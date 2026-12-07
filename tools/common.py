"""Shared paths and helpers for the Vietnamese patch build."""
import hashlib
import json
import struct
import sys
from pathlib import Path

PATCH = Path(__file__).resolve().parents[1]
WORKSPACE = PATCH.parent
ULTIMATE = WORKSPACE / "PVZ_FUSION_ULTIMATE"
ENGLISH_GAME = WORKSPACE / "PVZ_FUSION_ENGLISH_PATCH" / "EnglishGame"
CHINESE_FILES = WORKSPACE / "PVZ_FUSION_ENGLISH_PATCH" / "OriginalFiles"
DUMPER = ULTIMATE / "Tools" / "Il2CppDumper"
TRANSLATIONS = PATCH / "translations"
WORK = PATCH / "work"

METADATA = "PlantsVsZombiesRH_Data/il2cpp_data/Metadata/global-metadata.dat"
BUNDLE = "PlantsVsZombiesRH_Data/data.unity3d"

sys.path.insert(0, str(PATCH / "tools" / "deps"))
sys.path.insert(0, str(ULTIMATE / "Tools" / "python-deps"))


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def metadata_header(data):
    magic, version, table, size, payload, length = struct.unpack_from("<6I", data)
    if (magic, version) != (0xFAB11BAF, 31) or size % 8 or table + size > len(data) or payload + length > len(data):
        raise ValueError("Unsupported metadata layout")
    return table, size, payload, length


def read_literals(data):
    table, size, payload, length = metadata_header(data)
    result = []
    for count, offset in struct.iter_unpack("<II", data[table:table + size]):
        if offset + count > length:
            raise ValueError("Invalid literal boundary")
        result.append(data[payload + offset:payload + offset + count].decode("utf-8", "surrogateescape"))
    return result


def write_literals(data, replacements):
    """Return metadata bytes where literal index -> new text; appends a new string pool."""
    table, _, payload, length = metadata_header(data)
    patched = bytearray(data)
    pool = bytearray(data[payload:payload + length])
    for index, text in sorted(replacements.items()):
        encoded = text.encode("utf-8")
        struct.pack_into("<II", patched, table + index * 8, len(encoded), len(pool))
        pool.extend(encoded)
    patched.extend(b"\0" * (-len(patched) % 16))
    struct.pack_into("<II", patched, 16, len(patched), len(pool))
    patched.extend(pool)
    return bytes(patched)


def load_json(path, default=None):
    path = Path(path)
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save_json(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
