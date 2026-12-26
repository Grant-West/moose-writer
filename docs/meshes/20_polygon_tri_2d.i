# Any polygon, filled with triangles (2D). Use for: Irregular outlines: gussets, wedges, cross-sections that are not made of rectangles.
# Check it: app-opt -i 20_polygon_tri_2d.i --mesh-only
[Mesh]
  [outline]
    type = PolyLineMeshGenerator
    points = '0 0 0  2 0 0  2 0.5 0  1 1.5 0  0 1 0'
    loop = true
    num_edges_between_points = 8
  []
  [fill]
    type = XYDelaunayGenerator
    boundary = outline
    desired_area = 0.005
    output_boundary = outer
  []
[]
