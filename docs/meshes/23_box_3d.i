# Box (3D). Use for: 3D blocks, bars and plates.
# Check it: app-opt -i 23_box_3d.i --mesh-only
[Mesh]
  [box]
    type = GeneratedMeshGenerator
    dim = 3
    nx = 20
    ny = 4
    nz = 4
    xmax = 2
    ymax = 0.2
    zmax = 0.2
  []
[]
