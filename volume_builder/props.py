# SPDX-License-Identifier: GPL-3.0-or-later
import bpy
from bpy.props import BoolProperty, CollectionProperty, EnumProperty, FloatProperty, IntProperty, PointerProperty

_rebuild_guard = False


def request_rebuild(self, context):
    """Property update callback: regenerate the builder's node tree."""
    if _rebuild_guard:
        return
    obj = self.id_data
    if not isinstance(obj, bpy.types.Object) or not obj.volume_builder.is_builder:
        return
    from . import nodes, sync

    nodes.rebuild(obj)
    sync.remember(obj)


def _on_display(self, context):
    from . import sync

    obj = self.id_data
    for input_obj in sync.input_objects(obj):
        sync.apply_display(obj, input_obj)


def _on_layer_object(self, context):
    from . import sync

    obj = self.id_data
    if self.object is not None and obj.volume_builder.is_builder:
        sync.apply_display(obj, self.object)
    request_rebuild(self, context)


def _object_poll(self, obj):
    builder = self.id_data
    return obj != builder and obj.type in {"MESH", "CURVE", "CURVES", "FONT", "SURFACE", "META", "POINTCLOUD", "EMPTY"}


MODES = (
    ("UNION", "Union", "Add this object to the volume", "SELECT_EXTEND", 0),
    ("SUBTRACT", "Subtract", "Cut this object out of the volume", "SELECT_SUBTRACT", 1),
    ("INTERSECT", "Intersect", "Keep only where this object and the volume overlap", "SELECT_INTERSECT", 2),
)

FILTERS = (
    ("GAUSSIAN", "Smooth (Gaussian)", "Soft, even smoothing (repeated box filter ≈ Gaussian)", "SMOOTHCURVE", 0),
    ("MEAN", "Mean", "Box filter smoothing", "SPHERECURVE", 1),
    ("MEDIAN", "Median", "Smooths while keeping edges a bit crisper", "SHARPCURVE", 2),
    ("LAPLACIAN", "Laplacian Flow", "Curvature-based smoothing", "MOD_SMOOTH", 3),
    ("CURVATURE", "Mean Curvature", "Mean-curvature flow smoothing", "MOD_SMOOTH", 4),
    ("FILLET", "Fillet", "Round off concave (inner) corners", "MOD_BEVEL", 5),
    ("OFFSET", "Dilate / Erode", "Grow (positive) or shrink (negative) the surface", "FULLSCREEN_ENTER", 6),
    ("CLOSE", "Close", "Grow then shrink: fills gaps, cracks and creases", "SNAP_VOLUME", 7),
    ("OPEN", "Open", "Shrink then grow: rounds off thin parts and sharp outer edges", "SNAP_FACE", 8),
)


class VB_PG_layer(bpy.types.PropertyGroup):
    kind: EnumProperty(
        items=(("OBJECT", "Object", ""), ("FILTER", "Filter", "")), default="OBJECT", update=request_rebuild
    )
    object: PointerProperty(type=bpy.types.Object, poll=_object_poll, update=_on_layer_object)
    enabled: BoolProperty(name="Enabled", default=True, update=request_rebuild)
    mode: EnumProperty(name="Mode", items=MODES, default="UNION", update=request_rebuild)
    radius: FloatProperty(
        name="Smooth Radius",
        default=0.0,
        min=0.0,
        soft_max=2.0,
        subtype="DISTANCE",
        unit="LENGTH",
        update=request_rebuild,
        description="Blend this object smoothly into the volume. 0 = hard boolean",
    )
    point_radius: FloatProperty(
        name="Curve / Point Radius",
        default=0.1,
        min=0.001,
        soft_max=2.0,
        subtype="DISTANCE",
        unit="LENGTH",
        update=request_rebuild,
        description="Thickness used for curves, splines and point clouds",
    )
    filter_type: EnumProperty(name="Filter", items=FILTERS, default="GAUSSIAN", update=request_rebuild)
    width: IntProperty(
        name="Width", default=1, min=1, soft_max=6, max=12, update=request_rebuild, description="Filter size in voxels"
    )
    iterations: IntProperty(name="Iterations", default=1, min=1, soft_max=10, max=50, update=request_rebuild)
    distance: FloatProperty(
        name="Distance",
        default=0.05,
        soft_min=-1.0,
        soft_max=1.0,
        subtype="DISTANCE",
        unit="LENGTH",
        update=request_rebuild,
    )
    from_child: BoolProperty(default=False, description="Added automatically because it's a child")


class VB_PG_builder(bpy.types.PropertyGroup):
    is_builder: BoolProperty(default=False)
    layers: CollectionProperty(type=VB_PG_layer)
    active_layer: IntProperty(name="Active Layer")
    node_group: PointerProperty(type=bpy.types.NodeTree)
    voxel_size: FloatProperty(
        name="Voxel Size",
        default=0.05,
        min=0.0005,
        soft_min=0.005,
        soft_max=0.5,
        subtype="DISTANCE",
        unit="LENGTH",
        precision=4,
        update=request_rebuild,
        description="Size of one voxel. Smaller = more detail, but slower",
    )
    threshold: FloatProperty(
        name="Surface Offset",
        default=0.0,
        soft_min=-0.5,
        soft_max=0.5,
        subtype="DISTANCE",
        unit="LENGTH",
        update=request_rebuild,
        description="Move the meshed surface out (positive) or in (negative)",
    )
    adaptivity: FloatProperty(
        name="Adaptivity",
        default=0.0,
        min=0.0,
        max=1.0,
        subtype="FACTOR",
        update=request_rebuild,
        description="Reduce polygons in flat areas (like the Volume Mesher's Adaptive setting)",
    )
    shade_smooth: BoolProperty(name="Shade Smooth", default=True, update=request_rebuild)
    auto_children: BoolProperty(
        name="Use Children",
        default=True,
        description="Objects parented to the builder are added to the list automatically",
    )
    input_display: EnumProperty(
        name="Inputs",
        default="WIRE",
        update=_on_display,
        items=(
            ("WIRE", "Wire", "Show input objects as wireframe and hide them in renders"),
            ("BOUNDS", "Bounds", "Show input objects as bounding boxes and hide them in renders"),
            ("HIDDEN", "Hidden", "Hide input objects in the viewport and in renders"),
            ("KEEP", "Untouched", "Don't change how input objects are displayed"),
        ),
    )


classes = (VB_PG_layer, VB_PG_builder)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Object.volume_builder = PointerProperty(type=VB_PG_builder)


def unregister():
    del bpy.types.Object.volume_builder
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
