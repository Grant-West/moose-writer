"""Verify every mesh in mesh_library.py with MOOSE and write docs/meshes/*.i and docs/MESHING.md.

  python3 docs/build_meshing.py /path/to/your-app-opt [conda-env-bin-folder]

The 'Builds' and 'Boundaries' lines in MESHING.md come from MOOSE's own --mesh-only report, so they are
exactly what each block produces with your build. An entry that fails to build stops the script.
"""
import sys
from pathlib import Path

DOCS = Path(__file__).resolve().parent
sys.path.insert(0, str(DOCS))
sys.path.insert(0, str(DOCS.parent / "app"))
import mesh_check  # noqa: E402
from mesh_library import LIB  # noqa: E402

ESSENTIALS = """# MOOSE meshing essentials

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
"""


def fmt(v):
    return f"{0.0 if abs(v) < 1e-9 else v:.4g}"


def built(s):
    lo, hi = s["bbox"]
    axes = "xyz"[: max(1, s.get("dim", 3))]
    box = ", ".join(f"{a} {fmt(lo[i])} to {fmt(hi[i])}" for i, a in enumerate(axes))
    types = sorted({b["type"] for b in s["blocks"]})
    size = {1: "length", 2: "area", 3: "volume"}.get(s.get("dim"), "size")
    return f"{s['elems']} {'/'.join(types)} elements, {s['nodes']} nodes, {size} {fmt(s['volume'])}; {box}"


def main():
    exe = sys.argv[1] if len(sys.argv) > 1 else ""
    env_bin = sys.argv[2] if len(sys.argv) > 2 else ""
    out_dir = DOCS / "meshes"
    out_dir.mkdir(exist_ok=True)
    cats = {"1D": "1D", "2D": "2D", "3D": "3D"}
    index, body = [], []
    for n, e in enumerate(LIB, 1):
        res = mesh_check.check(e["mesh"], exe, env_bin)
        if not res["ok"]:
            sys.exit(f"{e['key']} failed to build:\n{res['error']}")
        s = res["summary"]
        names = [b["name"] or f"id {b['id']}" for b in s["sidesets"]]
        nodesets = [b["name"] for b in s["nodesets"] if b["name"] and b["name"] not in names]
        blocks = [b["name"] or str(b["id"]) for b in s["blocks"]]
        fname = f"{n:02d}_{e['key']}.i"
        (out_dir / fname).write_text(f"# {e['title']} ({e['cat']}). Use for: {e['use']}\n"
                                     f"# Check it: app-opt -i {fname} --mesh-only\n" + e["mesh"] + "\n")
        anchor = f"{n}-{e['title']}".lower()
        anchor = "".join(c if c.isalnum() else "-" for c in anchor)
        while "--" in anchor:
            anchor = anchor.replace("--", "-")
        index.append(f"| {n} | {cats[e['cat']]} | [{e['title']}](#{anchor.strip('-')}) | {e['use']} |")
        body.append(f"### {n}. {e['title']}\n\n**{e['cat']}.** Use for: {e['use']}\n\n```mesh\n{e['mesh']}\n```\n\n"
                    f"- **Builds:** {built(s)}\n- **Boundaries:** {', '.join(f'`{x}`' for x in names) or 'none'}\n"
                    + (f"- **Node sets:** {', '.join(f'`{x}`' for x in nodesets)}\n" if nodesets else "")
                    + (f"- **Blocks:** {', '.join(f'`{x}`' for x in blocks)}\n" if len(blocks) > 1 else "")
                    + (f"- **Coordinates:** `coord_type = {e['coord']}`\n" if e["coord"] else "")
                    + f"\n{e['tip']}\n\nFile: `docs/meshes/{fname}`\n")
        print(f"ok  {fname:34s} {built(s)}")
    text = (ESSENTIALS + f"\n{len(LIB)} meshes, all checked with `--mesh-only`. **Use in prompt** puts the block and its boundary names in "
            "the chat box; **Check** builds it and shows what MOOSE made.\n\n| # | | Mesh | Use for |\n|---|---|---|---|\n"
            + "\n".join(index) + "\n\n" + "\n".join(body))
    (DOCS / "MESHING.md").write_text(text)
    print(f"wrote {DOCS / 'MESHING.md'} with {len(LIB)} meshes")


if __name__ == "__main__":
    main()
