# Troubleshooting & FAQ

### "Volume Builder" isn't in the Add menu

- Check you're on **Blender 5.0 or newer** (Help › About).
- Check the extension is enabled: **Edit › Preferences › Get Extensions**, find *Volume Modeler*.
- The Add menu entry is in the **3D Viewport** in **Object Mode**.

### An input is missing from the result

- **Open meshes don't have an inside.** A plane, a single face or a mesh with holes adds
  nothing. Add a **Solidify** modifier to the input, or close the holes.
- **Flat text** has no volume – set *Extrude* (Object Data › Geometry) above 0.
- Is the layer **enabled** (checkbox)?
- Is it **below** a layer that removes it? Remember the order: bottom first.
- Is it far away from the rest and *Intersect* is used somewhere above it?
- Is it smaller than the **voxel size**? Lower the voxel size.

### Parts come out inside-out or with holes

Make sure the input is closed and its normals point outward (Edit Mode › Mesh › Normals ›
Recalculate Outside). Self-intersecting meshes are fine.

### The surface looks blocky or stepped

Lower the **Voxel Size**, or add a light **Smooth (Gaussian)** filter at the top of the list.
Turn **Adaptivity** down to 0 for an even mesh.

### A smooth blend looks cut off or flat

The blend is limited by the grid's narrow band, which is capped for memory. Keep **Smooth
Radius** below about **25 × Voxel Size** – lower the voxel size or the radius.

### Everything got slow

See [Performance](performance.md). Short version: raise the voxel size while working,
turn filters off while editing, and avoid many separate smooth blends (group objects in a folder).

### I parented an object but it's not in the list

**Use Children** has to be on (builder settings). Supported types: mesh, curve, text,
surface, metaball, point cloud and empty. Lights, cameras, armatures etc. are ignored.

### I removed a layer and the object disappeared / reappeared

**Remove Layer** un-parents the object (otherwise *Use Children* would add it right back)
and restores how it was displayed. If it's hidden, check its eye icon in the Outliner.

### My input objects render

Set **Inputs** to *Wire*, *Bounds* or *Hidden* – each of those hides inputs in renders.
*Untouched* leaves them as they were.

### Can I edit the generated node tree?

You can look at it (`Volume Builder · <name>` in the Geometry Node editor), but changes are
overwritten whenever the layers change. To customize, **Convert to Mesh**, or add your own
Geometry Nodes modifier *after* the Volume Builder modifier in the modifier stack.

### Keyframing Smooth Radius doesn't animate

Builder settings are baked into the generated tree, so keyframes on them don't play back
(yet). Animate the input objects instead. See the
[User Guide](user-guide.md#animation-and-rendering).

### The material is wrong

The builder's **active material** is used for the whole result. Materials on inputs are not
carried over.

### What happens when I duplicate a builder?

Shift D on a builder gives you an independent copy: if you only
selected the builder, its child inputs (and folder contents) are duplicated along with it
and parented to the copy. If you selected the inputs too, Blender's normal duplicate
already does that. Inputs that aren't children of the builder are shared by both copies.

### Reporting a bug

Please [open an issue](https://github.com/davdwsl/blender-volume-modeler/issues/new/choose)
with your Blender version, OS, what you did, and – if possible – a small `.blend` file
that shows the problem.
