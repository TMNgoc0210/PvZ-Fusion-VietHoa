"""Extract every English source needed for translation from EnglishGame into work/."""
from common import BUNDLE, ENGLISH_GAME, WORK, save_json
import bundle_io


def main():
    env = bundle_io.load(ENGLISH_GAME / BUNDLE, typetrees=True)
    names = bundle_io.script_names(env)
    statics, objects, assets = [], set(), {}
    for obj in env.objects:
        kind = obj.type.name
        if kind == "GameObject":
            objects.add(obj.read().m_Name)
        elif kind == "TextAsset":
            asset = obj.read()
            try:
                assets[f"{obj.path_id}"] = {"name": asset.m_Name, "text": bundle_io.decode_script(asset)}
            except UnicodeDecodeError:
                pass
        elif kind == "MonoBehaviour":
            cls = bundle_io.script_of(obj, names)
            if cls in bundle_io.TEXT_CLASSES:
                tree = obj.read_typetree()
                text = tree.get(bundle_io.text_field(cls))
                if isinstance(text, str) and text.strip():
                    statics.append({"file": obj.assets_file.name, "id": obj.path_id, "cls": cls, "text": text})
    save_json(WORK / "static_texts.json", statics)
    save_json(WORK / "gameobject_names.json", sorted(objects))
    save_json(WORK / "text_assets.json", assets)
    print(f"{len(statics)} static texts, {len(objects)} object names, {len(assets)} text assets")


if __name__ == "__main__":
    main()
