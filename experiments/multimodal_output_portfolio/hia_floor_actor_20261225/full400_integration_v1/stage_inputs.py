"""Copy the two already retained public inputs; never import a model or ELF."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile

CLOSURE_SHA = "dabd78d6b1fe55c0f56210396271f54b8b3b01a09074e126e075e7b4c111b269"
HIA_INPUTS = {
    "floor_actor_contract.py": ("floor_actor_contract.py",
        "c68dca1e4d60e4be41e6486312ba498fd95bba3fc7b2e504bd23db4a236f2331"),
    "CONTRACT.json": ("HIA_CONTRACT.json",
        "bcc7d64335d5e04c611b53180d6ec51e03be0b427b3d270b5362a65e720fa823"),
    "results/retained/native.so": ("native.so",
        "d9b37062138dd78386e7f3983b18e1a0b6f4a8992ceea401a18d38dc6512ea68"),
    "results/retained/build.json": ("HIA_BUILD.json",
        "3f5bc473a9b2fe4ccc865474534cfafeb4bd72f5fe045774ef0df51fd721fe78"),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--closure", type=Path, required=True)
    parser.add_argument("--hia-v2", type=Path, required=True)
    options = parser.parse_args()
    here = Path(__file__).resolve().parent
    destination = here / "inputs"
    if destination.exists() or (here / "INPUT_MANIFEST.json").exists():
        raise ValueError("Staging already exists; inspect its original identity instead of overwriting")
    if sha(options.closure.read_bytes()) != CLOSURE_SHA:
        raise ValueError("The retained full400 public closure differs")
    copies = {}
    for name, (target, expected) in HIA_INPUTS.items():
        raw = (options.hia_v2 / name).read_bytes()
        if sha(raw) != expected:
            raise ValueError("The already qualified HIA input differs: " + name)
        copies[target] = raw
    with zipfile.ZipFile(options.closure) as archive:
        names = [item.filename for item in archive.infolist() if not item.is_dir()]
        if len(names) != len(set(names)):
            raise ValueError("Duplicate archive members are not admitted")
        for name in names:
            path = PurePosixPath(name)
            if path.is_absolute() or ".." in path.parts or "\\" in name:
                raise ValueError("Unsafe archive member")
        destination.mkdir()
        for name in names:
            target = destination / "reference" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(name))
    for name, raw in copies.items():
        (destination / name).write_bytes(raw)
    files = {
        str(path.relative_to(here)): {"bytes": path.stat().st_size, "sha256": sha(path.read_bytes())}
        for path in sorted(destination.rglob("*")) if path.is_file()
    }
    receipt = {
        "schema": "hepta.hia.full400.input-staging.v1",
        "closure_archive_sha256": CLOSURE_SHA,
        "closure_archive_bytes": options.closure.stat().st_size,
        "source_commit": "8f2a8e11a1ccb1fcbb25c561d0cd15ae75a4779e",
        "files": files,
        "model_or_native_code_executed": False,
        "originals_changed": False,
    }
    (here / "INPUT_MANIFEST.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"files": len(files), "bytes": sum(v["bytes"] for v in files.values()),
                      "input_manifest_sha256": sha((here / "INPUT_MANIFEST.json").read_bytes()),
                      "model_or_native_code_executed": False}, indent=2))


if __name__ == "__main__":
    main()
