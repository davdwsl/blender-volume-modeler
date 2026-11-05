```text
oooooo     oooo   .oooooo.   ooooo        ooooo     ooo ooo        ooooo oooooooooooo
 `888.     .8'   d8P'  `Y8b  `888'        `888'     `8' `88.       .888' `888'     `8
  `888.   .8'   888      888  888          888       8   888b     d'888   888
   `888. .8'    888      888  888          888       8   8 Y88. .P  888   888oooo8
    `888.8'     888      888  888          888       8   8  `888'   888   888    "
     `888'      `88b    d88'  888       o  `88.    .8'   8    Y     888   888       o
      `8'        `Y8bood8P'  o888ooooood8    `YbodP'    o8o        o888o o888ooooood8

ooo        ooooo   .oooooo.   oooooooooo.   oooooooooooo ooooo        oooooooooooo ooooooooo.
`88.       .888'  d8P'  `Y8b  `888'   `Y8b  `888'     `8 `888'        `888'     `8 `888   `Y88.
 888b     d'888  888      888  888      888  888          888          888          888   .d88'
 8 Y88. .P  888  888      888  888      888  888oooo8     888          888oooo8     888ooo88P'
 8  `888'   888  888      888  888      888  888    "     888          888    "     888`88b.
 8    Y     888  `88b    d88'  888     d88'  888       o  888       o  888       o  888  `88b.
o8o        o888o  `Y8bood8P'  o888bood8P'   o888ooooood8 o888ooooood8 o888ooooood8 o888o  o888o
```

**SDF volume modeling for Blender 5.0+.** Combine objects as
signed distance fields – add, subtract, intersect, blend them smoothly, smooth
the result with filters – and get a clean, watertight mesh that stays live
while you keep editing.

[![CI](https://github.com/davdwsl/blender-volume-modeler/actions/workflows/ci.yml/badge.svg)](https://github.com/davdwsl/blender-volume-modeler/actions/workflows/ci.yml)
![Blender 5.0+](https://img.shields.io/badge/Blender-5.0%2B-orange)
[![License: GPL-3.0-or-later](https://img.shields.io/badge/license-GPL--3.0--or--later-blue)](LICENSE)

## Why

Volume modeling is one of the fastest ways to block out organic shapes,
hard-surface parts with rounded joins, or anything a boolean modifier chokes on.
Blender 5.0 added real SDF grid nodes (OpenVDB) to Geometry Nodes, but using them
means wiring a node tree by hand for every shape.

Volume Modeler gives you a simple layer-based workflow on top of those nodes: drop
objects into a **Volume Builder**, pick a mode per object, and the add-on writes and
maintains the node tree for you.

## Features

- **Union, Subtract, Intersect** per object – order matters, like layers in an image editor.
- **Smooth Radius** per object for soft blends instead of hard seams.
- **Filters** that act on everything below them: Smooth (Gaussian), Mean, Median,
  Laplacian Flow, Mean Curvature, Fillet, Dilate / Erode, Close, Open.
- **Live**: move, scale, edit or animate any input and the result follows. Modifiers on inputs count.
- **Parent to add**: parent objects to the builder and they appear in the list automatically.
- **Folders**: an Empty with children acts as a group; builders can be nested.
- **Curves become tubes** with a thickness you set; extruded text, NURBS surfaces and metaballs work too.
- **Volume Mesher settings**: voxel size, adaptivity, surface offset, shade smooth.
- **Convert to Mesh** when you're done – a plain, watertight mesh ready for sculpting or retopology.
- No external dependencies; pure Python generating standard Geometry Nodes.

| Booleans | Smooth radius |
|---|---|
| ![Union, subtract and intersect, hard and smooth](docs/images/booleans.png) | ![Two spheres with smooth radius 0, 0.1, 0.25 and 0.5](docs/images/smooth-radius.png) |

| Filters | Inputs |
|---|---|
| ![No filter, smooth, dilate, erode, close and open](docs/images/filters.png) | ![A curve as a tube, an empty used as a folder, and extruded text](docs/images/inputs.png) |

## Install

1. Download the latest `volume_modeler-x.y.z.zip` from the
   [Releases](https://github.com/davdwsl/blender-volume-modeler/releases) page.
2. In Blender: **Edit › Preferences › Get Extensions**, open the **⌄** menu in the
   top right and choose **Install from Disk…**
3. Pick the zip. That's it.

Requires **Blender 5.0 or newer** (it uses the SDF grid nodes introduced in 5.0).

## Quick start

1. Add two overlapping meshes, e.g. a sphere and a cube, and select both.
2. **Add (Shift A) › Volume Builder.** The two objects become its inputs, are parented
   to it and turn into wireframes; the builder shows the combined, watertight mesh.
3. Open the sidebar (**N**) › **Volume** tab. Click the cube's layer and set **Mode** to
   *Subtract* and **Smooth Radius** to `0.2`.
4. Move the cube around – the cut follows live.
5. Click the wrench to add a **Smooth (Gaussian)** filter, tweak **Voxel Size** for
   more or less detail, and use **Convert to Mesh** when you're happy.

The [Getting Started guide](docs/getting-started.md) walks through this with more detail.

## Documentation

| | |
|---|---|
| [Getting Started](docs/getting-started.md) | Install and build your first shape in five minutes |
| [User Guide](docs/user-guide.md) | Layers, modes, smooth blends, filters, inputs, hierarchies, materials, animation |
| [Reference](docs/reference.md) | Every setting, operator and Python property |
| [Performance](docs/performance.md) | Voxel size, memory, and keeping it fast |
| [Troubleshooting & FAQ](docs/troubleshooting.md) | Missing parts, holes, slow updates … |
| [How It Works](docs/how-it-works.md) | The generated node tree and the code layout – start here to contribute |

## Contributing

Bug reports, ideas and pull requests are very welcome – see
[CONTRIBUTING.md](CONTRIBUTING.md) for how to set up a development environment,
run the tests and build the extension. Please follow the
[Code of Conduct](CODE_OF_CONDUCT.md).

## License

[GPL-3.0-or-later](LICENSE), like Blender itself and as required for Blender add-ons.

