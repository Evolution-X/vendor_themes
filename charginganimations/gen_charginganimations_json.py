#!/usr/bin/env python3
# SPDX-FileCopyrightText: crDroid Android Project
# SPDX-License-Identifier: Apache-2.0
"""
Builds charginganimations/charginganimations.json for the Theme Store charging animations picker.

Run from the repo root:  python3 charginganimations/gen_charginganimations_json.py
Every .apk in charginganimations/ becomes an entry. Each must be an overlay in the
android.theme.customization.charging_animation category. The package name and version are
read with aapt2 (from $AAPT2 or PATH). Names already in charginganimations.json are kept, so
they can be edited by hand; new files default to their overlay label.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

DIR = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(DIR, "charginganimations.json")
CATEGORY = "android.theme.customization.charging_animation"
MAX_BYTES = 16 * 1024 * 1024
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
    return {
        "package": package.group(1) if package else None,
        "label": label.group(1) if label else None,
        "versionCode": int(version.group(1)) if version else 1,
        "category": category.group(1) if category else None,
    }


def main():
    aapt2 = os.environ.get("AAPT2") or shutil.which("aapt2")
    if not aapt2:
        sys.exit("aapt2 not found; set AAPT2 or add it to PATH")

    known = {}
    if os.path.isfile(INDEX):
        with open(INDEX) as f:
            known = {e["file"]: e for e in json.load(f).get("charginganimations", [])}

    entries = []
    packages = set()
    for file in sorted(os.listdir(DIR), key=str.lower):
        base, ext = os.path.splitext(file)
        if ext.lower() != ".apk":
            continue
        path = os.path.join(DIR, file)
        size = os.path.getsize(path)
        if not SAFE.match(file) or file.startswith("."):
            sys.exit(f"{file}: use only letters, digits, '.', '_' and '-' in the name")
        if size > MAX_BYTES:
            sys.exit(f"{file}: {size} bytes is over the 16 MiB limit")
        info = manifest(aapt2, path)
        if info["category"] != CATEGORY:
            sys.exit(f"{file}: overlay category is {info['category']}, expected {CATEGORY}")
        if not info["package"] or info["package"] in packages:
            sys.exit(f"{file}: missing or duplicate package name {info['package']}")
        packages.add(info["package"])
        old = known.get(file, {})
        entries.append({
            "id": re.sub(r"(charginganimation)?overlay$", "", base.lower()) or base.lower(),
            "name": old.get("name") or info["label"] or base,
            "package": info["package"],
            "versionCode": info["versionCode"],
            "file": file,
            "size": size,
            "sha256": sha256(path),
        })

    with open(INDEX, "w") as f:
        json.dump({"version": 1, "charginganimations": entries}, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"Wrote {len(entries)} entries to {INDEX}")


if __name__ == "__main__":
    main()
