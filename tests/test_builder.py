# SPDX-License-Identifier: GPL-3.0-or-later
"""Creating builders, booleans and smooth blends."""

import pytest
from conftest import stats


def test_add_from_selection(two_spheres):
    builder, a, b = two_spheres
    vb = builder.volume_builder
    assert vb.is_builder
    assert [layer.object for layer in vb.layers] == [a, b]
    # Inputs become children, keep their place, and are shown as wireframe.
    assert a.parent == builder and b.parent == builder
    assert abs(a.matrix_world.translation.x + 0.6) < 1e-5
    assert a.display_type == "WIRE" and a.hide_render


def test_union_is_watertight(two_spheres):
    builder, _a, _b = two_spheres
    s = stats(builder)
    assert s.watertight
    assert (s.x_min, s.x_max) == (-1.6, 1.6)


def test_subtract_and_intersect(two_spheres):
    builder, _a, _b = two_spheres
    union = stats(builder).volume
    layer = builder.volume_builder.layers[1]

    layer.mode = "SUBTRACT"
    sub = stats(builder)
    assert sub.watertight
    assert sub.volume < union / 2
    assert sub.x_max < 0  # the right half is cut away

    layer.mode = "INTERSECT"
    inter = stats(builder)
    assert inter.volume < sub.volume
    assert (inter.x_min, inter.x_max) == (-0.4, 0.4)


@pytest.mark.parametrize("mode", ["UNION", "SUBTRACT", "INTERSECT"])
def test_smooth_radius_changes_shape(two_spheres, mode):
    builder, _a, _b = two_spheres
    layer = builder.volume_builder.layers[1]
    layer.mode = mode
    hard = stats(builder)
    layer.radius = 0.25
    smooth = stats(builder)
    assert smooth.watertight
    if mode == "UNION":
        assert smooth.volume > hard.volume  # the blend fills the crease
    else:
        assert 0.7 * hard.volume < smooth.volume < hard.volume  # edges get rounded off


def test_layer_order_matters(two_spheres, scene):
    from conftest import add_cube, parent_to

    builder, _a, b = two_spheres
    vb = builder.volume_builder
    parent_to(add_cube((0, 0, 1.2), size=0.8), builder)
    vb.layers[1].mode = "SUBTRACT"
    vb.active_layer = 1
    import bpy

    before = stats(builder).volume
    bpy.ops.volume_builder.move_layer(direction="UP")
    after = stats(builder).volume
    assert vb.layers[2].object == b
    assert abs(before - after) > 1e-3


def test_voxel_size_and_adaptivity(two_spheres):
    builder, _a, _b = two_spheres
    vb = builder.volume_builder
    vb.voxel_size = 0.1
    coarse = stats(builder).verts
    vb.voxel_size = 0.03
    fine = stats(builder).verts
    assert fine > coarse
    vb.adaptivity = 0.8
    assert stats(builder).verts < fine


def test_builder_material_is_applied(two_spheres):
    import bpy

    builder, _a, _b = two_spheres
    mat = bpy.data.materials.new("Clay")
    builder.data.materials.append(mat)
    bpy.context.view_layer.update()
    evaluated = builder.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    try:
        used = {mesh.materials[p.material_index].original for p in mesh.polygons}
        assert used == {mat}
    finally:
        evaluated.to_mesh_clear()
