# Quarter ring with symmetry edges (2D). Use for: Quarter models of pipes and rings in plane strain.
# Check it: app-opt -i 10_quarter_annulus_2d.i --mesh-only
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
