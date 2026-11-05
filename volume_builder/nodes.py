# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate the Geometry Nodes tree behind a Volume Builder.

The layer list is turned into a chain of SDF grid operations (Blender 5.0
grid nodes, OpenVDB under the hood):

    object layers -> Mesh/Points to SDF Grid
    combine       -> SDF Grid Boolean (hard) or a smooth min/max blend
    filter layers -> SDF Mean / Median / Laplacian / Curvature / Offset / Fillet
    mesher        -> Grid to Mesh (+ shade smooth)

The tree is regenerated whenever the layer list changes; it only takes a few
milliseconds. Object transforms are live (Object Info in Relative space).
"""

import math

import bpy

TREE_PREFIX = "Volume Builder"

# Object types that can feed a builder (empties act as folders).
SOURCE_TYPES = frozenset({"MESH", "CURVE", "CURVES", "FONT", "SURFACE", "META", "POINTCLOUD"})


def _empty_tree(name):
    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    return ng


def ensure_tree(builder_obj):
    vb = builder_obj.volume_builder
    ng = vb.node_group
    if ng is None or ng.users > 2:  # don't edit a tree another builder still uses
        ng = _empty_tree(f"{TREE_PREFIX} · {builder_obj.name}")
        vb.node_group = ng
    mod = builder_obj.modifiers.get(TREE_PREFIX)
    if mod is None or mod.type != "NODES":
        mod = builder_obj.modifiers.new(TREE_PREFIX, "NODES")
    if mod.node_group != ng:
        mod.node_group = ng
    return ng, mod


class _Builder:
    """Small helper that lays nodes out in columns while wiring them."""

    def __init__(self, ng, voxel, band):
        self.ng = ng
        self.n = ng.nodes
        self.l = ng.links
        self.voxel = voxel
        self.band = band
        self.col = 0
        self.row = 0

    def node(self, kind, x=None, y=None, label=None, **props):
        node = self.n.new(kind)
        for k, v in props.items():
            setattr(node, k, v)
        node.location = (x if x is not None else self.col * 260, y if y is not None else -self.row * 220)
        if label:
            node.label = label
        return node

    def link(self, out, inp):
        self.l.new(out, inp)

    # -- sources -----------------------------------------------------------------
    def mesh_grid(self, geo, x, y):
        m = self.node("GeometryNodeMeshToSDFGrid", x, y)
        self.link(geo, m.inputs["Mesh"])
        m.inputs["Voxel Size"].default_value = self.voxel
        m.inputs["Band Width"].default_value = self.band
        return m.outputs[0]

    def points_grid(self, geo, radius, x, y):
        p = self.node("GeometryNodePointsToSDFGrid", x, y)
        self.link(geo, p.inputs["Points"])
        p.inputs["Radius"].default_value = radius
        p.inputs["Voxel Size"].default_value = self.voxel
        return p.outputs[0]

    def has_elements(self, geo, component, count_name, x, y):
        """Bool socket: does *geo* contain any mesh faces / points?"""
        ds = self.node("GeometryNodeAttributeDomainSize", x, y, component=component)
        self.link(geo, ds.inputs[0])
        cmp = self.node("FunctionNodeCompare", x + 160, y, data_type="INT", operation="GREATER_THAN")
        self.link(ds.outputs[count_name], cmp.inputs["A"])
        cmp.inputs["B"].default_value = 0
        return cmp.outputs[0]

    def switch(self, cond, if_false, if_true, x, y):
        """Pick one of two grids. Empty grids break SDF booleans, so we route around them."""
        sw = self.node("GeometryNodeSwitch", x, y, input_type="FLOAT")
        self.link(cond, sw.inputs["Switch"])
        self.link(if_false, sw.inputs["False"])
        self.link(if_true, sw.inputs["True"])
        return sw.outputs[0]

    def bool_op(self, a, b, op, x, y):
        n = self.node("FunctionNodeBooleanMath", x, y, operation=op)
        self.link(a, n.inputs[0])
        self.link(b, n.inputs[1])
        return n.outputs[0]

    def object_grid(self, obj, layer, x, y):
        """(grid socket, has-geometry bool socket) for one input object."""
        info = self.node("GeometryNodeObjectInfo", x, y, label=obj.name, transform_space="RELATIVE")
        info.inputs["Object"].default_value = obj
        realize = self.node("GeometryNodeRealizeInstances", x + 180, y)
        self.link(info.outputs["Geometry"], realize.inputs["Geometry"])
        geo = realize.outputs[0]
        if obj.type == "MESH" or obj.volume_builder.is_builder:
            ok = self.has_elements(geo, "MESH", "Face Count", x + 360, y - 140)
            return self.mesh_grid(geo, x + 360, y), ok
        if obj.type == "POINTCLOUD":
            ok = self.has_elements(geo, "POINTCLOUD", "Point Count", x + 360, y - 140)
            return self.points_grid(geo, layer.point_radius, x + 360, y), ok
        # Curves, text, surfaces, metaballs: use whatever components exist.
        # Curves become closed tubes (exact and smooth via Mesh to SDF Grid);
        # the curve's own point radius tapers the tube.
        sep = self.node("GeometryNodeSeparateComponents", x + 360, y)
        self.link(geo, sep.inputs[0])
        r = max(layer.point_radius, 1e-4)
        segments = int(min(max(math.ceil(1.5 * math.pi * math.sqrt(2.0 * r / self.voxel)), 12), 64))
        profile = self.node("GeometryNodeCurvePrimitiveCircle", x + 360, y - 300)
        profile.inputs["Resolution"].default_value = segments
        profile.inputs["Radius"].default_value = r
        tube = self.node("GeometryNodeCurveToMesh", x + 540, y - 160)
        self.link(sep.outputs["Curve"], tube.inputs["Curve"])
        self.link(profile.outputs["Curve"], tube.inputs["Profile Curve"])
        tube.inputs["Fill Caps"].default_value = True
        meshes = self.node("GeometryNodeJoinGeometry", x + 720, y)
        self.link(sep.outputs["Mesh"], meshes.inputs[0])
        self.link(tube.outputs["Mesh"], meshes.inputs[0])
        mesh_geo = meshes.outputs[0]
        mesh_g = self.mesh_grid(mesh_geo, x + 900, y)
        mesh_ok = self.has_elements(mesh_geo, "MESH", "Face Count", x + 900, y + 140)
        pts = sep.outputs["Point Cloud"]
        pts_g = self.points_grid(pts, r, x + 900, y - 160)
        pts_ok = self.has_elements(pts, "POINTCLOUD", "Point Count", x + 900, y - 300)
        both = self.boolean(mesh_g, pts_g, "UNION", x + 1080, y)
        only_one = self.switch(mesh_ok, pts_g, mesh_g, x + 1080, y - 160)
        grid = self.switch(self.bool_op(mesh_ok, pts_ok, "AND", x + 1080, y - 300), only_one, both, x + 1260, y)
        return grid, self.bool_op(mesh_ok, pts_ok, "OR", x + 1260, y - 160)

    def combine(self, acc, acc_ok, g, g_ok, mode, radius, x, y):
        """Combine with guards: empty inputs are skipped instead of breaking the result."""
        if radius > 0:
            res = self.smooth_boolean(acc, g, mode, radius, x, y)
        else:
            res = self.boolean(acc, g, mode, x, y)
        # acc empty: a union starts from g, subtract/intersect stay empty.
        start = g if mode == "UNION" else acc
        res = self.switch(acc_ok, start, res, x + 700, y + 80)
        # g empty: union/subtract leave acc as it is, intersecting with nothing leaves nothing.
        skip = g if mode == "INTERSECT" else acc
        res = self.switch(g_ok, skip, res, x + 880, y + 80)
        if mode == "UNION":
            ok = self.bool_op(acc_ok, g_ok, "OR", x + 880, y - 80)
        elif mode == "INTERSECT":
            ok = self.bool_op(acc_ok, g_ok, "AND", x + 880, y - 80)
        else:
            ok = acc_ok
        return res, ok

    # -- combining -----------------------------------------------------------------
    def boolean(self, a, b, mode, x, y):
        op = {"UNION": "UNION", "SUBTRACT": "DIFFERENCE", "INTERSECT": "INTERSECT"}[mode]
        node = self.node("GeometryNodeSDFGridBoolean", x, y, operation=op)
        if op == "DIFFERENCE":
            self.link(a, node.inputs[0])
            self.link(b, node.inputs[1])
        else:
            # Union / intersect only read the multi-input socket.
            self.link(a, node.inputs[1])
            self.link(b, node.inputs[1])
        return node.outputs[0]

    def smooth_boolean(self, a, b, mode, radius, x, y):
        """Smooth union / subtract / intersect with a blend radius.

        Evaluates smooth-min/max of both distance fields on the voxels of the
        hard result, then merges with a slightly eroded hard result so the
        (inactive) interior stays solid.
        """
        k = 2.0 * radius
        hard = self.boolean(a, b, mode, x, y + 200)
        f2g = self.node("GeometryNodeFieldToGrid", x + 200, y, label="Smooth Blend")
        f2g.grid_items.new("FLOAT", "SDF")
        self.link(hard, f2g.inputs["Topology"])
        pos = self.node("GeometryNodeInputPosition", x - 200, y - 120)
        sa = self.node("GeometryNodeSampleGrid", x, y - 60)
        self.link(a, sa.inputs["Grid"])
        self.link(pos.outputs[0], sa.inputs["Position"])
        sb = self.node("GeometryNodeSampleGrid", x, y - 220)
        self.link(b, sb.inputs["Grid"])
        self.link(pos.outputs[0], sb.inputs["Position"])
        b_val = sb.outputs[0]
        if mode == "SUBTRACT":
            neg = self.node("ShaderNodeMath", x + 100, y - 220, operation="MULTIPLY")
            self.link(b_val, neg.inputs[0])
            neg.inputs[1].default_value = -1.0
            b_val = neg.outputs[0]
        blend = self.node(
            "ShaderNodeMath", x + 200, y - 140, operation="SMOOTH_MIN" if mode == "UNION" else "SMOOTH_MAX"
        )
        self.link(sa.outputs[0], blend.inputs[0])
        self.link(b_val, blend.inputs[1])
        blend.inputs[2].default_value = k
        self.link(blend.outputs[0], f2g.inputs["SDF"])
        bg = self.node("GeometryNodeSetGridBackground", x + 400, y)
        self.link(f2g.outputs["SDF"], bg.inputs["Grid"])
        bg.inputs["Background"].default_value = self.band * self.voxel
        erode = self.node("GeometryNodeSDFGridOffset", x + 400, y + 200)
        self.link(hard, erode.inputs["Grid"])
        erode.inputs["Distance"].default_value = -(k / 6.0 + 2.0 * self.voxel)
        return self.boolean(bg.outputs[0], erode.outputs[0], "UNION", x + 600, y)

    # -- filters -------------------------------------------------------------------
    def filter(self, grid, layer, x, y):
        f = layer.filter_type
        it = max(1, layer.iterations)
        if f == "GAUSSIAN":
            # A box filter applied a few times converges to a Gaussian.
            node = self.node("GeometryNodeSDFGridMean", x, y, label="Gaussian")
            node.inputs["Width"].default_value = max(1, layer.width)
            node.inputs["Iterations"].default_value = it * 3
        elif f == "MEAN":
            node = self.node("GeometryNodeSDFGridMean", x, y)
            node.inputs["Width"].default_value = max(1, layer.width)
            node.inputs["Iterations"].default_value = it
        elif f == "MEDIAN":
            node = self.node("GeometryNodeSDFGridMedian", x, y)
            node.inputs["Width"].default_value = max(1, layer.width)
            node.inputs["Iterations"].default_value = it
        elif f == "LAPLACIAN":
            node = self.node("GeometryNodeSDFGridLaplacian", x, y)
            node.inputs["Iterations"].default_value = it
        elif f == "CURVATURE":
            node = self.node("GeometryNodeSDFGridMeanCurvature", x, y)
            node.inputs["Iterations"].default_value = it
        elif f == "FILLET":
            node = self.node("GeometryNodeSDFGridFillet", x, y)
            node.inputs["Iterations"].default_value = it
        elif f == "OFFSET":
            node = self.node("GeometryNodeSDFGridOffset", x, y, label="Dilate / Erode")
            node.inputs["Distance"].default_value = layer.distance
        elif f in {"CLOSE", "OPEN"}:
            d = abs(layer.distance) or self.voxel * 2
            first = d if f == "CLOSE" else -d
            a = self.node("GeometryNodeSDFGridOffset", x, y, label="Close" if f == "CLOSE" else "Open")
            a.inputs["Distance"].default_value = first
            self.link(grid, a.inputs["Grid"])
            node = self.node("GeometryNodeSDFGridOffset", x + 180, y)
            node.inputs["Distance"].default_value = -first
            self.link(a.outputs[0], node.inputs["Grid"])
            return node.outputs[0]
        else:
            return grid
        self.link(grid, node.inputs["Grid"])
        return node.outputs[0]


def layer_objects(layer, builder_obj, seen=None):
    """Objects a layer stands for. Empties with children act as folders."""
    obj = layer.object
    if obj is None or obj == builder_obj:
        return []
    if obj.type == "EMPTY":
        out = []
        seen = seen or set()
        for child in sorted(obj.children, key=lambda o: o.name):
            if child.name in seen or child == builder_obj:
                continue
            seen.add(child.name)
            if child.type == "EMPTY":
                fake = type("L", (), {"object": child, "point_radius": layer.point_radius})
                out.extend(layer_objects(fake, builder_obj, seen))
            elif child.type in SOURCE_TYPES:
                out.append(child)
        return out
    if obj.type in SOURCE_TYPES:
        return [obj]
    return []


def band_width(vb):
    """Narrow band (in voxels) wide enough for blends, offsets and filters."""
    reach = 0.0
    filt = 0
    for layer in vb.layers:
        if not layer.enabled:
            continue
        if layer.kind == "OBJECT" and layer.radius > 0:
            k = 2.0 * layer.radius
            reach = max(reach, k + k / 6.0 + 2 * vb.voxel_size)
        elif layer.kind == "FILTER":
            if layer.filter_type in {"OFFSET", "CLOSE", "OPEN"}:
                reach = max(reach, abs(layer.distance) + vb.voxel_size)
            elif layer.filter_type in {"GAUSSIAN", "MEAN", "MEDIAN"}:
                filt = max(filt, layer.width)
    bw = 3 + int(math.ceil(reach / max(vb.voxel_size, 1e-6))) + filt
    return int(min(max(bw, 3), 64))


def rebuild(builder_obj):
    """(Re)generate the node tree for a builder object."""
    vb = builder_obj.volume_builder
    ng, _mod = ensure_tree(builder_obj)
    ng.nodes.clear()
    b = _Builder(ng, max(vb.voxel_size, 1e-4), band_width(vb))
    out = b.node("NodeGroupOutput", 0, 0)

    acc = None
    acc_ok = None
    x = 0
    y = 0
    for li, layer in enumerate(vb.layers):
        if not layer.enabled:
            continue
        y = -li * 420
        if layer.kind == "FILTER":
            if acc is not None:
                acc = b.filter(acc, layer, x, 0)
                x += 260
            continue
        objs = layer_objects(layer, builder_obj)
        if not objs:
            continue
        grid = grid_ok = None
        for oi, obj in enumerate(objs):
            g, g_ok = b.object_grid(obj, layer, -2400, y - oi * 300)
            if grid is None:
                grid, grid_ok = g, g_ok
            else:
                grid, grid_ok = b.combine(grid, grid_ok, g, g_ok, "UNION", 0.0, -800, y - oi * 300)
        if acc is None:
            # The first object is the base, whatever its mode.
            acc, acc_ok = grid, grid_ok
            continue
        acc, acc_ok = b.combine(acc, acc_ok, grid, grid_ok, layer.mode, layer.radius, x, y)
        x += 1100 if layer.radius > 0 else 1000

    if acc is None:
        out.location = (x + 400, 0)
        return ng
    mesher = b.node("GeometryNodeGridToMesh", x + 200, 0, label="Volume Mesher")
    b.link(acc, mesher.inputs["Grid"])
    mesher.inputs["Threshold"].default_value = vb.threshold
    mesher.inputs["Adaptivity"].default_value = vb.adaptivity
    geo = mesher.outputs[0]
    if vb.shade_smooth:
        sm = b.node("GeometryNodeSetShadeSmooth", x + 400, 0)
        b.link(geo, sm.inputs[0])
        sm.inputs["Shade Smooth"].default_value = True
        geo = sm.outputs[0]
    mat = builder_obj.active_material
    if mat is not None:
        # Generated meshes don't pick up the object's material slots by themselves.
        sm = b.node("GeometryNodeSetMaterial", x + 600, 0)
        b.link(geo, sm.inputs["Geometry"])
        sm.inputs["Material"].default_value = mat
        geo = sm.outputs[0]
    out.location = (x + 850, 0)
    b.link(geo, out.inputs[0])
    return ng
