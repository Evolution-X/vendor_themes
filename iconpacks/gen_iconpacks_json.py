#!/usr/bin/env python3
# SPDX-FileCopyrightText: crDroid Android Project
# SPDX-License-Identifier: Apache-2.0
"""
Builds iconpacks/iconpacks.json for the Theme Store icon packs picker.

Run from the repo root:  python3 iconpacks/gen_iconpacks_json.py
Every .apk in iconpacks/ must be an overlay in one of the
android.theme.customization.icon_pack.* categories. Overlays whose package names differ only in
the last segment (com.android.theme.icon_pack.<id>.<part>) form one pack, and every pack needs
an icon_pack.android overlay. The package name, target, category and version are read with
aapt2 (from $AAPT2 or PATH). Names already in iconpacks.json are kept, so they can be edited by
hand; new packs default to their overlay label.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

DIR = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(DIR, "iconpacks.json")
PREFIX = "android.theme.customization.icon_pack."
PARTS = ["android", "systemui", "settings", "launcher", "themepicker"]
MAX_BYTES = 4 * 1024 * 1024
SAFE = re.compile(r"^[A-Za-z0-9._-]+$")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def manifest(aapt2, path):
    out = subprocess.run([aapt2, "dump", "xmltree", "--file", "AndroidManifest.xml", path],
                         capture_output=True, text=True, check=True).stdout

    package = re.search(r'\bpackage="([^"]+)"', out)
    label = re.search(r'android:label\(0x[0-9a-f]+\)="[^"]*" \(Raw: "([^"]*)"\)', out)
    version = re.search(r'android:versionCode\(0x[0-9a-f]+\)=(\d+)', out)
    category = re.search(r'android:category\(0x[0-9a-f]+\)="([^"]*)"', out)
    target = re.search(r'android:targetPackage\(0x[0-9a-f]+\)="([^"]*)"', out)
    return {
        "package": package.group(1) if package else None,
        "label": label.group(1) if label else None,
        "versionCode": int(version.group(1)) if version else 1,
        "category": category.group(1) if category else None,
        "target": target.group(1) if target else None,
    }


def main():
    aapt2 = os.environ.get("AAPT2") or shutil.which("aapt2")
    if not aapt2:
        sys.exit("aapt2 not found; set AAPT2 or add it to PATH")

    known = {}
    if os.path.isfile(INDEX):
        with open(INDEX) as f:
            known = {e["id"]: e for e in json.load(f).get("iconpacks", [])}

    packs = {}
    packages = set()
    for file in sorted(os.listdir(DIR), key=str.lower):
        if os.path.splitext(file)[1].lower() != ".apk":
            continue
        path = os.path.join(DIR, file)
        size = os.path.getsize(path)
        if not SAFE.match(file) or file.startswith("."):
            sys.exit(f"{file}: use only letters, digits, '.', '_' and '-' in the name")
        if size > MAX_BYTES:
            sys.exit(f"{file}: {size} bytes is over the 4 MiB limit")
        info = manifest(aapt2, path)
        category = info["category"] or ""
        if not category.startswith(PREFIX) or category[len(PREFIX):] not in PARTS:
            sys.exit(f"{file}: overlay category {category} is not an icon pack category")
        if not info["package"] or "." not in info["package"] or info["package"] in packages:
            sys.exit(f"{file}: missing or duplicate package name {info['package']}")
        if not info["target"]:
            sys.exit(f"{file}: missing target package")
        packages.add(info["package"])
        group = info["package"].rsplit(".", 1)[0]
        pack = packs.setdefault(group, {"label": info["label"], "overlays": {}})
        if category in pack["overlays"]:
            sys.exit(f"{file}: pack {group} already has a {category} overlay")
        if category == PREFIX + "android":
            pack["label"] = info["label"] or pack["label"]
        pack["overlays"][category] = {
            "package": info["package"],
            "category": category,
            "target": info["target"],
            "versionCode": info["versionCode"],
            "file": file,
            "size": size,
            "sha256": sha256(path),
        }

    entries = []
    for group, pack in packs.items():
        if PREFIX + "android" not in pack["overlays"]:
            sys.exit(f"{group}: no icon_pack.android overlay")
        pack_id = group.rsplit(".", 1)[-1].lower()
        if not SAFE.match(pack_id) or any(e["id"] == pack_id for e in entries):
            sys.exit(f"{group}: bad or duplicate id {pack_id}")
        entries.append({
            "id": pack_id,
            "name": known.get(pack_id, {}).get("name") or pack["label"] or pack_id,
            "overlays": [pack["overlays"][PREFIX + p] for p in PARTS
                         if PREFIX + p in pack["overlays"]],
        })
    entries.sort(key=lambda e: e["name"].lower())

    with open(INDEX, "w") as f:
        json.dump({"version": 1, "iconpacks": entries}, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"Wrote {len(entries)} packs to {INDEX}")


if __name__ == "__main__":
    main()
