# SPDX-License-Identifier: GPL-3.0-or-later
"""Print the CHANGELOG.md section for one version (used for GitHub release notes).

python tools/changelog_section.py 1.0.0
"""

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def section(version):
    text = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read()
    match = re.search(rf"^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## \[|\Z)", text, re.S | re.M)
    return match.group(1).strip() if match else f"Volume Modeler {version}"


if __name__ == "__main__":
    print(section(sys.argv[1]))
