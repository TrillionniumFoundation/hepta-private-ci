"""Nest the verified R17 offline inputs with the frozen direct-candidate runner."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

HERE = Path(__file__).resolve().parent
FAST_MANIFEST = "aef4124d487bc436b051826ed039d9c39418b7401e8bf15a278b6e78363e1145"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=HERE / "cloud_bundle.zip")
    args = parser.parse_args()
    digest = lambda value: hashlib.sha256(value).hexdigest()
    with zipfile.ZipFile(args.base) as archive:
        data = archive.read("FROZEN_IMPLEMENTATION.json")
        if digest(data) != FAST_MANIFEST:
            raise ValueError("wrong frozen fast manifest")
        expected = json.loads(data)["files"]
        if set(archive.namelist()) != set(expected) | {"FROZEN_IMPLEMENTATION.json"}:
            raise ValueError("unexpected base archive members")
        content = {name: archive.read(name) for name in archive.namelist()}
        for name, sha in expected.items():
            if digest(content[name]) != sha:
                raise ValueError("base file mismatch: " + name)
    files = {"fast/" + name: data for name, data in content.items()}
    for name in ["PROTOCOL.md", "run.py", "direct_guard.py", "test_direct.py"]:
        files["direct/" + name] = (HERE / name).read_bytes()
    manifest = dict(schema="hepta-r17-direct-offline-inputs-v1", fast_manifest_sha256=FAST_MANIFEST,
                    entrypoint="python direct/run.py --mode full --output results",
                    network_required=False, cpu_task_budget_seconds=600,
                    files={name: digest(data) for name, data in files.items()})
    raw = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    (HERE / "FROZEN_DIRECT.json").write_bytes(raw)
    with zipfile.ZipFile(args.output, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
        archive.writestr("FROZEN_DIRECT.json", raw)
    print(json.dumps(dict(path=str(args.output), bytes=args.output.stat().st_size,
                          sha256=digest(args.output.read_bytes()), manifest_sha256=digest(raw), files=len(files)), sort_keys=True))


if __name__ == "__main__":
    main()
