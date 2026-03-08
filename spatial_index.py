from scipy.spatial import KDTree

def find_collisions(satellite_positions, debris_positions):
    
    if not debris_positions: return []

    tree = KDTree(debris_positions)
    
    collisions = tree.query_ball_point(satellite_positions, r=0.1)
    return collisions