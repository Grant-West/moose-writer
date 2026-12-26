# Ring (annulus) in the plane (2D). Use for: Rings, tubes in cross-section (plane strain), disks with a hole.
# Check it: app-opt -i 09_annulus_2d.i --mesh-only
[Mesh]
  [ring]
    type = AnnularMeshGenerator
    rmin = 0.1
    rmax = 0.3
    nr = 10
    nt = 72
  []
[]
