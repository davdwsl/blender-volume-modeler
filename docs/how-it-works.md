# How It Works

This page is for contributors and the curious: what the add-on generates, how it keeps
things in sync, and where to change what.

- [The big picture](#the-big-picture)
- [The generated node tree](#the-generated-node-tree)
- [Smooth booleans](#smooth-booleans)
- [Empty inputs](#empty-inputs)
- [Keeping builders in sync](#keeping-builders-in-sync)
- [Code layout](#code-layout)
- [Ideas for contributions](#ideas-for-contributions)

## The big picture

A Volume Builder is an ordinary mesh object with one **Geometry Nodes modifier** (named
*Volume Builder*). The add-on stores the layer list on the object
(`Object.volume_builder`, a `PropertyGroup`) and **generates the node group** for that
modifier from it. All the heavy lifting – voxelizing, booleans, filters, meshing – is done
by Blender's built-in SDF grid nodes (OpenVDB under the hood). The add-on itself is pure
Python and only runs when the layer list or the scene hierarchy changes, never per frame.

```mermaid
flowchart LR
    UI["Panel / operators"] -->|edit| Props["Object.volume_builder<br/>(layers, settings)"]
    Props -->|update callback| Gen["nodes.rebuild()"]
    Hier["Parenting, deleting,<br/>folders changing"] -->|depsgraph handler| Sync["sync.sync_builder()"]
    Sync --> Props
    Sync --> Gen
    Gen -->|writes| Tree["Geometry Nodes tree<br/>'Volume Builder · name'"]
    Tree -->|evaluated by Blender| Mesh["Result mesh"]
    Inputs["Input objects<br/>(transforms, modifiers…)"] -->|Object Info nodes, live| Tree
```

Because inputs are read through **Object Info** nodes, moving or animating an input
doesn't involve the add-on at all – Blender's dependency graph re-evaluates the tree.

## The generated node tree

For each layer, bottom to top:

```mermaid
flowchart LR
    subgraph Source ["per object layer"]
        OI["Object Info<br/>(Relative)"] --> RI["Realize Instances"]
        RI --> M2S["Mesh to SDF Grid"]
        RI --> C2M["Curve to Mesh<br/>(tube, filled caps)"] --> M2S
        RI --> PC["point clouds"] --> P2S["Points to SDF Grid"]
    end
    Source --> C{"combine with<br/>everything below"}
    C -->|radius = 0| B["SDF Grid Boolean"]
    C -->|radius > 0| SB["smooth blend<br/>(see below)"]
    B --> F["filter layers<br/>SDF Mean / Median / Laplacian /<br/>Mean Curvature / Fillet / Offset"]
    SB --> F
    F --> G2M["Grid to Mesh<br/>(threshold, adaptivity)"] --> SS["Set Shade Smooth"] --> SM["Set Material"] --> OUT["Group Output"]
```

- Inputs are read in **Relative** space, so the result lives in the builder's local space.
- **Folders** (empties) contribute one grid per descendant, unioned before the folder's
  own mode is applied.
- **Curves** become closed tubes with *Curve to Mesh* (a circle profile sized by
  *Curve / Point Radius*, enough segments to stay smooth at the voxel size, filled caps)
  and go through *Mesh to SDF Grid* together with any mesh component (bevels, text fill).
  Point clouds use *Points to SDF Grid*.
- The **narrow band** width (in voxels) is computed from the largest smooth radius, offset
  distance and filter width so blends and filters have data to work with (`band_width()`,
  capped at 64).
- The **Gaussian** filter is *SDF Grid Mean* with three times the iterations.
- **Close / Open** are two *SDF Grid Offset* nodes with opposite signs.

## Smooth booleans

Blender's *SDF Grid Boolean* is a hard min/max. For a blend radius `r` the add-on builds:

1. The **hard** boolean of A and B – its active voxels define where values are needed.
2. A **Field to Grid** node on that topology that samples both input grids at each voxel
   position (*Sample Grid*) and combines them with **Smooth Minimum** (union) or
   **Smooth Maximum** (intersect; subtract uses `smax(a, -b)`), with smoothness `k = 2r`.
3. The background value of that grid is set to "outside" (*Set Grid Background*).
4. Since step 2 only produces values on the hard result's active voxels, the deep interior
   is filled back in by unioning with the hard result **eroded** by `k/6 + 2 voxels`
   (`k/6` is the furthest the polynomial smooth-min moves a surface).

The result is a proper SDF, so later filters and booleans keep working on it.

## Empty inputs

*SDF Grid Boolean* misbehaves when one input grid is empty (e.g. a curve without points,
a mesh with no faces). Every source therefore also produces a **has-geometry** boolean
(*Domain Size* > 0), and `combine()` routes around empty grids with *Switch* nodes:

| Below | This layer | Result |
|---|---|---|
| empty | union | this layer |
| empty | subtract / intersect | empty |
| something | empty, union / subtract | unchanged |
| something | empty, intersect | empty |

## Keeping builders in sync

`sync.py` registers a `depsgraph_update_post` handler. When objects or collections change it:

1. removes layers whose object was deleted, and auto-added layers whose object was un-parented;
2. adds new children as layers (if **Use Children** is on);
3. compares a cheap **signature** (voxel size, material, layer objects and folder contents)
   with the last one and rebuilds the tree only if it changed.

Layer settings rebuild immediately through property `update` callbacks (`props.request_rebuild`).
`props._rebuild_guard` suppresses rebuilds while operators add several layers at once.

Input display settings are remembered in a custom property (`_volume_builder_orig`) on each
input so they can be restored when it leaves the builder.

## Code layout

```
volume_builder/
  __init__.py              register / unregister
  blender_manifest.toml    extension manifest (id, version, Blender version, license)
  props.py                 PropertyGroups: builder settings and layers, update callbacks
  nodes.py                 node tree generator: sources, booleans, smooth blend, filters, mesher
  sync.py                  children → layers, input display, depsgraph handler
  ops.py                   operators (add, add shape/selected/filter, remove, move, convert …)
  ui.py                    sidebar + properties panels, layer list, menus
tests/                     pytest suite, runs headless with the bpy module
tools/
  build_extension.py       validate + build the installable zip without a Blender binary
  render_docs_images.py    renders every image in docs/images
```

### Adding a filter

1. Add an entry to `FILTERS` in `props.py` (identifier, name, description, icon, number).
2. Handle it in `_Builder.filter()` in `nodes.py`.
3. If it needs voxels beyond the surface, account for it in `band_width()`.
4. Show its settings in `ui.draw_layer()` and the list row in `VB_UL_layers.draw_item()`.
5. Add it to `FILTERS` in `tests/test_filters.py` and document it in
   [user-guide.md](user-guide.md#filters) and [reference.md](reference.md#filter-layer-settings).

### Adding an input type

Handle the object type in `_Builder.object_grid()` (return a grid socket and a
"has geometry" boolean socket), add it to `SOURCE_TYPES` in `nodes.py`, and add a test in
`tests/test_hierarchy.py`.

## Ideas for contributions

- **Animatable settings** – expose smooth radius, filter values and voxel size as modifier
  inputs (or drivers) so they can be keyframed.
- **Collection instances** as inputs (today an instancing Empty only acts as a folder for its children).
- **Fog / density volumes** and a Volume output instead of a mesh.
- **Per-layer materials** carried over to the result.
- **Field-like falloffs** (e.g. blend radius varying in space).
- **Viewport performance**: an optional coarse "preview" voxel size while transforming.
- **Better primitives**: capsules, rounded boxes directly as SDFs without meshes.

Open an issue to discuss before starting on something big.
