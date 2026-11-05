# Performance

Volume modeling trades geometry headaches for compute. Here's how to keep it fast.

## Voxel size is everything

The work grows with the number of voxels near the surface. Halving the **Voxel Size**
roughly **quadruples** the time and memory for a given shape (surface area in voxels),
and the mesh gets about four times as many polygons.

| Voxel size (for a ~2 m object) | Feels like |
|---|---|
| 0.1 m | Instant – blocking out |
| 0.05 m (default) | Interactive |
| 0.02 m | Detailed, still workable |
| 0.01 m and below | Final quality; expect noticeable updates |

The panel shows a warning when the estimated voxel count of the inputs' bounding box
passes ~40 million.

**Workflow:** block out at a coarse size, and only lower it once the shape is right.

## What costs what

| Operation | Cost |
|---|---|
| Hard Union / Subtract / Intersect | Cheap |
| Filters | Cheap to moderate; Width and Iterations multiply the cost |
| **Smooth Radius** | The most expensive part. The blend is evaluated per voxel near the surface, and larger radii need a wider band of voxels. |
| Curves / point clouds | Cost scales with curve length / point count divided by voxel size |
| Each extra layer | One more grid + boolean |

If interaction gets slow:

1. Raise the voxel size while you work.
2. Turn off filter layers (checkbox) while editing, turn them back on at the end.
3. Group many small objects in a **folder** – they're unioned first, then blended once,
   instead of one smooth blend per object.
4. Keep Smooth Radius reasonable: big radii widen the narrow band for the whole builder.

## Memory

Grids only store voxels near surfaces (a *narrow band*), not the full box, so memory
follows surface area rather than volume. The band is widened automatically to fit your
largest blend, offset and filter, and capped at 64 voxels.

## Animation

The builder recomputes whenever an input changes, including every frame of an
animation. For long renders, consider a coarser voxel size or baking the geometry.
