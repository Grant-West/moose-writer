# C-ring with a slot, rotated into the x-z plane (3D). Use for: Split rings, C-ring compression tests, any extruded ring with a cut.
# Check it: app-opt -i 30_c_ring_3d.i --mesh-only
[Mesh]
  [ring2d]
    type = AnnularMeshGenerator
    rmin = 40
    rmax = 50
    nr = 4
    nt = 144
  []
  [ring3d]
    type = AdvancedExtruderGenerator
    input = ring2d
    direction = '0 0 -1'
    heights = 10
    num_layers = 4
  []
  [to_xz]
    type = ParsedNodeTransformGenerator
    input = ring3d
    x_function = 'x'
    y_function = '-z'
    z_function = 'y + 50'
  []
  [slot]
    type = ParsedSubdomainMeshGenerator
    input = to_xz
    combinatorial_geometry = 'x > 0 & z > 40 & z < 60'
    block_id = 9
  []
  [cut]
    type = BlockDeletionGenerator
    input = slot
    block = 9
  []
  [quadratic]
    type = ElementOrderConversionGenerator
    input = cut
    conversion_type = SECOND_ORDER_NONFULL
  []
  [top_line]
    type = BoundingBoxNodeSetGenerator
    input = quadratic
    new_boundary = top_line
    bottom_left = '-0.01 -1 99.99'
    top_right = '0.01 11 100.01'
  []
  [bottom_line]
    type = BoundingBoxNodeSetGenerator
    input = top_line
    new_boundary = bottom_line
    bottom_left = '-0.01 -1 -0.01'
    top_right = '0.01 11 0.01'
  []
[]
