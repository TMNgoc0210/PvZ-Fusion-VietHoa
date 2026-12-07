"""Check Vietnamese translations against their English source.

Usage: python validate.py            -> checks all translation files, prints problems, exit 1 if any
"""
import collections
import re
import sys
import unicodedata

from common import TRANSLATIONS, WORK, load_json

PLACEHOLDER = re.compile(r"\{[A-Za-z0-9_]+(?:[,:][^{}]*)?\}|%[sdif]|\\[nt]")
TAG = re.compile(r"<[^<>]{1,80}>")
HAN = re.compile(r"[㐀-鿿]")
VI_LETTERS = set("aàáảãạăằắẳẵặâầấẩẫậbcdđeèéẻẽẹêềếểễệghiìíỉĩịklmnoòóỏõọôồốổỗộơờớởỡợpqrstuùúủũụưừứửữựvwxyỳýỷỹỵfjz")
VI_LETTERS |= {c.upper() for c in VI_LETTERS}
EXTRA = set(" \t\n\r0123456789.,:;!?'\"()[]{}<>/\\|-+*=%&#@$^_~`…–—“”‘’•·×→←↑↓★☆♪%°±≥≤²³½")
_font_chars = None


def font_chars():
    global _font_chars
    if _font_chars is None:
        path = WORK / "PvZ2-Vietnamese.ttf"
        if path.exists():
            import common  # noqa: F401
            from fontTools.ttLib import TTFont
            _font_chars = set(chr(c) for c in TTFont(str(path)).getBestCmap())
        else:
            _font_chars = set()
    return _font_chars


def problems(en, vi, strict_lines=True):
    out = []
    if not isinstance(vi, str) or not vi:
        return out
    if unicodedata.normalize("NFC", vi) != vi:
        out.append("not NFC")
    if set(HAN.findall(vi)) - set(HAN.findall(en)):
        out.append("contains Chinese")
    if collections.Counter(PLACEHOLDER.findall(en)) != collections.Counter(PLACEHOLDER.findall(vi)):
        out.append(f"placeholders {PLACEHOLDER.findall(en)} -> {PLACEHOLDER.findall(vi)}")
    if collections.Counter(t.lower() for t in TAG.findall(en)) != collections.Counter(t.lower() for t in TAG.findall(vi)):
        out.append(f"tags {TAG.findall(en)} -> {TAG.findall(vi)}")
    if strict_lines and en.count("\n") != vi.count("\n"):
        out.append(f"newlines {en.count(chr(10))} -> {vi.count(chr(10))}")
    lead_en, lead_vi = en[:len(en) - len(en.lstrip())], vi[:len(vi) - len(vi.lstrip())]
    trail_en, trail_vi = en[len(en.rstrip()):], vi[len(vi.rstrip()):]
    if lead_en != lead_vi or trail_en != trail_vi:
        out.append("leading/trailing whitespace differs")
    allowed = VI_LETTERS | EXTRA | set(en)
    fonts = font_chars()
    bad = {c for c in TAG.sub("", vi) if c not in allowed or (fonts and c not in fonts and c not in "\n\r\t" and c not in en)}
    if bad:
        out.append(f"characters not in font: {''.join(sorted(bad))!r}")
    return out


def check_all(verbose=True):
    count = 0
    errors = []
    meta = load_json(TRANSLATIONS / "metadata.json", {})
    for key, row in meta.items():
        for p in problems(row["en"], row.get("vi", "")):
            errors.append(("metadata", key, row["en"], row["vi"], p))
        count += bool(row.get("vi"))
    for name, strict in (("ui.json", True), ("text.json", True)):
        table = load_json(TRANSLATIONS / name, {})
        for en, vi in table.items():
            for p in problems(en, vi, strict):
                errors.append((name, en[:60], en, vi, p))
            count += bool(vi)
    if verbose:
        for e in errors[:300]:
            print(f"[{e[0]}] {e[1]!r}: {e[4]}\n    EN: {e[2][:200]!r}\n    VI: {e[3][:200]!r}")
        print(f"{count} translated, {len(errors)} problems")
    return errors


if __name__ == "__main__":
    sys.exit(1 if check_all() else 0)
