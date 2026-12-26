# T-section by stitching two blocks (2D). Use for: Joints, flanges and webs, any shape made from rectangles that share an edge.
# Check it: app-opt -i 18_t_section_2d.i --mesh-only
[Mesh]
  [flange]
    type = GeneratedMeshGenerator
    dim = 2
    nx = 30
    ny = 3
    xmin = -0.15
    xmax = 0.15
    ymin = 0.2
    ymax = 0.23
    boundary_name_prefix = flange
  []
  [web]
    type = GeneratedMeshGenerator
    dim = 2
    nx = 2
    ny = 20
    xmin = -0.01
    xmax = 0.01
    ymin = 0
    ymax = 0.2
    boundary_name_prefix = web
  []
  [web_id]
    type = SubdomainIDGenerator
    input = web
    subdomain_id = 1
  []
  [stitch]
    type = StitchedMeshGenerator
    inputs = 'flange web_id'
    stitch_boundaries_pairs = 'flange_bottom web_top'
    clear_stitched_boundary_ids = false
  []
[]
