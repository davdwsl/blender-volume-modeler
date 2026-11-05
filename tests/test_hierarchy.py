# SPDX-License-Identifier: GPL-3.0-or-later
"""Children, folders, curves, nested builders and clean-up."""

import bpy
from conftest import add_cube, add_sphere, make_builder, parent_to, stats


def test_parenting_adds_a_layer(two_spheres):
    builder, _a, _b = two_spheres
    before = stats(builder).volume
    cube = add_cube((0, 0, 1.2), size=0.8)
    parent_to(cube, builder)
    assert any(layer.object == cube for layer in builder.volume_builder.layers)
    assert stats(builder).volume > before


def test_unparenting_removes_layer_and_restores_display(two_spheres):
    builder, _a, _b = two_spheres
    cube = add_cube((0, 0, 1.2), size=0.8)
    parent_to(cube, builder)
    world = cube.matrix_world.copy()
    cube.parent = None
    cube.matrix_world = world
    bpy.context.view_layer.update()
    assert not any(layer.object == cube for layer in builder.volume_builder.layers)
    assert cube.display_type == "TEXTURED" and not cube.hide_render


def test_deleted_input_is_pruned(two_spheres):
    builder, _a, b = two_spheres
    bpy.data.objects.remove(b)
    bpy.context.view_layer.update()
    assert len(builder.volume_builder.layers) == 1
    assert stats(builder).watertight


def test_empty_acts_as_folder(two_spheres):
    builder, _a, _b = two_spheres
    before = stats(builder).volume
    bpy.ops.object.empty_add(location=(0, 0, -1.5))
    folder = bpy.context.active_object
    for x in (0.5, -0.5):
        parent_to(add_cube((x, 0, -1.5), size=0.5), folder)
    parent_to(folder, builder)
    assert any(layer.object == folder for layer in builder.volume_builder.layers)
    with_folder = stats(builder).volume
    assert with_folder > before
    # A new object dropped into the folder is picked up too.
    parent_to(add_cube((0, 0, -2.5), size=0.5), folder)
    assert stats(builder).volume > with_folder


def test_curve_becomes_tube(two_spheres):
    builder, _a, _b = two_spheres
    before = stats(builder).volume
    bpy.ops.curve.primitive_bezier_circle_add(radius=1.0, location=(0, 0, 2.5))
    curve = bpy.context.active_object
    parent_to(curve, builder)
    layer = next(layer for layer in builder.volume_builder.layers if layer.object == curve)
    layer.point_radius = 0.15
    after = stats(builder)
    assert after.watertight
    assert after.volume > before + 0.1


def test_empty_mesh_input_does_not_break_result(two_spheres):
    builder, _a, _b = two_spheres
    before = stats(builder).volume
    empty_obj = bpy.data.objects.new("Empty Mesh", bpy.data.meshes.new("Empty Mesh"))
    bpy.context.collection.objects.link(empty_obj)
    parent_to(empty_obj, builder)
    for mode in ("UNION", "SUBTRACT", "INTERSECT"):
        next(layer for layer in builder.volume_builder.layers if layer.object == empty_obj).mode = mode
        result = stats(builder).volume
        if mode == "INTERSECT":
            assert result < 1e-6  # intersecting with nothing leaves nothing
        else:
            assert abs(result - before) < 1e-3


def test_nested_builder(two_spheres):
    builder, _a, _b = two_spheres
    inner = make_builder(add_sphere("Inner", (3, 0, 0), radius=0.4))
    parent_to(inner, builder)
    assert any(layer.object == inner for layer in builder.volume_builder.layers)
    assert stats(builder).x_max > 3


def _duplicate(objects, active):
    for obj in bpy.context.scene.objects:
        obj.select_set(obj in objects)
    bpy.context.view_layer.objects.active = active
    bpy.ops.object.duplicate()
    bpy.context.view_layer.update()
    return bpy.context.active_object


def test_duplicating_builder_alone_copies_its_inputs(two_spheres):
    builder, a, b = two_spheres
    copy = _duplicate([builder], builder)
    layers = copy.volume_builder.layers
    assert len(layers) == 2
    assert all(layer.object.parent == copy for layer in layers)
    assert {layer.object for layer in layers}.isdisjoint({a, b})
    # Independent: editing the copy doesn't touch the original.
    original = stats(builder).volume
    layers[1].mode = "SUBTRACT"
    assert abs(stats(builder).volume - original) < 1e-6
    assert stats(copy).volume < original / 2
    # And moving the copy moves its result.
    copy.location.x += 10
    bpy.context.view_layer.update()
    assert copy.volume_builder.node_group != builder.volume_builder.node_group


def test_duplicating_builder_with_inputs(two_spheres):
    builder, a, b = two_spheres
    copy = _duplicate([builder, a, b], builder)
    assert [layer.object.parent for layer in copy.volume_builder.layers] == [copy, copy]
    assert [layer.object for layer in builder.volume_builder.layers] == [a, b]


def test_duplicating_builder_with_folder(two_spheres):
    builder, _a, _b = two_spheres
    bpy.ops.object.empty_add(location=(0, 0, -1.5))
    folder = bpy.context.active_object
    parent_to(add_cube((0, 0, -1.5), size=0.5), folder)
    parent_to(folder, builder)
    expected = stats(builder).volume
    copy = _duplicate([builder], builder)
    copied_folder = next(layer.object for layer in copy.volume_builder.layers if layer.object.type == "EMPTY")
    assert copied_folder is not folder and len(copied_folder.children) == 1
    assert abs(stats(copy).volume - expected) < 1e-3


def test_folder_contents_get_input_display(two_spheres):
    builder, _a, _b = two_spheres
    bpy.ops.object.empty_add(location=(0, 0, -1.5))
    folder = bpy.context.active_object
    inner = add_cube((0, 0, -1.5), size=0.5)
    parent_to(inner, folder)
    parent_to(folder, builder)
    assert inner.display_type == "WIRE" and inner.hide_render
    # Leaving the folder restores it.
    world = inner.matrix_world.copy()
    inner.parent = None
    inner.matrix_world = world
    bpy.context.view_layer.update()
    assert inner.display_type == "TEXTURED" and not inner.hide_render


def test_deleting_builder_restores_inputs(two_spheres):
    builder, a, _b = two_spheres
    bpy.data.objects.remove(builder)
    bpy.context.view_layer.update()
    assert a.display_type == "TEXTURED" and not a.hide_render


def test_curve_tube_is_smooth_and_follows_radius(scene):
    bpy.ops.curve.primitive_bezier_curve_add(location=(0, 0, 0))
    curve = bpy.context.active_object
    builder = make_builder(curve)
    layer = builder.volume_builder.layers[0]
    layer.point_radius = 0.1
    thin = stats(builder)
    layer.point_radius = 0.2
    thick = stats(builder)
    assert thin.watertight and thick.watertight
    # Volume of a tube grows with the radius squared (caps aside).
    assert 3.0 < thick.volume / thin.volume < 4.6
