# Thick cylinder as an axisymmetric slice (RZ) (2D). Use for: Pressurized pipes and vessels, hot cylinders, rotating disks: anything symmetric about an axis.
# Check it: app-opt -i 08_rz_cylinder_slice.i --mesh-only
[Mesh]
  coord_type = RZ
  [slice]
    type = GeneratedMeshGenerator
    dim = 2
    nx = 40
    ny = 2
    xmin = 0.1
    xmax = 0.3
    ymin = 0
    ymax = 0.01
  []
  [names]
    type = RenameBoundaryGenerator
    input = slice
    old_boundary = 'left right'
    new_boundary = 'inner outer'
  []
[]
