"""Fixed nine-checkpoint evaluation identities; no fitting or mode selection."""
import argparse
import hashlib
import importlib
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
SEEDS = (1103, 2207, 3301)
ARMS = POLICIES = ("path_zero", "path_loo", "event_bound_loo")
BASELINES = ("initial_dynamic", "actor_only", "generator_only", "joint", "static_T", "initial_static_T")
SOURCES = ("eval_common.py", "checkpoint_gate.py", "laws.py", "paths.py", "export.py", "baseline_gate.py", "score.py", "score_stats.py", "PROTOCOL.md")
REFERENCE = {"frozen_generator.py": "1c013d4acff9b264255ca790c2ee1a6ca0b7c24d2b731778502409c23c5f7e2b",
             "linear_actor.py": "24182d21bd64614252b035e427d6d99b370f7dc5c3785f57b35f59be8dc3c621"}
TRAIN_PUBLICATION = "48d0160fee7c567fb0593591873050caa9832ff7"
TRAIN_FREEZE = "02a1b7ced37f204aef2627ef05e61d2c143fd94c25aed92ec019c81b64f5d766"
TRAIN_EXECUTION_FREEZE = "042aa2f4bcf5e3022fbb400313d1fb13338d9c71c7cbad8823f471e2fdb51490"
TRAIN_MANIFEST = "4706c5e0b98b8dfe499647db94bee5acdd2f9d8dc983b19ff1712b78fd7b1ba0"
TRAIN_INNER_MANIFEST = "773c26fc79ed129a7371c76bc76c985c329d442bae62d10f397c185e3eddd34c"
TRAIN_RECEIPT = "71409a5f1b0cb53107f81f591ec95747eb227ba22683f2aa558ab33a96300623"
TRAIN_TERMINAL = "59c465a8aacd741fbc370736e1df1e76affb04d7f3510031030b740d42495e60"
OLD_PUBLICATION = "897d7ff62f206a54ffb616fa532b34701c9eb75c"
OLD_FREEZE = "8e635b7b98affde0bd21b3c5d2261e0f1be50e9abefbe4a658b84a475c0a52da"
OLD_SCORE_MANIFEST = "f4bf6be91a52b22de9c535209795475d21dd586a66822357bc3d10e22e628a69"
OLD_SCORE_RECEIPT = "b83dc886008dd782d955e84ea7de2f43616b68597fdb7bffc936cd4f528d964c"
INPUT_SHA = "700fe7d274b8edbe973e4877106bc6b26f20476142ce50901d79a06f3da1eeb0"
TARGET_SHA = "dbcc2b795b939b1521b0dd7d5d2b6b4d796614d84129873fac6bdeb57fb49942"
PLAN = dict(seeds=list(SEEDS), policies=list(POLICIES), baselines=list(BASELINES), validation_rows=359, actual_paths=3231, law_batches=54, checkpoint_step=600,
    budget=18000, fee=5e-6, sample_seed_prefix=20261221, export_batch_size=64,
    probability_atol=2e-10, feature_atol=2e-11, image_atol=2e-11, mass_atol=2e-13,
    source_training_publication=TRAIN_PUBLICATION, source_training_freeze=TRAIN_FREEZE,
    input_sha256=INPUT_SHA, target_sha256=TARGET_SHA, validation_previously_used=True,
    python=[3, 14, 4], numpy="2.3.5", old_models_reexecuted=0)
GENERATOR_SHAPES = {
    "encoder.0.weight": (32, 128), "encoder.0.bias": (32,),
    "encoder.2.weight": (16, 32), "encoder.2.bias": (16,),
    "text_head.weight": (10, 16), "text_head.bias": (10,),
    "image_head.weight": (64, 16), "image_head.bias": (64,),
    "text_refiner.0.weight": (32, 90), "text_refiner.0.bias": (32,),
    "text_refiner.2.weight": (10, 32), "text_refiner.2.bias": (10,),
    "image_refiner.0.weight": (32, 90), "image_refiner.0.bias": (32,),
    "image_refiner.2.weight": (64, 32), "image_refiner.2.bias": (64,)}
ACTOR_SHAPES = {"standard_weight": (96, 3), "standard_bias": (3,), "mean": (96,),
                "scale": (96,), "weight": (96, 3), "bias": (3,)}


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(path):
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def dump(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def arrays(path):
    with np.load(path, allow_pickle=False) as archive:
        return {name: archive[name].copy() for name in archive.files}


def npz(path, values):
    with Path(path).open("xb") as stream:
        np.savez_compressed(stream, **values)


def members(root):
    root = Path(root).resolve()
    result = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), "Symlink in closed artifact")
        if path.is_file() and path != root / "MANIFEST.json":
            result[str(path.relative_to(root))] = identity(path)
    return result


def closed(root, expected_sha):
    require(identity(root / "MANIFEST.json")["sha256"] == expected_sha, "Manifest identity changed")
    saved = json.loads((root / "MANIFEST.json").read_bytes())
    require(saved == members(root), "Closed artifact is incomplete or changed")
    return saved


def source_gate(freeze_sha, reference=None):
    path = HERE / "SOURCE_FREEZE.json"
    require(identity(path)["sha256"] == freeze_sha, "Evaluation source freeze changed")
    frozen = json.loads(path.read_bytes())
    require(frozen["schema"] == "hepta.selected-trajectory-evaluation.freeze.v1" and frozen["plan"] == PLAN
            and set(frozen["sources"]) == set(SOURCES), "Different evaluation plan or inventory")
    actual = {name: identity(HERE / name) for name in SOURCES}
    require(actual == frozen["sources"], "Evaluation source changed")
    if reference is not None:
        actual["reference"] = {name: identity(reference / name) for name in REFERENCE}
        require(all(actual["reference"][n]["sha256"] == s for n, s in REFERENCE.items()), "Reference changed")
    require(sys.version_info[:3] == (3, 14, 4) and np.__version__ == "2.3.5", "Fixed evaluation runtime required")
    require(Path(np.__file__).resolve().is_relative_to(Path(sys.prefix).resolve()), "NumPy outside runtime")
    return actual


def references(root):
    sys.path.insert(0, str(root.resolve()))
    modules = {name: importlib.import_module(name) for name in ("frozen_generator", "linear_actor")}
    require(all(Path(v.__file__).resolve() == (root / (n + ".py")).resolve() for n, v in modules.items()),
            "Wrong reference import location")
    return modules["frozen_generator"], modules["linear_actor"]


def read_inputs(path):
    require(identity(path)["sha256"] == INPUT_SHA, "Reused validation input identity changed")
    data = arrays(path)
    require(set(data) == {"x", "id"}, "Generation input includes unexpected fields")
    x, ids = data["x"], data["id"]
    require(x.shape == (359, 128) and x.dtype == np.float32 and np.isfinite(x).all()
            and ((0 <= x) & (x <= 1)).all() and np.isin(x[:, 64:], [0, 1]).all(), "Invalid public input")
    require(ids.shape == (359,) and ids.dtype == np.int64 and len(np.unique(ids)) == 359
            and ((0 <= ids) & (ids < 1797)).all(), "Invalid validation identifiers")
    return data


def close_output(output):
    dump(output / "MANIFEST.json", members(output))


def parser(description):
    result = argparse.ArgumentParser(description=description)
    result.add_argument("--freeze-sha256", required=True)
    result.add_argument("--publication", required=True)
    result.add_argument("--output", type=Path, required=True)
    return result
