"""Rebuild the frozen HCSNI01 inputs from verified original train and split."""
import ast
import hashlib
import json
from pathlib import Path
import struct
import time

import numpy as np


ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1] / "hepta-private-ci"
SOURCE_COMMIT = "7a7083b305e4a3d5cf2d31b98e7e90b82a065752"
SOURCE_PATH = "research/wsp_causal_scope_hcsn_20261220/study/study.py"
SOURCE_BLOB = "3a1f600c34f4d514629b0dde6050b1e2bcf82396"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def store_exact(path, payload):
    if path.exists():
        if path.read_bytes() != payload:
            raise ValueError("Refusing to overwrite differing bytes: " + path.name)
    else:
        with path.open("xb") as stream:
            stream.write(payload)


def main():
    started = time.perf_counter()
    raw_source = (ROOT / "original_study_source.py").read_bytes()
    if git_blob(raw_source) != SOURCE_BLOB:
        raise ValueError("Pinned source byte identity differs")
    source_ast = ast.parse(raw_source)
    normalize_nodes = [node for node in source_ast.body
                       if isinstance(node, ast.FunctionDef) and node.name == "normalize"]
    if len(normalize_nodes) != 1:
        raise ValueError("Expected one original normalize function")
    # Only the independently inspected original five-line normalization runs.
    # The original study's fitting and official-test paths are never imported.
    namespace = {"np": np}
    exec(compile(ast.Module(body=normalize_nodes, type_ignores=[]), SOURCE_PATH, "exec"), namespace)
    normalize = namespace["normalize"]
    expected = {
        "train.npz": "f2fa113df27bcb7b79f8131e0477b7560b5d44c6788aeccd9bbe92bcb9e47160",
        "split.npz": "ebfc06efe1a440a93699e851fe9a31801e87290337905a02ad7781ef06732e20",
    }
    for name, digest in expected.items():
        if sha((ROOT / name).read_bytes()) != digest:
            raise ValueError("Original input hash differs: " + name)
    with np.load(ROOT / "train.npz", allow_pickle=False) as archive:
        if archive.files != ["train"]:
            raise ValueError("Original train-only archive structure differs")
        rows = archive["train"].copy()
    with np.load(ROOT / "split.npz", allow_pickle=False) as archive:
        fit, validation = archive["fit"].copy(), archive["validation"].copy()
    if rows.shape != (7494, 17) or fit.shape != (5999,) or validation.shape != (1495,):
        raise ValueError("Original data or split shape differs")
    if not np.array_equal(np.sort(np.r_[fit, validation]), np.arange(7494)):
        raise ValueError("Split does not partition the original training rows")
    rng = np.random.default_rng(20261208851)
    expected_fit, expected_validation = [], []
    for label in range(10):
        indices = rng.permutation(np.flatnonzero(rows[:, -1] == label))
        count = len(indices) // 5
        expected_validation.extend(indices[:count])
        expected_fit.extend(indices[count:])
    if not np.array_equal(fit, np.sort(expected_fit)) or not np.array_equal(validation, np.sort(expected_validation)):
        raise ValueError("Split differs from the original recorded seed algorithm")

    def encode(indices):
        data = rows[indices]
        features = normalize(data)
        if features.dtype != np.float32 or features.shape != (len(indices), 8, 5):
            raise ValueError("Original normalizer output contract differs")
        return (b"HCSNI01\0" + struct.pack(">3I", len(indices), 8, 10)
                + features.astype("<f4").tobytes(order="C")
                + data[:, -1].astype(np.uint8).tobytes())

    fit_payload, validation_payload = encode(fit), encode(validation)
    fixture_path = REPO / "codex-rs/hepta-neuron/fixtures/hcsn_qvi/development_inputs.bin"
    fixture = fixture_path.read_bytes()
    if validation_payload != fixture or git_blob(validation_payload) != "27baaaf87cda2505631d42faf71584f9e1807346":
        raise ValueError("Rebuilt validation differs from the frozen development fixture")
    store_exact(ROOT / "fit_inputs.bin", fit_payload)
    store_exact(ROOT / "validation_inputs.bin", validation_payload)
    result = {
        "schema": "hepta.hcsn.original-input-encoding.v1",
        "normalization_source_commit": SOURCE_COMMIT,
        "normalization_source_path": SOURCE_PATH,
        "normalization_source_git_blob": SOURCE_BLOB,
        "normalization_source_sha256": sha(raw_source),
        "original_input_sha256": expected,
        "archive_restore_receipt_sha256": sha((ROOT / "RESTORE_RECEIPT.json").read_bytes()),
        "binary_schema": "HCSNI01\\0; big-endian u32 examples, unique_frames, repeats; little-endian f32 [examples,8,5]; u8 labels[examples]",
        "feature_order": ["x", "y", "delta_x", "delta_y", "position"],
        "normalization": "Original normalize function AST: f32 coordinates/50-1; first delta zero; f32 diff; f32 linspace(-1,1,8); concatenate; repeat each frame 10 times only when loading; cast to f64 after f32 normalization",
        "split_seed": 20261208851,
        "split_original_index_order_preserved": True,
        "split_original_algorithm_reproduced": True,
        "validation_exact_byte_match": True,
        "validation_fixture_git_blob": git_blob(fixture),
        "validation_fixture_sha256": sha(fixture),
        "fit_inputs": {"path": "fit_inputs.bin", "rows": 5999, "unique_frames": 8,
                       "repeats": 10, "steps": 80, "bytes": len(fit_payload),
                       "sha256": sha(fit_payload), "git_blob": git_blob(fit_payload)},
        "validation_inputs": {"path": "validation_inputs.bin", "rows": 1495,
                              "bytes": len(validation_payload), "sha256": sha(validation_payload)},
        "official_test_downloaded_or_opened": False,
        "model_inference_or_training_executed": False,
        "development_is_independent": False,
        "numpy_version": np.__version__,
        "wall_seconds": time.perf_counter() - started,
    }
    (ROOT / "ENCODING_RECEIPT.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
