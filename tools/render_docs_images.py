# SPDX-License-Identifier: GPL-3.0-or-later
"""Render the images used in the README and docs.

Run with Blender's Python module (Python 3.11):

    pip install "bpy==5.0.*" pillow
    python tools/render_docs_images.py docs/images            # everything
    python tools/render_docs_images.py docs/images booleans   # one image

Every scene is built from scratch with the add-on's own operators, so the
images always show what the current code actually produces.
"""

import math
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bpy  # noqa: E402

import volume_builder  # noqa: E402
from volume_builder import ops  # noqa: E402

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # pragma: no cover
    sys.exit("Pillow is needed to put the panels together: pip install pillow")

# Look ---------------------------------------------------------------------------
BACKGROUND = (0.16, 0.165, 0.18)
CLAY = (0.9, 0.3, 0.09, 1.0)
CUTTER = (0.25, 0.55, 0.95, 1.0)
SAMPLES = int(os.environ.get("VB_SAMPLES", "48"))
PANEL = (480, 360)
LABEL_COLOR = (34, 34, 38)
FONT_PATHS = (
    "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf",
    "/System/Library/Fonts/SFNS.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
)


def font(size):
    for path in FONT_PATHS:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


# Scene helpers --------------------------------------------------------------------
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = SAMPLES
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = True
    scene.render.resolution_x, scene.render.resolution_y = PANEL
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    world = bpy.data.worlds.new("Studio")
    world.color = BACKGROUND
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (*BACKGROUND, 1.0)
    bg.inputs["Strength"].default_value = 0.55
    scene.world = world
    # Soft key light + rim light.
    for name, energy, rot, size in (
        ("Key", 4.5, (48, 0, 30), 6.0),
        ("Rim", 2.5, (65, 0, 205), 3.0),
    ):
        light = bpy.data.objects.new(name, bpy.data.lights.new(name, "SUN"))
        light.data.energy = energy
        light.data.angle = math.radians(size)
        light.rotation_euler = tuple(math.radians(a) for a in rot)
        scene.collection.objects.link(light)
    # Floor that blends into the background (shadow only feel).
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, -1.25))
    floor = bpy.context.active_object
    floor.name = "Floor"
    floor.data.materials.append(material("Floor", (*BACKGROUND, 1.0), roughness=1.0))
    return scene


def material(name, color, roughness=0.42):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = roughness
    mat.diffuse_color = color
    return mat


def camera(location, target=(0, 0, 0), lens=50):
    scene = bpy.context.scene
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    cam.data.lens = lens
    scene.collection.objects.link(cam)
    cam.location = location
    direction = (
        target[0] - location[0],
        target[1] - location[1],
        target[2] - location[2],
    )
    from mathutils import Vector

    cam.rotation_euler = Vector(direction).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    return cam


def sphere(location, radius=1.0, name="Sphere"):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=location, segments=64, ring_count=32)
    obj = bpy.context.active_object
    obj.name = name
    return obj


def cube(location, size=1.0, name="Cube", rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=size, location=location, rotation=rotation)
    obj = bpy.context.active_object
    obj.name = name
    return obj


def cylinder(location, radius=0.5, depth=2.0, rotation=(0, 0, 0), name="Cylinder"):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, vertices=64, location=location, rotation=rotation)
    obj = bpy.context.active_object
    obj.name = name
    return obj


def builder(*inputs, voxel=0.025):
    for obj in bpy.context.scene.objects:
        obj.select_set(obj in inputs)
    bpy.ops.volume_builder.add()
    b = bpy.context.active_object
    b.volume_builder.voxel_size = voxel
    b.data.materials.append(material("Clay", CLAY))
    return b


def layer_of(b, obj):
    return next(layer for layer in b.volume_builder.layers if layer.object == obj)


def add_filter(b, filter_type, **settings):
    bpy.context.view_layer.objects.active = b
    bpy.ops.volume_builder.add_filter(filter_type=filter_type)
    layer = b.volume_builder.layers[-1]
    for key, value in settings.items():
        setattr(layer, key, value)
    return layer


def render(path, size=PANEL):
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = path
    bpy.context.view_layer.update()
    bpy.ops.render.render(write_still=True)
    return path


# Compositing ------------------------------------------------------------------------
def grid(paths_and_labels, out, columns, title=None):
    tiles = [(Image.open(p).convert("RGB"), label) for p, label in paths_and_labels]
    w, h = tiles[0][0].size
    rows = math.ceil(len(tiles) / columns)
    gap = 6
    title_h = 0
    sheet = Image.new("RGB", (columns * w + (columns - 1) * gap, rows * h + (rows - 1) * gap + title_h), (24, 24, 27))
    draw = ImageDraw.Draw(sheet)
    f = font(22)
    for i, (img, label) in enumerate(tiles):
        x = (i % columns) * (w + gap)
        y = title_h + (i // columns) * (h + gap)
        sheet.paste(img, (x, y))
        if label:
            tw = draw.textlength(label, font=f)
            pad = 10
            box = (x + 14, y + h - 46, x + 14 + tw + 2 * pad, y + h - 14)
            draw.rounded_rectangle(box, radius=8, fill=(245, 245, 247))
            draw.text((box[0] + pad, box[1] + 4), label, fill=LABEL_COLOR, font=f)
    sheet.save(out, optimize=True)
    print("wrote", out)


# Scenes ------------------------------------------------------------------------------
def scene_booleans(out, tmp):
    panels = []
    for label, mode, radius in (
        ("Union", "UNION", 0.0),
        ("Subtract", "SUBTRACT", 0.0),
        ("Intersect", "INTERSECT", 0.0),
        ("Smooth Union", "UNION", 0.4),
        ("Smooth Subtract", "SUBTRACT", 0.2),
        ("Smooth Intersect", "INTERSECT", 0.2),
    ):
        reset()
        base = sphere((-0.3, 0.15, 0), 1.0, "Sphere")
        box = cube((0.45, -0.35, 0.15), 1.3, "Cube", rotation=(0, 0, math.radians(20)))
        b = builder(base, box)
        layer = layer_of(b, box)
        layer.mode = mode
        layer.radius = radius
        camera((2.4, -5.6, 3.1), target=(0.05, -0.1, 0.05), lens=50)
        panels.append((render(os.path.join(tmp, f"bool_{label}.png")), label))
    grid(panels, out, columns=3)


def scene_radius(out, tmp):
    panels = []
    for radius in (0.0, 0.1, 0.25, 0.5):
        reset()
        a = sphere((-0.75, 0, 0), 0.85, "A")
        c = sphere((0.75, 0, 0), 0.85, "B")
        b = builder(a, c)
        layer_of(b, c).radius = radius
        camera((0, -5.6, 3.0), target=(0, 0, -0.15), lens=50)
        panels.append((render(os.path.join(tmp, f"radius_{radius}.png")), f"Smooth Radius {radius:g} m"))
    grid(panels, out, columns=4)


def scene_filters(out, tmp):
    panels = []
    variants = (
        ("No filter", None, {}),
        ("Smooth (Gaussian)", "GAUSSIAN", {"width": 2, "iterations": 2}),
        ("Dilate", "OFFSET", {"distance": 0.12}),
        ("Erode", "OFFSET", {"distance": -0.1}),
        ("Close", "CLOSE", {"distance": 0.15}),
        ("Open", "OPEN", {"distance": 0.15}),
    )
    for label, filter_type, settings in variants:
        reset()
        box = cube((0, 0, 0), 1.6, "Cube", rotation=(0, 0, math.radians(30)))
        bar = cylinder((0, 0, 0.9), 0.35, 2.4, rotation=(math.radians(90), 0, math.radians(30)), name="Bar")
        b = builder(box, bar)
        notch = cube((0.0, 0.0, 0.85), 0.5, "Notch", rotation=(0, 0, math.radians(30)))
        ops._parent_keep_transform(notch, b)
        bpy.context.view_layer.update()
        layer_of(b, notch).mode = "SUBTRACT"
        if filter_type:
            add_filter(b, filter_type, **settings)
        camera((3.6, -5.2, 3.4), target=(0, 0, 0.2), lens=50)
        panels.append((render(os.path.join(tmp, f"filter_{label}.png")), label))
    grid(panels, out, columns=3)


def scene_inputs(out, tmp):
    panels = []
    # Curve as a tube.
    reset()
    blob = sphere((0, 0, 0), 0.75, "Blob")
    b = builder(blob)
    bpy.ops.curve.primitive_bezier_circle_add(radius=1.25, location=(0, 0, 0))
    ring = bpy.context.active_object
    ring.rotation_euler = (math.radians(60), 0, math.radians(20))
    ops._parent_keep_transform(ring, b)
    bpy.context.view_layer.update()
    layer = layer_of(b, ring)
    layer.point_radius = 0.16
    layer.radius = 0.2
    camera((3.0, -4.8, 3.0), target=(0, 0, -0.1), lens=50)
    panels.append((render(os.path.join(tmp, "inputs_curve.png")), "Curve → tube"))
    # Folder (empty with children).
    reset()
    base = cube((0, 0, -0.35), 1.8, "Base")
    base.scale = (1, 1, 0.35)
    b = builder(base)
    bpy.ops.object.empty_add(location=(0, 0, 0.3))
    folder = bpy.context.active_object
    folder.name = "Spikes"
    for i in range(6):
        angle = i / 6 * math.tau
        s = sphere((0.62 * math.cos(angle), 0.62 * math.sin(angle), 0.3), 0.26, f"Ball {i}")
        ops._parent_keep_transform(s, folder)
    ops._parent_keep_transform(folder, b)
    bpy.context.view_layer.update()
    layer_of(b, folder).radius = 0.15
    camera((3.0, -4.6, 3.0), lens=50)
    panels.append((render(os.path.join(tmp, "inputs_folder.png")), "Empty = folder"))
    # Text.
    reset()
    bpy.ops.object.text_add(location=(-1.3, 0, 0), rotation=(math.radians(90), 0, 0))
    text = bpy.context.active_object
    text.data.body = "SDF"
    text.data.extrude = 0.18
    text.data.size = 1.2
    slab = cube((0.15, 0.25, 0.4), 1.0, "Slab")
    slab.scale = (1.9, 0.25, 0.75)
    b = builder(slab)
    ops._parent_keep_transform(text, b)
    bpy.context.view_layer.update()
    layer_of(b, text).radius = 0.06
    camera((1.0, -5.4, 2.9), target=(0.15, 0, 0.2), lens=50)
    panels.append((render(os.path.join(tmp, "inputs_text.png")), "Text (filled)"))
    grid(panels, out, columns=3)


def scene_gif(out, tmp):
    reset()
    a = sphere((-1.4, 0, 0), 0.8, "A")
    c = sphere((1.4, 0, 0), 0.8, "B")
    b = builder(a, c, voxel=0.035)
    layer_of(b, c).radius = 0.35
    camera((0, -6.0, 3.1), target=(0, 0, -0.15), lens=50)
    bpy.context.scene.cycles.samples = max(16, SAMPLES // 3)
    frames = []
    count = 28
    for i in range(count):
        t = i / count
        offset = 1.25 - 0.85 * (0.5 - 0.5 * math.cos(t * math.tau))  # in and out again
        a.location.x, c.location.x = -offset, offset
        frames.append(Image.open(render(os.path.join(tmp, f"gif_{i:02d}.png"), size=(480, 270))).convert("RGB"))
    palette = frames[len(frames) // 2].quantize(colors=128, method=Image.Quantize.MEDIANCUT)
    frames = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=70, loop=0, optimize=True)
    print("wrote", out)


SCENES = {
    "booleans": ("booleans.png", scene_booleans),
    "radius": ("smooth-radius.png", scene_radius),
    "filters": ("filters.png", scene_filters),
    "inputs": ("inputs.png", scene_inputs),
    "blend": ("smooth-blend.gif", scene_gif),
}


def main(argv):
    if not argv:
        sys.exit(__doc__)
    out_dir = os.path.abspath(argv[0])
    wanted = argv[1:] or list(SCENES)
    os.makedirs(out_dir, exist_ok=True)
    volume_builder.register()
    tmp = tempfile.mkdtemp(prefix="vb_docs_")
    try:
        for key in wanted:
            filename, fn = SCENES[key]
            fn(os.path.join(out_dir, filename), tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a != "--"] if "--" not in sys.argv else sys.argv[sys.argv.index("--") + 1 :])
