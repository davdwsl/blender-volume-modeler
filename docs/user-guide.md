# User Guide

- [Concepts](#concepts)
- [Creating a builder](#creating-a-builder)
- [Layers and their order](#layers-and-their-order)
- [Modes: Union, Subtract, Intersect](#modes-union-subtract-intersect)
- [Smooth Radius](#smooth-radius)
- [Filters](#filters)
- [What can be an input](#what-can-be-an-input)
- [Children, folders and nested builders](#children-folders-and-nested-builders)
- [How inputs are displayed](#how-inputs-are-displayed)
- [The mesher](#the-mesher)
- [Materials](#materials)
- [Animation and rendering](#animation-and-rendering)
- [Convert to Mesh](#convert-to-mesh)
- [Workflow tips](#workflow-tips)

## Concepts

A **signed distance field (SDF)** stores, for every point in space, how far it is from a
surface – negative inside, positive outside. Combining shapes then becomes simple math on
those distances, which is why SDF booleans never produce broken geometry and why blends
can be perfectly smooth. Space is sampled on a 3D grid of **voxels**; the **Voxel Size**
decides how fine that grid is.

Volume Modeler gives you three things:

| | |
|---|---|
| **Volume Builder** | An object whose mesh is generated from its layers. |
| **Layers** | The builder's ordered list: *object layers* (inputs) and *filter layers*. |
| **Mesher** | The final step that turns the distance field back into polygons. |

Everything is non-destructive: inputs stay editable, and the builder recomputes when anything changes.

## Creating a builder

- **Shift A › Volume Builder** – selected objects become its inputs (and children). With
  nothing selected you get an empty builder at the 3D cursor.
- With a builder active:
  - **+** (Add Shape) adds a sphere, cube, cylinder, cone, torus or ico sphere *inside* the
    builder, either as **Add** or **Subtract**.
  - **⌖** (Add Selected) adds the other selected objects (and parents them, so they move with it).
  - Or simply **parent** any object to the builder (Ctrl P): it's added automatically.

## Layers and their order

The list is read **from the bottom up**:

- The **bottom** object layer is the base. Its mode doesn't matter.
- Every layer above is combined with the result of everything below it.
- **Filter layers** act on everything below them.

So "sphere, subtract cube, smooth filter" (bottom to top) gives a smoothed cut-out,
while "sphere, smooth filter, subtract cube" gives a smooth sphere with a sharp cut.
Use **↑ / ↓** to reorder.

Each layer has a **checkbox** to switch it off without deleting it.

**Remove Layer (−)** removes the layer and un-parents its object (so it isn't added right
back). The object itself is kept and gets its normal display back.

## Modes: Union, Subtract, Intersect

![Union, subtract and intersect, hard and smooth](images/booleans.png)

| Mode | Result |
|---|---|
| **Union** | Everything below **plus** this object. |
| **Subtract** | Everything below **minus** this object. |
| **Intersect** | Only where everything below **and** this object overlap. |

Inputs that are empty (for example a curve with no points yet) are skipped for Union and
Subtract, so they never wipe your result. Intersecting with an empty input gives an
empty result – that's what intersect means.

## Smooth Radius

![Smooth radius 0, 0.1, 0.25 and 0.5](images/smooth-radius.png)

Every object layer has a **Smooth Radius** (in scene units). At `0` the boolean is hard.
Above `0`, the two surfaces blend into each other over roughly that distance:

- **Union** grows a soft fillet where the shapes meet.
- **Subtract** rounds the edges of the cut.
- **Intersect** rounds the edges where the shapes overlap.

The blend uses a polynomial *smooth minimum* of the two distance fields – the same
technique used in SDF modeling tools and shader art. Keep the radius below about
**25 × Voxel Size**: the add-on widens the grid's narrow band to fit your blends, but
caps it for memory, so very large radii relative to the voxel size get clipped.

Smooth blends are more expensive than hard ones – see [Performance](performance.md).

## Filters

![No filter, smooth, dilate, erode, close and open](images/filters.png)

Add filters with the **wrench** button. A filter changes everything **below** it in the list.

| Filter | What it does | Settings |
|---|---|---|
| **Smooth (Gaussian)** | Soft, even smoothing. Implemented as a box filter applied three times per iteration, which converges to a Gaussian. | Width, Iterations |
| **Mean** | Box-filter smoothing. | Width, Iterations |
| **Median** | Smoothing that keeps edges a bit crisper and removes small noise. | Width, Iterations |
| **Laplacian Flow** | Curvature-based smoothing. | Iterations |
| **Mean Curvature** | Mean-curvature flow; shrinks bumps more than flat areas. | Iterations |
| **Fillet** | Rounds off concave (inner) corners. | Iterations |
| **Dilate / Erode** | Grows (positive distance) or shrinks (negative) the whole surface. | Distance |
| **Close** | Grows, then shrinks by the same amount: fills gaps, cracks and creases. | Distance |
| **Open** | Shrinks, then grows: rounds off thin parts and sharp outer edges. | Distance |

**Width** is in voxels, so the same filter is stronger at a coarse voxel size than at a
fine one. Distances are in scene units.

## What can be an input

| Object type | How it's used |
|---|---|
| **Mesh** | Its closed surface. Modifiers, shape keys and armatures are applied first. |
| **Curve** | A closed tube along the curve with radius **Curve / Point Radius**. The curve's own point radius (Alt S in Edit Mode) tapers the tube. If the curve has a bevel or extrusion, that filled geometry is used too. |
| **Text** | The filled letters. The text needs **Extrude** (Geometry › Extrude) above 0 – flat text has no volume. |
| **Surface (NURBS)**, **Metaball** | Their evaluated mesh. |
| **Point cloud** | Each point becomes a ball of **Curve / Point Radius**. |
| **Empty** | A folder – see below. |
| **Another Volume Builder** | Its result, see [nested builders](#children-folders-and-nested-builders). |

Inputs should be **closed (watertight) meshes**. An open mesh such as a plane has no
inside, so it contributes nothing; give it thickness with a **Solidify** modifier.
See [Troubleshooting](troubleshooting.md) if a part is missing.

![A curve as a tube, an empty used as a folder, and extruded text](images/inputs.png)

## Children, folders and nested builders

**Use Children** (on by default) follows the object hierarchy:

- **Parent** an object to the builder → it's added as a layer.
- **Un-parent** it → its layer is removed and its display is restored.
- **Delete** an input → its layer is removed.

**Folders.** An **Empty** used as an input stands for all of its children (recursively).
They're unioned together first, then the folder layer is combined with the rest using the
folder's own mode and smooth radius. Drop new objects into the folder and they're picked
up automatically. This is how you group parts, e.g. "subtract all of these holes with
one smooth radius".

**Nested builders.** Parent one Volume Builder to another and the inner builder's result
becomes a layer of the outer one, with its own mode and blend.

Inputs don't *have* to be children. Objects added with **Add Selected** with *Parent to
Builder* switched off stay where they are in the hierarchy; they still work, but they
don't move with the builder.

Positions are evaluated **relative to the builder**: moving the builder moves the whole
result (children move along); moving an input changes the shape.

## How inputs are displayed

**Inputs** (builder settings) sets how input objects look:

| Option | Viewport | Render |
|---|---|---|
| **Wire** (default) | Wireframe | Hidden |
| **Bounds** | Bounding box | Hidden |
| **Hidden** | Hidden | Hidden |
| **Untouched** | As before | As before |

The original display settings are remembered and restored when an object leaves the builder.

## The mesher

| Setting | |
|---|---|
| **Voxel Size** | Grid resolution in scene units. Smaller = more detail, more memory, slower. The panel warns when the estimated voxel count gets large. |
| **Adaptivity** | 0–1. Merges polygons on flat areas. 0 = even quads everywhere. |
| **Surface Offset** | Moves the meshed surface out (positive) or in (negative) without a filter. |
| **Shade Smooth** | Smooth shading for the result (on by default). |

## Materials

Give the **builder** a material like any other object – it's applied to the whole result.
The builder uses its *active* material; per-input materials aren't carried over (the
result is a single new surface). If you need several materials, convert to a mesh and
assign them in Edit Mode, or split the shape into several builders.

## Animation and rendering

Inputs stay live during playback and rendering: animate an input's transform,
modifiers, shape keys or armature and the builder recomputes every frame. Inputs hidden
in renders still feed the builder when you render.

The **builder's own settings** (modes, Smooth Radius, filter settings, Voxel Size …) are
written into the generated node tree when you change them, so keyframing them has no
effect during playback yet. To animate a blend, animate the *objects* instead – e.g. move
two inputs into each other, or scale a cutter. (Animatable settings would make a great
contribution – see [How It Works](how-it-works.md#ideas-for-contributions).)

Recomputing costs time per frame; for long animations consider a coarser voxel size or
baking the result (e.g. with a *Bake* node or an Alembic export).

## Convert to Mesh

**Convert to Mesh** (bottom of the panel) creates a regular mesh object from the
current result, with the builder's transform and materials. The builder is hidden (not
deleted) so you can go back and change things. The new mesh is watertight, which makes
it a good starting point for sculpting or remeshing (e.g. with QuadRemesher or Blender's
Remesh).

## Workflow tips

- **Block out coarse, finish fine.** Work at a large voxel size and lower it at the end.
- **Use folders for repeated cuts.** Put all holes into one Empty and subtract the folder.
- **Sculpt-ready base meshes.** Build with smooth unions, add a light Gaussian filter,
  convert, then sculpt.
- **Close before smoothing.** A *Close* filter fills hairline gaps that smoothing would
  otherwise turn into dents.
- **The node tree is yours to read.** Every builder writes a Geometry Nodes tree named
  `Volume Builder · <name>`. Open it in the Geometry Node editor to see exactly what
  happens – but don't edit it: it's regenerated whenever the layers change.
