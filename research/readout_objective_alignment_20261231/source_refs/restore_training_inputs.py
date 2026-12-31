"""Restore pinned train/split bytes and encode HCSNI01 inputs; never run a model.

Requires Python 3 and NumPy. Example, from the repository root:
  python3 tools/hcsn/qvi_sensitivity_20261221/restore_training_inputs.py \
    --output /tmp/hcsn-original-inputs-new

Use --archive and --normalization-source for verified offline caches.
The output directory must be explicitly supplied. Differing existing bytes
are never overwritten; use a fresh directory for each execution receipt.
"""
import argparse
import ast
import hashlib
import inspect
import io
import json
from pathlib import Path
import struct
import subprocess
import sys
import tarfile
import time

import numpy as np


ARCHIVE = {
    "commit": "c3a090dc05ece8a6c821cd9fc39fd489ec33d38b",
    "path": "research/hcsn_continuous_boundary/experiments/primary_training/archives/training_seed271_initial.tar.gz",
    "blob": "dbdd66350c6dedaabffefd7b6e2fbe941eccba26",
    "sha256": "1ab993099dd0be33c78316837a4edd29f5377957fa7f7ae4f188a9eae40f4fd6",
    "bytes": 287343,
}
NORMALIZER = {
    "commit": "7a7083b305e4a3d5cf2d31b98e7e90b82a065752",
    "path": "research/wsp_causal_scope_hcsn_20261220/study/study.py",
    "blob": "3a1f600c34f4d514629b0dde6050b1e2bcf82396",
    "sha256": "00398958374dca631066d596e82b8d4ec112580b90ee9ccc3bb69a687898b085",
    "bytes": 17898,
}
MEMBERS = {
    "training/data/pendigits_train_only.npz": {
        "output": "train.npz", "bytes": 98647,
        "sha256": "f2fa113df27bcb7b79f8131e0477b7560b5d44c6788aeccd9bbe92bcb9e47160",
    },
    "training/results/split.npz": {
        "output": "split.npz", "bytes": 11905,
        "sha256": "ebfc06efe1a440a93699e851fe9a31801e87290337905a02ad7781ef06732e20",
    },
}
FIT_SHA = "02158986a9070faad0c03ff6ccc6528bad5d745b3b0f1b7b997efa7cafef025b"
DEV_SHA = "ea7433fb6da645255eabed3b2ef3540fdb44fcc0e01ddad47335bb6cbd8430d6"
DEV_BLOB = "27baaaf87cda2505631d42faf71584f9e1807346"
DEV_PATH = "codex-rs/hepta-neuron/fixtures/hcsn_qvi/development_inputs.bin"
SPLIT_SEED = 20261208851


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verified_source(spec, cache, repo, remote, no_fetch):
    explicit_fetch = False
    if cache is not None:
        payload = cache.read_bytes()
        mode = "verified_offline_cache"
    else:
        command = ["git", "-C", str(repo), "show", spec["commit"] + ":" + spec["path"]]
        result = subprocess.run(command, capture_output=True, timeout=60)
        if result.returncode:
            require(not no_fetch, "Pinned Git object unavailable; provide its cache or allow fetch")
            remotes = subprocess.run(
                ["git", "-C", str(repo), "remote"], capture_output=True, text=True, timeout=60
            )
            require(remotes.returncode == 0 and remote in remotes.stdout.splitlines(),
                    "Fetch remote must be a configured repository remote name")
            print("Fetching pinned commit " + spec["commit"] + " via configured remote " + remote,
                  file=sys.stderr)
            fetched = subprocess.run(
                ["git", "-C", str(repo), "fetch", "--no-tags", "--depth=1",
                 "--filter=blob:none", remote, spec["commit"]],
                capture_output=True, timeout=60,
            )
            require(fetched.returncode == 0, "Pinned commit fetch failed; use verified offline caches")
            explicit_fetch = True
            result = subprocess.run(command, capture_output=True, timeout=60)
        require(result.returncode == 0, "Cannot read pinned Git file; use verified offline caches")
        payload = result.stdout
        mode = "git_show"
    require(len(payload) == spec["bytes"], "Pinned source length mismatch: " + spec["path"])
    require(sha(payload) == spec["sha256"], "Pinned source SHA-256 mismatch: " + spec["path"])
    require(git_blob(payload) == spec["blob"], "Pinned source Git blob mismatch: " + spec["path"])
    return payload, {"mode": mode, "explicit_commit_fetch_attempted": explicit_fetch}


def extract_whitelist(payload):
    outputs = {}
    # No extract()/extractall(), imports, or evaluation of other archive members.
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r|gz") as archive:
        for member in archive:
            if member.name not in MEMBERS:
                continue
            spec = MEMBERS[member.name]
            require(spec["output"] not in outputs, "Duplicate whitelisted archive member")
            require(member.isfile() and not member.issym() and not member.islnk(),
                    "Whitelisted member must be a regular file")
            require(member.size == spec["bytes"], "Whitelisted member length mismatch")
            stream = archive.extractfile(member)
            require(stream is not None, "Cannot read whitelisted archive member")
            data = stream.read(spec["bytes"] + 1)
            require(len(data) == spec["bytes"] and sha(data) == spec["sha256"],
                    "Whitelisted member content mismatch: " + member.name)
            outputs[spec["output"]] = data
    require(set(outputs) == {"train.npz", "split.npz"}, "Missing whitelisted archive member")
    return outputs


def normalize(rows):
    xy=rows[:,:16].astype(np.float32).reshape(-1,8,2)/50.-1.
    change=np.concatenate((np.zeros_like(xy[:,:1]),np.diff(xy,axis=1)),axis=1)
    pos=np.broadcast_to(np.linspace(-1,1,8,dtype=np.float32)[None,:,None],(*xy.shape[:2],1))
    return np.concatenate((xy,change,pos),axis=-1)


def verify_normalizer(source):
    original = [node for node in ast.parse(source).body
                if isinstance(node, ast.FunctionDef) and node.name == "normalize"]
    require(len(original) == 1, "Expected exactly one pinned normalize function")
    local = ast.parse(inspect.getsource(normalize)).body[0]
    original_ast = ast.dump(original[0], include_attributes=False)
    local_ast = ast.dump(local, include_attributes=False)
    require(original_ast == local_ast, "Local audited normalizer AST differs from pinned source")
    return sha(original_ast.encode())


def encode_inputs(outputs):
    with np.load(io.BytesIO(outputs["train.npz"]), allow_pickle=False) as archive:
        require(archive.files == ["train"], "Unexpected train-only NPZ structure")
        rows = archive["train"].copy()
    with np.load(io.BytesIO(outputs["split.npz"]), allow_pickle=False) as archive:
        require(set(archive.files) == {"fit", "validation"}, "Unexpected split NPZ structure")
        fit, validation = archive["fit"].copy(), archive["validation"].copy()
    require(rows.shape == (7494, 17) and rows.dtype == np.uint8, "Original row contract mismatch")
    require(fit.shape == (5999,) and validation.shape == (1495,), "Original split shape mismatch")
    require(all(x.dtype.kind == "i" and x.dtype.itemsize == 8 for x in (fit, validation)),
            "Original split indices must be int64")
    require(np.array_equal(np.sort(np.r_[fit, validation]), np.arange(7494)),
            "Split must partition the original training rows")
    require(np.all(rows[:, -1] < 10), "Class labels must be below ten")
    rng = np.random.default_rng(SPLIT_SEED)
    expected_fit, expected_validation = [], []
    for label in range(10):
        indices = rng.permutation(np.flatnonzero(rows[:, -1] == label))
        count = len(indices) // 5
        expected_validation.extend(indices[:count])
        expected_fit.extend(indices[count:])
    require(np.array_equal(fit, np.sort(expected_fit))
            and np.array_equal(validation, np.sort(expected_validation)),
            "Split differs from its pinned seed algorithm")
    for name, indices, expected in (
        ("fit_inputs.bin", fit, FIT_SHA), ("validation_inputs.bin", validation, DEV_SHA)
    ):
        data = rows[indices]
        features = normalize(data)
        require(features.dtype == np.float32 and features.shape == (len(indices), 8, 5)
                and np.isfinite(features).all(), "Normalizer output contract mismatch")
        encoded = (b"HCSNI01\0" + struct.pack(">3I", len(indices), 8, 10)
                   + features.astype("<f4").tobytes(order="C")
                   + data[:, -1].astype(np.uint8).tobytes())
        require(sha(encoded) == expected, "Encoded input differs from pinned bytes: " + name)
        outputs[name] = encoded


def write_new_outputs(directory, outputs):
    require(not directory.is_symlink(), "Output directory must not be a symlink")
    if directory.exists():
        require(directory.is_dir(), "Output path must be a directory")
        require(set(p.name for p in directory.iterdir()).issubset(outputs),
                "Output directory must be new or dedicated to these exact outputs")
    # Check every collision before writing any output; never replace a file.
    for name, payload in outputs.items():
        target = directory / name
        require(not target.is_symlink(), "Output file must not be a symlink: " + name)
        if target.exists():
            require(target.is_file() and target.read_bytes() == payload,
                    "Refusing to overwrite differing bytes: " + name)
    directory.mkdir(parents=True, exist_ok=True)
    for name, payload in outputs.items():
        target = directory / name
        if not target.exists():
            with target.open("xb") as handle:
                handle.write(payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="explicit fresh output directory")
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--archive", type=Path, help="offline cache of the exact pinned tar.gz")
    parser.add_argument("--normalization-source", type=Path, help="offline cache of exact study.py")
    parser.add_argument("--remote", default="origin", help="configured Git remote name for missing commits")
    parser.add_argument("--no-fetch", action="store_true", help="fail if git show cannot read pinned files")
    args = parser.parse_args()
    started, cpu_started = time.perf_counter(), time.process_time()
    archive, archive_access = verified_source(
        ARCHIVE, args.archive, args.repo, args.remote, args.no_fetch
    )
    source, source_access = verified_source(
        NORMALIZER, args.normalization_source, args.repo, args.remote, args.no_fetch
    )
    normalizer_ast_sha = verify_normalizer(source)
    outputs = extract_whitelist(archive)
    encode_inputs(outputs)
    fixture = (args.repo / DEV_PATH).read_bytes()
    require(sha(fixture) == DEV_SHA and git_blob(fixture) == DEV_BLOB,
            "Current development fixture identity mismatch")
    require(outputs["validation_inputs.bin"] == fixture,
            "Rebuilt validation is not byte-identical to current development fixture")
    receipt = {
        "schema": "hepta.hcsn.pinned-training-input-restoration.v1",
        "archive": {**ARCHIVE, **archive_access},
        "normalization_source": {**NORMALIZER, **source_access},
        "normalizer_ast_sha256": normalizer_ast_sha,
        "normalizer_ast_equal_to_pinned_source": True,
        "old_study_imported_or_executed": False,
        "archive_members_extracted": MEMBERS,
        "train_rows": 7494, "fit_rows": 5999, "validation_rows": 1495,
        "split_seed": SPLIT_SEED, "split_seed_algorithm_verified": True,
        "original_split_index_order_preserved": True,
        "binary_schema": "HCSNI01 NUL; BE u32 N,unique8,repeats10; LE f32[N,8,5]; u8[N] labels",
        "feature_order": ["x", "y", "delta_x", "delta_y", "position"],
        "normalization": "Pinned float32 /50-1, first delta zero, diff, linspace(-1,1,8); repeats occur at model input loading",
        "development_fixture_path": DEV_PATH,
        "development_fixture_git_blob": DEV_BLOB,
        "validation_exact_byte_match": True,
        "development_is_independent_test": False,
        "official_test_extracted_or_opened": False,
        "model_inference_or_training_executed": False,
        "numpy_version": np.__version__,
        "outputs": {name: {"bytes": len(data), "sha256": sha(data), "git_blob": git_blob(data)}
                    for name, data in outputs.items()},
        "wall_seconds_before_output_writes": time.perf_counter()-started,
        "python_cpu_seconds_before_output_writes": time.process_time()-cpu_started,
        "cpu_scope": "Python process only; Git child CPU is not included",
    }
    outputs["RESTORE_INPUTS_RECEIPT.json"] = (json.dumps(receipt, indent=2)+"\n").encode()
    write_new_outputs(args.output, outputs)
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError, tarfile.TarError) as error:
        print("Restoration refused: " + str(error), file=sys.stderr)
        raise SystemExit(1) from None
