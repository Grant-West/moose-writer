# Layered (sandwich) plate (2D). Use for: Composites, coatings, multilayer walls in 2D.
# Check it: app-opt -i 07_layered_plate_2d.i --mesh-only
[Mesh]
  [layers]
    type = CartesianMeshGenerator
    dim = 2
    dx = '1'
    ix = '40'
    dy = '0.02 0.1 0.02'
    iy = '3 8 3'
    subdomain_id = '1 2 3'
  []
  [names]
    type = RenameBlockGenerator
    input = layers
    old_block = '1 2 3'
    new_block = 'skin_bottom core skin_top'
  []
[]
