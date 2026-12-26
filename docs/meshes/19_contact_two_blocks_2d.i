# Two separate bodies for contact (2D). Use for: Indentation, a punch on a block, any problem where two parts touch but are not joined.
# Check it: app-opt -i 19_contact_two_blocks_2d.i --mesh-only
[Mesh]
  [base]
    type = GeneratedMeshGenerator
    dim = 2
    nx = 20
    ny = 10
    xmax = 2
    ymax = 1
    boundary_name_prefix = base
  []
  [punch]
    type = GeneratedMeshGenerator
    dim = 2
    nx = 8
    ny = 6
    xmin = 0.7
    xmax = 1.3
    ymin = 1
    ymax = 1.4
    boundary_name_prefix = punch
    boundary_id_offset = 10
  []
  [punch_id]
    type = SubdomainIDGenerator
    input = punch
    subdomain_id = 1
  []
  [combine]
    type = CombinerGenerator
    inputs = 'base punch_id'
  []
  [names]
    type = RenameBlockGenerator
    input = combine
    old_block = '0 1'
    new_block = 'base punch'
  []
[]
