# Box with quadratic HEX20 elements (3D). Use for: 3D bending and stress concentrations, where linear HEX8 elements lock.
# Check it: app-opt -i 24_box_hex20_3d.i --mesh-only
[Mesh]
  [box]
    type = GeneratedMeshGenerator
    dim = 3
    nx = 10
    ny = 2
    nz = 2
    xmax = 1
    ymax = 0.1
    zmax = 0.1
    elem_type = HEX20
  []
[]
