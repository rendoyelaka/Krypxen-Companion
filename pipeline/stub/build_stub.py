#!/usr/bin/env python3
"""
build_stub.py — Builds a minimal resources.arsc stub that preserves
only the manifest-referenced resources so Android can boot the app
without crashing or changing icons.

Preserved resources (from AndroidManifest.xml):
  - @drawable/app_icon
  - @drawable/after_installation_icon
  - @string/app_name
  - @string/accessibility_service_description
  - @xml/accessibility_config
  - @xml/backup_rules
  - @xml/data_extraction_rules
  - @bool/enable_system_alarm_service_default
  - @bool/enable_system_foreground_service_default
  - @bool/enable_system_job_service_default
  - @integer/google_play_services_version
"""

import struct
import os
import shutil


def build_stub_resources(decoded_dir, output_path):
    """
    Strategy: Use apktool to build a stripped project that contains
    only the manifest-required resources, then extract its resources.arsc.

    This is safer than hand-crafting binary resources.arsc because
    apktool handles the complex binary format correctly.
    """
    stub_dir = os.path.join(os.path.dirname(output_path), "stub_project")

    # Clean previous
    if os.path.exists(stub_dir):
        shutil.rmtree(stub_dir)

    # Copy full decoded project as base
    shutil.copytree(decoded_dir, stub_dir)

    # Files/folders to KEEP in res/
    keep_files = {
        "drawable/app_icon.png",
        "drawable/after_installation_icon.png",
    }

    keep_folders_prefix = {
        "xml/",        # accessibility_config, backup_rules, data_extraction_rules
        "mipmap-",     # launcher icons (safety)
    }

    keep_values_files = {
        "strings.xml",
        "styles.xml",
        "bools.xml",
        "integers.xml",
        "ids.xml",
        "attrs.xml",
        "colors.xml",   # may be referenced by styles
        "themes.xml",   # may hold theme definitions
        "dimens.xml",   # may be referenced by styles
    }

    res_dir = os.path.join(stub_dir, "res")

    # Walk res/ and remove non-essential files
    for root, dirs, files in os.walk(res_dir, topdown=False):
        rel_root = os.path.relpath(root, res_dir)

        for f in files:
            rel_path = os.path.join(rel_root, f).replace("\\", "/")
            if rel_path.startswith("./"):
                rel_path = rel_path[2:]

            should_keep = False

            # Check exact file matches
            if rel_path in keep_files:
                should_keep = True

            # Check folder prefix matches
            for prefix in keep_folders_prefix:
                if rel_path.startswith(prefix):
                    should_keep = True
                    break

            # Check values files
            if rel_root.startswith("values"):
                if f in keep_values_files:
                    should_keep = True

            if not should_keep:
                os.remove(os.path.join(root, f))

        # Remove empty directories
        if not os.listdir(root) and root != res_dir:
            os.rmdir(root)

    # Strip values/strings.xml to only keep app_name
    strings_path = os.path.join(res_dir, "values", "strings.xml")
    if os.path.exists(strings_path):
        _strip_strings_xml(strings_path)

    # Strip integers.xml to only keep google_play_services_version
    integers_path = os.path.join(res_dir, "values", "integers.xml")
    if os.path.exists(integers_path):
        _strip_integers_xml(integers_path)

    # Strip bools.xml to only keep the 3 required bools
    bools_path = os.path.join(res_dir, "values", "bools.xml")
    if os.path.exists(bools_path):
        _strip_bools_xml(bools_path)

    # Strip ALL styles/colors/dimens/attrs/ids from all values folders
    import glob
    for pattern in ["styles.xml", "colors.xml", "dimens.xml", "attrs.xml", "ids.xml", "themes.xml"]:
        for f in glob.glob(os.path.join(stub_dir, "res", "values*", pattern)):
            os.remove(f)

    # Replace all android:theme references in manifest with framework theme
    # (appcompat themes don't exist in stripped stub — use android framework theme)
    manifest_path = os.path.join(stub_dir, "AndroidManifest.xml")
    _patch_stub_manifest_themes(manifest_path)

    return stub_dir


def _strip_strings_xml(path):
    """Keep only app_name and accessibility_service_description in strings.xml"""
    import re
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    keep_names = ["app_name", "accessibility_service_description"]
    entries = []
    for name in keep_names:
        match = re.search(rf'<string name="{name}">.*?</string>', content, re.DOTALL)
        if match:
            entries.append(f'    {match.group(0)}')

    with open(path, "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="utf-8"?>\n')
        f.write('<resources>\n')
        f.write('\n'.join(entries) + '\n')
        f.write('</resources>\n')


def _strip_integers_xml(path):
    """Keep only google_play_services_version"""
    import re
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    match = re.search(r'<integer name="google_play_services_version">.*?</integer>', content)
    if match:
        with open(path, "w", encoding="utf-8") as f:
            f.write('<?xml version="1.0" encoding="utf-8"?>\n')
            f.write('<resources>\n')
            f.write(f'    {match.group(0)}\n')
            f.write('</resources>\n')


def _strip_bools_xml(path):
    """Keep only the 3 enable_system_* bools"""
    import re
    keep_names = [
        "enable_system_alarm_service_default",
        "enable_system_foreground_service_default",
        "enable_system_job_service_default",
    ]

    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    entries = []
    for name in keep_names:
        match = re.search(rf'<bool name="{name}">.*?</bool>', content)
        if match:
            entries.append(f'    {match.group(0)}')

    with open(path, "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="utf-8"?>\n')
        f.write('<resources>\n')
        f.write('\n'.join(entries) + '\n')
        f.write('</resources>\n')


def _patch_stub_manifest_themes(path):
    """Replace all custom/appcompat theme refs with android framework themes for the stub."""
    import re
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    # Replace any @style/ theme with @android:style/Theme.NoTitleBar
    # This covers Theme.AppCompat.NoActionBar, Theme.ChildApp, etc.
    content = re.sub(
        r'android:theme="@style/[^"]*"',
        'android:theme="@android:style/Theme.NoTitleBar"',
        content
    )

    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


if __name__ == "__main__":
    import sys
    if len(sys.argv) != 3:
        print(f"Usage: {sys.argv[0]} <decoded_dir> <output_path>")
        sys.exit(1)

    stub_dir = build_stub_resources(sys.argv[1], sys.argv[2])
    print(f"Stub project created at: {stub_dir}")
