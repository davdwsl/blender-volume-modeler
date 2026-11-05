# SPDX-License-Identifier: GPL-3.0-or-later
"""Test setup.

The tests run headless with Blender's Python module (``pip install "bpy==5.0.*"``,
Python 3.11). The add-on is imported straight from the repository and registered
once per test session; every test gets an empty factory scene.
"""

import os
import sys
from dataclasses import dataclass

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bpy  # noqa: E402  (must come before bmesh)
import bmesh  # noqa: E402

import volume_builder  # noqa: E402
from volume_builder import ops  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def addon():
    volume_builder.register()
    yield volume_builder
    volume_builder.unregister()


@pytest.fixture()
def scene():
    """A fresh, empty scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


@dataclass
class MeshStats:
    verts: int
    volume: float
    non_manifold_edges: int
    x_min: float
    x_max: float

    @property
    def watertight(self):
        return self.verts > 0 and self.non_manifold_edges == 0


def stats(obj) -> MeshStats:
    """Evaluate *obj* and measure the resulting mesh."""
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    xs = [v.co.x for v in mesh.vertices] or [0.0]
    result = MeshStats(
        verts=len(mesh.vertices),
        volume=bm.calc_volume(),
        non_manifold_edges=sum(1 for e in bm.edges if not e.is_manifold),
        x_min=round(min(xs), 2),
        x_max=round(max(xs), 2),
    )
    bm.free()
    evaluated.to_mesh_clear()
    return result


def add_sphere(name, location, radius=1.0):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=location, segments=48, ring_count=24)
    obj = bpy.context.active_object
    obj.name = name
    return obj


def add_cube(location, size=1.0):
    bpy.ops.mesh.primitive_cube_add(size=size, location=location)
    return bpy.context.active_object


def parent_to(child, parent):
    """Parent like the user would (keep transform) and let the add-on react."""
    ops._parent_keep_transform(child, parent)
    bpy.context.view_layer.update()


def make_builder(*inputs):
    """Select *inputs* and run Add > Volume Builder. Returns the builder object."""
    for obj in bpy.context.scene.objects:
        obj.select_set(obj in inputs)
    bpy.ops.volume_builder.add()
    return bpy.context.active_object


@pytest.fixture()
def two_spheres(scene):
    """Builder with two overlapping unit spheres at x = -0.6 and x = 0.6."""
    a = add_sphere("A", (-0.6, 0, 0))
    b = add_sphere("B", (0.6, 0, 0))
    builder = make_builder(a, b)
    return builder, a, b
