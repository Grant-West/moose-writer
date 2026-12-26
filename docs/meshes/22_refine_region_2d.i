# Refine only one region (2D). Use for: Finer elements near a hole, crack, load or interface, without refining everywhere.
# Check it: app-opt -i 22_refine_region_2d.i --mesh-only
[Mesh]
  [plate]
    type = GeneratedMeshGenerator
    dim = 2
    nx = 20
    ny = 10
    xmax = 2
    ymax = 1
  []
  [region]
    type = SubdomainBoundingBoxGenerator
    input = plate
    block_id = 1
    bottom_left = '0.8 0 0'
    top_right = '1.2 1 0'
  []
  [refine]
    type = RefineBlockGenerator
    input = region
    block = 1
    refinement = 2
  []
[]
