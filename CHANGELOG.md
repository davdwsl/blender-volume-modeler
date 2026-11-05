# Changelog

All notable changes to Volume Modeler are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the
project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.0.0] – 2026-11-05

First public release.

### Added

- **Volume Builder** object: combine objects as signed distance fields and get a
  watertight mesh (Blender 5.0 SDF grid nodes).
- Per-layer **Union / Subtract / Intersect** and **Smooth Radius**.
- **Filters**: Smooth (Gaussian), Mean, Median, Laplacian Flow, Mean Curvature, Fillet,
  Dilate / Erode, Close, Open.
- Inputs: meshes, curves (as tubes, tapered by the curve's point radius), extruded text,
  NURBS surfaces, metaballs, point clouds, **Empties as folders**, nested builders.
- **Use Children**: parenting adds layers, un-parenting and deleting remove them.
- Duplicating a builder on its own also duplicates its inputs.
- Input display modes (Wire, Bounds, Hidden, Untouched), applied to folder contents too.
- Mesher settings: Voxel Size, Adaptivity, Surface Offset, Shade Smooth; builder material.
- **Convert to Mesh**.
- Sidebar and Properties panels, Add menu entry, Python API on `Object.volume_builder`.

[Unreleased]: https://github.com/davdwsl/blender-volume-modeler/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/davdwsl/blender-volume-modeler/releases/tag/v1.0.0
