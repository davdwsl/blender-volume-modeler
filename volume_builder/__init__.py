# SPDX-License-Identifier: GPL-3.0-or-later
"""Volume Modeler - SDF volume modeling with Geometry Nodes."""

from . import ops, props, sync, ui


def register():
    import bpy

    props.register()
    for c in ops.classes:
        bpy.utils.register_class(c)
    ui.register()
    sync.register()


def unregister():
    import bpy

    sync.unregister()
    ui.unregister()
    for c in reversed(ops.classes):
        bpy.utils.unregister_class(c)
    props.unregister()
