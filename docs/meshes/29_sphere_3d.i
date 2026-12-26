# Solid sphere (3D). Use for: Spheres and balls in 3D, for example contact with a plane or thermal shock.
# Check it: app-opt -i 29_sphere_3d.i --mesh-only
[Mesh]
  [ball]
    type = SphereMeshGenerator
    radius = 0.1
    nr = 3
  []
  [names]
    type = RenameBoundaryGenerator
    input = ball
    old_boundary = 0
    new_boundary = outer
  []
[]
