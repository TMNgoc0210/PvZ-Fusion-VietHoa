"""Build the Vietnamese game from the verified English 4.2 Hotfix 4 game.

Output: PVZ_FUSION_VIETNAMESE_PATCH/VietnameseGame (complete, playable copy)
        work/build/  the two patched files + manifest (input for the patch package)
"""
import argparse
import json
import shutil
import tempfile
import unicodedata
from pathlib import Path

from common import (BUNDLE, ENGLISH_GAME, METADATA, PATCH, TRANSLATIONS, WORK, WORKSPACE, load_json, read_literals,
                    save_json, sha256, write_literals)
import bundle_io
import bundle_writer
import font_vi
import segments
import validate

OUTPUT = PATCH / "VietnameseGame"
BUILD = WORK / "build"


def english_manifest():
    manifest = load_json(WORKSPACE / "PVZ_FUSION_ENGLISH_PATCH" / "compatibility.json")
    for entry in manifest["files"]:
        expected = entry.get("patched", entry["original"])
        if sha256(ENGLISH_GAME / entry["path"]) != expected:
            raise ValueError(f"EnglishGame file changed: {entry['path']}")
    return manifest


def nfc(value):
    return unicodedata.normalize("NFC", value)


def build_metadata():
    data = (ENGLISH_GAME / METADATA).read_bytes()
    english = read_literals(data)
    table = load_json(TRANSLATIONS / "metadata.json", {})
    replacements = {}
    for key, row in table.items():
        vi = row.get("vi")
        if not vi:
            continue
        index = int(key)
        if english[index] != row["en"]:
            raise ValueError(f"English literal changed at {index}")
        issues = validate.problems(row["en"], nfc(vi))
        if issues:
            raise ValueError(f"Invalid translation for literal {index}: {issues}")
        replacements[index] = nfc(vi)
    patched = write_literals(data, replacements)
    check = read_literals(patched)
    if len(check) != len(english) or any(check[i] != v for i, v in replacements.items()):
        raise ValueError("Metadata round-trip failed")
    untouched = [i for i in range(len(english)) if i not in replacements and check[i] != english[i]]
    if untouched:
        raise ValueError(f"Metadata changed outside the translation table: {untouched[:5]}")
    print(f"metadata: {len(replacements)} literals translated")
    return patched


def checked_table(name):
    table = {}
    for en, vi in load_json(TRANSLATIONS / name, {}).items():
        if vi:
            vi = nfc(vi)
            issues = validate.problems(en, vi)
            if issues:
                raise ValueError(f"Invalid {name} translation {en[:60]!r}: {issues}")
            table[en] = vi
    return table


def build_bundle(target, skip=()):
    env = bundle_io.load(ENGLISH_GAME / BUNDLE, typetrees=True)
    names = bundle_io.script_names(env)
    ui = checked_table("ui.json")
    memory = checked_table("text.json")
    font_cache = {}
    counts = {"fonts": 0, "assets": 0, "fields": 0, "ui": 0}
    for obj in env.objects:
        kind = obj.type.name
        if kind == "Font" and "font" not in skip and obj.assets_file.name == "resources.assets" and obj.path_id in bundle_io.PVZ2_FONTS:
            font = obj.read()
            source = bytes(font.m_FontData)
            if source not in font_cache:
                font_cache[source] = font_vi.augment(source)
            font.m_FontData = list(font_cache[source]) if isinstance(font.m_FontData, list) else font_cache[source]
            font.save()
            counts["fonts"] += 1
        elif kind == "TextAsset" and "assets" not in skip:
            asset = obj.read()
            try:
                text = bundle_io.decode_script(asset)
                data = json.loads(text)
            except ValueError:
                continue
            fields = list(segments.asset_fields(asset.m_Name, data))
            changed = 0
            for row, key in fields:
                new = segments.rebuild(row[key], memory)
                if new != row[key]:
                    row[key] = new
                    changed += 1
            if changed:
                asset.m_Script = json.dumps(data, ensure_ascii=False, indent=4)
                asset.save()
                counts["assets"] += 1
                counts["fields"] += changed
        elif kind == "MonoBehaviour" and ui and "ui" not in skip:
            cls = bundle_io.script_of(obj, names)
            if cls in bundle_io.TEXT_CLASSES:
                tree = obj.read_typetree()
                field = bundle_io.text_field(cls)
                if tree.get(field) in ui:
                    tree[field] = ui[tree[field]]
                    obj.save_typetree(tree)
                    counts["ui"] += 1
    if "font" not in skip and counts["fonts"] != len(bundle_io.PVZ2_FONTS):
        raise ValueError("Not every PvZ2 font was patched")
    print(f"bundle: {counts}")
    bundle_writer.save_streaming(env.file, target)
    return counts


def verify_bundle(path, skip_font=False):
    env = bundle_io.load(path)
    for obj in env.objects:
        if obj.type.name == "Font" and obj.path_id in bundle_io.PVZ2_FONTS and obj.assets_file.name == "resources.assets":
            import io
            from fontTools.ttLib import TTFont
            cmap = TTFont(io.BytesIO(bytes(obj.read().m_FontData))).getBestCmap()
            missing = [c for c in font_vi.VIETNAMESE if ord(c) not in cmap]
            if missing and not skip_font:
                raise ValueError(f"Font {obj.path_id} still misses {missing}")
        elif obj.type.name == "TextAsset":
            asset = obj.read()
            if asset.m_Name in segments.FIELDS:
                json.loads(bundle_io.decode_script(asset))
    print("bundle verified: fonts complete, JSON assets parse")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-bundle", action="store_true", help="reuse work/build bundle")
    parser.add_argument("--without", default="", help="debug: comma list of font,assets,ui to leave unchanged")
    args = parser.parse_args()
    manifest = english_manifest()
    if validate.check_all(verbose=False):
        validate.check_all(verbose=True)
        raise SystemExit("Fix translation problems first")
    BUILD.mkdir(parents=True, exist_ok=True)
    metadata = build_metadata()
    (BUILD / "global-metadata.dat").write_bytes(metadata)
    bundle_path = BUILD / "data.unity3d"
    if not (args.skip_bundle and bundle_path.exists()):
        tmp = BUILD / "data.unity3d.tmp"
        build_bundle(tmp, tuple(filter(None, args.without.split(","))))
        import gc
        gc.collect()
        tmp.replace(bundle_path)
        verify_bundle(bundle_path, "font" in args.without)
        gc.collect()
    files = {METADATA: BUILD / "global-metadata.dat", BUNDLE: bundle_path}
    # assemble the playable copy
    stage = Path(tempfile.mkdtemp(prefix=".stage-", dir=PATCH))
    try:
        for entry in manifest["files"]:
            target = stage / entry["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(files.get(entry["path"], ENGLISH_GAME / entry["path"]), target)
        result = {"base": "PVZ Fusion 4.2 + English Hotfix 4", "files": []}
        for entry in manifest["files"]:
            row = {"path": entry["path"], "chinese": entry["original"],
                   "english": entry.get("patched", entry["original"]), "vietnamese": sha256(stage / entry["path"])}
            result["files"].append(row)
        save_json(stage / "vietnamese-manifest.json", result)
        save_json(BUILD / "vietnamese-manifest.json", result)
        if OUTPUT.exists():
            old = PATCH / ".old-VietnameseGame"
            if old.exists():
                shutil.rmtree(old)
            OUTPUT.rename(old)
            stage.rename(OUTPUT)
            shutil.rmtree(old)
        else:
            stage.rename(OUTPUT)
    finally:
        if stage.exists():
            shutil.rmtree(stage)
    print(f"Built {OUTPUT}")


if __name__ == "__main__":
    main()
