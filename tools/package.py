"""Build the public release: one installer EXE that contains only deltas (no game data).

    python package.py              -> release/PvZ_Fusion_4.2_VietHoa_v<ver>_Setup.exe (+ .sha256, HUONG_DAN)
    python package.py --full-game  -> also release/PVZ_Fusion_4.2_TiengViet/ (complete game, local use only)

Inputs: work/build (output of build.py), the English Hotfix 4 game and the Chinese 4.2 originals.
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import delta
from common import BUNDLE, CHINESE_FILES, ENGLISH_GAME, METADATA, PATCH, WORK, load_json, sha256

RELEASE = PATCH / "release"
DELTAS = WORK / "delta"
CSC = Path(r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe")
SOURCE = PATCH / "tools" / "installer" / "CaiDatVietHoa.cs"


def version():
    return re.search(r'Version = "([\d.]+)"', SOURCE.read_text(encoding="utf-8-sig")).group(1)


def make_deltas(build):
    DELTAS.mkdir(parents=True, exist_ok=True)
    for prefix, base in (("en", ENGLISH_GAME), ("cn", CHINESE_FILES)):
        for kind, rel, name in (("bundle", BUNDLE, "data.unity3d"), ("metadata", METADATA, "global-metadata.dat")):
            out = DELTAS / f"{prefix}_{kind}.vhd"
            if not out.exists():
                delta.make(base / rel, build / name, out)
            if not delta.verify(base / rel, out, build / name):
                raise ValueError(f"delta check failed: {out.name}")


def compile_installer(target, manifest):
    resources = [f"/resource:{manifest},vietnamese-manifest.json"]
    resources += [f"/resource:{p},{p.name}" for p in sorted(DELTAS.glob("*.vhd"))]
    subprocess.run([str(CSC), "/nologo", "/target:exe", "/platform:anycpu", "/codepage:65001", "/optimize+",
                    "/r:System.Windows.Forms.dll", f"/out:{target}", *resources, str(SOURCE)], check=True)


def main():
    build = WORK / "build"
    manifest_path = build / "vietnamese-manifest.json"
    manifest = load_json(manifest_path)
    expected = {row["path"]: row["vietnamese"] for row in manifest["files"]}
    for rel, name in ((BUNDLE, "data.unity3d"), (METADATA, "global-metadata.dat")):
        if sha256(build / name) != expected[rel]:
            raise ValueError(f"work/build/{name} does not match the manifest")
    make_deltas(build)
    ver = version()
    RELEASE.mkdir(exist_ok=True)
    exe = RELEASE / f"PvZ_Fusion_4.2_VietHoa_v{ver}_Setup.exe"
    compile_installer(exe, manifest_path)
    (RELEASE / (exe.name + ".sha256")).write_text(f"{sha256(exe).upper()}  {exe.name}\n", encoding="ascii")
    shutil.copy2(PATCH / "docs" / "HUONG_DAN_CAI_DAT.txt", RELEASE / "HUONG_DAN_CAI_DAT.txt")
    print(f"Installer: {exe} ({exe.stat().st_size} bytes)")

    if "--full-game" in sys.argv:
        game, out = PATCH / "VietnameseGame", RELEASE / "PVZ_Fusion_4.2_TiengViet"
        for rel, digest in expected.items():
            if sha256(game / rel) != digest:
                raise ValueError(f"VietnameseGame/{rel} does not match the manifest")
        if out.exists():
            shutil.rmtree(out)
        shutil.copytree(game, out)
        shutil.copy2(PATCH / "docs" / "DOC_TRUOC_KHI_CHOI.txt", out / "DOC_TRUOC_KHI_CHOI.txt")
        print(f"Full game (local use only, do not publish): {out}")


if __name__ == "__main__":
    main()
