# Load on part of an edge (2D). Use for: A punch, a pressure pad, a heat flux over a strip, a partial support.
# Check it: app-opt -i 17_load_patch_2d.i --mesh-only
[Mesh]
  [block]
    type = GeneratedMeshGenerator
    dim = 2
    nx = 40
    ny = 20
    xmax = 2
    ymax = 1
  []
  [patch]
    type = ParsedGenerateSideset
    input = block
    combinatorial_geometry = 'y > 1 - 1e-6 & x > 0.8 - 1e-6 & x < 1.2 + 1e-6'
    included_boundaries = top
    new_sideset_name = load_patch
  []
[]
