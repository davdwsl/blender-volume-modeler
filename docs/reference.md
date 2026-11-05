# Reference

Every setting, button and operator, with defaults. For explanations see the
[User Guide](user-guide.md).

- [Where to find things](#where-to-find-things)
- [Builder settings](#builder-settings)
- [Object layer settings](#object-layer-settings)
- [Filter layer settings](#filter-layer-settings)
- [Operators](#operators)
- [Python access](#python-access)

## Where to find things

| Place | What's there |
|---|---|
| **3D Viewport › Add (Shift A) › Volume Builder** | Create a builder from the selection. |
| **3D Viewport › Sidebar (N) › Volume** | Full builder panel. With an input object active it shows that object's layer settings and a button to jump to its builder. |
| **Properties › Object › Volume Builder** | The same panel, when a builder is the active object. |
| **Geometry Node editor** | The generated tree `Volume Builder · <name>` (read-only in practice – it's regenerated). |

## Builder settings

| Setting | Default | Range | Description |
|---|---|---|---|
| **Voxel Size** | 0.05 m | ≥ 0.0005 m | Size of one voxel. Smaller = more detail, slower. |
| **Adaptivity** | 0 | 0 – 1 | Reduce polygons in flat areas. |
| **Surface Offset** | 0 m | any | Move the meshed surface out (+) or in (−). |
| **Shade Smooth** | on | | Smooth shading for the result. |
| **Use Children** | on | | Objects parented to the builder are added (and removed) automatically. |
| **Inputs** | Wire | Wire, Bounds, Hidden, Untouched | How input objects are displayed. Every option except *Untouched* hides inputs in renders. |

## Object layer settings

| Setting | Default | Range | Description |
|---|---|---|---|
| **Enabled** (checkbox) | on | | Include the layer. |
| **Object** | | mesh, curve, text, surface, metaball, point cloud, empty | The input. |
| **Mode** | Union | Union, Subtract, Intersect | How this layer combines with everything below it. Ignored for the bottom layer. |
| **Smooth Radius** | 0 m | ≥ 0 (soft max 2 m) | Blend distance. 0 = hard boolean. Keep below ~25 × Voxel Size. |
| **Curve / Point Radius** | 0.1 m | ≥ 0.001 m | Tube radius for curves (multiplied by each curve point's own radius) and ball radius for points. Shown for curves, text, point clouds and folders. |

## Filter layer settings

| Setting | Default | Range | Used by |
|---|---|---|---|
| **Filter** | Smooth (Gaussian) | see below | |
| **Width** | 1 voxel | 1 – 12 | Smooth (Gaussian), Mean, Median |
| **Iterations** | 1 | 1 – 50 | all except the offset filters |
| **Distance** | 0.05 m (new filters: 2 × Voxel Size, at least 0.02 m) | any | Dilate / Erode, Close, Open |

Filters: **Smooth (Gaussian)** (box filter × 3 per iteration), **Mean**, **Median**,
**Laplacian Flow**, **Mean Curvature**, **Fillet**, **Dilate / Erode** (+ grows, − shrinks),
**Close** (grow then shrink), **Open** (shrink then grow). For Close and Open the sign of
Distance is ignored; a distance of 0 uses 2 × Voxel Size.

## Operators

Buttons in the panel and their Python names (handy for keymaps and scripts):

| Button | Operator | Options |
|---|---|---|
| Add › Volume Builder | `volume_builder.add` | `use_selected` (default on) |
| **+** Add Shape | `volume_builder.add_primitive` | `primitive`: SPHERE, CUBE, CYLINDER, CONE, TORUS, ICO · `mode`: UNION, SUBTRACT, INTERSECT |
| **⌖** Add Selected | `volume_builder.add_selected` | `parent` (default on), `mode` |
| **🔧** Add Filter | `volume_builder.add_filter` | `filter_type`: GAUSSIAN, MEAN, MEDIAN, LAPLACIAN, CURVATURE, FILLET, OFFSET, CLOSE, OPEN |
| **−** Remove Layer | `volume_builder.remove_layer` | |
| **↑ ↓** Move Layer | `volume_builder.move_layer` | `direction`: UP, DOWN (as shown in the list) |
| Select Object | `volume_builder.select_layer_object` | |
| Select Builder | `volume_builder.select_builder` | |
| Convert to Mesh | `volume_builder.convert` | `hide_builder` (default on) |
| **⟳** Rebuild | `volume_builder.rebuild` | Regenerates the node tree (normally automatic). |

All operators work on the active builder, or on the builder that the active object belongs to.

## Python access

Builder data lives on the object as `obj.volume_builder`:

```python
import bpy

b = bpy.context.active_object
vb = b.volume_builder

vb.is_builder          # True for Volume Builders
vb.voxel_size = 0.02
vb.adaptivity = 0.3
vb.threshold = 0.0     # "Surface Offset" in the UI
vb.shade_smooth = True
vb.auto_children = True
vb.input_display = "WIRE"   # WIRE, BOUNDS, HIDDEN, KEEP

for layer in vb.layers:     # bottom (base) first
    if layer.kind == "OBJECT":
        print(layer.object.name, layer.mode, layer.radius, layer.point_radius, layer.enabled)
    else:                   # "FILTER"
        print(layer.filter_type, layer.width, layer.iterations, layer.distance)
```

Changing these properties rebuilds the node tree automatically. Example – build a
smooth-blended chain of spheres from a script:

```python
import bpy

spheres = []
for i in range(5):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.5, location=(i * 0.8, 0, (i % 2) * 0.3))
    spheres.append(bpy.context.active_object)

for obj in bpy.context.scene.objects:
    obj.select_set(obj in spheres)
bpy.ops.volume_builder.add()

builder = bpy.context.active_object
for layer in builder.volume_builder.layers[1:]:
    layer.radius = 0.25
bpy.ops.volume_builder.add_filter(filter_type="GAUSSIAN")
```

The internal names (`volume_builder.*`, `Object.volume_builder`) are part of the public
interface and will only change with a major version.
