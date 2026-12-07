"""Map every IL2CPP string literal to the methods that load it (static x64 scan).

Output: work/literal_usage.json  {literal_index: [method names]}
"""
import bisect
import re
import struct

from common import CHINESE_FILES, DUMPER, ENGLISH_GAME, METADATA, WORK, load_json, read_literals, save_json


def sections(pe):
    off = struct.unpack_from("<I", pe, 0x3C)[0]
    count = struct.unpack_from("<H", pe, off + 6)[0]
    opt = struct.unpack_from("<H", pe, off + 20)[0]
    base = off + 24 + opt
    out = []
    for i in range(count):
        name, vsize, va, rsize, raw = struct.unpack_from("<8sIIII", pe, base + i * 40)
        out.append((name.rstrip(b"\0").decode(), va, vsize, raw, rsize))
    return out


def main():
    pe = (ENGLISH_GAME / "GameAssembly.dll").read_bytes()
    strings = load_json(DUMPER / "stringliteral.json")
    chinese = read_literals((CHINESE_FILES / METADATA).read_bytes())
    by_value = {}
    for i, value in enumerate(chinese):
        by_value.setdefault(value, []).append(i)
    slot_to_index = {}
    for s in strings:
        found = by_value.get(s["value"], [])
        if len(found) != 1:
            raise ValueError(f"Ambiguous literal {s['value']!r}")
        slot_to_index[int(s["address"], 16)] = found[0]
    script = load_json(DUMPER / "script.json")
    methods = sorted((m["Address"], m["Name"]) for m in script["ScriptMethod"])
    starts = [m[0] for m in methods]
    usage = {}
    pattern = re.compile(rb"[\x48\x4C][\x8B\x8D][\x05\x0D\x15\x1D\x25\x2D\x35\x3D]", re.S)
    for name, va, vsize, raw, rsize in sections(pe):
        if name not in (".text", "il2cpp"):
            continue
        blob = pe[raw:raw + min(vsize, rsize)]
        for match in pattern.finditer(blob):
            pos = match.start()
            if pos + 7 > len(blob):
                continue
            disp = struct.unpack_from("<i", blob, pos + 3)[0]
            target = va + pos + 7 + disp
            index = slot_to_index.get(target)
            if index is None:
                continue
            rva = va + pos
            k = bisect.bisect_right(starts, rva) - 1
            owner = methods[k][1] if k >= 0 else "?"
            usage.setdefault(index, set()).add(owner)
    save_json(WORK / "literal_usage.json", {str(k): sorted(v) for k, v in sorted(usage.items())})
    print(f"{len(usage)} of {len(strings)} literals referenced")


if __name__ == "__main__":
    main()
