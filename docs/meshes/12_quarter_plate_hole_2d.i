# Quarter plate with a circular hole (2D). Use for: Stress concentration at a hole (Kirsch problem), thermal stress at a hole.
# Check it: app-opt -i 12_quarter_plate_hole_2d.i --mesh-only
[Mesh]
  [ccm]
    type = ConcentricCircleMeshGenerator
    num_sectors = 24
    radii = '0.01 0.02 0.05'
    rings = '2 8 8 10'
    has_outer_square = on
    pitch = 0.4
    preserve_volumes = off
    portion = top_right
    smoothing_max_it = 3
  []
  [hole]
    type = BlockDeletionGenerator
    input = ccm
    block = 1
    new_boundary = hole
  []
[]
