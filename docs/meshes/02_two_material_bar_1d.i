# Two-material bar with a named interface (1D). Use for: Layered walls, bimaterial bars, anything with different materials along a line.
# Check it: app-opt -i 02_two_material_bar_1d.i --mesh-only
[Mesh]
  [bar]
    type = CartesianMeshGenerator
    dim = 1
    dx = '0.2 0.3'
    ix = '8 12'
    subdomain_id = '1 2'
  []
  [names]
    type = RenameBlockGenerator
    input = bar
    old_block = '1 2'
    new_block = 'aluminum steel'
  []
  [interface]
    type = SideSetsBetweenSubdomainsGenerator
    input = names
    primary_block = aluminum
    paired_block = steel
    new_boundary = interface
  []
[]
