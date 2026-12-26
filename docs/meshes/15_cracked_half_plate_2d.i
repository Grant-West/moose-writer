# Edge-cracked plate (half model) with crack tip and ligament (2D). Use for: Fracture mechanics: J-integral, stress intensity factors, phase-field crack setups.
# Check it: app-opt -i 15_cracked_half_plate_2d.i --mesh-only
[Mesh]
  [plate]
    type = GeneratedMeshGenerator
    dim = 2
    nx = 40
    ny = 40
    xmax = 1
    ymax = 1
  []
  [ligament]
    type = ParsedGenerateSideset
    input = plate
    combinatorial_geometry = 'y < 1e-6 & x > 0.3 - 1e-6'
    included_boundaries = bottom
    new_sideset_name = ligament
  []
  [tip]
    type = ExtraNodesetGenerator
    input = ligament
    coord = '0.3 0 0'
    new_boundary = crack_tip
  []
[]
