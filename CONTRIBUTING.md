# Contributing to Volume Modeler

Thanks for helping! Bug reports, ideas, docs fixes and code are all welcome.

- [Reporting bugs and asking for features](#reporting-bugs-and-asking-for-features)
- [Development setup](#development-setup)
- [Running the add-on from your clone](#running-the-add-on-from-your-clone)
- [Tests](#tests)
- [Code style](#code-style)
- [Build the extension zip](#build-the-extension-zip)
- [Pull requests](#pull-requests)
- [Releases](#releases)

## Reporting bugs and asking for features

Use the [issue templates](https://github.com/davdwsl/blender-volume-modeler/issues/new/choose).
For bugs, the most helpful things are your **Blender version**, your **OS**, the steps to
reproduce and – if you can – a **small .blend file** that shows the problem. For bigger
features, please open an issue to talk about the approach before writing a lot of code.

New to the code? [docs/how-it-works.md](docs/how-it-works.md) explains the architecture and
lists [ideas for contributions](docs/how-it-works.md#ideas-for-contributions).

## Development setup

You need **Python 3.11** – the version Blender 5.0 ships with – because the tests run the
add-on inside Blender's Python module (`bpy`).

```bash
git clone https://github.com/davdwsl/blender-volume-modeler.git
cd blender-volume-modeler
python3.11 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt  # bpy (~800 MB installed), pytest, ruff, pillow
```

On Linux, `bpy` needs a few X11/GL libraries; on Debian/Ubuntu:
`sudo apt install libgl1 libegl1 libx11-6 libxi6 libxrender1 libxfixes3 libxext6 libxxf86vm1 libxkbcommon0 libsm6`.

## Running the add-on from your clone

Link the package folder into Blender's extensions folder, so Blender loads your working copy:

| OS | Extensions folder |
|---|---|
| macOS | `~/Library/Application Support/Blender/5.0/extensions/user_default/` |
| Linux | `~/.config/blender/5.0/extensions/user_default/` |
| Windows | `%APPDATA%\Blender Foundation\Blender\5.0\extensions\user_default\` |

```bash
# macOS / Linux
ln -s "$(pwd)/volume_builder" ~/Library/Application\ Support/Blender/5.0/extensions/user_default/volume_modeler
```

```bat
:: Windows (cmd, as administrator or with developer mode)
mklink /D "%APPDATA%\Blender Foundation\Blender\5.0\extensions\user_default\volume_modeler" "%CD%\volume_builder"
```

The link name must be `volume_modeler` (the extension id). Uninstall a released version of
Volume Modeler first so the two don't clash. Restart Blender, or use **F3 › Reload Scripts**
after changes.

## Tests

```bash
python -m pytest            # all tests, ~30 s
python -m pytest -k filter  # just the filter tests
```

The tests start a factory-fresh Blender scene for each test, build shapes with the add-on's
operators and measure the resulting mesh (volume, extent, watertightness). Please add a
test for every bug fix and new feature – `tests/conftest.py` has helpers (`two_spheres`,
`stats()`, `parent_to()` …).

Things the tests can't see – the panels and how they feel – need a quick manual check in Blender.

## Code style

- [Ruff](https://docs.astral.sh/ruff/) for linting and formatting (config in `pyproject.toml`):
  ```bash
  ruff check .
  ruff format .
  ```
- Every Python file starts with `# SPDX-License-Identifier: GPL-3.0-or-later`.
- Keep user-facing text short and plain; property descriptions show up as tooltips.
- The add-on must not need anything outside Blender: no pip dependencies at runtime.
- Never edit a generated node tree by hand – change the generator in `nodes.py`.

## Build the extension zip

```bash
python tools/build_extension.py      # -> dist/volume_modeler-<version>.zip
```

This validates `volume_builder/blender_manifest.toml` and builds the zip with the extension
tool that ships inside `bpy`, so you don't need a Blender binary. Install the zip with
**Preferences › Get Extensions › ⌄ › Install from Disk…**

### Documentation images

All images in `docs/images` are rendered by a script from scenes built with the add-on:

```bash
python tools/render_docs_images.py docs/images            # all (takes a while on CPU)
python tools/render_docs_images.py docs/images filters    # one: booleans radius filters inputs blend
VB_SAMPLES=16 python tools/render_docs_images.py /tmp/draft booleans   # quick draft
```

Update them when a change affects how results look.

## Pull requests

1. Fork, create a branch (`fix/curve-caps`, `feature/fog-volumes` …).
2. Make your change with tests and docs.
3. Run `ruff check .`, `ruff format .` and `python -m pytest`.
4. Add a line under **[Unreleased]** in [CHANGELOG.md](CHANGELOG.md).
5. Open the PR and fill in the template. CI runs lint, tests and a build.

Small, focused PRs are reviewed fastest. By contributing you agree that your work is
licensed under the project's [GPL-3.0-or-later](LICENSE) license.

## Releases

(For maintainers.)

1. Update `version` in `volume_builder/blender_manifest.toml`.
2. Move the **[Unreleased]** notes in `CHANGELOG.md` to a new version section with today's date.
3. Commit, then tag and push:
   ```bash
   git tag v1.1.0
   git push origin main v1.1.0
   ```
4. The **Release** workflow runs the tests, builds the zip and publishes a GitHub release with
   the changelog section as notes.
