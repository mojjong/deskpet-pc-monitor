"""Copy upstream license/notice files from the exact restored NuGet packages."""
from pathlib import Path
import json
import shutil

root = Path(__file__).resolve().parents[1]
assets = json.loads((root/"sensor/obj/project.assets.json").read_text(encoding="utf-8-sig"))
dest = root/"build/sensors/licenses/nuget"
for key, meta in assets["libraries"].items():
    if meta.get("type") != "package":
        continue
    folder = next((Path(p)/meta["path"] for p in assets["packageFolders"] if (Path(p)/meta["path"]).is_dir()), None)
    if folder is None:
        raise SystemExit(f"Missing restored package {key}")
    for candidate in folder.rglob("*"):
        if not candidate.is_file():
            continue
        name = candidate.name.lower()
        if name.endswith(".nuspec") or any(x in name for x in ("license","notice","copying","copyright")):
            target = dest / key.replace("/","-") / candidate.relative_to(folder)
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(candidate,target)
