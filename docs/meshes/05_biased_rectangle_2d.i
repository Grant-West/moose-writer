# Rectangle graded toward one edge (2D). Use for: Boundary layers, steep gradients near a loaded or heated edge.
# Check it: app-opt -i 05_biased_rectangle_2d.i --mesh-only
[Mesh]
  [plate]
    type = GeneratedMeshGenerator
    dim = 2
    nx = 30
    ny = 30
    xmax = 1
    ymax = 1
    bias_x = 0.9
    bias_y = 1.1
  []
[]
