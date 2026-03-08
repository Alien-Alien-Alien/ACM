import numpy as np


DRY_MASS = 500.0  
INITIAL_FUEL_MASS = 50.0 
ISP = 300.0
G0 = 9.80665

def calculate_mass_loss(current_mass, delta_v_mag):
    dm = current_mass * (1 - np.exp(-delta_v_mag / (ISP * G0)))
    return dm