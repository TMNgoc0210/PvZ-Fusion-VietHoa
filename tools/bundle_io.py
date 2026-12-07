"""UnityPy helpers for the English-patched 4.2 bundle."""
from common import DUMPER

import UnityPy  # noqa: E402
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator  # noqa: E402

UNITY_VERSION = "2022.3.62f1"
TEXT_CLASSES = ("TextMeshProUGUI", "TextMeshPro", "Text")
# Unity legacy Font objects whose TTF data the English patch replaced with the PvZ2 font.
# All TMP font assets of the game are dynamic and render from these fonts.
PVZ2_FONTS = (8658, 8659, 8661, 8663)


def load(path, typetrees=False):
    env = UnityPy.load(str(path))
    if typetrees:
        generator = TypeTreeGenerator(UNITY_VERSION)
        generator.load_local_dll_folder(str(DUMPER / "DummyDll"))
        env.typetree_generator = generator
    return env


def script_names(env):
    names = {}
    for obj in env.objects:
        if obj.type.name == "MonoScript":
            script = obj.read()
            names[(obj.assets_file.name, obj.path_id)] = script.m_ClassName
    return names


def script_of(obj, names):
    reader = obj.reader
    reader.Position = obj.byte_start
    reader.read_int()
    reader.read_long()
    reader.read_boolean()
    reader.align_stream()
    file_id = reader.read_int()
    path_id = reader.read_long()
    assets = obj.assets_file
    file_name = assets.name if file_id == 0 else assets.externals[file_id - 1].path.split("/")[-1]
    return names.get((file_name, path_id))


def text_field(class_name):
    return "m_Text" if class_name == "Text" else "m_text"


def text_assets(env):
    for obj in env.objects:
        if obj.type.name == "TextAsset":
            yield obj


def decode_script(asset):
    script = asset.m_Script
    if isinstance(script, bytes):
        return script.decode("utf-8-sig")
    return script.encode("utf-8", "surrogateescape").decode("utf-8-sig")
