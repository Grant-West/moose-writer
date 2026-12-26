# Quadratic (second-order) elements (2D). Use for: Bending, stress concentrations, contact: anywhere linear elements are too stiff or too coarse.
# Check it: app-opt -i 06_second_order_2d.i --mesh-only
[Mesh]
  [plate]
    type = GeneratedMeshGenerator
    dim = 2
    nx = 20
    ny = 10
    xmax = 2
    ymax = 1
    elem_type = QUAD8
  []
[]
