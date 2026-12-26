# Beam with point supports and a load point (2D). Use for: Three- and four-point bending, simply supported beams, point loads.
# Check it: app-opt -i 16_beam_supports_2d.i --mesh-only
[Mesh]
  [beam]
    type = GeneratedMeshGenerator
    dim = 2
    nx = 100
    ny = 10
    xmax = 1
    ymax = 0.1
    elem_type = QUAD8
  []
  [pin]
    type = ExtraNodesetGenerator
    input = beam
    coord = '0 0 0'
    new_boundary = pin
  []
  [roller]
    type = ExtraNodesetGenerator
    input = pin
    coord = '1 0 0'
    new_boundary = roller
  []
  [load_point]
    type = ExtraNodesetGenerator
    input = roller
    coord = '0.5 0.1 0'
    new_boundary = load_point
  []
[]
