# Rectangle (2D). Use for: Plates, plane strain and plane stress sections, 2D heat conduction.
# Check it: app-opt -i 04_rectangle_2d.i --mesh-only
[Mesh]
  [plate]
    type = GeneratedMeshGenerator
    dim = 2
    nx = 40
    ny = 20
    xmin = 0
    xmax = 2
    ymin = 0
    ymax = 1
  []
[]
