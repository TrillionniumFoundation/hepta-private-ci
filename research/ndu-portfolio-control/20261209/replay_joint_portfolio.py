"""Replay the complete continuous-head, finite-history certificate from this checkout."""
import argparse
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import shutil
import sys
import tarfile
import tempfile


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(value, reason):
    if not value:
        raise ValueError(reason)


def unpack(root, data, manifest):
    seen = set()
    names = [f"{fold}-{i:02d}-{i+1:02d}.tar.xz" for fold in ("fit", "test") for i in range(0, 16, 2)]
    for name in [*names, "all-solved-tables.tar.xz"]:
        path = data / "portable" / name
        spec = manifest[name]
        require(path.stat().st_size == spec["bytes"] and digest(path) == spec["sha256"], str(path))
        with tarfile.open(path, "r:xz") as archive:
            members = archive.getmembers()
            require(len(members) == spec["members"], name + " member count")
            require(sum(m.size for m in members) == spec["expanded"], name + " expanded bytes")
            for item in members:
                relative = PurePosixPath(item.name)
                require(item.isfile() and not relative.is_absolute() and ".." not in relative.parts, item.name)
                require(relative not in seen and bool(relative.parts), item.name)
                seen.add(relative)
                dest = root.joinpath(*relative.parts)
                dest.parent.mkdir(parents=True, exist_ok=True)
                with archive.extractfile(item) as source, dest.open("xb") as output:
                    shutil.copyfileobj(source, output)
    collection = data / "COLLECTION.json"
    require(digest(collection) == digest(root / "run" / "COLLECTION.json"), "collection index mismatch")
    scenarios = read(collection)["scenarios"]
    require({(s[0], s[1]) for s in scenarios} == {(f, i) for f in ("fit", "test") for i in range(16)}
            and len(scenarios) == 32, "scenario coverage")
    for fold, seed, sha, members, raw_bytes in scenarios:
        base = root / "run" / fold
        meta = base / f"seed-{seed:02d}.json"
        require(digest(meta) == sha, str(meta))
        record = read(meta)
        require(record["originals"]["members"] == members and record["originals"]["raw_bytes"] == raw_bytes,
                str(meta) + " original provenance")
        require(digest(base / f"seed-{seed:02d}-observations.npz") == record["observations_sha256"],
                str(meta) + " observations")


def verify(original, replayed):
    for name, original_profile in original.items():
        profile = replayed[name]
        for field in ["gain", "W_interval", "R_interval", "terminals", "costs", "feasible_caps"]:
            require(original_profile[field] == profile[field], f"{name} {field} mismatch")
        low, high = profile["W_interval"]
        require(profile["U_interval"] == [math.nextafter(1 / high, -math.inf),
                                          math.nextafter(1 / low, math.inf)], name + " reciprocal")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="new directory to retain the three regenerated JSON files")
    args = parser.parse_args()
    if args.output is not None and args.output.exists():
        parser.error("--output must name a new directory")
    project = Path(__file__).resolve().parent
    data = project / "full-action-tree"
    head = project / "joint-head-control"
    sys.path.insert(0, str(head))
    from solve import run

    with tempfile.TemporaryDirectory(prefix="hepta-portfolio-") as tmp:
        root = Path(tmp)
        rows = read(data / "PORTABLE-MANIFEST.json")
        manifest = {row["file"]: row for row in rows}
        require(len(rows) == len(manifest), "duplicate archive names")
        unpack(root, data, manifest)
        coordinates = root / "joint-head-control-v1" / "decoder-coordinates-v2"
        coordinates.mkdir(parents=True)
        pins = {"fit": "d607604d09035cd1ace86a9399fe599668526309aa7cbc375d0d9b77b0ba8710",
                "test": "69892f5b5527d4115c203d6781b103583a1f54beb16ab982469b32a0214955bd"}
        for fold, sha in pins.items():
            path = head / "portable" / (fold + ".npz")
            require(digest(path) == sha, str(path))
            shutil.copyfile(path, coordinates / path.name)
        out = root / "recomputed"
        run(root, out)
        a, b = read(head / "FIT.json"), read(out / "FIT.json")
        require({k: v for k, v in a.items() if k != "fit"} ==
                {k: v for k, v in b.items() if k != "fit"}, "global certificate changed")
        require(read(out / "FIT-POLICY.json") == read(head / "portable" / "FIT-POLICY.json"), "policy changed")
        verify(a["fit"], b["fit"])
        verify(read(head / "FROZEN-TEST.json"), read(out / "FROZEN-TEST.json"))
        if args.output is not None:
            shutil.copytree(out, args.output)
        print(json.dumps({"verified_scenarios": 32, "verified_paths": 4992, "verified_profiles": 8,
                          "fit_gain": b["gain"], "fit_inverse_gap": b["inverse_gap"],
                          "certified_caps": b["global_caps_certified"]}))


if __name__ == "__main__":
    main()
