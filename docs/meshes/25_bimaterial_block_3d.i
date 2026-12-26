# Two-material block with an interface (3D). Use for: Bonded joints, coatings, thermal mismatch between materials in 3D.
# Check it: app-opt -i 25_bimaterial_block_3d.i --mesh-only
[Mesh]
  [block]
    type = CartesianMeshGenerator
    dim = 3
    dx = '0.5 0.5'
    ix = '10 10'
    dy = '0.2'
    iy = '4'
    dz = '0.2'
    iz = '4'
    subdomain_id = '1 2'
  []
  [names]
    type = RenameBlockGenerator
    input = block
    old_block = '1 2'
    new_block = 'left_part right_part'
  []
  [interface]
    type = SideSetsBetweenSubdomainsGenerator
    input = names
    primary_block = left_part
    paired_block = right_part
    new_boundary = interface
  []
[]
