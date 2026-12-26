# Bar or slab (1D). Use for: 1D conduction through a wall, an axial bar, any problem that varies along one coordinate.
# Check it: app-opt -i 01_bar_1d.i --mesh-only
[Mesh]
  [bar]
    type = GeneratedMeshGenerator
    dim = 1
    nx = 50
    xmin = 0
    xmax = 2
  []
[]
