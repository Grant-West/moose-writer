# MOOSE Writer

Describe a finite element problem in plain English and get a working [MOOSE](https://mooseframework.inl.gov) input file. A fine-tuned 9B language model running on your own computer writes the file. MOOSE checks it and runs it, and the model repairs it after any error until it works. You watch every try in a chat window. Each run is saved as a project folder with the input file, the Exodus results and a headline line such as `results.e · Max T 61.5 °C · Max von Mises 166 MPa`.

Everything runs locally. No data leaves your computer.

## How it works

1. You type a request. If something essential is missing (supports, material values, what to report), the app asks first.
2. The model is shown the 3 most similar worked examples from a library of 6,899 and writes a file.
3. MOOSE checks the file (`--check-input`), then runs it.
4. If the check or the run fails, the exact error goes back to the model, with the real parameter names from your MOOSE build, and it tries again. Repairs alternate with fresh attempts, up to 6 tries.
5. The first file that runs and matches the request is saved. The app runs it once more in your project folder, so the `.e` and `.csv` results are kept, and records the max temperature, max stresses and the values you asked for.

**A file that runs can still be the wrong problem.** Read the input file and sanity-check the numbers before relying on them.

## Install

You need three things: **Ollama**, a **MOOSE application** with heat transfer and solid mechanics (for example `combined-opt`, or a RACCOON build), and **Python 3.9 or newer**.

### macOS

1. Install Ollama from [ollama.com](https://ollama.com) and start it.
2. Install MOOSE with conda by following the [MOOSE install guide](https://mooseframework.inl.gov/getting_started/installation/index.html), and build an application such as `modules/combined`.
3. Run these commands in a terminal:

```
git clone https://github.com/Grant-West/moose-writer.git
cd moose-writer
./scripts/get_model.sh          # downloads the model (7.4 GB) and adds it to Ollama
./scripts/install_mac.sh        # creates "MOOSE Writer" in ~/Applications
```

4. Open **MOOSE Writer** from Launchpad or `~/Applications`. On first launch, check the **Settings** tab: point *MOOSE executable* at your `-opt` program.

### Linux

```
git clone https://github.com/Grant-West/moose-writer.git
cd moose-writer
./scripts/get_model.sh
./scripts/install_linux.sh      # adds MOOSE Writer to your applications menu
```

The window uses Qt (installed by the script). If it can't open a window, run `python3 app/main.py --browser` to use the same app in your web browser.

### Windows

MOOSE does not run natively on Windows, so use **WSL 2** (Ubuntu):

1. Install MOOSE inside WSL.
2. Install Ollama for Windows, or inside WSL.
3. Follow the Linux steps inside WSL. Windows 11 shows WSL windows directly. Otherwise use `python3 app/main.py --browser` and open the link it prints. *Show folder* opens Windows Explorer.

### Without the installers

```
pip install pywebview           # optional; without it the app opens in your browser
python3 app/main.py
```

## Using the app

| Tab | What it does |
|---|---|
| **Chat** | Type a request and press **Run** (⌘/Ctrl+Enter). Each try appears as it finishes: ✓ runs, ~ runs but something doesn't match the request, ! passes the check but the run fails, ✗ rejected by MOOSE's check. The status line says what is happening now (*the model is writing the file*, *MOOSE is checking the file*, *running the simulation*) with a timer, and the step bar lights the current step. When a try fails, its file opens on the right with MOOSE's verdict and the message sent back to the model, so you can see what went wrong. If you can fix it, edit it there and press **Stop the model and run my fix**: the model stops, your version becomes the project's file and runs. Every try is kept in the project's `tries/` folder, and **View** next to any try opens it. Open *Live log* for the full output. **Stop** ends the run. Scroll up any time; the view only follows new output while you are at the bottom. Drag the line above the message box to make it taller, drag the edges of the sidebar and the editor to resize them, and ⟨ hides the sidebar (☰ brings it back); the app remembers the sizes. In the sidebar, × takes a project off *Recent* (it stays in Projects) and *Clear* empties the list. |
| **Projects** | Every run, newest first. Each card has a headline banner (status, Exodus file, max/min temperature, von Mises and principal stresses, and your reported values), the folder location, and buttons to show it in Finder or open the `.i` and `.e` files. **Delete** moves the project folder to the Trash (it can be restored from there). |
| **Open .i** | Opens the input file in an editor beside the chat, so the request stays on the left. Edit it, **Save** (⌘/Ctrl+S), and **Save and run** (⌘/Ctrl+Enter) runs it with the MOOSE executable from Settings, in the project folder. MOOSE's output streams below the editor, and when the run finishes you get the same results banner and `.e`/`.csv` files as a normal run. If MOOSE stops with an error, its message is shown with *Go to line* buttons. **Mesh only** builds just the mesh of the file (MOOSE `--mesh-only`), lists its blocks and boundaries, writes `<name>_mesh.e`, and stops without solving. The first save keeps the model's original as `<name>.model.i`. |
| **Meshing** | A mesh checker, the meshing essentials, and a library of 30 verified `[Mesh]` blocks (1D, 2D, axisymmetric and 3D: holes, cracks, contact pairs, layered parts, rings, cylinders, spheres). **Check** builds a mesh with MOOSE and lists its size and every block and boundary name. **Use in prompt** puts the block and its boundary names in the chat box. The same guide is in [docs/MESHING.md](docs/MESHING.md). |
| **How to** | This guide. *Use this prompt* copies an example into the chat. |
| **Settings** | Model name, MOOSE executable, the conda environment's `bin` folder, the projects folder, the number of tries and the time limit. **Parallel MOOSE**: run MOOSE as `mpiexec -n N` (the final run, your edited runs and mesh-only; optionally the model's tries too). The same *Parallel* toggle sits next to the Run button and in the editor. `mpiexec` is taken from the MOOSE conda environment. |

Each project folder (default `~/MOOSE Writer Projects/<date>_<name>/`) contains:

| File | Contents |
|---|---|
| `<name>.i` | The working input file |
| `<name>_out.e` | Exodus results. Open in ParaView. |
| `<name>_out.csv` | Postprocessor values over time |
| `request.txt` | What you asked |
| `trace.json` | Every try: the file, MOOSE's verdict, and the message sent back |
| `log.txt`, `moose_run.log` | Progress and the final MOOSE output |
| `project.json` | The summary shown in the Projects tab |

Units in the banner come from your request. Temperatures show °C or K if you wrote them. Stresses show in MPa: converted from Pa when the modulus was given in Pa, or as-is when you worked in MPa. Max stress values are element values, so on a coarse mesh they can sit below the true peak.

## How to write a good prompt

The model does best when the request reads like a complete problem statement. In order of importance:

1. **Give every number with its unit:** lengths, material values, loads, temperatures. Don't put numbers in the request that won't appear in the file. The checker flags missing numbers, so say "a 0.5 % accurate mesh" in words or leave it out. Write powers of ten as `1e6`, not `1e+06`: the checker misreads `1e+06`.
2. **Say the dimension and the coordinate system:** 1D, 2D plane strain or plane stress, 3D, axisymmetric RZ (radius along x, axis along y) or spherical (RSPHERICAL). For plane stress, add "set planar_formulation = WEAK_PLANE_STRESS".
3. **Name every face and say what holds it,** using MOOSE's names: `left`/`right` (x), `bottom`/`top` (y), `back`/`front` (z). Write "held in x only", "fixed in all directions" or "free". Say "add no other supports" when that's true.
4. **Say what to report and give each value a name:** "Report the temperature at x = 0.5 m as T_probe." Ask for nodal stresses when you need peak values ("report stresses as nodal values").
5. **Tell it the tricky convention when there is one.** In RZ the hoop stress is `stress_zz`. For thermal expansion with no heat solve, say "no heat conduction solve is needed".
6. **For non-trivial geometry, give it the `[Mesh]` block** and ask for the physics. The **Meshing** tab has 30 ready blocks. The model sets up physics far more reliably than it builds meshes. With the mesh supplied, a 3D C-ring with principal stresses ran correctly on the first try, while the same problem without the mesh failed.
7. **One problem per request.** To change something, use *Edit and run again*, which starts a new project with the edited prompt.

The examples the model sees steer it more than the instructions do. If it keeps choosing the wrong approach, reword the request using the words a MOOSE test of that kind would use (for example "mortar contact", "indentation", "J-integral").

## Example prompts

All of these ran correctly in testing. Click *Use this prompt* to try one.

### 1D conduction

```prompt
Steady heat conduction in a 1D bar of length 2 m with thermal conductivity 45 W/m/K. The left end is held at 300 C and the right end at 50 C. Report the temperature at x = 0.5 m as T_probe.
```

### Plane strain tension

```prompt
A 2D square of side 2 m in plane strain, small strain linear elasticity, E = 200 GPa, nu = 0.25. The left edge is held in x only and the bottom edge in y only. A uniform tensile traction of 10 MPa pulls the right edge in +x; the top edge is free. Report the x displacement of the right edge as u_right and the y displacement of the top edge as v_top.
```

### Transient heating

```prompt
Transient heat conduction in a 2D square of side 1 m, density 7800 kg/m^3, specific heat 500 J/kg/K, thermal conductivity 0.6 W/m/K, starting at a uniform 25 C. A uniform volumetric heat source of 1e6 W/m^3 acts everywhere and all edges are insulated. Run from t = 0 to 100 s with time steps of 5 s. Report the average temperature at the end as T_avg.
```

### Convection from a cylinder (RZ)

```prompt
Steady heat conduction in a long hollow cylinder, modeled axisymmetrically in RZ (radius along x, axis along y) as a slice 0.05 m tall. Inner radius 0.1 m, outer radius 0.15 m, thermal conductivity 1.5 W/m/K. The inner surface is held at 300 C. The outer surface loses heat by convection to air at 20 C with a heat transfer coefficient of 50 W/m^2/K. The top and bottom of the slice are insulated. Report the outer surface temperature as T_outer and the total heat flowing out through the outer surface of the modeled slice, in W, as Q_out.
```

### 3D bar with lateral contraction

```prompt
A 3D bar, 2 m long in x with a 0.2 m by 0.2 m square cross section (y and z), small strain linear elasticity, E = 110 GPa, nu = 0.35. The face x = 0 is held in x, the face y = 0 in y and the face z = 0 in z (rollers, no other supports). A uniform tensile traction of 20 MPa pulls the face x = 2 m in +x. Report the x displacement of the loaded end as u_end and the y displacement of the face y = 0.2 m as v_side.
```

### Constrained thermal expansion

```prompt
A 3D cube of side 1 m, small strain linear elasticity, E = 30 GPa, nu = 0.25, thermal expansion coefficient 2.3e-05 per K. Every face of the cube is held so it cannot move normal to itself. The cube is heated uniformly by 20 K above its stress-free temperature (no heat conduction solve is needed). Report the xx stress at the center of the cube, in Pa, as sxx_center.
```

### Thermal stress at a hole (mesh supplied)

```prompt
Thermal stress concentration at a circular hole in a thin steel plate, small strain. The plate is thin, so it is in plane stress. MOOSE's 2D default is not plane stress, so set planar_formulation = WEAK_PLANE_STRESS explicitly. Quarter model by symmetry: the quarter plate spans x from 0 to 0.2 m and y from 0 to 0.2 m, with a hole of radius 0.01 m centred at the origin. Use exactly this [Mesh] block:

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

Its boundaries are left (x = 0), bottom (y = 0), right (x = 0.2), top (y = 0.2) and hole. Steel: E = 200 GPa, nu = 0.3, thermal expansion coefficient 1.2e-5 per C. The whole plate is heated uniformly from a stress-free 20 C to 70 C. Supports: symmetry on left (held in x) and bottom (held in y); the right edge is also held in x, so the plate cannot expand in x; the top edge and the hole are free. The peak stress sits right on the hole edge, and MOOSE's default element-average stresses underestimate it, so output the stresses as nodal values with material_output_order = FIRST and material_output_family = LAGRANGE in the SolidMechanics block. Report stress_xx at the top of the hole (0, 0.01) as sxx_hole_top, stress_yy at the side of the hole (0.01, 0) as syy_hole_side, and stress_xx far from the hole at (0, 0.2) as sxx_remote.
```

### 3D C-ring under compression (mesh supplied)

```prompt
Work in mm, MPa, N units. A 3D C ring: centered at 0,0,50 in the x-z plane, outer radius 50 mm, inner radius 40 mm, 10 mm deep in +y, with a slot cut where x > 0 and 40 < z < 60. Use exactly this [Mesh] block, which builds the ring with second-order elements and names the line of nodes at the top (top_line, the highest line of the ring) and at the bottom (bottom_line, the lowest line):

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

Apply a -2 mm displacement in z (downward) to top_line, and also hold top_line at u_x = 0 and u_y = 0. Fix all displacements to 0 on bottom_line. The C ring is concrete with E = 70000 MPa and nu = 0.2. Use small strain linear elasticity for a steady state solve. Output the maximum and minimum principal stresses at the outer radius midheight (x=-50, y=5, z=50) and the inner radius midheight (x=-40, y=5, z=50). Create the maximum and minimum principal stresses as nodal output variables before reporting them.
```

## How well it does

The model was tested on 90 problems with exact answers in three tiers of 30 (6 variants each of 15 problem types), with 4 tries per problem. A problem counts as correct only if every requested value is within 1 % (easy) or 2 % (medium and hard) of the exact answer.

| Tier | Problems | Correct | Right on the first try | Median time |
|---|---|---|---|---|
| Easy: one field, simple geometry | 1D conduction, end flux, heat generation, plane strain, 3D tension | **30/30** | 30 | 24 s |
| Medium: one extra step | free and constrained thermal expansion, transient heating, two-layer wall, thick cylinder (RZ) | **21/30** | 17 | 42 s |
| Hard: coupled or special coordinates | convection cylinder (RZ), thermo-mechanical cylinder, spinning rotor, thick sphere, two-material bar | **6/30** | 5 | 156 s |

Times are wall-clock on an Apple M3 Pro (18 GB), including MOOSE's check and run. Writing one file takes the model about 25–90 s.

**Strengths:** steady and transient conduction, convection, plane strain and 3D elasticity, thermal expansion, and RZ heat transfer. When you supply the mesh, it sets up the physics of fairly complex 3D problems.

**Weak points:**
- **Hoop stress in RZ.** It solves the cylinder correctly but reports the wrong component; the hoop stress is `stress_zz`. Say so in the prompt.
- **Body forces and spherical coordinates.** It invents objects that don't exist, such as `CentrifugalForce` and `StressDivergenceCentrosymmetricSpherical`.
- **Multi-block 1D meshes.** It often builds an invalid `[Mesh]` for a bar or wall made of two materials.
- **Meshing in general.** Holes, slots and curved 3D parts are where it fails most. Give it the mesh.

## The model

`moose-qwen-r3` is Qwen3.5-9B fine-tuned with LoRA on MOOSE input files and their descriptions, quantized to Q6_K GGUF (7.4 GB). It needs about 10 GB of free memory and runs on Apple Silicon, or on an NVIDIA GPU with 8 GB or more. Thinking mode is off.

- Download: [huggingface.co/gwest-eng/moose-qwen-r3-GGUF](https://huggingface.co/gwest-eng/moose-qwen-r3-GGUF). `scripts/get_model.sh` downloads it and runs `ollama create`.
- `model/Modelfile` is the Ollama definition (prompt template, system prompt, temperature 0).

## Repository layout

| Path | Contents |
|---|---|
| `app/main.py` | The desktop app: window, runs, project log |
| `app/ui/` | The interface (HTML, CSS, JavaScript) |
| `engine/moose_write.py` | Request → generate → check → run → repair loop. It can also be used on its own from a terminal: `python3 engine/moose_write.py "your request" -o file.i --model moose-qwen-r3 --exe /path/to/app-opt` |
| `engine/out/examples.jsonl` | 6,899 worked examples the model is shown |
| `engine/catalog/` | Parameter catalog used in repair hints |
| `docs/MESHING.md`, `docs/meshes/` | Meshing essentials and the 30-mesh library (`docs/build_meshing.py` re-checks every mesh and rebuilds the guide) |
| `model/Modelfile` | Ollama model definition |
| `scripts/` | Installers and the model download |

## Troubleshooting

- **"Ollama not running"**: start the Ollama app, or run `ollama serve`.
- **"model not installed"**: run `./scripts/get_model.sh`, or set the model name in Settings to one listed by `ollama list`.
- **"MOOSE not found"**: set *MOOSE executable* in Settings to your `-opt` file.
- **`JITCompile() failed`**: set *MOOSE conda environment bin folder* in Settings, for example `~/miniforge3/envs/moose/bin`.
- **Every try is rejected with "not a registered object"**: your MOOSE application may lack a module. Use one built with solid mechanics and heat transfer, such as `combined-opt`.
- **Long runs on a Mac**: MOOSE Writer keeps the Mac awake while a run is going (`caffeinate`), but closing the lid on battery still puts it to sleep.

## License

The app and engine code are under LGPL-2.1, like MOOSE. The example library comes from MOOSE's own input files (LGPL-2.1). The model is a fine-tune of [Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B) (Apache-2.0).
