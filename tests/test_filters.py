# SPDX-License-Identifier: GPL-3.0-or-later
"""Filter layers."""

import bpy
import pytest
from conftest import stats

FILTERS = ["GAUSSIAN", "MEAN", "MEDIAN", "LAPLACIAN", "CURVATURE", "FILLET", "OFFSET", "CLOSE", "OPEN"]


@pytest.mark.parametrize("filter_type", FILTERS)
def test_filter_keeps_mesh_watertight(two_spheres, filter_type):
    builder, _a, _b = two_spheres
    builder.volume_builder.active_layer = len(builder.volume_builder.layers) - 1
    bpy.ops.volume_builder.add_filter(filter_type=filter_type)
    assert builder.volume_builder.layers[-1].kind == "FILTER"
    assert stats(builder).watertight


def test_dilate_grows_erode_shrinks(two_spheres):
    builder, _a, _b = two_spheres
    base = stats(builder).volume
    bpy.ops.volume_builder.add_filter(filter_type="OFFSET")
    layer = builder.volume_builder.layers[-1]
    layer.distance = 0.1
    assert stats(builder).volume > base
    layer.distance = -0.1
    assert stats(builder).volume < base


def test_disabled_filter_is_ignored(two_spheres):
    builder, _a, _b = two_spheres
    base = stats(builder).volume
    bpy.ops.volume_builder.add_filter(filter_type="OFFSET")
    builder.volume_builder.layers[-1].distance = 0.2
    builder.volume_builder.layers[-1].enabled = False
    assert abs(stats(builder).volume - base) < 1e-6
