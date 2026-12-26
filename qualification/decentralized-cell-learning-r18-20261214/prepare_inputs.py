"""Materialize the frozen offline layout without rewriting any prior manifest."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

FAST = "aef4124d487bc436b051826ed039d9c39418b7401e8bf15a278b6e78363e1145"
DIRECT = "ed73d142b31cbc882d639dbeabc4e4ebe7a0f18e3b6f054df92e777386298cd4"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def checked(path, expected):
    raw = path.read_bytes()
    require(digest(raw) == expected, "frozen input identity: " + str(path))
    return raw


def fast_path(fast, name):
    staged = fast / name
    if staged.is_file():
        return staged
    qualification = fast.parent.parent
    r16 = qualification / "decentralized-cell-learning-r16-20261213/residual"
    if name == "inputs/cases.npz":
        return qualification / "decentralized-cell-learning-r13-20261212/wsp/cases.npz"
    if name == "inherited/r15_replay.py":
        return qualification / "decentralized-cell-learning-r15-20261213/recursive/replay.py"
    if name.startswith("inherited/"):
        tail = name.split("/", 1)[1]
        path = r16 / tail
        return r16 / "replay.py" if tail == "r16_replay.py" and not path.is_file() else path
    if name.startswith("expected/"):
        tail = name.split("/", 1)[1]
        path = r16 / "results" / tail
        return r16 / "results/results.json" if tail == "r16_results.json" and not path.is_file() else path
    return staged


def collect(fast, direct):
    fast_raw = checked(fast / "FROZEN_IMPLEMENTATION.json", FAST)
    direct_raw = checked(direct / "FROZEN_DIRECT.json", DIRECT)
    fm, dm = json.loads(fast_raw), json.loads(direct_raw)
    require(dm["fast_manifest_sha256"] == FAST, "manifest ancestry")
    direct_sources = {"PROTOCOL.md", "run.py", "direct_guard.py", "test_direct.py"}
    expected_names = {"fast/" + n for n in fm["files"]} | {"fast/FROZEN_IMPLEMENTATION.json"}
    expected_names |= {"direct/" + n for n in direct_sources}
    require(set(dm["files"]) == expected_names, "complete input member set")
    payload, origins = {}, {}
    for name, expected in dm["files"].items():
        parts = name.split("/")
        require(parts[0] in ("fast", "direct") and all(p and p not in (".", "..") for p in parts),
                "relative input member required")
        prefix, relative = name.split("/", 1)
        path = fast_path(fast, relative) if prefix == "fast" else direct / relative
        raw = checked(path, expected)
        if prefix == "fast" and relative != "FROZEN_IMPLEMENTATION.json":
            require(fm["files"][relative] == expected, "nested manifest identity")
        payload[name] = raw
        origins[name] = str(path)
    payload["FROZEN_DIRECT.json"] = direct_raw
    return payload, origins


def materialize(fast, direct, output):
    require(not output.exists() and not output.is_symlink(), "create-only output directory")
    payload, origins = collect(fast.resolve(), direct.resolve())
    # Complete validation precedes all output writes. A filesystem failure may
    # still leave a partial directory; it receives no success receipt.
    output.mkdir(parents=True)
    for name, raw in payload.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
    alias = output / "direct/FROZEN_DIRECT.json"
    with alias.open("xb") as stream:
        stream.write(payload["FROZEN_DIRECT.json"])
    archive_path = output / "direct_inputs.zip"
    with zipfile.ZipFile(archive_path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, raw in sorted(payload.items()):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    files = {name: {"bytes": len(raw), "sha256": digest(raw)} for name, raw in payload.items()}
    files["direct/FROZEN_DIRECT.json"] = files["FROZEN_DIRECT.json"]
    for name, identity in files.items():
        raw = (output / name).read_bytes()
        require(len(raw) == identity["bytes"] and digest(raw) == identity["sha256"], "output readback: " + name)
    receipt = dict(schema="r18-frozen-input-layout-v1", complete=True, files=files,
        source_paths=origins, fast_manifest_sha256=FAST, direct_manifest_sha256=DIRECT,
        direct_manifest_alias="direct/FROZEN_DIRECT.json", input_archive_sha256=digest(archive_path.read_bytes()),
        input_archive_bytes=archive_path.stat().st_size, archive_members=sorted(payload),
        source_manifests_rewritten=False, experiments_executed=0)
    with (output / "PREPARATION.json").open("x") as stream:
        json.dump(receipt, stream, ensure_ascii=False, indent=2, sort_keys=True)
        stream.write("\n")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fast", type=Path, required=True)
    parser.add_argument("--direct", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = materialize(args.fast, args.direct, args.output)
    print(json.dumps(dict(complete=result["complete"], files=len(result["files"]),
                         input_archive_sha256=result["input_archive_sha256"], output=str(args.output))))
