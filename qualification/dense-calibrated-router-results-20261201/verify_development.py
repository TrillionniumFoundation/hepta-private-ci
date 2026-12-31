"""Read-only verification of the original development publication; no model execution."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "ci-development-46567461580-1.zip"
ZIP_SHA = "1f71716ad17bcb2aa1357fde7466d8c96421e5ce011d05fd183a8432dee1f649"
SELECTED_SHA = "e6dac557c9d1bdc892b512dfe972ba95a754ce2bd006f98ac6de3caffe91992f"
MANIFEST_SHA = "f18591234771af307e0ea6fd7e379db13b3e4af01d942e30f104b387d21889fc"
ELF_SHA = "acc69d9d3eef03a0f8150ee3770c4cc0b6a9437ece4bded367d7a2747e455eaa"
PREFIX = "hepta-calibrated-development/development/"

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def pairs(items):
    out = {}
    for key, value in items:
        require(key not in out, "duplicate JSON key")
        out[key] = value
    return out

def read_json(raw):
    return json.loads(raw, object_pairs_hook=pairs)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    args = parser.parse_args()
    raw = args.archive.read_bytes()
    require(len(raw) == 1422110 and digest(raw) == ZIP_SHA, "complete original ZIP identity")
    with zipfile.ZipFile(args.archive) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)) == 73, "original member count/uniqueness")
        for name in names:
            path = Path(name)
            require(not path.is_absolute() and ".." not in path.parts, "member path")
        coverage = {}
        for prefix in ("hepta-calibrated-development", PREFIX.rstrip("/")):
            manifest_raw = archive.read(prefix + "/MANIFEST.json")
            manifest = read_json(manifest_raw)
            for name, pin in manifest.items():
                data = archive.read(prefix + "/" + name)
                require(len(data) == pin["bytes"] and digest(data) == pin["sha256"],
                        "archive manifest entry: " + name)
            present = {name for name in names if name.startswith(prefix + "/")}
            expected = {prefix + "/" + name for name in manifest} | {prefix + "/MANIFEST.json"}
            uncovered, missing = present - expected, expected - present
            if prefix == PREFIX.rstrip("/"):
                require(not uncovered and not missing and len(manifest) == 31,
                        "complete selection manifest coverage")
                require(digest(manifest_raw) == MANIFEST_SHA, "selected manifest identity")
            else:
                require(uncovered == {PREFIX + "MANIFEST.json"} and not missing and len(manifest) == 64,
                        "preserve the original documented outer-manifest omission")
            coverage[prefix] = dict(entries=len(manifest), uncovered=sorted(uncovered), missing=sorted(missing))
        selection = ROOT / "development"
        local = set()
        for path in selection.rglob("*"):
            require(not path.is_symlink(), "publication symlink")
            if path.is_file():
                relative = path.relative_to(selection).as_posix()
                local.add(relative)
                require(path.read_bytes() == archive.read(PREFIX + relative), "publication bytes: " + relative)
        expected = {name[len(PREFIX):] for name in names if name.startswith(PREFIX)}
        require(local == expected and len(local) == 32, "complete published selection directory")
        selected_raw = (selection / "SELECTED.json").read_bytes()
        selected = read_json(selected_raw)
        require(digest(selected_raw) == SELECTED_SHA, "selected identity")
        require(selected["candidate"] == "1/full" and selected["threshold_q24"] == -541442,
                "frozen selected candidate")
        require(selected["native_source_commit"] == "30d4f13e517ffad9e72efd46b8f63c6517e74250",
                "qualified source")
        require(selected["final_loaded"] is False and selected["final_scored"] is False,
                "development-only evidence")
        elf = archive.read("hepta-calibrated-development-preparation/native/digits_kernel_router")
        require(len(elf) == 4338536 and digest(elf) == ELF_SHA == selected["native_binary_sha256"],
                "actual qualified ELF")
        for name, pin in selected["model_sha256"].items():
            require(digest((selection / "selected" / (name + ".json")).read_bytes()) == pin,
                    "model identity: " + name)
        for name in ("FINAL_DIFF.patch", "INDEX_DIFF.patch", "FINAL_STATUS.bin"):
            require(archive.read("hepta-calibrated-development/" + name) == b"", "qualified source changed")
    print(json.dumps(dict(status="verified", selection_files=len(local), archive_members=73,
        original_manifest_coverage=coverage, selected_sha256=SELECTED_SHA,
        native_binary_sha256=ELF_SHA, final_inputs_opened=False, native_executions=0), sort_keys=True))

if __name__ == "__main__":
    main()
