# Hollow sphere along the radius (RSPHERICAL) (1D). Use for: Thick spheres under pressure, radial heat flow in a sphere.
# Check it: app-opt -i 03_sphere_radial_1d.i --mesh-only
[Mesh]
  coord_type = RSPHERICAL
  [line]
    type = GeneratedMeshGenerator
    dim = 1
    nx = 40
    xmin = 0.2
    xmax = 0.4
  []
  [names]
    type = RenameBoundaryGenerator
    input = line
    old_boundary = 'left right'
    new_boundary = 'inner outer'
  []
[]
