# SPDX-License-Identifier: GPL-3.0-or-later
"""Keep builders in sync: children -> layers, display of inputs, auto rebuild."""

import bpy
from bpy.app.handlers import persistent

from . import nodes

_signatures = {}  # builder session_uid -> structure signature
_busy = False
_ORIG_KEY = "_volume_builder_orig"


def builders(scene=None):
    objs = scene.objects if scene is not None else bpy.data.objects
    return [o for o in objs if o.volume_builder.is_builder]


# ---------------------------------------------------------------------------
# Input display
# ---------------------------------------------------------------------------


def apply_display(builder, obj):
    mode = builder.volume_builder.input_display
    if _ORIG_KEY not in obj:
        obj[_ORIG_KEY] = {
            "display_type": obj.display_type,
            "hide_render": int(obj.hide_render),
            "hidden": int(obj.hide_get()) if _in_view_layer(obj) else 0,
        }
    orig = obj[_ORIG_KEY]
    if mode == "KEEP":
        _restore_values(obj, orig)
        return
    obj.hide_render = True
    if mode == "HIDDEN":
        obj.display_type = orig.get("display_type", "TEXTURED")
        if _in_view_layer(obj):
            obj.hide_set(True)
    else:
        if _in_view_layer(obj):
            obj.hide_set(False)
        if obj.type != "EMPTY":
            obj.display_type = "WIRE" if mode == "WIRE" else "BOUNDS"


def _in_view_layer(obj):
    try:
        return obj.name in bpy.context.view_layer.objects
    except Exception:
        return False


def _restore_values(obj, orig):
    try:
        obj.display_type = orig.get("display_type", "TEXTURED")
    except Exception:
        pass
    obj.hide_render = bool(orig.get("hide_render", 0))
    if _in_view_layer(obj):
        obj.hide_set(bool(orig.get("hidden", 0)))


def restore_display(obj):
    if obj is None or _ORIG_KEY not in obj:
        return
    _restore_values(obj, obj[_ORIG_KEY])
    del obj[_ORIG_KEY]


def input_objects(builder):
    """Every object that feeds *builder*: layer objects plus everything inside folders."""
    out = []
    for layer in builder.volume_builder.layers:
        obj = layer.object
        if layer.kind != "OBJECT" or obj is None:
            continue
        out.append(obj)
        if obj.type == "EMPTY":
            out.extend(obj.children_recursive)
    return out


_last_builder_count = -1


def refresh_display(force=False):
    """Give every input (folder contents included) the input display; restore objects that left.

    Runs after structural changes only, so moving objects around stays cheap.
    """
    global _last_builder_count
    all_builders = builders()
    if not force and len(all_builders) == _last_builder_count:
        return
    _last_builder_count = len(all_builders)
    owner = {}
    for b in all_builders:
        for obj in input_objects(b):
            owner.setdefault(obj, b)
    for obj, b in owner.items():
        if _ORIG_KEY not in obj:
            apply_display(b, obj)
    for obj in bpy.data.objects:
        if _ORIG_KEY in obj and obj not in owner:
            restore_display(obj)


def object_in_any_builder(obj, exclude=None):
    for b in builders():
        if b == exclude:
            continue
        if any(layer.object == obj for layer in b.volume_builder.layers):
            return True
    return False


# ---------------------------------------------------------------------------
# Layers
# ---------------------------------------------------------------------------


def add_object_layer(builder, obj, mode="UNION", from_child=False):
    from . import props

    vb = builder.volume_builder
    for layer in vb.layers:
        if layer.object == obj:
            return layer
    props._rebuild_guard = True
    try:
        layer = vb.layers.add()
        layer.kind = "OBJECT"
        layer.object = obj
        layer.mode = mode
        layer.from_child = from_child
        vb.active_layer = len(vb.layers) - 1
    finally:
        props._rebuild_guard = False
    apply_display(builder, obj)
    return layer


def signature(builder):
    vb = builder.volume_builder
    mat = builder.active_material
    sig = [vb.voxel_size, mat.name if mat else None]
    for layer in vb.layers:
        obj = layer.object
        entry = (layer.kind, layer.enabled, obj.name if obj else None, obj.type if obj else None)
        if obj is not None and obj.type == "EMPTY":
            entry += tuple(sorted(c.name for c in obj.children_recursive))
        sig.append(entry)
    return tuple(sig)


def remember(builder):
    _signatures[builder.session_uid] = signature(builder)


def _copy_input(obj, parent):
    """Duplicate an input (and, for folders, everything inside it) under *parent*."""
    new = obj.copy()
    if obj.data is not None:
        new.data = obj.data.copy()
    for coll in obj.users_collection:
        coll.objects.link(new)
    new.parent = parent
    new.matrix_parent_inverse = obj.matrix_parent_inverse.copy()
    for child in obj.children:
        _copy_input(child, new)
    return new


def adopt_duplicate(builder):
    """Handle a builder that was duplicated on its own (Shift D on just the builder).

    The copy still lists the original's children. The copy gets
    its own duplicates of those inputs, parented to it. (When the inputs were
    duplicated together with the builder, Blender has already remapped them.)
    """
    from . import props

    vb = builder.volume_builder
    tree = vb.node_group
    if tree is None:
        return False
    originals = [b for b in builders() if b != builder and b.volume_builder.node_group == tree]
    if not originals:
        return False
    source = originals[0]
    changed = False
    props._rebuild_guard = True
    try:
        for layer in vb.layers:
            obj = layer.object
            if layer.kind != "OBJECT" or obj is None or not layer.from_child or obj.parent != source:
                continue
            layer.object = _copy_input(obj, builder)
            changed = True
    finally:
        props._rebuild_guard = False
    return changed


def sync_builder(builder):
    """Add new children, drop deleted/unparented ones, rebuild if needed."""
    vb = builder.volume_builder
    changed = adopt_duplicate(builder)
    # Remove layers whose object was deleted, or auto-added children that left.
    for i in range(len(vb.layers) - 1, -1, -1):
        layer = vb.layers[i]
        if layer.kind != "OBJECT":
            continue
        gone = layer.object is None
        left = layer.from_child and layer.object is not None and layer.object.parent != builder
        if gone or left:
            if left:
                restore_display(layer.object)
            vb.layers.remove(i)
            changed = True
    if vb.active_layer >= len(vb.layers):
        vb.active_layer = max(0, len(vb.layers) - 1)
    if vb.auto_children:
        listed = {layer.object for layer in vb.layers if layer.object is not None}
        for child in sorted(builder.children, key=lambda o: o.name):
            if child in listed:
                continue
            if child.type not in nodes.SOURCE_TYPES | {"EMPTY"}:
                continue
            add_object_layer(builder, child, from_child=True)
            changed = True
    sig = signature(builder)
    if changed or _signatures.get(builder.session_uid) != sig:
        nodes.rebuild(builder)
        _signatures[builder.session_uid] = sig
        return True
    return False


@persistent
def on_depsgraph_update(scene, depsgraph):
    global _busy
    if _busy:
        return
    # Only look when objects were added, removed or re-parented.
    relevant = False
    for upd in depsgraph.updates:
        idb = upd.id
        if isinstance(idb, (bpy.types.Object, bpy.types.Collection, bpy.types.Scene)):
            relevant = True
            break
    if not relevant:
        return
    _busy = True
    try:
        changed = False
        for b in builders(getattr(scene, "original", scene)):
            try:
                changed = sync_builder(b) or changed
            except Exception as ex:
                print(f"[Volume Builder] sync failed for {b.name}: {ex}")
        refresh_display(force=changed)
    finally:
        _busy = False


@persistent
def on_load(*_args):
    global _last_builder_count
    _last_builder_count = -1
    _signatures.clear()
    for b in builders():
        remember(b)


def register():
    if on_depsgraph_update not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(on_depsgraph_update)
    if on_load not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(on_load)


def unregister():
    for lst, fn in (
        (bpy.app.handlers.depsgraph_update_post, on_depsgraph_update),
        (bpy.app.handlers.load_post, on_load),
    ):
        if fn in lst:
            lst.remove(fn)
