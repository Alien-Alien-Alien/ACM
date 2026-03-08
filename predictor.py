import numpy as np
from scipy.spatial import KDTree
from .engine import rk4_step

def predict_conjunctions(satellites, debris, horizon=86400, dt_predict=60):
    
    warnings = []
   
    temp_sats = {s_id: {"r": np.copy(s.r), "v": np.copy(s.v)} for s_id, s in satellites.items()}
    temp_deb = {d_id: {"r": np.copy(d["r"]), "v": np.copy(d["v"])} for d_id, d in debris.items()}
    
    for t_future in range(0, horizon, dt_predict):
        # 
        for s in temp_sats.values():
            s["r"], s["v"] = rk4_step(s["r"], s["v"], dt_predict)
        for d in temp_deb.values():
            d["r"], d["v"] = rk4_step(d["r"], d["v"], dt_predict)
            
        # 
        s_pos = [s["r"] for s in temp_sats.values()]
        d_pos = [d["r"] for d in temp_deb.values()]
        
        if d_pos:
            tree = KDTree(d_pos)
            
            danger_zones = tree.query_ball_point(s_pos, r=0.5)
            
            for sat_idx, debris_indices in enumerate(danger_zones):
                if debris_indices:
                    sat_id = list(temp_sats.keys())[sat_idx]
                    for d_idx in debris_indices:
                        deb_id = list(temp_deb.keys())[d_idx]
                        warnings.append((sat_id, deb_id, t_future))
        
       
        if len(warnings) > 10: break 
        
    return warnings