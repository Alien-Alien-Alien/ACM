import numpy as np

MU = 398600.4418
RE = 6378.137
J2 = 1.08263e-3

def get_j2_acceleration(r):
    r_mag = np.linalg.norm(r)
    z_sq_r_sq = (r[2]**2) / (r_mag**2)
    factor = (1.5 * J2 * MU * RE**2) / (r_mag**5)
    return factor * np.array([
        r[0] * (5 * z_sq_r_sq - 1),
        r[1] * (5 * z_sq_r_sq - 1),
        r[2] * (5 * z_sq_r_sq - 3)
    ])

def get_rtn_matrix(r, v):
   
    r_hat = r / np.linalg.norm(r)
    h = np.cross(r, v)
    n_hat = h / np.linalg.norm(h)
    t_hat = np.cross(n_hat, r_hat)
    return np.column_stack((r_hat, t_hat, n_hat)) # RTN to ECI Matrix

def rk4_step(r, v, dt):
    def accel(pos):
        return -(MU / np.linalg.norm(pos)**3) * pos + get_j2_acceleration(pos)
    
    
    k1_v = accel(r)
    k1_r = v
    
    k2_v = accel(r + 0.5 * dt * k1_r)
    k2_r = v + 0.5 * dt * k1_v
    
    k3_v = accel(r + 0.5 * dt * k2_r)
    k3_r = v + 0.5 * dt * k2_v
    
    k4_v = accel(r + dt * k3_r)
    k4_r = v + dt * k3_v
    
    new_r = r + (dt/6.0) * (k1_r + 2*k2_r + 2*k3_r + k4_r)
    new_v = v + (dt/6.0) * (k1_v + 2*k2_v + 2*k3_v + k4_v)
    return new_r, new_v

def check_ground_station_los(sat_r, stations_list):
    
    RE = 6378.137
    sat_norm = np.linalg.norm(sat_r)
    
    for station_r in stations_list:
        station_r = np.array(station_r)
        
        dot_product = np.dot(sat_r, station_r) / (sat_norm * np.linalg.norm(station_r))
        # Elevation angle check (simplification: if dot product > RE/sat_dist, it's visible)
        if dot_product > (RE / sat_norm):
            return True
    return False