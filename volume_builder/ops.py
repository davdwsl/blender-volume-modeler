# SPDX-License-Identifier: GPL-3.0-or-later
import bpy
from bpy.props import BoolProperty, EnumProperty

from . import nodes, props, sync

_SOURCE_TYPES = nodes.SOURCE_TYPES | {"EMPTY"}


def active_builder(context):
    obj = context.active_object
    if obj is None:
        return None
    if obj.volume_builder.is_builder:
        return obj
    # A selected input object: use the builder it belongs to.
    if obj.parent is not None and obj.parent.volume_builder.is_builder:
        return obj.parent
    for b in sync.builders(context.scene):
        if any(layer.object == obj for layer in b.volume_builder.layers):
            return b
    return None


def _parent_keep_transform(child, parent):
    mw = child.matrix_world.copy()
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()
    child.matrix_world = mw


def make_builder(context, name="Volume Builder", location=None):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    coll = context.collection or context.scene.collection
    coll.objects.link(obj)
    obj.location = location if location is not None else context.scene.cursor.location
    vb = obj.volume_builder
    props._rebuild_guard = True
    try:
        vb.is_builder = True
    finally:
        props._rebuild_guard = False
    nodes.rebuild(obj)
    return obj


class VB_OT_add(bpy.types.Operator):
    """Add a Volume Builder. Selected objects become its inputs"""

    bl_idname = "volume_builder.add"
    bl_label = "Volume Builder"
    bl_options = {"REGISTER", "UNDO"}

    use_selected: BoolProperty(name="Use Selected Objects", default=True)

    def execute(self, context):
        sel = [o for o in context.selected_objects if o.type in _SOURCE_TYPES and not o.volume_builder.is_builder]
        loc = context.scene.cursor.location.copy()
        if self.use_selected and sel:
            # Put the builder in the middle of the selection.
            loc = sum((o.matrix_world.translation for o in sel), sel[0].matrix_world.translation * 0) / len(sel)
        builder = make_builder(context, location=loc)
        context.view_layer.update()
        if self.use_selected:
            for o in sel:
                _parent_keep_transform(o, builder)
                sync.add_object_layer(builder, o, from_child=True)
        nodes.rebuild(builder)
        sync.remember(builder)
        for o in context.selected_objects:
            o.select_set(False)
        builder.select_set(True)
        context.view_layer.objects.active = builder
        return {"FINISHED"}


_PRIMS = (
    ("SPHERE", "Sphere", "", "MESH_UVSPHERE", 0),
    ("CUBE", "Cube", "", "MESH_CUBE", 1),
    ("CYLINDER", "Cylinder", "", "MESH_CYLINDER", 2),
    ("CONE", "Cone", "", "MESH_CONE", 3),
    ("TORUS", "Torus", "", "MESH_TORUS", 4),
    ("ICO", "Ico Sphere", "", "MESH_ICOSPHERE", 5),
)


class VB_OT_add_primitive(bpy.types.Operator):
    """Add a primitive inside the active Volume Builder"""

    bl_idname = "volume_builder.add_primitive"
    bl_label = "Add Primitive"
    bl_options = {"REGISTER", "UNDO"}

    primitive: EnumProperty(items=_PRIMS, name="Shape")
    mode: EnumProperty(items=props.MODES, name="Mode", default="UNION")

    @classmethod
    def poll(cls, context):
        return active_builder(context) is not None

    def execute(self, context):
        builder = active_builder(context)
        if context.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        loc = builder.matrix_world.translation.copy()
        add = {
            "SPHERE": lambda: bpy.ops.mesh.primitive_uv_sphere_add(
                radius=0.5, segments=48, ring_count=24, location=loc
            ),
            "CUBE": lambda: bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc),
            "CYLINDER": lambda: bpy.ops.mesh.primitive_cylinder_add(radius=0.5, depth=1.0, vertices=48, location=loc),
            "CONE": lambda: bpy.ops.mesh.primitive_cone_add(radius1=0.5, depth=1.0, vertices=48, location=loc),
            "TORUS": lambda: bpy.ops.mesh.primitive_torus_add(major_radius=0.5, minor_radius=0.15, location=loc),
            "ICO": lambda: bpy.ops.mesh.primitive_ico_sphere_add(radius=0.5, subdivisions=3, location=loc),
        }[self.primitive]
        add()
        obj = context.active_object
        obj.name = f"{dict((p[0], p[1]) for p in _PRIMS)[self.primitive]}"
        _parent_keep_transform(obj, builder)
        sync.add_object_layer(builder, obj, mode=self.mode, from_child=True)
        nodes.rebuild(builder)
        sync.remember(builder)
        return {"FINISHED"}


class VB_OT_add_selected(bpy.types.Operator):
    """Add the selected objects to the active Volume Builder"""

    bl_idname = "volume_builder.add_selected"
    bl_label = "Add Selected"
    bl_options = {"REGISTER", "UNDO"}

    parent: BoolProperty(
        name="Parent to Builder", default=True, description="Make them children of the builder (so they move with it)"
    )
    mode: EnumProperty(items=props.MODES, name="Mode", default="UNION")

    @classmethod
    def poll(cls, context):
        return active_builder(context) is not None

    def execute(self, context):
        builder = active_builder(context)
        n = 0
        for o in context.selected_objects:
            if o == builder or o.type not in _SOURCE_TYPES:
                continue
            if self.parent and o.parent != builder:
                _parent_keep_transform(o, builder)
            sync.add_object_layer(builder, o, mode=self.mode, from_child=self.parent)
            n += 1
        if not n:
            self.report({"WARNING"}, "Select objects to add (and make the builder active)")
            return {"CANCELLED"}
        nodes.rebuild(builder)
        sync.remember(builder)
        return {"FINISHED"}


class VB_OT_add_filter(bpy.types.Operator):
    """Add a filter layer. It affects everything below it in the list"""

    bl_idname = "volume_builder.add_filter"
    bl_label = "Add Filter"
    bl_options = {"REGISTER", "UNDO"}

    filter_type: EnumProperty(items=props.FILTERS, name="Filter")

    @classmethod
    def poll(cls, context):
        return active_builder(context) is not None

    def execute(self, context):
        builder = active_builder(context)
        vb = builder.volume_builder
        props._rebuild_guard = True
        try:
            layer = vb.layers.add()
            layer.kind = "FILTER"
            layer.filter_type = self.filter_type
            if self.filter_type in {"OFFSET", "CLOSE", "OPEN"}:
                layer.distance = max(vb.voxel_size * 2, 0.02)
            vb.active_layer = len(vb.layers) - 1
        finally:
            props._rebuild_guard = False
        nodes.rebuild(builder)
        sync.remember(builder)
        return {"FINISHED"}


class VB_OT_remove_layer(bpy.types.Operator):
    """Remove the selected layer (the object itself is kept)"""

    bl_idname = "volume_builder.remove_layer"
    bl_label = "Remove Layer"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        b = active_builder(context)
        return b is not None and len(b.volume_builder.layers) > 0

    def execute(self, context):
        builder = active_builder(context)
        vb = builder.volume_builder
        i = vb.active_layer
        if not (0 <= i < len(vb.layers)):
            return {"CANCELLED"}
        layer = vb.layers[i]
        obj = layer.object
        if obj is not None and obj.parent == builder:
            # Un-parent so auto "Use Children" doesn't add it right back.
            mw = obj.matrix_world.copy()
            obj.parent = None
            obj.matrix_world = mw
        vb.layers.remove(i)
        if obj is not None and not sync.object_in_any_builder(obj):
            sync.restore_display(obj)
        vb.active_layer = min(i, len(vb.layers) - 1)
        nodes.rebuild(builder)
        sync.remember(builder)
        return {"FINISHED"}


class VB_OT_move_layer(bpy.types.Operator):
    """Move the selected layer up or down (the list is applied from the bottom up)"""

    bl_idname = "volume_builder.move_layer"
    bl_label = "Move Layer"
    bl_options = {"REGISTER", "UNDO"}

    direction: EnumProperty(items=(("UP", "Up", ""), ("DOWN", "Down", "")))

    def execute(self, context):
        builder = active_builder(context)
        if builder is None:
            return {"CANCELLED"}
        vb = builder.volume_builder
        i = vb.active_layer
        # Display is reversed (top of the list = applied last).
        j = i + 1 if self.direction == "UP" else i - 1
        if not (0 <= j < len(vb.layers)):
            return {"CANCELLED"}
        vb.layers.move(i, j)
        vb.active_layer = j
        nodes.rebuild(builder)
        sync.remember(builder)
        return {"FINISHED"}


class VB_OT_select_layer_object(bpy.types.Operator):
    """Select the object of the active layer"""

    bl_idname = "volume_builder.select_layer_object"
    bl_label = "Select Object"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        builder = active_builder(context)
        if builder is None:
            return {"CANCELLED"}
        vb = builder.volume_builder
        if not (0 <= vb.active_layer < len(vb.layers)):
            return {"CANCELLED"}
        obj = vb.layers[vb.active_layer].object
        if obj is None:
            return {"CANCELLED"}
        if obj.hide_get():
            obj.hide_set(False)
        for o in context.selected_objects:
            o.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj
        return {"FINISHED"}


class VB_OT_select_builder(bpy.types.Operator):
    """Select the Volume Builder this object belongs to"""

    bl_idname = "volume_builder.select_builder"
    bl_label = "Select Builder"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        builder = active_builder(context)
        if builder is None:
            return {"CANCELLED"}
        for o in context.selected_objects:
            o.select_set(False)
        builder.select_set(True)
        context.view_layer.objects.active = builder
        return {"FINISHED"}


class VB_OT_rebuild(bpy.types.Operator):
    """Regenerate the builder's node tree"""

    bl_idname = "volume_builder.rebuild"
    bl_label = "Rebuild"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        builder = active_builder(context)
        if builder is None:
            return {"CANCELLED"}
        sync.sync_builder(builder)
        nodes.rebuild(builder)
        sync.remember(builder)
        return {"FINISHED"}


class VB_OT_convert(bpy.types.Operator):
    """Make a regular mesh from the builder's current result (Current State to Object)"""

    bl_idname = "volume_builder.convert"
    bl_label = "Convert to Mesh"
    bl_options = {"REGISTER", "UNDO"}

    hide_builder: BoolProperty(name="Hide Builder", default=True)

    @classmethod
    def poll(cls, context):
        return active_builder(context) is not None

    def execute(self, context):
        builder = active_builder(context)
        dg = context.evaluated_depsgraph_get()
        ev = builder.evaluated_get(dg)
        mesh = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
        if not len(mesh.vertices):
            bpy.data.meshes.remove(mesh)
            self.report({"WARNING"}, "The builder is empty")
            return {"CANCELLED"}
        obj = bpy.data.objects.new(f"{builder.name} Mesh", mesh)
        for coll in builder.users_collection:
            coll.objects.link(obj)
        obj.matrix_world = builder.matrix_world.copy()
        for slot in builder.material_slots:
            obj.data.materials.append(slot.material)
        if self.hide_builder:
            builder.hide_set(True)
            builder.hide_render = True
        for o in context.selected_objects:
            o.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj
        return {"FINISHED"}


classes = (
    VB_OT_add,
    VB_OT_add_primitive,
    VB_OT_add_selected,
    VB_OT_add_filter,
    VB_OT_remove_layer,
    VB_OT_move_layer,
    VB_OT_select_layer_object,
    VB_OT_select_builder,
    VB_OT_rebuild,
    VB_OT_convert,
)
