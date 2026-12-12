---
type: regex
pattern: "GLB OK: \\d+ triangles"
match: contains
target:
  source: file
  path: glb_check.txt
---
