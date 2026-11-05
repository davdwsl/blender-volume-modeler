# SPDX-License-Identifier: GPL-3.0-or-later
"""Convert to Mesh and saving/loading files."""

import os

import bpy
from conftest import stats


def test_convert_to_mesh(two_spheres):
    builder, _a, _b = two_spheres
    bpy.context.view_layer.objects.active = builder
    bpy.ops.volume_builder.convert()
    mesh_obj = bpy.context.active_object
    assert mesh_obj is not builder
    assert mesh_obj.type == "MESH" and not mesh_obj.modifiers
    assert len(mesh_obj.data.vertices) > 0
    assert builder.hide_get()


def test_survives_save_and_reload(two_spheres, tmp_path):
    builder, _a, _b = two_spheres
    builder.volume_builder.layers[1].radius = 0.2
    expected = stats(builder).volume
    path = os.fspath(tmp_path / "builder.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.open_mainfile(filepath=path)
    reloaded = bpy.data.objects["Volume Builder"]
    assert abs(stats(reloaded).volume - expected) < 1e-4
