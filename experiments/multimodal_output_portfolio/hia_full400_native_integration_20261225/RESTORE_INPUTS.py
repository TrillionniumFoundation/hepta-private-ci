"""Post-execution archive restoration only; no model or native imports."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile

HERE = Path(__file__).resolve().parent
CLOSURE_SHA = "dabd78d6b1fe55c0f56210396271f54b8b3b01a09074e126e075e7b4c111b269"
INPUT_MANIFEST_SHA = "87ab05646f845d86e59c2d9ba81501fd25d0257084a749afdeaead48079d74d4"
SOURCES = {
    "full400_integration_v1": "9d41e644e3d59f91777abde050b90276221fc4979f2673f5caa42974a2c12427",
    "full400_integration_v2": "8a86fc814bb83cfd71b7989d3a517eb42281aef827a2d23b7b59c748d5c9d56b",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    archive_path = HERE / "frozen_inputs/weighted_floor_complete_recovery_v2.zip"
    if sha(archive_path.read_bytes()) != CLOSURE_SHA:
        raise ValueError("The shared retained model archive differs")
    with zipfile.ZipFile(archive_path) as archive:
        for version, source_sha in SOURCES.items():
            directory = HERE / version
            if sha((directory / "SOURCE_MANIFEST.json").read_bytes()) != source_sha:
                raise ValueError("A frozen version source manifest differs")
            manifest_raw = (directory / "INPUT_MANIFEST.json").read_bytes()
            if sha(manifest_raw) != INPUT_MANIFEST_SHA:
                raise ValueError("The shared input contract differs")
            for name, row in json.loads(manifest_raw)["files"].items():
                path = PurePosixPath(name)
                if path.is_absolute() or ".." in path.parts or "\\" in name or path.parts[0] != "inputs":
                    raise ValueError("Unsafe input path")
                if name.startswith("inputs/reference/"):
                    raw = archive.read(name[len("inputs/reference/"):])
                else:
                    raw = (HERE / "frozen_inputs/native" / path.name).read_bytes()
                if len(raw) != row["bytes"] or sha(raw) != row["sha256"]:
                    raise ValueError("An input payload differs: " + name)
                target = directory / name
                if target.exists():
                    if target.read_bytes() != raw:
                        raise ValueError("Refusing to overwrite a different existing input: " + str(target))
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as stream:
                    stream.write(raw)
    print(json.dumps({"versions": list(SOURCES), "inputs_per_version": 138,
                      "model_or_elf_executed": False}, indent=2))


if __name__ == "__main__":
    main()
