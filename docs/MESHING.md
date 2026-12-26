# MOOSE meshing essentials

The model sets up physics far more reliably than it builds meshes, so the fastest route to a working
input file is often: **pick or adapt a mesh below, check it, then give it to the model** with
*Use in prompt*. Every example here was built with MOOSE (`--mesh-only`), and the boundary names listed
under each one come from MOOSE's own report.

## The essentials

### 1. A `[Mesh]` block is a chain of generators

Each sub-block is one step. It takes the previous step's mesh through `input =` and changes it. The last
step in the chain is the mesh MOOSE uses (or set `final_generator = name` in `[Mesh]`).

```
[Mesh]
  [box]                                # step 1: make a mesh
    type = GeneratedMeshGenerator
    dim = 2
    nx = 20
    ny = 10
  []
  [hole_region]                        # step 2: change it
    type = SubdomainBoundingBoxGenerator
    input = box
    block_id = 1
    bottom_left = '0.4 0.4 0'
    top_right = '0.6 0.6 0'
  []
[]
```

### 2. The most common mistake: old mesh types inside a chain

Inside sub-blocks, every type must be a **generator**: `GeneratedMeshGenerator`, not `GeneratedMesh`;
`FileMeshGenerator`, not `FileMesh`. Mixing them gives
*"Task add_mesh_generator is not registered to build MooseMesh derived objects"*. This was the model's most
common error in testing (24 of the failures).

### 3. Boundary names each generator gives you

| Generator | Boundaries it names |
|---|---|
| `GeneratedMeshGenerator` 1D | `left` (x min), `right` (x max) |
| `GeneratedMeshGenerator` 2D | `bottom`, `right`, `top`, `left` |
| `GeneratedMeshGenerator` 3D | `back` (z min), `bottom`, `right`, `top`, `left`, `front` (z max) |
| `AnnularMeshGenerator` | `rmin`, `rmax`, plus `dmin`, `dmax` for a partial ring |
| `ConcentricCircleMeshGenerator` | `outer` without a square; `left`, `bottom`, `right`, `top` with one |
| `BlockDeletionGenerator` | the new edge, named by `new_boundary` |
| `AdvancedExtruderGenerator` | the side names carry over; give the end faces ids with `bottom_boundary`/`top_boundary`, then names |
| `SphereMeshGenerator` | surface is id 0, unnamed (rename it) |

Rename any of them with `RenameBoundaryGenerator`, and use `boundary_name_prefix` when combining two meshes.

### 4. Blocks (subdomains) hold materials

Every element belongs to a block (default id 0). Make extra blocks with `SubdomainBoundingBoxGenerator`
(a box), `ParsedSubdomainMeshGenerator` (a formula), or `CartesianMeshGenerator` (`subdomain_id` per cell).
Name them with `RenameBlockGenerator`, then assign each material with `block = name`. Remove a block with
`BlockDeletionGenerator`: that is how holes, slots and notches are cut.

### 5. Picking sides and nodes for loads and supports

| To select | Use |
|---|---|
| Part of an edge or face | `ParsedGenerateSideset` with `combinatorial_geometry` and `included_boundaries` |
| The surface between two blocks | `SideSetsBetweenSubdomainsGenerator` |
| Faces by their normal direction | `SideSetsFromNormalsGenerator` |
| A single node (pin, point load, crack tip) | `ExtraNodesetGenerator` with `coord`; it must be an existing node |
| A line or patch of nodes | `BoundingBoxNodeSetGenerator` with a thin box |

Add a small tolerance (`1e-6`) to every comparison in a formula, so sides exactly on the limit are included.

### 6. Coordinate systems

`coord_type` goes directly in `[Mesh]`. **RZ**: x is the radius, y is the axis, and the hoop stress is
`stress_zz`. **RSPHERICAL**: a 1D line along the radius, and the hoop stress is `stress_yy`. A thick cylinder or
sphere under uniform loads needs only a thin slice or a line, not a 3D model.

### 7. Element order

Linear elements (QUAD4, HEX8, TRI3) are the default. Quadratic ones (QUAD8, QUAD9, HEX20, HEX27, TRI6) are
far more accurate in bending and at stress concentrations. Set `elem_type` in `GeneratedMeshGenerator`, or
convert any mesh with `ElementOrderConversionGenerator` (`conversion_type = SECOND_ORDER_NONFULL` gives
HEX20/QUAD8). Variables then need `order = SECOND`.

### 8. Meshes from other programs

`FileMeshGenerator` reads Exodus (`.e`, from Cubit/Coreform or a previous MOOSE run) and Gmsh (`.msh`)
files. Gmsh *physical groups* become block and boundary names. Any generator chain can save its result: run
`app-opt -i file.i --mesh-only`, which writes `file_in.e`.

```
[Mesh]
  [part]
    type = FileMeshGenerator
    file = bracket.msh
  []
[]
```

### 9. Always check the mesh before solving

Use **Check mesh** in this tab (or `app-opt -i file.i --mesh-only`). It reports the size, the volume, the
bounding box, and every block, sideset and node set with its name. Compare the volume and box with your
drawing, confirm each boundary you plan to load exists, and open the `.e` file in ParaView to look at it.

### 10. Giving a mesh to the model

Write the physics in words and paste the mesh block verbatim: *"Use exactly this [Mesh] block: … Its boundaries
are …"*. **Use in prompt** does this for you, including the boundary list MOOSE reports. Name each boundary
again when you describe the supports and loads.

## Library

30 meshes, all checked with `--mesh-only`. **Use in prompt** puts the block and its boundary names in the chat box; **Check** builds it and shows what MOOSE made.

| # | | Mesh | Use for |
|---|---|---|---|
| 1 | 1D | [Bar or slab](#1-bar-or-slab) | 1D conduction through a wall, an axial bar, any problem that varies along one coordinate. |
| 2 | 1D | [Two-material bar with a named interface](#2-two-material-bar-with-a-named-interface) | Layered walls, bimaterial bars, anything with different materials along a line. |
| 3 | 1D | [Hollow sphere along the radius (RSPHERICAL)](#3-hollow-sphere-along-the-radius-rspherical) | Thick spheres under pressure, radial heat flow in a sphere. |
| 4 | 2D | [Rectangle](#4-rectangle) | Plates, plane strain and plane stress sections, 2D heat conduction. |
| 5 | 2D | [Rectangle graded toward one edge](#5-rectangle-graded-toward-one-edge) | Boundary layers, steep gradients near a loaded or heated edge. |
| 6 | 2D | [Quadratic (second-order) elements](#6-quadratic-second-order-elements) | Bending, stress concentrations, contact: anywhere linear elements are too stiff or too coarse. |
| 7 | 2D | [Layered (sandwich) plate](#7-layered-sandwich-plate) | Composites, coatings, multilayer walls in 2D. |
| 8 | 2D | [Thick cylinder as an axisymmetric slice (RZ)](#8-thick-cylinder-as-an-axisymmetric-slice-rz) | Pressurized pipes and vessels, hot cylinders, rotating disks: anything symmetric about an axis. |
| 9 | 2D | [Ring (annulus) in the plane](#9-ring-annulus-in-the-plane) | Rings, tubes in cross-section (plane strain), disks with a hole. |
| 10 | 2D | [Quarter ring with symmetry edges](#10-quarter-ring-with-symmetry-edges) | Quarter models of pipes and rings in plane strain. |
| 11 | 2D | [Solid disk (all quadrilaterals)](#11-solid-disk-all-quadrilaterals) | Solid circular sections, disks, round bars in cross-section. |
| 12 | 2D | [Quarter plate with a circular hole](#12-quarter-plate-with-a-circular-hole) | Stress concentration at a hole (Kirsch problem), thermal stress at a hole. |
| 13 | 2D | [Full plate with a central hole](#13-full-plate-with-a-central-hole) | When the loading is not symmetric, so a quarter model can't be used. |
| 14 | 2D | [L-shaped part (cutting a block out)](#14-l-shaped-part-cutting-a-block-out) | Brackets, re-entrant corners, any shape made by removing rectangles. |
| 15 | 2D | [Edge-cracked plate (half model) with crack tip and ligament](#15-edge-cracked-plate-half-model-with-crack-tip-and-ligament) | Fracture mechanics: J-integral, stress intensity factors, phase-field crack setups. |
| 16 | 2D | [Beam with point supports and a load point](#16-beam-with-point-supports-and-a-load-point) | Three- and four-point bending, simply supported beams, point loads. |
| 17 | 2D | [Load on part of an edge](#17-load-on-part-of-an-edge) | A punch, a pressure pad, a heat flux over a strip, a partial support. |
| 18 | 2D | [T-section by stitching two blocks](#18-t-section-by-stitching-two-blocks) | Joints, flanges and webs, any shape made from rectangles that share an edge. |
| 19 | 2D | [Two separate bodies for contact](#19-two-separate-bodies-for-contact) | Indentation, a punch on a block, any problem where two parts touch but are not joined. |
| 20 | 2D | [Any polygon, filled with triangles](#20-any-polygon-filled-with-triangles) | Irregular outlines: gussets, wedges, cross-sections that are not made of rectangles. |
| 21 | 2D | [Rotate and move a mesh](#21-rotate-and-move-a-mesh) | Parts that are not aligned with the axes, or that need to sit at a given position. |
| 22 | 2D | [Refine only one region](#22-refine-only-one-region) | Finer elements near a hole, crack, load or interface, without refining everywhere. |
| 23 | 3D | [Box](#23-box) | 3D blocks, bars and plates. |
| 24 | 3D | [Box with quadratic HEX20 elements](#24-box-with-quadratic-hex20-elements) | 3D bending and stress concentrations, where linear HEX8 elements lock. |
| 25 | 3D | [Two-material block with an interface](#25-two-material-block-with-an-interface) | Bonded joints, coatings, thermal mismatch between materials in 3D. |
| 26 | 3D | [3D plate with a hole (extruded quarter model)](#26-3d-plate-with-a-hole-extruded-quarter-model) | Thick plates with holes, bolt holes, 3D stress concentration. |
| 27 | 3D | [Quarter of a thick cylinder in 3D](#27-quarter-of-a-thick-cylinder-in-3d) | Pressure vessels and pipes when a 3D model is needed (end effects, non-axisymmetric loads). |
| 28 | 3D | [Solid cylinder (round bar)](#28-solid-cylinder-round-bar) | Round bars in torsion or tension, shafts, pins. |
| 29 | 3D | [Solid sphere](#29-solid-sphere) | Spheres and balls in 3D, for example contact with a plane or thermal shock. |
| 30 | 3D | [C-ring with a slot, rotated into the x-z plane](#30-c-ring-with-a-slot-rotated-into-the-x-z-plane) | Split rings, C-ring compression tests, any extruded ring with a cut. |

### 1. Bar or slab

**1D.** Use for: 1D conduction through a wall, an axial bar, any problem that varies along one coordinate.

```mesh
[Mesh]
  [bar]
    type = GeneratedMeshGenerator
    dim = 1
    nx = 50
    xmin = 0
    xmax = 2
  []
[]
```

- **Builds:** 50 EDGE2 elements, 51 nodes, length 2; x 0 to 2
- **Boundaries:** `left`, `right`

The ends are `left` (x = xmin) and `right` (x = xmax). For elasticity in 1D use `displacements = 'disp_x'`.

File: `docs/meshes/01_bar_1d.i`

### 2. Two-material bar with a named interface

**1D.** Use for: Layered walls, bimaterial bars, anything with different materials along a line.

```mesh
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
```

- **Builds:** 20 EDGE2 elements, 21 nodes, length 0.5; x 0 to 0.5
- **Boundaries:** `left`, `right`, `interface`
- **Blocks:** `aluminum`, `steel`

`dx` lists the length of each segment, `ix` the elements in each, and `subdomain_id` the block of each. Assign materials with `block = aluminum` and `block = steel`. This replaces the `SubdomainBoundingBoxGenerator` approach, which fails on 1D lines.

File: `docs/meshes/02_two_material_bar_1d.i`

### 3. Hollow sphere along the radius (RSPHERICAL)

**1D.** Use for: Thick spheres under pressure, radial heat flow in a sphere.

```mesh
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
```

- **Builds:** 40 EDGE2 elements, 41 nodes, length 0.2; x 0.2 to 0.4
- **Boundaries:** `inner`, `outer`
- **Coordinates:** `coord_type = RSPHERICAL`

x is the radius. `coord_type` goes directly in `[Mesh]`, not in a sub-block or in `[Problem]`. In RSPHERICAL the hoop stress is `stress_yy` (and `stress_zz`). No special stress-divergence object is needed: the `Physics/SolidMechanics/QuasiStatic` action handles the coordinate system.

File: `docs/meshes/03_sphere_radial_1d.i`

### 4. Rectangle

**2D.** Use for: Plates, plane strain and plane stress sections, 2D heat conduction.

```mesh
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
```

- **Builds:** 800 QUAD4 elements, 861 nodes, area 2; x 0 to 2, y 0 to 1
- **Boundaries:** `bottom`, `right`, `top`, `left`

The sides are `left`, `right`, `bottom` and `top`. Choose nx and ny so the elements are roughly square.

File: `docs/meshes/04_rectangle_2d.i`

### 5. Rectangle graded toward one edge

**2D.** Use for: Boundary layers, steep gradients near a loaded or heated edge.

```mesh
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
```

- **Builds:** 900 QUAD4 elements, 961 nodes, area 1; x 0 to 1, y 0 to 1
- **Boundaries:** `bottom`, `right`, `top`, `left`

`bias_x` is the ratio of each element's width to the previous one, going in +x. A value below 1 makes elements shrink toward `right`, and above 1 makes them grow. Keep it between 0.5 and 2.

File: `docs/meshes/05_biased_rectangle_2d.i`

### 6. Quadratic (second-order) elements

**2D.** Use for: Bending, stress concentrations, contact: anywhere linear elements are too stiff or too coarse.

```mesh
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
```

- **Builds:** 200 QUAD8 elements, 661 nodes, area 2; x 0 to 2, y 0 to 1
- **Boundaries:** `bottom`, `right`, `top`, `left`

With QUAD8, QUAD9, TRI6, HEX20 or HEX27 elements, set `order = SECOND` on the variables (`Physics/SolidMechanics/QuasiStatic` does this itself), and on any LAGRANGE AuxVariable used with `save_in`.

File: `docs/meshes/06_second_order_2d.i`

### 7. Layered (sandwich) plate

**2D.** Use for: Composites, coatings, multilayer walls in 2D.

```mesh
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
```

- **Builds:** 560 QUAD4 elements, 615 nodes, area 0.14; x 0 to 1, y 0 to 0.14
- **Boundaries:** `bottom`, `right`, `top`, `left`
- **Blocks:** `skin_bottom`, `core`, `skin_top`

`subdomain_id` has one entry per cell of the dx × dy grid, row by row from the bottom. Here there is 1 column and 3 rows.

File: `docs/meshes/07_layered_plate_2d.i`

### 8. Thick cylinder as an axisymmetric slice (RZ)

**2D.** Use for: Pressurized pipes and vessels, hot cylinders, rotating disks: anything symmetric about an axis.

```mesh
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
```

- **Builds:** 80 QUAD4 elements, 123 nodes, area 0.002; x 0.1 to 0.3, y 0 to 0.01
- **Boundaries:** `bottom`, `outer`, `top`, `inner`
- **Coordinates:** `coord_type = RZ`

x is the radius and y is the axis. In RZ the hoop stress is **`stress_zz`**, not `stress_yy`. Hold `top` and `bottom` in y for a long cylinder (plane strain). Use `ComputeAxisymmetricRZSmallStrain` if you write the strain material yourself.

File: `docs/meshes/08_rz_cylinder_slice.i`

### 9. Ring (annulus) in the plane

**2D.** Use for: Rings, tubes in cross-section (plane strain), disks with a hole.

```mesh
[Mesh]
  [ring]
    type = AnnularMeshGenerator
    rmin = 0.1
    rmax = 0.3
    nr = 10
    nt = 72
  []
[]
```

- **Builds:** 720 QUAD4 elements, 792 nodes, area 0.251; x -0.3 to 0.3, y -0.3 to 0.3
- **Boundaries:** `rmin`, `rmax`

The boundaries are `rmin` (inner) and `rmax` (outer). AnnularMeshGenerator only makes 2D meshes; extrude it for 3D (see the 3D cylinder below).

File: `docs/meshes/09_annulus_2d.i`

### 10. Quarter ring with symmetry edges

**2D.** Use for: Quarter models of pipes and rings in plane strain.

```mesh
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
```

- **Builds:** 240 QUAD4 elements, 275 nodes, area 0.06279; x 0 to 0.3, y 0 to 0.3
- **Boundaries:** `rmin`, `rmax`, `dmin`, `dmax`

`dmin` and `dmax` are angles in **degrees**. They also name the straight edges: `dmin` lies along +x (hold it in y) and `dmax` along +y (hold it in x).

File: `docs/meshes/10_quarter_annulus_2d.i`

### 11. Solid disk (all quadrilaterals)

**2D.** Use for: Solid circular sections, disks, round bars in cross-section.

```mesh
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
```

- **Builds:** 384 QUAD4 elements, 401 nodes, area 0.03142; x -0.1003 to 0.1003, y -0.1003 to 0.1003
- **Boundaries:** `outer`
- **Blocks:** `1`, `2`

`num_sectors` is per quarter circle. `rings` gives the element layers in each annulus, starting from the center. The outer circle is boundary `outer`.

File: `docs/meshes/11_disk_2d.i`

### 12. Quarter plate with a circular hole

**2D.** Use for: Stress concentration at a hole (Kirsch problem), thermal stress at a hole.

```mesh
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
```

- **Builds:** 769 QUAD4 elements, 832 nodes, area 0.03992; x 0 to 0.2, y 0 to 0.2
- **Boundaries:** `left`, `bottom`, `right`, `top`, `hole`
- **Blocks:** `2`, `3`, `4`

The hole radius is 0.01 and the quarter plate spans 0 to 0.2 (pitch / 2). Deleting block 1, the inner disk, makes the hole and names its edge `hole`. Symmetry edges: `left` (hold in x) and `bottom` (hold in y). For peak stress at the hole, ask for nodal stresses.

File: `docs/meshes/12_quarter_plate_hole_2d.i`

### 13. Full plate with a central hole

**2D.** Use for: When the loading is not symmetric, so a quarter model can't be used.

```mesh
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
```

- **Builds:** 1332 QUAD4 elements, 1416 nodes, area 0.1597; x -0.2 to 0.2, y -0.2 to 0.2
- **Boundaries:** `left`, `bottom`, `right`, `top`, `hole`
- **Blocks:** `2`, `3`, `4`

The plate spans -0.2 to 0.2 in x and y. A full model has no symmetry edges, so to stop it floating, pin one corner node (see the beam example for `ExtraNodesetGenerator`).

File: `docs/meshes/13_full_plate_hole_2d.i`

### 14. L-shaped part (cutting a block out)

**2D.** Use for: Brackets, re-entrant corners, any shape made by removing rectangles.

```mesh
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
```

- **Builds:** 300 QUAD4 elements, 341 nodes, area 3; x 0 to 2, y 0 to 2
- **Boundaries:** `bottom`, `right`, `top`, `left`, `notch`

Make sure the cut lines fall on element edges (here every 0.1). The new inner edges are named `notch`. The re-entrant corner at (1, 1) is a stress singularity: refine there, and don't trust the peak value.

File: `docs/meshes/14_l_shape_2d.i`

### 15. Edge-cracked plate (half model) with crack tip and ligament

**2D.** Use for: Fracture mechanics: J-integral, stress intensity factors, phase-field crack setups.

```mesh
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
```

- **Builds:** 1600 QUAD4 elements, 1681 nodes, area 1; x 0 to 1, y 0 to 1
- **Boundaries:** `bottom`, `right`, `top`, `left`, `ligament`
- **Node sets:** `crack_tip`

The upper half of a plate with an edge crack of length 0.3 along y = 0. Apply the symmetry condition (hold in y) on `ligament` only: the crack faces, the rest of `bottom`, stay free. `crack_tip` is the node at the tip, for `DomainIntegral` (`crack_front_points` or `boundary = crack_tip`). Put the tip on a node: here the spacing is 0.025.

File: `docs/meshes/15_cracked_half_plate_2d.i`

### 16. Beam with point supports and a load point

**2D.** Use for: Three- and four-point bending, simply supported beams, point loads.

```mesh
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
```

- **Builds:** 1000 QUAD8 elements, 3221 nodes, area 0.1; x 0 to 1, y 0 to 0.1
- **Boundaries:** `bottom`, `right`, `top`, `left`
- **Node sets:** `pin`, `roller`, `load_point`

`pin`: hold x and y. `roller`: hold y only. Apply a point force at `load_point` with a `NodalKernel` (`UserForcingFunctionNodalKernel`) or a displacement with `DirichletBC`. Each coordinate must be an existing node.

File: `docs/meshes/16_beam_supports_2d.i`

### 17. Load on part of an edge

**2D.** Use for: A punch, a pressure pad, a heat flux over a strip, a partial support.

```mesh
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
```

- **Builds:** 800 QUAD4 elements, 861 nodes, area 2; x 0 to 2, y 0 to 1
- **Boundaries:** `bottom`, `right`, `top`, `left`, `load_patch`

Selects the sides of `top` between x = 0.8 and 1.2. The small 1e-6 tolerances make sure sides exactly on the limits are included. The full `top` still exists, so put the load on `load_patch`.

File: `docs/meshes/17_load_patch_2d.i`

### 18. T-section by stitching two blocks

**2D.** Use for: Joints, flanges and webs, any shape made from rectangles that share an edge.

```mesh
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
```

- **Builds:** 130 QUAD4 elements, 184 nodes, area 0.013; x -0.15 to 0.15, y 0 to 0.23
- **Boundaries:** `flange_bottom`, `flange_right`, `flange_top`, `flange_left`, `web_bottom`, `web_right`, `web_top`, `web_left`
- **Blocks:** `0`, `1`

The two meshes must have matching nodes along the stitched edge. Here the flange spacing is 0.01 and the web is 0.02 wide with 2 elements. Boundary names keep their prefixes, such as `web_bottom` and `flange_top`. The web is block 1 and the flange block 0.

File: `docs/meshes/18_t_section_2d.i`

### 19. Two separate bodies for contact

**2D.** Use for: Indentation, a punch on a block, any problem where two parts touch but are not joined.

```mesh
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
```

- **Builds:** 248 QUAD4 elements, 294 nodes, area 2.24; x 0 to 2, y 0 to 1.4
- **Boundaries:** `base_bottom`, `base_right`, `base_top`, `base_left`, `punch_bottom`, `punch_right`, `punch_top`, `punch_left`
- **Blocks:** `base`, `punch`

The bodies touch at y = 1 but are not connected. Contact goes between `punch_bottom` (secondary, the finer or smaller surface) and `base_top` (primary). `boundary_id_offset` keeps the two bodies' boundary ids distinct. For mortar contact, use `line_search = none`.

File: `docs/meshes/19_contact_two_blocks_2d.i`

### 20. Any polygon, filled with triangles

**2D.** Use for: Irregular outlines: gussets, wedges, cross-sections that are not made of rectangles.

```mesh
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
```

- **Builds:** 703 TRI3 elements, 382 nodes, area 2.25; x 0 to 2, y 0 to 1.5
- **Boundaries:** `outer`

List the corners in order (counter-clockwise). `desired_area` sets the triangle size. All outer edges are one boundary, `outer`. To load one edge, add a `ParsedGenerateSideset` as in the load-patch example.

File: `docs/meshes/20_polygon_tri_2d.i`

### 21. Rotate and move a mesh

**2D.** Use for: Parts that are not aligned with the axes, or that need to sit at a given position.

```mesh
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
```

- **Builds:** 80 QUAD4 elements, 105 nodes, area 0.1; x 0.45 to 1.366, y 0.2 to 0.7866
- **Boundaries:** `bottom`, `right`, `top`, `left`

ROTATE takes Euler angles in degrees. In 2D the first value rotates about z. The side names (`left`, `top`, ...) follow the part, so `left` is still the bar's end even after rotation.

File: `docs/meshes/21_transform_2d.i`

### 22. Refine only one region

**2D.** Use for: Finer elements near a hole, crack, load or interface, without refining everywhere.

```mesh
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
```

- **Builds:** 860 QUAD4 elements, 935 nodes, area 2; x 0 to 2, y 0 to 1
- **Boundaries:** `bottom`, `right`, `top`, `left`
- **Blocks:** `0`, `1`

Each refinement level splits elements in half in each direction. The result has hanging nodes at the region's edge, which MOOSE handles automatically. Give block 1 the same material as block 0 (`block = '0 1'`).

File: `docs/meshes/22_refine_region_2d.i`

### 23. Box

**3D.** Use for: 3D blocks, bars and plates.

```mesh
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
```

- **Builds:** 320 HEX8 elements, 525 nodes, volume 0.08; x 0 to 2, y 0 to 0.2, z 0 to 0.2
- **Boundaries:** `back`, `bottom`, `right`, `top`, `left`, `front`

The faces are `left`/`right` (x), `bottom`/`top` (y) and `back`/`front` (z). In 3D, elasticity needs three displacements and enough supports to stop all six rigid motions.

File: `docs/meshes/23_box_3d.i`

### 24. Box with quadratic HEX20 elements

**3D.** Use for: 3D bending and stress concentrations, where linear HEX8 elements lock.

```mesh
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
```

- **Builds:** 40 HEX20 elements, 321 nodes, volume 0.01; x 0 to 1, y 0 to 0.1, z 0 to 0.1
- **Boundaries:** `back`, `bottom`, `right`, `top`, `left`, `front`

HEX20 is much cheaper than HEX27 and nearly as accurate. To convert an existing mesh, add `ElementOrderConversionGenerator` with `conversion_type = SECOND_ORDER_NONFULL`.

File: `docs/meshes/24_box_hex20_3d.i`

### 25. Two-material block with an interface

**3D.** Use for: Bonded joints, coatings, thermal mismatch between materials in 3D.

```mesh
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
```

- **Builds:** 320 HEX8 elements, 525 nodes, volume 0.04; x 0 to 1, y 0 to 0.2, z 0 to 0.2
- **Boundaries:** `back`, `bottom`, `right`, `top`, `left`, `front`, `interface`
- **Blocks:** `left_part`, `right_part`

`subdomain_id` has one entry per cell of the dx × dy × dz grid.

File: `docs/meshes/25_bimaterial_block_3d.i`

### 26. 3D plate with a hole (extruded quarter model)

**3D.** Use for: Thick plates with holes, bolt holes, 3D stress concentration.

```mesh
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
```

- **Builds:** 687 HEX8 elements, 1056 nodes, volume 0.0003992; x 0 to 0.2, y 0 to 0.2, z 0 to 0.01
- **Boundaries:** `left`, `bottom`, `right`, `top`, `hole`, `back`, `front`
- **Blocks:** `2`, `3`, `4`

Build in 2D, then extrude in z. The 2D edge names (`left`, `bottom`, `hole`, ...) become faces. Give the new end faces ids with `bottom_boundary`/`top_boundary`, then names. This plate is 0.01 thick.

File: `docs/meshes/26_plate_hole_3d.i`

### 27. Quarter of a thick cylinder in 3D

**3D.** Use for: Pressure vessels and pipes when a 3D model is needed (end effects, non-axisymmetric loads).

```mesh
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
```

- **Builds:** 720 HEX8 elements, 1001 nodes, volume 0.009398; x 0 to 0.2, y 0 to 0.2, z 0 to 0.4
- **Boundaries:** `inner`, `outer`, `sym_y`, `sym_x`, `bottom_end`, `top_end`

The axis is z. `sym_y` (the face on the xz-plane) is held in y, and `sym_x` (the face on the yz-plane) in x. Hold `bottom_end` in z.

File: `docs/meshes/27_thick_cylinder_3d.i`

### 28. Solid cylinder (round bar)

**3D.** Use for: Round bars in torsion or tension, shafts, pins.

```mesh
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
```

- **Builds:** 4080 HEX8 elements, 4557 nodes, volume 0.003927; x -0.05029 to 0.05029, y -0.05029 to 0.05029, z 0 to 0.5
- **Boundaries:** `outer`, `bottom_end`, `top_end`
- **Blocks:** `1`, `2`

Radius 0.05 and length 0.5 along z. The curved surface is `outer`.

File: `docs/meshes/28_solid_cylinder_3d.i`

### 29. Solid sphere

**3D.** Use for: Spheres and balls in 3D, for example contact with a plane or thermal shock.

```mesh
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
```

- **Builds:** 3584 HEX8 elements, 3817 nodes, volume 0.004119; x -0.1 to 0.1, y -0.1 to 0.1, z -0.1 to 0.1
- **Boundaries:** `outer`

A sphere centered at the origin. SphereMeshGenerator leaves the surface unnamed (id 0), so rename it. The faceted surface makes the volume about 2 % low at nr = 3; raise `nr` for accuracy. For a hollow sphere under uniform loads, use the 1D RSPHERICAL mesh instead: it's exact and much cheaper.

File: `docs/meshes/29_sphere_3d.i`

### 30. C-ring with a slot, rotated into the x-z plane

**3D.** Use for: Split rings, C-ring compression tests, any extruded ring with a cut.

```mesh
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
```

- **Builds:** 2136 HEX20 elements, 12087 nodes, volume 2.621e+04; x -50 to 48.81, y 0 to 10, z 0 to 100
- **Boundaries:** `rmin`, `rmax`, `id 2`, `id 3`
- **Node sets:** `top_line`, `bottom_line`

Units are mm. The ring is centered at (0, 0, 50) in the x-z plane and is 10 deep in +y. The slot is at x > 0, between z = 40 and 60. `ParsedNodeTransformGenerator` rotates and moves nodes with formulas. `BoundingBoxNodeSetGenerator` picks a line of nodes with a thin box. The flat faces at y = 0 and y = 10 are unnamed boundaries 2 and 3. The model got this problem right on the first try when given this block.

File: `docs/meshes/30_c_ring_3d.i`
