"""Create/refresh translation unit files in translations/ from work/ extracts.

Existing Vietnamese text is kept. Files:
  metadata.json  {literal id: {"en", "vi", "ctx"}}   strings from code
  ui.json        {english: vietnamese}               static UI text in prefabs/scenes
  text.json      {english: vietnamese}               Almanac, help, tips (segment memory)
"""
import collections
import json
import re

from common import TRANSLATIONS, WORK, load_json, save_json
import segments

HAN = re.compile(r"[㐀-鿿]")
SKIP_CLASS = ("GameLevel.EventNodes.", "RhythmGameEditor.", "TravelRogueDebugConsole", "GodFruitNinja.FruitNinjaConsole",
              "AutoChess.AutoChessSaveSystem", "ScriptMapper", "MaLiangService")
RISKY_METHOD = re.compile(r"\$\$(Parse|TryParse|Deserialize|Serialize|FromJson|ToJson|Load\w*|Read\w*|Equals|CompareTo|"
                          r"GetHashCode|OnValidate|Find\w*|Get(Type|Enum)\w*|Is\w*Name|Contains\w*)$")
LOG = re.compile(r"^\s*\[[A-Za-z_.]+\]")
IDENT = re.compile(r"^[A-Za-z0-9_./\\:#-]+$")


def json_strings(value, out):
    if isinstance(value, dict):
        for k, v in value.items():
            out.add(k)
            json_strings(v, out)
    elif isinstance(value, list):
        for v in value:
            json_strings(v, out)
    elif isinstance(value, str):
        out.add(value)


def main():
    assets = load_json(WORK / "text_assets.json")
    names = set(load_json(WORK / "gameobject_names.json"))
    lawn = zombie = None
    other_values = set()
    text_units = collections.Counter()
    for entry in assets.values():
        try:
            data = json.loads(entry["text"])
        except ValueError:
            continue
        if entry["name"] == "LawnStrings":
            lawn = data
        if entry["name"] == "ZombieStrings":
            zombie = data
        fields = list(segments.asset_fields(entry["name"], data))
        for row, key in fields:
            for unit in segments.units(row[key]):
                text_units[unit] += 1
        if not fields and entry["name"] not in segments.FIELDS:
            json_strings(data, other_values)
    proper = {p["name"] for p in lawn["plants"]} | {z["name"] for z in zombie["zombies"]}

    rows = load_json(WORK / "metadata_candidates.json")
    old = load_json(TRANSLATIONS / "metadata.json", {})
    metadata, skipped, skipped_rows = {}, collections.Counter(), []
    for row in rows:
        en, methods = row["en"], row["methods"]
        reason = None
        if not methods:
            reason = "unused"
        elif any(m.startswith(SKIP_CLASS) for m in methods):
            reason = "editor/debug"
        elif HAN.search(en):
            reason = "contains CJK"
        elif not segments.translatable(en):
            reason = "no words"
        elif LOG.match(en):
            reason = "log"
        elif IDENT.match(en.strip()) and (re.search(r"[a-z][A-Z]|_|/|\.\w", en) or " " not in en):
            reason = "identifier" if not re.fullmatch(r"[A-Z][a-z]+[!?.]?", en.strip()) else None
        if reason is None and en.strip() in proper:
            reason = "plant/zombie name"
        if reason is None and (row["cn"] in names or en in other_values):
            reason = "used as data key"
        if reason is None and any(RISKY_METHOD.search(m) for m in methods):
            reason = "risky method"
        if reason:
            skipped[reason] += 1
            skipped_rows.append({"id": row["id"], "reason": reason, "en": en, "ctx": methods[:3]})
            continue
        ctx = sorted({m.replace("$$", ".") for m in methods})[:3]
        vi = old.get(str(row["id"]), {}).get("vi", "")
        metadata[str(row["id"])] = {"en": en, "vi": vi, "ctx": ctx}
    save_json(TRANSLATIONS / "metadata.json", metadata)
    save_json(WORK / "metadata_skipped.json", skipped_rows)

    statics = load_json(WORK / "static_texts.json")
    old_ui = load_json(TRANSLATIONS / "ui.json", {})
    ui = {}
    for item in statics:
        text = item["text"]
        if not segments.translatable(text) or text.strip() in proper or (" " not in text.strip() and re.search(r"[a-z][A-Z]|_|^\w+\d+$", text.strip())):
            continue
        ui[text] = old_ui.get(text, "")
    save_json(TRANSLATIONS / "ui.json", dict(sorted(ui.items())))

    old_text = load_json(TRANSLATIONS / "text.json", {})
    text = {u: old_text.get(u, "") for u in sorted(text_units) if u not in proper}
    save_json(TRANSLATIONS / "text.json", text)

    def words(values):
        return sum(len(segments.TAG.sub("", v).split()) for v in values)
    print("metadata", len(metadata), "words", words(v["en"] for v in metadata.values()), dict(skipped))
    print("ui", len(ui), "words", words(ui))
    print("text", len(text), "words", words(text))


if __name__ == "__main__":
    main()
