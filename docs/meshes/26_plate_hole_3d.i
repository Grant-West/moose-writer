# 3D plate with a hole (extruded quarter model) (3D). Use for: Thick plates with holes, bolt holes, 3D stress concentration.
# Check it: app-opt -i 26_plate_hole_3d.i --mesh-only
[Mesh]
  [ccm]
    type = ConcentricCircleMeshGenerator
    num_sectors = 12
    radii = '0.01 0.02 0.05'
    rings = '2 4 4 6'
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
  [extrude]
    type = AdvancedExtruderGenerator
    input = hole
    direction = '0 0 1'
    heights = 0.01
    num_layers = 3
    bottom_boundary = 100
    top_boundary = 101
  []
  [names]
    type = RenameBoundaryGenerator
    input = extrude
    old_boundary = '100 101'
    new_boundary = 'back front'
  []
[]
