# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate the manifest and build the installable extension zip.

Uses the extension tool that ships inside Blender (and the ``bpy`` module), so
no Blender binary is needed:

    pip install "bpy==5.0.*"
    python tools/build_extension.py            # -> dist/volume_modeler-<version>.zip

With a Blender binary you can do the same with:

    blender --command extension build --source-dir volume_builder --output-dir dist
"""

import glob
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "volume_builder")
DIST = os.path.join(ROOT, "dist")


def find_tool():
    import bpy

    scripts = bpy.utils.system_resource("SCRIPTS")
    hits = glob.glob(os.path.join(scripts, "addons_core", "bl_pkg", "cli", "blender_ext.py"))
    if not hits:
        sys.exit(f"Couldn't find blender_ext.py in {scripts}")
    return hits[0]


def main():
    tool = find_tool()
    os.makedirs(DIST, exist_ok=True)
    for args in (["validate", SOURCE], ["build", "--source-dir", SOURCE, "--output-dir", DIST]):
        result = subprocess.run([sys.executable, tool, *args])
        if result.returncode:
            sys.exit(result.returncode)


if __name__ == "__main__":
    main()
