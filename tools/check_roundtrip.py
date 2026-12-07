"""Check that typetree read/write reproduces original bytes for text components."""
import collections

from common import BUNDLE, ENGLISH_GAME
import bundle_io


def main():
    env = bundle_io.load(ENGLISH_GAME / BUNDLE, typetrees=True)
    names = bundle_io.script_names(env)
    stats = collections.Counter()
    shown = 0
    for obj in env.objects:
        if obj.type.name != "MonoBehaviour":
            continue
        cls = bundle_io.script_of(obj, names)
        if cls not in bundle_io.TEXT_CLASSES:
            continue
        raw = obj.get_raw_data()
        tree = obj.read_typetree()
        from UnityPy.helpers import TypeTreeHelper
        from UnityPy.streams import EndianBinaryWriter
        writer = EndianBinaryWriter(endian=obj.reader.endian)
        node = obj._get_typetree_node(None)
        TypeTreeHelper.write_typetree(tree, node, writer, obj.assets_file)
        data = writer.bytes
        same = data == raw
        stats[(cls, same)] += 1
        if not same and shown < 5:
            shown += 1
            i = next((k for k in range(min(len(raw), len(data))) if raw[k] != data[k]), min(len(raw), len(data)))
            print(cls, obj.path_id, "len", len(raw), len(data), "first diff at", i)
            print("  raw ", raw[max(0, i - 16):i + 32].hex())
            print("  new ", data[max(0, i - 16):i + 32].hex())
    print(stats)


if __name__ == "__main__":
    main()
