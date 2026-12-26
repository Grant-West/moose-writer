# Rotate and move a mesh (2D). Use for: Parts that are not aligned with the axes, or that need to sit at a given position.
# Check it: app-opt -i 21_transform_2d.i --mesh-only
[Mesh]
  [bar]
    type = GeneratedMeshGenerator
    dim = 2
    nx = 20
    ny = 4
    xmax = 1
    ymax = 0.1
  []
  [rotate]
    type = TransformGenerator
    input = bar
    transform = ROTATE
    vector_value = '30 0 0'
  []
  [move]
    type = TransformGenerator
    input = rotate
    transform = TRANSLATE
    vector_value = '0.5 0.2 0'
  []
[]
