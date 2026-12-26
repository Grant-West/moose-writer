# L-shaped part (cutting a block out) (2D). Use for: Brackets, re-entrant corners, any shape made by removing rectangles.
# Check it: app-opt -i 14_l_shape_2d.i --mesh-only
[Mesh]
  [square]
    type = GeneratedMeshGenerator
    dim = 2
    nx = 20
    ny = 20
    xmax = 2
    ymax = 2
  []
  [corner]
    type = SubdomainBoundingBoxGenerator
    input = square
    block_id = 1
    bottom_left = '1 1 0'
    top_right = '2 2 0'
  []
  [cut]
    type = BlockDeletionGenerator
    input = corner
    block = 1
    new_boundary = notch
  []
[]
