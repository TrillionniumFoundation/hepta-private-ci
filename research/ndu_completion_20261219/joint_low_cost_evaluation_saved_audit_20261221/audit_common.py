"""Standalone readback gates; no imports from the evaluated implementation."""
import hashlib
import json
from pathlib import Path

SEEDS = (1103, 2207, 3301)
ARMS = ("actor_only", "generator_only", "joint", "static_T")
POLICIES = ("initial_dynamic", *ARMS, "initial_static_T")
ROUTES = ("STOP", "T", "TI", "I", "IT")
COSTS = (6080, 9568, 14496, 11296, 14496)
METRICS = ("quality", "utility", "macs", "text_accuracy", "foreground_mse")
COMPARATORS = ("actor_only", "generator_only", "static_T", "initial_dynamic")
TARGET_SHA = "dbcc2b795b939b1521b0dd7d5d2b6b4d796614d84129873fac6bdeb57fb49942"
INPUT_SHA = "700fe7d274b8edbe973e4877106bc6b26f20476142ce50901d79a06f3da1eeb0"
TRAIN_FREEZE = "6495e0d549b6cb5e325916b7ca598b8bd87442610b4f469a2df0037fef74355b"
TRAIN_COMMIT = "ecbb793d13f54ffd9f432f40f889abe613f8a0e5"
EVAL_COMMIT = "897d7ff62f206a54ffb616fa532b34701c9eb75c"
EVAL_FREEZE = "8e635b7b98affde0bd21b3c5d2261e0f1be50e9abefbe4a658b84a475c0a52da"
FIXED = {
    "training": dict(receipt="2ba127f5cdb2ecb61607729dfe2c9541e6a954661dfab8dbdf9d2e6908f2272b",
        manifest="7bd85976250682631f9b9420912f22f0cb4d4184bf476e4c153a6b9acc339d7f",
        result="0701122798a63aaeafd9de10f70946bdfc4966bb90e8cba6b5c2ce8ef701f338", members=149),
    "export": dict(receipt="08387bd95ad93c0054c39cc6084e476a25bc97607093195dd025b0acf5d5470b",
        manifest="64d0600714464c38128a040238134c49ec5d8c6779f2e67ed4257b29ef6aaf43",
        result="e7f88fe25e681ae664d09d469520f735a26a914b64eb32674938944d8a42ac01", members=183),
    "score": dict(receipt="b83dc886008dd782d955e84ea7de2f43616b68597fdb7bffc936cd4f528d964c",
        manifest="f4bf6be91a52b22de9c535209795475d21dd586a66822357bc3d10e22e628a69",
        result="a8ea939550c7b129ffabf484b5ac01238975fd18dac0cfe04f70e0089c2a554f", members=104)}
SOURCE_NAMES = ("audit_common.py", "audit_laws.py", "audit_traces.py", "audit_tables.py", "audit_saved.py", "PROTOCOL_ZH.md")
STATE = {"assertions": 0, "scope": "startup", "maximum_errors": {}}


def need(condition, message):
    STATE["assertions"] += 1
    if not condition:
        raise ValueError(f"{STATE['scope']}: {message}")


def identity(path):
    path = Path(path)
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            digest.update(block)
    return dict(bytes=path.stat().st_size, sha256=digest.hexdigest())


def read_json(path):
    return json.loads(Path(path).read_bytes())


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def members(root):
    root = Path(root)
    result = {}
    need(not root.is_symlink(), "Root cannot be a symlink")
    for path in sorted(root.rglob("*")):
        need(not path.is_symlink(), "Symlink in closed inventory")
        if path.is_file() and path != root / "MANIFEST.json":
            result[path.relative_to(root).as_posix()] = identity(path)
    return result


def closed(root, expected):
    need(identity(root / "MANIFEST.json")["sha256"] == expected, "Manifest hash")
    stored = read_json(root / "MANIFEST.json")
    need(stored == members(root), "Manifest members, bytes or hashes differ")
    return stored


def receipt(path, digest, kind, freeze, publication):
    need(identity(path)["sha256"] == digest, "Execution receipt hash")
    value = read_json(path)
    prefix = "hepta.joint-low-cost-training" if kind == "training" else "hepta.joint-low-cost-evaluation"
    need(value["schema"] == f"{prefix}.{kind}-exit.v1" and value["actual_exit_code"] == 0
         and value["terminal_state"] == "succeeded" and value["source_freeze_sha256"] == freeze
         and value["source_publication"] == publication
         and all(value[k] is True for k in ("output_complete", "output_durable", "exit_confirmed")),
         "Successful authoritative execution receipt required")
    return value


def own_sources(digest):
    root = Path(__file__).resolve().parent
    freeze = root / "SOURCE_FREEZE.json"
    need(identity(freeze)["sha256"] == digest, "Audit freeze changed")
    value = read_json(freeze)
    need(value["schema"] == "hepta.joint-low-cost-evaluation.saved-audit-freeze.v1"
         and set(value["sources"]) == set(SOURCE_NAMES), "Audit source inventory")
    actual = {name: identity(root / name) for name in SOURCE_NAMES}
    need(actual == value["sources"], "Audit source bytes changed")
    return dict(freeze=identity(freeze), sources=actual)


def policy_modes(policy):
    return ("fixed", "actual") if policy in ("static_T", "initial_static_T") else ("stochastic", "greedy", "actual")
