#!/usr/bin/env python3
# SPDX-FileCopyrightText: crDroid Android Project
# SPDX-License-Identifier: Apache-2.0
"""
Builds emoji/emoji.json for the Settings emoji picker.

Run from the repo root:  python3 emoji/gen_emoji_json.py
Every .ttf/.otf in emoji/ becomes an entry. The label is the file name with underscores as
spaces ("Apple_iOS_26.ttf" -> "Apple iOS 26"). Names already in emoji.json are kept, so labels
can be edited by hand. Each font also gets a copy in emoji/preview/ with only the emoji that the
picker draws, which Settings loads with the list. Needs fontTools (pip install fonttools).
"""
import hashlib
import json
import os
import re
import shutil
import sys

from fontTools import subset
from fontTools.ttLib import TTFont

DIR = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(DIR, "emoji.json")
PREVIEW_DIR = os.path.join(DIR, "preview")
MAX_BYTES = 128 * 1024 * 1024
MAX_PREVIEW_BYTES = 1024 * 1024
# The cards and the notification of the picker: PREVIEW_EMOJI in EmojiController.kt and
# emoji_preview_sample in evolution_strings.xml of Evolver. Keep them the same.
PREVIEW_TEXT = (
    "\U0001F600\U0001F60D\U0001F389\u2764\uFE0F\U0001F44D"
    " \U0001F44D\U0001F3FD\U0001F3F3\uFE0F\u200D\U0001F308"
)
SAFE = re.compile(r"^[A-Za-z0-9._-]+$")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_preview(path, target):
    options = subset.Options()
    options.layout_features = ["*"]
    options.notdef_outline = True
    options.name_IDs = [1, 2, 4, 6]
    options.drop_tables = ["meta", "DSIG", "vhea", "vmtx", "VORG"]
    font = TTFont(path, recalcTimestamp=False)
    subsetter = subset.Subsetter(options)
    subsetter.populate(text=PREVIEW_TEXT)
    subsetter.subset(font)
    font.save(target)
    if os.path.getsize(target) > MAX_PREVIEW_BYTES:
        sys.exit(f"{target}: is over the 1 MiB limit")


def main():
    names = {}
    if os.path.isfile(INDEX):
        with open(INDEX) as f:
            names = {e["file"]: e.get("name") for e in json.load(f).get("emoji", [])}

    shutil.rmtree(PREVIEW_DIR, ignore_errors=True)
    os.mkdir(PREVIEW_DIR)
    entries = []
    for file in sorted(os.listdir(DIR)):
        base, ext = os.path.splitext(file)
        if ext.lower() not in (".ttf", ".otf"):
            continue
        path = os.path.join(DIR, file)
        size = os.path.getsize(path)
        if not SAFE.match(file) or file.startswith("."):
            sys.exit(f"{file}: use only letters, digits, '.', '_' and '-' in the name")
        if size > MAX_BYTES:
            sys.exit(f"{file}: {size} bytes is over the 128 MiB limit")
        with open(path, "rb") as f:
            if f.read(7) == b"version":
                sys.exit(f"{file}: is a Git LFS pointer; raw.githubusercontent.com won't serve it")
        build_preview(path, os.path.join(PREVIEW_DIR, file))
        entries.append({
            "id": base.lower(),
            "name": names.get(file) or base.replace("_", " "),
            "file": file,
            "size": size,
            "sha256": sha256(path),
            "preview": file,
        })

    with open(INDEX, "w") as f:
        json.dump({"version": 1, "emoji": entries}, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"Wrote {len(entries)} entries to {INDEX}")


if __name__ == "__main__":
    main()
