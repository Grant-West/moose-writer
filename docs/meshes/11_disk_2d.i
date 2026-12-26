# Solid disk (all quadrilaterals) (2D). Use for: Solid circular sections, disks, round bars in cross-section.
# Check it: app-opt -i 11_disk_2d.i --mesh-only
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
