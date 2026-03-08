import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException
from scipy.spatial import KDTree
from datetime import datetime, timedelta
import os
import httpx # Required for internal API calls
from .model import Satellite
from .physics.integrator import rk4_step, get_rtn_matrix, check_ground_station_los
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins for hackathon testing
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)



app = FastAPI(title="AETHER ACM - Orbital Debris Avoidance")

# Global State
satellites = {} 
debris = {}      
current_sim_time = None

# Load Ground Stations (Spec 5.5.1)
GROUND_STATIONS = []
gs_path = os.path.join(os.path.dirname(__file__), "data", "ground_stations.csv")
if os.path.exists(gs_path):
    df = pd.read_csv(gs_path)
    GROUND_STATIONS = df.to_dict('records')

# --- Evasion Logic Helper ---
def calculate_evasion_sequence(sat_id, tca_time):
    """
    Calculates a 2-burn sequence: Evasion (T-20m) and Recovery (T+15m).
    Uses a transverse (y-axis) shift for maximum efficiency.
    """
    # 1. Evasion Burn (Prograde in RTN)
    evasion_time = tca_time - timedelta(minutes=20)
    dv_evasion_rtn = {"x": 0.0, "y": 0.005, "z": 0.0} # 5 m/s transverse
    
    # 2. Recovery Burn (Retrograde in RTN)
    # 35 mins after evasion satisfies the 600s cooldown requirement
    recovery_time = tca_time + timedelta(minutes=15) 
    dv_recovery_rtn = {"x": 0.0, "y": -0.005, "z": 0.0}
    
    return {
        "satelliteId": sat_id,
        "maneuver_sequence": [
            {
                "burnTime": evasion_time.isoformat() + "Z",
                "deltaV_vector": dv_evasion_rtn
            },
            {
                "burnTime": recovery_time.isoformat() + "Z",
                "deltaV_vector": dv_recovery_rtn
            }
        ]
    }

# --- API Endpoints ---

@app.post("/api/telemetry")
async def telemetry(data: dict):
    global current_sim_time
    try:
        ts_str = data["timestamp"].replace("Z", "+00:00")
        current_sim_time = datetime.fromisoformat(ts_str)
        
        for obj in data["objects"]:
            r = [obj["r"]["x"], obj["r"]["y"], obj["r"]["z"]]
            v = [obj["v"]["x"], obj["v"]["y"], obj["v"]["z"]]
            
            if obj["type"] == "SATELLITE":
                satellites[obj["id"]] = Satellite(obj["id"], r, v)
            else:
                debris[obj["id"]] = {"r": np.array(r), "v": np.array(v)}

        # Run 24h prediction
        conjunctions = run_predictive_ca(satellites, debris)
        
        # AUTOMATION: For every conjunction found, trigger evasion
        for conj in conjunctions:
            maneuver_payload = calculate_evasion_sequence(conj["sat_id"], conj["tca"])
            # Internally schedule the maneuver
            await schedule_maneuver(maneuver_payload)

        return {
            "status": "ACK",
            "processed_count": len(data["objects"]),
            "active_cdm_warnings": len(conjunctions)
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/maneuver/schedule")
async def schedule_maneuver(data: dict):
    sat_id = data.get("satelliteId")
    sat = satellites.get(sat_id)
    if not sat:
        return {"status": "ERROR", "msg": "Satellite not found"}

    scheduled_count = 0
    for burn in data.get("maneuver_sequence", []):
        try:
            burn_ts = datetime.fromisoformat(burn["burnTime"].replace("Z", "+00:00"))
            
            # Validation: 10s Future Buffer
            if (burn_ts - current_sim_time).total_seconds() < 10:
                continue
            
            dv_rtn = np.array([
                burn["deltaV_vector"]["x"], 
                burn["deltaV_vector"]["y"], 
                burn["deltaV_vector"]["z"]
            ], dtype=float)

            # Validation: 15 m/s Limit
            if np.linalg.norm(dv_rtn) > 0.015:
                continue

            # Convert RTN to ECI for the physics engine
            rtn_to_eci_mat = get_rtn_matrix(sat.r, sat.v)
            dv_eci = rtn_to_eci_mat @ dv_rtn
            
            sat.plans.append((burn_ts, dv_eci))
            scheduled_count += 1
            
        except Exception as e:
            print(f"Error processing burn: {e}")
            continue

    return {"status": "SCHEDULED", "maneuvers_count": scheduled_count}

@app.post("/api/simulate/step")
async def simulate_step(data: dict):
    global current_sim_time
    if current_sim_time is None:
        return {"status": "ERROR", "msg": "No telemetry initialized"}

    step_seconds = data["step_seconds"]
    dt = 10.0 
    iterations = int(step_seconds / dt)
    maneuvers_executed = 0

    for _ in range(iterations):
        current_sim_time += timedelta(seconds=dt)
        
        # Apply Scheduled Burns
        for sat in satellites.values():
            for b_time, dv_eci in list(sat.plans):
                if current_sim_time >= b_time:
                    # Cooldown logic is handled inside sat.apply_burn
                    if sat.apply_burn(dv_eci, current_sim_time.timestamp()):
                        maneuvers_executed += 1
                    sat.plans.remove((b_time, dv_eci))

        # Propagate All
        for sat in satellites.values():
            sat.r, sat.v = rk4_step(sat.r, sat.v, dt)
        for d_id in debris:
            debris[d_id]["r"], debris[d_id]["v"] = rk4_step(debris[d_id]["r"], debris[d_id]["v"], dt)

    # Collision Check
    sat_pos = [s.r for s in satellites.values()]
    deb_pos = [d["r"] for d in debris.values()]
    collisions_count = 0
    if deb_pos and sat_pos:
        tree = KDTree(deb_pos)
        results = tree.query_ball_point(sat_pos, r=0.1)
        collisions_count = sum(len(match) for match in results)

    return {
        "status": "STEP_COMPLETE",
        "new_timestamp": current_sim_time.isoformat(),
        "collisions_detected": collisions_count,
        "maneuvers_executed": maneuvers_executed
    }

@app.get("/api/visualization/snapshot")
async def get_snapshot():
    def eci_to_geodetic(r):
        x, y, z = r
        dist = np.linalg.norm(r)
        lat = np.degrees(np.arcsin(z / dist))
        lon = np.degrees(np.arctan2(y, x))
        return lat, lon, dist - 6378.137

    sat_data = []
    for s in satellites.values():
        lat, lon, alt = eci_to_geodetic(s.r)
        sat_data.append({
            "id": s.id, "lat": lat, "lon": lon,
            "fuel_kg": round(s.fuel, 2),
            "status": "NOMINAL" if s.is_nominal() else "WARNING"
        })

    debris_cloud = []
    for d_id, d_val in debris.items():
        d_lat, d_lon, d_alt = eci_to_geodetic(d_val["r"])
        debris_cloud.append([d_id, d_lat, d_lon, d_alt])

    return {
        "timestamp": current_sim_time.isoformat() if current_sim_time else "",
        "satellites": sat_data,
        "debris_cloud": debris_cloud
    }

def run_predictive_ca(sats, debris_field, horizon_hours=24):
    """
    Modified to return a list of specific conjunction events (sat_id and TCA).
    """
    conjunction_events = []
    dt = 300 
    steps = int((horizon_hours * 3600) / dt)
    
    # Deep copy for simulation
    temp_sats = {sid: {"r": np.copy(s.r), "v": np.copy(s.v)} for sid, s in sats.items()}
    temp_deb = {did: {"r": np.copy(d["r"]), "v": np.copy(d["v"])} for did, d in debris_field.items()}

    for i in range(steps):
        current_step_time = current_sim_time + timedelta(seconds=i*dt)
        for s in temp_sats.values():
            s["r"], s["v"] = rk4_step(s["r"], s["v"], dt)
        for d in temp_deb.values():
            d["r"], d["v"] = rk4_step(d["r"], d["v"], dt)
        
        s_ids = list(temp_sats.keys())
        s_pos = [s["r"] for s in temp_sats.values()]
        d_pos = [d["r"] for d in temp_deb.values()]
        
        if d_pos and s_pos:
            tree = KDTree(d_pos)
            hits = tree.query_ball_point(s_pos, r=0.1)
            
            for sat_idx, hit_list in enumerate(hits):
                if hit_list:
                    conjunction_events.append({
                        "sat_id": s_ids[sat_idx],
                        "tca": current_step_time
                    })
                    # To prevent duplicate maneuvers for the same event, 
                    # you would normally break or flag this satellite here.
                    
    return conjunction_events


