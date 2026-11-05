# SPDX-License-Identifier: GPL-3.0-or-later
import bpy
from mathutils import Vector

from . import ops, props

_TYPE_ICONS = {
    "MESH": "OUTLINER_OB_MESH",
    "CURVE": "OUTLINER_OB_CURVE",
    "CURVES": "OUTLINER_OB_CURVES",
    "FONT": "OUTLINER_OB_FONT",
    "SURFACE": "OUTLINER_OB_SURFACE",
    "META": "OUTLINER_OB_META",
    "POINTCLOUD": "OUTLINER_OB_POINTCLOUD",
    "EMPTY": "FILE_FOLDER",
}
_MODE_ICONS = {m[0]: m[3] for m in props.MODES}
_FILTER_NAMES = {f[0]: f[1] for f in props.FILTERS}
_FILTER_ICONS = {f[0]: f[3] for f in props.FILTERS}


class VB_UL_layers(bpy.types.UIList):
    """Layer list, applied from the bottom up: the top layer is applied last."""

    def filter_items(self, context, data, propname):
        items = getattr(data, propname)
        n = len(items)
        flags = [self.bitflag_filter_item] * n
        if self.filter_name:
            needle = self.filter_name.lower()
            for i, it in enumerate(items):
                name = it.object.name if it.object else _FILTER_NAMES.get(it.filter_type, "")
                if needle not in name.lower():
                    flags[i] = 0
        order = [n - 1 - i for i in range(n)]  # reversed: newest on top
        return flags, order

    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        row = layout.row(align=True)
        row.prop(item, "enabled", text="", emboss=False, icon="CHECKBOX_HLT" if item.enabled else "CHECKBOX_DEHLT")
        if item.kind == "FILTER":
            row.label(text=_FILTER_NAMES.get(item.filter_type, "Filter"), icon=_FILTER_ICONS.get(item.filter_type))
            sub = row.row(align=True)
            sub.alignment = "RIGHT"
            if item.filter_type in {"OFFSET", "CLOSE", "OPEN"}:
                sub.prop(item, "distance", text="")
            elif item.filter_type in {"GAUSSIAN", "MEAN", "MEDIAN"}:
                sub.label(text=f"{item.width}px ×{item.iterations}")
            else:
                sub.label(text=f"×{item.iterations}")
            return
        obj = item.object
        if obj is None:
            row.label(text="(missing object)", icon="ERROR")
            return
        ic = "MOD_REMESH" if obj.volume_builder.is_builder else _TYPE_ICONS.get(obj.type, "OBJECT_DATA")
        row.label(text=obj.name, icon=ic)
        sub = row.row(align=True)
        sub.prop(item, "mode", text="", icon_only=True, emboss=False, icon=_MODE_ICONS[item.mode])
        if item.radius > 0:
            sub.label(text="", icon="SMOOTHCURVE")


class VB_MT_add_filter(bpy.types.Menu):
    bl_label = "Add Filter"

    def draw(self, context):
        for ident, name, _d, icon, _n in props.FILTERS:
            self.layout.operator("volume_builder.add_filter", text=name, icon=icon).filter_type = ident


class VB_MT_add_primitive(bpy.types.Menu):
    bl_label = "Add Shape"

    def draw(self, context):
        layout = self.layout
        for mode, label in (("UNION", "Add"), ("SUBTRACT", "Subtract")):
            layout.label(text=label)
            for ident, name, _d, icon, _n in ops._PRIMS:
                op = layout.operator("volume_builder.add_primitive", text=name, icon=icon)
                op.primitive = ident
                op.mode = mode
            layout.separator()


def draw_builder(layout, context, builder):
    vb = builder.volume_builder
    row = layout.row()
    row.template_list("VB_UL_layers", "", vb, "layers", vb, "active_layer", rows=6)
    col = row.column(align=True)
    col.menu("VB_MT_add_primitive", text="", icon="ADD")
    col.operator("volume_builder.add_selected", text="", icon="RESTRICT_SELECT_OFF")
    col.menu("VB_MT_add_filter", text="", icon="MODIFIER")
    col.operator("volume_builder.remove_layer", text="", icon="REMOVE")
    col.separator()
    col.operator("volume_builder.move_layer", text="", icon="TRIA_UP").direction = "UP"
    col.operator("volume_builder.move_layer", text="", icon="TRIA_DOWN").direction = "DOWN"

    # Active layer settings.
    i = vb.active_layer
    if 0 <= i < len(vb.layers):
        layer = vb.layers[i]
        box = layout.box()
        draw_layer(box, layer, builder)

    # Builder + mesher settings.
    col = layout.column()
    col.use_property_split = True
    col.use_property_decorate = False
    col.prop(vb, "voxel_size")
    est = _estimate_voxels(builder)
    if est > 40_000_000:
        warn = col.row()
        warn.alert = True
        warn.label(text=f"~{est / 1e6:.0f}M voxels - this may be slow", icon="ERROR")
    col.separator()
    col.label(text="Mesher")
    col.prop(vb, "adaptivity")
    col.prop(vb, "threshold")
    col.prop(vb, "shade_smooth")
    col.separator()
    col.prop(vb, "auto_children")
    col.prop(vb, "input_display")
    row = layout.row(align=True)
    row.operator("volume_builder.convert", icon="MESH_DATA")
    row.operator("volume_builder.rebuild", text="", icon="FILE_REFRESH")


def draw_layer(layout, layer, builder):
    col = layout.column()
    col.use_property_split = True
    col.use_property_decorate = False
    if layer.kind == "FILTER":
        col.prop(layer, "filter_type")
        f = layer.filter_type
        if f in {"GAUSSIAN", "MEAN", "MEDIAN"}:
            col.prop(layer, "width")
        if f in {"OFFSET", "CLOSE", "OPEN"}:
            col.prop(layer, "distance")
        else:
            col.prop(layer, "iterations")
        col.label(text="Filters everything below them in the list", icon="INFO")
        return
    col.prop(layer, "object")
    col.row().prop(layer, "mode", expand=True)
    col.prop(layer, "radius")
    obj = layer.object
    if obj is not None and obj.type in {"CURVE", "CURVES", "POINTCLOUD", "FONT", "EMPTY"}:
        col.prop(layer, "point_radius")
    if obj is not None and obj.type == "EMPTY":
        col.label(text=f"Folder: {len(obj.children)} object(s) inside", icon="FILE_FOLDER")
    if obj is not None:
        col.operator("volume_builder.select_layer_object", icon="RESTRICT_SELECT_OFF")


def _estimate_voxels(builder):
    """Rough voxel count from the inputs' bounding boxes (builder space)."""
    vb = builder.volume_builder
    lo = [float("inf")] * 3
    hi = [float("-inf")] * 3
    inv = builder.matrix_world.inverted()
    found = False
    for layer in vb.layers:
        obj = layer.object
        if obj is None or layer.kind != "OBJECT":
            continue
        objs = [obj] + list(obj.children_recursive) if obj.type == "EMPTY" else [obj]
        for o in objs:
            if o.type == "EMPTY":
                continue
            for corner in o.bound_box:
                p = inv @ (o.matrix_world @ Vector(corner))
                for a in range(3):
                    lo[a] = min(lo[a], p[a])
                    hi[a] = max(hi[a], p[a])
                found = True
    if not found:
        return 0
    v = max(vb.voxel_size, 1e-6)
    return ((hi[0] - lo[0]) / v) * ((hi[1] - lo[1]) / v) * ((hi[2] - lo[2]) / v)


class VB_PT_sidebar(bpy.types.Panel):
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Volume"
    bl_label = "Volume Builder"

    def draw(self, context):
        layout = self.layout
        builder = ops.active_builder(context)
        if builder is None:
            layout.label(text="No Volume Builder selected", icon="INFO")
            layout.operator("volume_builder.add", icon="ADD")
            return
        obj = context.active_object
        if obj != builder:
            # An input object is active: show its own settings first.
            layer = next((lay for lay in builder.volume_builder.layers if lay.object == obj), None)
            row = layout.row()
            row.label(text=f"In: {builder.name}", icon="MOD_REMESH")
            row.operator("volume_builder.select_builder", text="", icon="RESTRICT_SELECT_OFF")
            if layer is not None:
                box = layout.box()
                draw_layer(box, layer, builder)
            return
        draw_builder(layout, context, builder)


class VB_PT_object(bpy.types.Panel):
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "object"
    bl_label = "Volume Builder"

    @classmethod
    def poll(cls, context):
        return context.object is not None and context.object.volume_builder.is_builder

    def draw(self, context):
        draw_builder(self.layout, context, context.object)


def draw_add_menu(self, context):
    self.layout.operator("volume_builder.add", icon="MOD_REMESH")


classes = (VB_UL_layers, VB_MT_add_filter, VB_MT_add_primitive, VB_PT_sidebar, VB_PT_object)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.VIEW3D_MT_add.append(draw_add_menu)


def unregister():
    bpy.types.VIEW3D_MT_add.remove(draw_add_menu)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
