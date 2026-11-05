# Getting Started

This guide gets Volume Modeler installed and walks you through your first shape.
It takes about five minutes.

## 1. Install

You need **Blender 5.0 or newer**. Older versions don't have the SDF grid nodes the
add-on is built on.

1. Download `volume_modeler-x.y.z.zip` from the
   [Releases](https://github.com/davdwsl/blender-volume-modeler/releases) page.
   (Don't unzip it.)
2. In Blender open **Edit › Preferences › Get Extensions**.
3. Open the **⌄** menu in the top right corner and choose **Install from Disk…**
4. Pick the zip. Volume Modeler is installed and enabled.

To update later, install the newer zip the same way. To remove it, find
*Volume Modeler* in the extensions list and choose **Uninstall** from its menu.

> Building from source instead? See [CONTRIBUTING.md](../CONTRIBUTING.md#build-the-extension-zip).

## 2. Your first Volume Builder

A **Volume Builder** is an object that turns other objects into one combined,
watertight mesh. Those other objects are its **inputs**, listed as **layers**.

1. Start with an empty scene. Add a **UV Sphere** (Shift A › Mesh › UV Sphere).
2. Add a **Cube** and move it so it overlaps the sphere (G X 1).
3. Select both.
4. **Shift A › Volume Builder** (at the bottom of the Add menu).

What just happened:

- A new object called *Volume Builder* was created in the middle of your selection.
- The sphere and the cube became its **children** and its two **layers**.
- They're now drawn as **wireframes** and hidden in renders. They're construction
  objects now – the builder shows the result.
- The builder's mesh is the **union** of the two: one closed surface, no internal faces.

## 3. The panel

Open the sidebar with **N** and click the **Volume** tab. (The same panel is in
**Properties › Object** when the builder is selected.)

```
 ┌ Volume Builder ─────────────────────────────┐
 │ ☑ Cube                       ⊕             │ ← applied last (top)
 │ ☑ Sphere                     ⊕             │ ← the base (bottom)
 │                                  + ⌖ 🔧 − ↑ ↓│
 │ ┌ Object  Cube ──────────────────────────┐ │
 │ │ Mode   [Union] Subtract  Intersect      │ │
 │ │ Smooth Radius        0 m                │ │
 │ └─────────────────────────────────────────┘ │
 │ Voxel Size           0.05 m                 │
 │ Mesher: Adaptivity · Surface Offset · …     │
 │ [ Convert to Mesh ]  ⟳                      │
 └─────────────────────────────────────────────┘
```

The list is read from the bottom up: the **bottom** layer is the base, and each layer
above it is applied on top of everything below. The buttons on the right add a
shape (**+**), add the selected objects (**⌖**), add a filter (**🔧**), remove a
layer (**−**) and reorder (**↑ ↓**).

## 4. Cut, then blend

1. Click the **Cube** layer.
2. Set **Mode** to **Subtract**. The cube now cuts a chunk out of the sphere.
3. Set **Smooth Radius** to `0.2`. The sharp edge of the cut becomes a rounded fillet.
4. Select the cube in the viewport and move it – the cut follows in real time.

Tip: with an input object selected, the sidebar shows that object's layer settings
directly, so you can tweak while you move it around.

## 5. Smooth the whole thing

1. Select the builder again.
2. Click the **wrench** and choose **Smooth (Gaussian)**.
3. The filter appears at the top of the list and softens everything below it.
   Raise **Width** or **Iterations** for a stronger effect.

## 6. Detail and output

- **Voxel Size** sets the resolution. Smaller = more detail, but slower and heavier.
  Start around `0.05` m and go down to `0.01` or below for final shapes.
- **Adaptivity** reduces polygons on flat areas.
- **Convert to Mesh** makes a regular mesh from the current result (the builder is
  hidden, not deleted, so you can go back).

The builder's material is applied to the result: give the builder a material like
any other object.

## Where next

- The [User Guide](user-guide.md) covers everything: curves as tubes, folders, nested
  builders, animation and more.
- Something looks wrong? Check [Troubleshooting](troubleshooting.md).
