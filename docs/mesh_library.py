"""Mesh library source: each entry is verified with --mesh-only, then written to docs/meshes/*.i and docs/MESHING.md."""

LIB = []


def add(key, cat, title, use, mesh, tip="", coord=""):
    LIB.append(dict(key=key, cat=cat, title=title, use=use, mesh=mesh.strip("\n"), tip=tip, coord=coord))


# ---------------------------------------------------------------- 1D
add("bar_1d", "1D", "Bar or slab", "1D conduction through a wall, an axial bar, any problem that varies along one coordinate.", """
[Mesh]
  [bar]
    type = GeneratedMeshGenerator
    dim = 1
    nx = 50
    xmin = 0
    xmax = 2
  []
[]
""", "The ends are `left` (x = xmin) and `right` (x = xmax). For elasticity in 1D use `displacements = 'disp_x'`.")

add("two_material_bar_1d", "1D", "Two-material bar with a named interface",
    "Layered walls, bimaterial bars, anything with different materials along a line.", """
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
""", "`dx` lists the length of each segment, `ix` the elements in each, and `subdomain_id` the block of each. Assign materials with `block = aluminum` and `block = steel`. This replaces the `SubdomainBoundingBoxGenerator` approach, which fails on 1D lines.")

add("sphere_radial_1d", "1D", "Hollow sphere along the radius (RSPHERICAL)",
    "Thick spheres under pressure, radial heat flow in a sphere.", """
[Mesh]
  coord_type = RSPHERICAL
  [line]
    type = GeneratedMeshGenerator
    dim = 1
    nx = 40
    xmin = 0.2
    xmax = 0.4
  []
  [names]
    type = RenameBoundaryGenerator
    input = line
    old_boundary = 'left right'
    new_boundary = 'inner outer'
  []
[]
""", "x is the radius. `coord_type` goes directly in `[Mesh]`, not in a sub-block or in `[Problem]`. In RSPHERICAL the hoop stress is `stress_yy` (and `stress_zz`). No special stress-divergence object is needed: the `Physics/SolidMechanics/QuasiStatic` action handles the coordinate system.",
    coord="RSPHERICAL")

# ---------------------------------------------------------------- 2D basic
add("rectangle_2d", "2D", "Rectangle", "Plates, plane strain and plane stress sections, 2D heat conduction.", """
[Mesh]
  [plate]
    type = GeneratedMeshGenerator
    dim = 2
    nx = 40
    ny = 20
    xmin = 0
    xmax = 2
    ymin = 0
    ymax = 1
  []
[]
""", "The sides are `left`, `right`, `bottom` and `top`. Choose nx and ny so the elements are roughly square.")

add("biased_rectangle_2d", "2D", "Rectangle graded toward one edge",
    "Boundary layers, steep gradients near a loaded or heated edge.", """
[Mesh]
  [plate]
    type = GeneratedMeshGenerator
    dim = 2
    nx = 30
    ny = 30
    xmax = 1
    ymax = 1
    bias_x = 0.9
    bias_y = 1.1
  []
[]
""", "`bias_x` is the ratio of each element's width to the previous one, going in +x. A value below 1 makes elements shrink toward `right`, and above 1 makes them grow. Keep it between 0.5 and 2.")

add("second_order_2d", "2D", "Quadratic (second-order) elements",
    "Bending, stress concentrations, contact: anywhere linear elements are too stiff or too coarse.", """
[Mesh]
  [plate]
    type = GeneratedMeshGenerator
    dim = 2
    nx = 20
    ny = 10
    xmax = 2
    ymax = 1
    elem_type = QUAD8
  []
[]
""", "With QUAD8, QUAD9, TRI6, HEX20 or HEX27 elements, set `order = SECOND` on the variables (`Physics/SolidMechanics/QuasiStatic` does this itself), and on any LAGRANGE AuxVariable used with `save_in`.")

add("layered_plate_2d", "2D", "Layered (sandwich) plate",
    "Composites, coatings, multilayer walls in 2D.", """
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
""", "`subdomain_id` has one entry per cell of the dx × dy grid, row by row from the bottom. Here there is 1 column and 3 rows.")

add("rz_cylinder_slice", "2D", "Thick cylinder as an axisymmetric slice (RZ)",
    "Pressurized pipes and vessels, hot cylinders, rotating disks: anything symmetric about an axis.", """
[Mesh]
  coord_type = RZ
  [slice]
    type = GeneratedMeshGenerator
    dim = 2
    nx = 40
    ny = 2
    xmin = 0.1
    xmax = 0.3
    ymin = 0
    ymax = 0.01
  []
  [names]
    type = RenameBoundaryGenerator
    input = slice
    old_boundary = 'left right'
    new_boundary = 'inner outer'
  []
[]
""", "x is the radius and y is the axis. In RZ the hoop stress is **`stress_zz`**, not `stress_yy`. Hold `top` and `bottom` in y for a long cylinder (plane strain). Use `ComputeAxisymmetricRZSmallStrain` if you write the strain material yourself.",
    coord="RZ")

add("annulus_2d", "2D", "Ring (annulus) in the plane",
    "Rings, tubes in cross-section (plane strain), disks with a hole.", """
[Mesh]
  [ring]
    type = AnnularMeshGenerator
    rmin = 0.1
    rmax = 0.3
    nr = 10
    nt = 72
  []
[]
""", "The boundaries are `rmin` (inner) and `rmax` (outer). AnnularMeshGenerator only makes 2D meshes; extrude it for 3D (see the 3D cylinder below).")

add("quarter_annulus_2d", "2D", "Quarter ring with symmetry edges",
    "Quarter models of pipes and rings in plane strain.", """
[Mesh]
  [ring]
    type = AnnularMeshGenerator
    rmin = 0.1
    rmax = 0.3
    nr = 10
    nt = 24
    dmin = 0
    dmax = 90
  []
[]
""", "`dmin` and `dmax` are angles in **degrees**. They also name the straight edges: `dmin` lies along +x (hold it in y) and `dmax` along +y (hold it in x).")

add("disk_2d", "2D", "Solid disk (all quadrilaterals)", "Solid circular sections, disks, round bars in cross-section.", """
[Mesh]
  [disk]
    type = ConcentricCircleMeshGenerator
    num_sectors = 8
    radii = '0.05 0.1'
    rings = '4 6'
    has_outer_square = false
    preserve_volumes = true
  []
[]
""", "`num_sectors` is per quarter circle. `rings` gives the element layers in each annulus, starting from the center. The outer circle is boundary `outer`.")

add("quarter_plate_hole_2d", "2D", "Quarter plate with a circular hole",
    "Stress concentration at a hole (Kirsch problem), thermal stress at a hole.", """
[Mesh]
  [ccm]
    type = ConcentricCircleMeshGenerator
    num_sectors = 24
    radii = '0.01 0.02 0.05'
    rings = '2 8 8 10'
    has_outer_square = on
    pitch = 0.4
    preserve_volumes = off
    portion = top_right
    smoothing_max_it = 3
  []
  [hole]
    type = BlockDeletionGenerator
    input = ccm
    block = 1
    new_boundary = hole
  []
[]
""", "The hole radius is 0.01 and the quarter plate spans 0 to 0.2 (pitch / 2). Deleting block 1, the inner disk, makes the hole and names its edge `hole`. Symmetry edges: `left` (hold in x) and `bottom` (hold in y). For peak stress at the hole, ask for nodal stresses.")

add("full_plate_hole_2d", "2D", "Full plate with a central hole",
    "When the loading is not symmetric, so a quarter model can't be used.", """
[Mesh]
  [ccm]
    type = ConcentricCircleMeshGenerator
    num_sectors = 12
    radii = '0.01 0.02 0.05'
    rings = '2 6 6 8'
    has_outer_square = on
    pitch = 0.4
    preserve_volumes = off
    smoothing_max_it = 3
  []
  [hole]
    type = BlockDeletionGenerator
    input = ccm
    block = 1
    new_boundary = hole
  []
[]
""", "The plate spans -0.2 to 0.2 in x and y. A full model has no symmetry edges, so to stop it floating, pin one corner node (see the beam example for `ExtraNodesetGenerator`).")

add("l_shape_2d", "2D", "L-shaped part (cutting a block out)",
    "Brackets, re-entrant corners, any shape made by removing rectangles.", """
[Mesh]
  [square]
    type = GeneratedMeshGenerator
    dim = 2
    nx = 20
    ny = 20
    xmax = 2
    ymax = 2
  []
  [corner]
    type = SubdomainBoundingBoxGenerator
    input = square
    block_id = 1
    bottom_left = '1 1 0'
    top_right = '2 2 0'
  []
  [cut]
    type = BlockDeletionGenerator
    input = corner
    block = 1
    new_boundary = notch
  []
[]
""", "Make sure the cut lines fall on element edges (here every 0.1). The new inner edges are named `notch`. The re-entrant corner at (1, 1) is a stress singularity: refine there, and don't trust the peak value.")

add("cracked_half_plate_2d", "2D", "Edge-cracked plate (half model) with crack tip and ligament",
    "Fracture mechanics: J-integral, stress intensity factors, phase-field crack setups.", """
[Mesh]
  [plate]
    type = GeneratedMeshGenerator
    dim = 2
    nx = 40
    ny = 40
    xmax = 1
    ymax = 1
  []
  [ligament]
    type = ParsedGenerateSideset
    input = plate
    combinatorial_geometry = 'y < 1e-6 & x > 0.3 - 1e-6'
    included_boundaries = bottom
    new_sideset_name = ligament
  []
  [tip]
    type = ExtraNodesetGenerator
    input = ligament
    coord = '0.3 0 0'
    new_boundary = crack_tip
  []
[]
""", "The upper half of a plate with an edge crack of length 0.3 along y = 0. Apply the symmetry condition (hold in y) on `ligament` only: the crack faces, the rest of `bottom`, stay free. `crack_tip` is the node at the tip, for `DomainIntegral` (`crack_front_points` or `boundary = crack_tip`). Put the tip on a node: here the spacing is 0.025.")

add("beam_supports_2d", "2D", "Beam with point supports and a load point",
    "Three- and four-point bending, simply supported beams, point loads.", """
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
""", "`pin`: hold x and y. `roller`: hold y only. Apply a point force at `load_point` with a `NodalKernel` (`UserForcingFunctionNodalKernel`) or a displacement with `DirichletBC`. Each coordinate must be an existing node.")

add("load_patch_2d", "2D", "Load on part of an edge",
    "A punch, a pressure pad, a heat flux over a strip, a partial support.", """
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
""", "Selects the sides of `top` between x = 0.8 and 1.2. The small 1e-6 tolerances make sure sides exactly on the limits are included. The full `top` still exists, so put the load on `load_patch`.")

add("t_section_2d", "2D", "T-section by stitching two blocks",
    "Joints, flanges and webs, any shape made from rectangles that share an edge.", """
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
""", "The two meshes must have matching nodes along the stitched edge. Here the flange spacing is 0.01 and the web is 0.02 wide with 2 elements. Boundary names keep their prefixes, such as `web_bottom` and `flange_top`. The web is block 1 and the flange block 0.")

add("contact_two_blocks_2d", "2D", "Two separate bodies for contact",
    "Indentation, a punch on a block, any problem where two parts touch but are not joined.", """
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
""", "The bodies touch at y = 1 but are not connected. Contact goes between `punch_bottom` (secondary, the finer or smaller surface) and `base_top` (primary). `boundary_id_offset` keeps the two bodies' boundary ids distinct. For mortar contact, use `line_search = none`.")

add("polygon_tri_2d", "2D", "Any polygon, filled with triangles",
    "Irregular outlines: gussets, wedges, cross-sections that are not made of rectangles.", """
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
""", "List the corners in order (counter-clockwise). `desired_area` sets the triangle size. All outer edges are one boundary, `outer`. To load one edge, add a `ParsedGenerateSideset` as in the load-patch example.")

add("transform_2d", "2D", "Rotate and move a mesh",
    "Parts that are not aligned with the axes, or that need to sit at a given position.", """
[Mesh]
  [bar]
    type = GeneratedMeshGenerator
    dim = 2
    nx = 20
    ny = 4
    xmax = 1
    ymax = 0.1
  []
  [rotate]
    type = TransformGenerator
    input = bar
    transform = ROTATE
    vector_value = '30 0 0'
  []
  [move]
    type = TransformGenerator
    input = rotate
    transform = TRANSLATE
    vector_value = '0.5 0.2 0'
  []
[]
""", "ROTATE takes Euler angles in degrees. In 2D the first value rotates about z. The side names (`left`, `top`, ...) follow the part, so `left` is still the bar's end even after rotation.")

add("refine_region_2d", "2D", "Refine only one region",
    "Finer elements near a hole, crack, load or interface, without refining everywhere.", """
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
""", "Each refinement level splits elements in half in each direction. The result has hanging nodes at the region's edge, which MOOSE handles automatically. Give block 1 the same material as block 0 (`block = '0 1'`).")

# ---------------------------------------------------------------- 3D
add("box_3d", "3D", "Box", "3D blocks, bars and plates.", """
[Mesh]
  [box]
    type = GeneratedMeshGenerator
    dim = 3
    nx = 20
    ny = 4
    nz = 4
    xmax = 2
    ymax = 0.2
    zmax = 0.2
  []
[]
""", "The faces are `left`/`right` (x), `bottom`/`top` (y) and `back`/`front` (z). In 3D, elasticity needs three displacements and enough supports to stop all six rigid motions.")

add("box_hex20_3d", "3D", "Box with quadratic HEX20 elements",
    "3D bending and stress concentrations, where linear HEX8 elements lock.", """
[Mesh]
  [box]
    type = GeneratedMeshGenerator
    dim = 3
    nx = 10
    ny = 2
    nz = 2
    xmax = 1
    ymax = 0.1
    zmax = 0.1
    elem_type = HEX20
  []
[]
""", "HEX20 is much cheaper than HEX27 and nearly as accurate. To convert an existing mesh, add `ElementOrderConversionGenerator` with `conversion_type = SECOND_ORDER_NONFULL`.")

add("bimaterial_block_3d", "3D", "Two-material block with an interface",
    "Bonded joints, coatings, thermal mismatch between materials in 3D.", """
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
""", "`subdomain_id` has one entry per cell of the dx × dy × dz grid.")

add("plate_hole_3d", "3D", "3D plate with a hole (extruded quarter model)",
    "Thick plates with holes, bolt holes, 3D stress concentration.", """
[Mesh]
  [ccm]
    type = ConcentricCircleMeshGenerator
    num_sectors = 12
    radii = '0.01 0.02 0.05'
    rings = '2 4 4 6'
    has_outer_square = on
    pitch = 0.4
    preserve_volumes = off
    portion = top_right
    smoothing_max_it = 3
  []
  [hole]
    type = BlockDeletionGenerator
    input = ccm
    block = 1
    new_boundary = hole
  []
  [extrude]
    type = AdvancedExtruderGenerator
    input = hole
    direction = '0 0 1'
    heights = 0.01
    num_layers = 3
    bottom_boundary = 100
    top_boundary = 101
  []
  [names]
    type = RenameBoundaryGenerator
    input = extrude
    old_boundary = '100 101'
    new_boundary = 'back front'
  []
[]
""", "Build in 2D, then extrude in z. The 2D edge names (`left`, `bottom`, `hole`, ...) become faces. Give the new end faces ids with `bottom_boundary`/`top_boundary`, then names. This plate is 0.01 thick.")

add("thick_cylinder_3d", "3D", "Quarter of a thick cylinder in 3D",
    "Pressure vessels and pipes when a 3D model is needed (end effects, non-axisymmetric loads).", """
[Mesh]
  [ring]
    type = AnnularMeshGenerator
    rmin = 0.1
    rmax = 0.2
    nr = 6
    nt = 12
    dmin = 0
    dmax = 90
  []
  [extrude]
    type = AdvancedExtruderGenerator
    input = ring
    direction = '0 0 1'
    heights = 0.4
    num_layers = 10
    bottom_boundary = 100
    top_boundary = 101
  []
  [names]
    type = RenameBoundaryGenerator
    input = extrude
    old_boundary = '100 101 rmin rmax dmin dmax'
    new_boundary = 'bottom_end top_end inner outer sym_y sym_x'
  []
[]
""", "The axis is z. `sym_y` (the face on the xz-plane) is held in y, and `sym_x` (the face on the yz-plane) in x. Hold `bottom_end` in z.")

add("solid_cylinder_3d", "3D", "Solid cylinder (round bar)", "Round bars in torsion or tension, shafts, pins.", """
[Mesh]
  [disk]
    type = ConcentricCircleMeshGenerator
    num_sectors = 6
    radii = '0.02 0.05'
    rings = '3 4'
    has_outer_square = false
    preserve_volumes = true
  []
  [extrude]
    type = AdvancedExtruderGenerator
    input = disk
    direction = '0 0 1'
    heights = 0.5
    num_layers = 20
    bottom_boundary = 100
    top_boundary = 101
  []
  [names]
    type = RenameBoundaryGenerator
    input = extrude
    old_boundary = '100 101'
    new_boundary = 'bottom_end top_end'
  []
[]
""", "Radius 0.05 and length 0.5 along z. The curved surface is `outer`.")

add("sphere_3d", "3D", "Solid sphere", "Spheres and balls in 3D, for example contact with a plane or thermal shock.", """
[Mesh]
  [ball]
    type = SphereMeshGenerator
    radius = 0.1
    nr = 3
  []
  [names]
    type = RenameBoundaryGenerator
    input = ball
    old_boundary = 0
    new_boundary = outer
  []
[]
""", "A sphere centered at the origin. SphereMeshGenerator leaves the surface unnamed (id 0), so rename it. The faceted surface makes the volume about 2 % low at nr = 3; raise `nr` for accuracy. For a hollow sphere under uniform loads, use the 1D RSPHERICAL mesh instead: it's exact and much cheaper.")

add("c_ring_3d", "3D", "C-ring with a slot, rotated into the x-z plane",
    "Split rings, C-ring compression tests, any extruded ring with a cut.", """
[Mesh]
  [ring2d]
    type = AnnularMeshGenerator
    rmin = 40
    rmax = 50
    nr = 4
    nt = 144
  []
  [ring3d]
    type = AdvancedExtruderGenerator
    input = ring2d
    direction = '0 0 -1'
    heights = 10
    num_layers = 4
  []
  [to_xz]
    type = ParsedNodeTransformGenerator
    input = ring3d
    x_function = 'x'
    y_function = '-z'
    z_function = 'y + 50'
  []
  [slot]
    type = ParsedSubdomainMeshGenerator
    input = to_xz
    combinatorial_geometry = 'x > 0 & z > 40 & z < 60'
    block_id = 9
  []
  [cut]
    type = BlockDeletionGenerator
    input = slot
    block = 9
  []
  [quadratic]
    type = ElementOrderConversionGenerator
    input = cut
    conversion_type = SECOND_ORDER_NONFULL
  []
  [top_line]
    type = BoundingBoxNodeSetGenerator
    input = quadratic
    new_boundary = top_line
    bottom_left = '-0.01 -1 99.99'
    top_right = '0.01 11 100.01'
  []
  [bottom_line]
    type = BoundingBoxNodeSetGenerator
    input = top_line
    new_boundary = bottom_line
    bottom_left = '-0.01 -1 -0.01'
    top_right = '0.01 11 0.01'
  []
[]
""", "Units are mm. The ring is centered at (0, 0, 50) in the x-z plane and is 10 deep in +y. The slot is at x > 0, between z = 40 and 60. `ParsedNodeTransformGenerator` rotates and moves nodes with formulas. `BoundingBoxNodeSetGenerator` picks a line of nodes with a thin box. The flat faces at y = 0 and y = 10 are unnamed boundaries 2 and 3. The model got this problem right on the first try when given this block.")
