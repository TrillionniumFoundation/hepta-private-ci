"""Standard-library constants and create-only evidence I/O; no scientific import."""
import hashlib
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCES = ("common.py", "fraction_grid.py", "extract_sampler.py", "spy.py",
    "torch_cases.py", "torch_checks.py", "run_contract.py", "outer.py",
    "identity.py", "freeze_identity_only.py", "PROTOCOL_ZH.md", "ENVIRONMENT_BINDING.json")
THREADS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")
PLAN = dict(fraction_cases=36, fraction_atoms=144, selectors=3,
    torch_cases=9, sample_method_calls=8, standalone_sample_tokens_calls=1,
    expected_spy_forwards=14, spy_forward_hard_limit=25,
    maximum_batch=2, maximum_sequence=6, vocabulary=3,
    mask_token_id=2, boa_token_id=151684, training_updates=0,
    real_model_forwards=0, data_rows=0, inner_wait_seconds=180,
    supervisor_seconds=300, seed_base=2026122100)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "Regular unlinked file: " + str(path))
    digest, size = hashlib.sha256(), 0
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1 << 20), b""):
            size += len(chunk)
            digest.update(chunk)
    return dict(bytes=size, sha256=digest.hexdigest())


def read_json(path):
    return json.loads(Path(path).read_bytes())


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as output:
        json.dump(value, output, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)
        output.write("\n")
        output.flush()
        os.fsync(output.fileno())


def save_manifest(directory, complete):
    directory = Path(directory)
    require(not (directory / "MANIFEST.json").exists(), "Create-only manifest")
    files = {}
    for path in sorted(directory.rglob("*")):
        require(not path.is_symlink(), "No linked artifact members")
        if path.is_file():
            files[path.relative_to(directory).as_posix()] = identity(path)
        else:
            require(path.is_dir(), "Only ordinary files/directories")
    write_json(directory / "MANIFEST.json", dict(output_complete=complete, files=files))
    return identity(directory / "MANIFEST.json")


def manifest_gate(directory):
    directory = Path(directory)
    manifest = read_json(directory / "MANIFEST.json")
    require(manifest["output_complete"] is True and "MANIFEST.json" not in manifest["files"],
            "A closed manifest excludes itself")
    observed = {}
    for path in sorted(directory.rglob("*")):
        require(not path.is_symlink(), "No linked completed artifacts")
        if path.is_file() and path != directory / "MANIFEST.json":
            observed[path.relative_to(directory).as_posix()] = identity(path)
        else:
            require(path.is_file() or path.is_dir(), "Ordinary completed members")
    require(observed == manifest["files"], "Exact complete member set and bytes")
    return identity(directory / "MANIFEST.json")
