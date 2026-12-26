# Solid cylinder (round bar) (3D). Use for: Round bars in torsion or tension, shafts, pins.
# Check it: app-opt -i 28_solid_cylinder_3d.i --mesh-only
[Mesh]
  [disk]
    type = ConcentricCircleMeshGenerator
    num_sectors = 6
    radii = '0.02 0.05'
    rings = '3 4'
    has_outer_square = false
    preserve_volumes = true
  []
  [extrude]
    type = AdvancedExtruderGenerator
    input = disk
    direction = '0 0 1'
    heights = 0.5
    num_layers = 20
    bottom_boundary = 100
    top_boundary = 101
  []
  [names]
    type = RenameBoundaryGenerator
    input = extrude
    old_boundary = '100 101'
    new_boundary = 'bottom_end top_end'
  []
[]
