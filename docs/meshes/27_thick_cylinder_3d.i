# Quarter of a thick cylinder in 3D (3D). Use for: Pressure vessels and pipes when a 3D model is needed (end effects, non-axisymmetric loads).
# Check it: app-opt -i 27_thick_cylinder_3d.i --mesh-only
[Mesh]
  [ring]
    type = AnnularMeshGenerator
    rmin = 0.1
    rmax = 0.2
    nr = 6
    nt = 12
    dmin = 0
    dmax = 90
  []
  [extrude]
    type = AdvancedExtruderGenerator
    input = ring
    direction = '0 0 1'
    heights = 0.4
    num_layers = 10
    bottom_boundary = 100
    top_boundary = 101
  []
  [names]
    type = RenameBoundaryGenerator
    input = extrude
    old_boundary = '100 101 rmin rmax dmin dmax'
    new_boundary = 'bottom_end top_end inner outer sym_y sym_x'
  []
[]
