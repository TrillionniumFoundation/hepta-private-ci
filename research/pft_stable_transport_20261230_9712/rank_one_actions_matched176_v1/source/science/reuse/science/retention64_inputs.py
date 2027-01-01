"""Fixed new-retention64 admission; stdlib only, no model or token operations."""
import hashlib
import json
import os
from pathlib import Path
import stat

ROWS = (0, 2502, 4797)
V, D = 50304, 128
ASSETS = {
    "model": {"bytes": 28143920, "sha256": "116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1"},
    "tokenizer": {"bytes": 2114042, "sha256": "870f4e2baa6b683221fa52004d5d6f40ab8c9d31961617304b78c910c2c3caf2"},
    "tokenizer_config": {"bytes": 4834, "sha256": "eee017c5bd133137f45907bd0a6e781e2ccd1a533734b7ed2a2f2f4446659809"},
    "candidate_rows": {"bytes": 1536, "sha256": "3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7"},
}
DATA = {
    "data/NEW_RETENTION64_PROMPTS_V1.json": {"bytes": 15339, "sha256": "88d25dcc64f5c14b630909019183a021a46d46b4480c5dd50bb31ea94d72ba6f"},
    "data/PRIOR_EXPOSURE_V1.json": {"bytes": 61171, "sha256": "129c098669c830719bbe60061d9e350b7b48185c6faf2b318a706c9ea3b901d4"},
    "data/MODEL_CONTEXT_V1.json": {"bytes": 37753, "sha256": "05ab7e6f7d193a83e745583d955a3025263548053a8d7b034009fe78df9891ec"},
}


def require(value, code):
    if not value:
        raise ValueError(code)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def parse(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(type(key) is str and key not in result, "DUPLICATE_JSON_KEY")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: require(False, "NONFINITE_JSON"))


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False,
                       allow_nan=False) + "\n").encode("utf-8")


def bump(counts, key, number=1):
    counts[key] = counts.get(key, 0) + number


def read_bound(path, pin, counts, cap=33554432):
    require(type(pin) is dict and set(pin) == {"bytes", "sha256"} and
            type(pin["bytes"]) is int and 0 <= pin["bytes"] <= cap and
            type(pin["sha256"]) is str and len(pin["sha256"]) == 64 and
            all(c in "0123456789abcdef" for c in pin["sha256"]), "INPUT_PIN")
    path = Path(path)
    require(path.is_absolute() and path.resolve() == path, "CANONICAL_INPUT_PATH")
    bump(counts, "opens_attempted")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    bump(counts, "opens_returned")
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_size == pin["bytes"], "INPUT_TYPE_SIZE")
        bump(counts, "reads_attempted")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(pin["bytes"] + 1)
            bump(counts, "reads_returned")
            bump(counts, "bytes_returned", len(raw))
        after = os.fstat(fd)
        key = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        require(key(before) == key(after), "INPUT_CHANGED_DURING_READ")
        bump(counts, "hashes_attempted")
        actual = identity(raw)
        bump(counts, "hashes_returned")
        require(actual == pin, "INPUT_IDENTITY")
        bump(counts, "reads_validated")
        return raw
    finally:
        bump(counts, "closes_attempted")
        os.close(fd)
        bump(counts, "closes_returned")


def write_bound(path, value, counts, cap=1048576):
    raw = encoded(value)
    require(len(raw) <= cap, "JSON_OUTPUT_CAP")
    bump(counts, "writes_attempted")
    with Path(path).open("xb") as stream:
        n = stream.write(raw)
        bump(counts, "bytes_written_returned", n)
        require(n == len(raw), "SHORT_OUTPUT_WRITE")
        stream.flush()
        os.fsync(stream.fileno())
    bump(counts, "writes_completed")
    return {"path": Path(path).name, **identity(raw)}


def read_freeze(source, freeze_sha, counts):
    path = source / "SOURCE_FREEZE_V1.json"
    require(path.is_file() and not path.is_symlink(), "FREEZE_FILE")
    n = path.stat().st_size
    raw = read_bound(path, {"bytes": n, "sha256": freeze_sha}, counts, 65536)
    freeze = parse(raw)
    require(set(freeze) == {"schema", "files"} and
            freeze["schema"] == "pft.joint76.retention64.source-freeze.v1" and
            type(freeze["files"]) is dict and 1 <= len(freeze["files"]) <= 32,
            "SOURCE_FREEZE_SCHEMA")
    return freeze


def verify_sources(source, freeze, counts):
    expected = set(freeze["files"]) | {"SOURCE_FREEZE_V1.json"}
    for rel in expected:
        p = Path(rel)
        require(type(rel) is str and not p.is_absolute() and ".." not in p.parts and
                str(p) == rel and "\\" not in rel, "SOURCE_RELATIVE")
    allowed_dirs = {str(parent) for rel in expected for parent in Path(rel).parents if str(parent) != "."}
    found, stack, entries = set(), [source], 0
    while stack:
        folder = stack.pop()
        with os.scandir(folder) as scan:
            for item in scan:
                entries += 1
                require(entries <= 96 and not item.is_symlink(), "SOURCE_ROSTER_BOUND")
                p = Path(item.path)
                if item.is_dir(follow_symlinks=False):
                    require(str(p.relative_to(source)) in allowed_dirs, "SOURCE_DIRECTORY_ROSTER")
                    stack.append(p)
                else:
                    require(item.is_file(follow_symlinks=False), "SOURCE_REGULAR_FILES")
                    found.add(str(p.relative_to(source)))
    require(found == expected, "SOURCE_ROSTER")
    result = {}
    for rel in sorted(freeze["files"]):
        result[rel] = identity(read_bound(source / rel, freeze["files"][rel], counts, 262144))
    return result


def load_contract(source, paths_file, paths_sha, freeze_sha, result):
    counts = result["io"]
    freeze = read_freeze(source, freeze_sha, counts)
    result["source_before"] = verify_sources(source, freeze, counts)
    protocol = parse(read_bound(source / "PROTOCOL_V1.json", freeze["files"]["PROTOCOL_V1.json"], counts, 65536))
    require(protocol["schema"] == "pft.joint76.retention64.protocol.v1" and
            protocol["assets"] == ASSETS and protocol["data"] == DATA and
            protocol["limits"]["forwards"] == 128 and protocol["limits"]["paired_positions"] == 4096,
            "FIXED_PROTOCOL")
    paths_file = Path(paths_file)
    require(paths_file.is_absolute() and paths_file.resolve() == paths_file and
            paths_file.is_file() and not paths_file.is_symlink(), "PATHS_FILE")
    raw_paths = read_bound(paths_file, {"bytes": paths_file.stat().st_size, "sha256": paths_sha}, counts, 65536)
    path_map = parse(raw_paths)
    require(set(path_map) == set(ASSETS) and all(type(v) is str for v in path_map.values()), "ASSET_PATHS")
    paths = {key: Path(value) for key, value in path_map.items()}
    require(len(set(paths.values())) == 4, "ASSET_PATH_ALIAS")
    retained, before = {}, {}
    result["input_before"] = before
    for name, pin in ASSETS.items():
        data = read_bound(paths[name], pin, counts)
        before[name] = identity(data)
        if name in ("candidate_rows", "tokenizer_config"):
            retained[name] = data
    result["input_before"] = before
    result["input_paths_identity"] = identity(raw_paths)
    data = {name: parse(read_bound(source / name, pin, counts, 131072)) for name, pin in DATA.items()}
    fixture = data["data/NEW_RETENTION64_PROMPTS_V1.json"]
    exposure = data["data/PRIOR_EXPOSURE_V1.json"]
    context = data["data/MODEL_CONTEXT_V1.json"]
    require(fixture["prefix_count"] == 64 and fixture["candidate_frozen_before_fixture"] == ASSETS["candidate_rows"] and
            len(fixture["prefixes"]) == 64 and len({r["id"] for r in fixture["prefixes"]}) == 64 and
            len({r["text"] for r in fixture["prefixes"]}) == 64, "FIXED_NEW_FIXTURE")
    require(exposure["record_count"] == 240 and len(exposure["records"]) == 240 and
            exposure["unique_token_sequence_count"] == 76, "PRIOR_EXPOSURE")
    require(context["candidate_rows"] == ASSETS["candidate_rows"] and
            context["parent_checkpoint"] == ASSETS["model"] and context["edited_rows"] == list(ROWS) and
            len(context["parent_parameter_state"]) == 76 and
            len(context["installed_candidate_parameter_state"]) == 76, "MODEL_CONTEXT")
    result["metadata_admission_completed_before_numeric_imports"] = True
    return protocol, freeze, paths, retained, fixture, exposure, context
