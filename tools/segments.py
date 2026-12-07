"""Split display text into translatable pieces and rebuild it.

A line is split on "\n". A line that looks like "label: value" with markup is split further on
rich-text tags so repeated labels ("Damage: ", "Cost: ") are translated once.
"""
import re

TAG = re.compile(r"(<[^<>]{1,80}>)")
LETTERS = re.compile(r"[A-Za-z]{2,}")
FIELDS = {
    "LawnStrings": ("plants", ("introduce", "info", "cost")),
    "ZombieStrings": ("zombies", ("introduce", "info")),
    "DetailStrings": ("details", ("title", "text")),
    "TalentData": ("talentDatas", ("name", "description")),
    "Goods": ("datas", ("description",)),
    "LevelCreatorHelp": ("topics", ("title", "body")),
}


def is_tips_asset(name):
    return name.startswith("level1") or "CustomIZ" in name


def translatable(text):
    return bool(LETTERS.search(text))


def pieces(line):
    """Yield (text, is_unit). Joining all text gives back the line."""
    runs = TAG.split(line)
    words = [len(r.split()) for r in runs[::2] if r.strip()]
    structured = ":" in line and "<" in line and words and max(words) <= 8
    if not structured:
        core = line.strip()
        if core and translatable(core):
            lead = line[:len(line) - len(line.lstrip())]
            trail = line[len(line.rstrip()):]
            yield lead, False
            yield core, True
            yield trail, False
        else:
            yield line, False
        return
    for i, run in enumerate(runs):
        if i % 2 or not run.strip() or not translatable(run):
            yield run, False
        else:
            core = run.strip()
            yield run[:len(run) - len(run.lstrip())], False
            yield core, True
            yield run[len(run.rstrip()):], False


def units(text):
    for line in text.split("\n"):
        for piece, is_unit in pieces(line):
            if is_unit:
                yield piece


def rebuild(text, memory):
    """Translate text with memory {en: vi}; untranslated units stay English."""
    lines = []
    for line in text.split("\n"):
        out = []
        for piece, is_unit in pieces(line):
            out.append(memory.get(piece) or piece if is_unit else piece)
        lines.append("".join(out))
    return "\n".join(lines)


def asset_fields(name, data):
    """Yield (container, key) pairs for display fields of a known TextAsset JSON."""
    if name in FIELDS:
        root, keys = FIELDS[name]
        for row in data.get(root, []):
            for key in keys:
                if isinstance(row.get(key), str):
                    yield row, key
    elif is_tips_asset(name) and isinstance(data, dict) and isinstance(data.get("tips"), str):
        yield data, "tips"
