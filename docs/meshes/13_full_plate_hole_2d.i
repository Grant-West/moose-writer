# Full plate with a central hole (2D). Use for: When the loading is not symmetric, so a quarter model can't be used.
# Check it: app-opt -i 13_full_plate_hole_2d.i --mesh-only
[Mesh]
  [ccm]
    type = ConcentricCircleMeshGenerator
    num_sectors = 12
    radii = '0.01 0.02 0.05'
    rings = '2 6 6 8'
    has_outer_square = on
    pitch = 0.4
    preserve_volumes = off
    smoothing_max_it = 3
  []
  [hole]
    type = BlockDeletionGenerator
    input = ccm
    block = 1
    new_boundary = hole
  []
[]
