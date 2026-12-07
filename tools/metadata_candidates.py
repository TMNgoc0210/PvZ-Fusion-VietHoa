"""Build work/metadata_candidates.json: literals that the English patch translated, with code context."""
import collections
import re

from common import CHINESE_FILES, ENGLISH_GAME, METADATA, WORK, load_json, read_literals, save_json

HAN = re.compile(r"[㐀-鿿＀-￯　-〿]")


def owner_class(name):
    return name.split("$$")[0]


def main():
    cn = read_literals((CHINESE_FILES / METADATA).read_bytes())
    en = read_literals((ENGLISH_GAME / METADATA).read_bytes())
    usage = load_json(WORK / "literal_usage.json")
    rows = []
    for i, (c, e) in enumerate(zip(cn, en)):
        if c == e or not HAN.search(c):
            continue
        rows.append({"id": i, "cn": c, "en": e, "methods": usage.get(str(i), [])})
    save_json(WORK / "metadata_candidates.json", rows)
    classes = collections.Counter(owner_class(m) for r in rows for m in r["methods"])
    print(len(rows))
    for k, v in classes.most_common(120):
        print(v, k)


if __name__ == "__main__":
    main()
