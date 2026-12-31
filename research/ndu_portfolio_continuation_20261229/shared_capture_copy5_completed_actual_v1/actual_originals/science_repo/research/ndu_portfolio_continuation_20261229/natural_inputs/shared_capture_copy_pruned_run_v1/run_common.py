"""Exact isolated source set, one bound request, and the original raw-free restore view."""
from itertools import islice
from pathlib import Path

from shared_capture_copy_catalog_qualification_v1.q_io import decoded, identity, read, write
from shared_capture_copy_catalog_qualification_v1.q_contract import REQUESTS

PRODUCTION_GENERATION = "66e07e276be6d8d93cf9979474d01056c0234a2180f5b539266de670caf3cd57"
BASE_LAYOUT_PIN = {"bytes": 41432, "sha256": "5298f1853cdf0a17b20e8f819d753162289d83276d41e3dbe129f55e2ccca2f9"}
PACKAGE = "research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_copy_pruned_run_v1/"
DRIVER_FILES = ("__init__.py", "base_source_layout.json", "run_common.py",
                "run_phases.py", "qualify_pruned.py")
PHASES = ("prefix", "suffix", "charged_failure")


def source_scope(source):
    base = decoded(read(Path(__file__).with_name("base_source_layout.json"), BASE_LAYOUT_PIN))
    if (set(source) != {"schema", "files", "copy5"}
            or source["schema"] != "hepta.copy-catalog-qualification-source.v1"
            or base["schema"] != "hepta.copy5-isolated-source-base.v1"
            or base["source_generation"] != PRODUCTION_GENERATION
            or type(source["files"]) is not list or len(source["files"]) != 165
            or len(base["files"]) != 160):
        raise ValueError("complete isolated 133 + 10 + 17 + 5 source layout")
    rows = {}
    for row in source["files"]:
        if type(row) is not dict or set(row) != {"relative_path", "bytes", "sha256"}:
            raise ValueError("exact full source file identity")
        name = row["relative_path"]
        if name in rows:
            raise ValueError("duplicate source member")
        rows[name] = {k: row[k] for k in ("bytes", "sha256")}
    expected = {row["relative_path"]: {k: row[k] for k in ("bytes", "sha256")}
                for row in base["files"]}
    if (set(rows) != set(expected) | {PACKAGE + name for name in DRIVER_FILES}
            or any(rows[name] != pin for name, pin in expected.items())
            or rows[PACKAGE + "base_source_layout.json"] != BASE_LAYOUT_PIN):
        raise ValueError("old 160 exact members, with exactly the five declared driver files")
    scope = source["copy5"]
    if (type(scope) is not dict or set(scope) != {"schema", "production_generation", "request_id"}
            or scope["schema"] != "hepta.copy5-three-phase-scope.v1"
            or scope["production_generation"] != PRODUCTION_GENERATION
            or scope["request_id"] not in REQUESTS):
        raise ValueError("Runtime binds one existing development request before the final source freeze")
    return dict(scope)


def make_fresh(inputs, root, anchor_file, scope):
    from shared_capture_conditional_data_v1.bank_contract import MODEL_ASSET_NAMES
    root = Path(root)
    root.mkdir(mode=0o700)
    (root / "model_assets").mkdir(mode=0o700)
    policy = inputs.load("policy/POLICY_MANIFEST.json")
    descriptor = decoded(policy)
    if set(descriptor["model_assets"]) != set(MODEL_ASSET_NAMES):
        raise ValueError("exact original nine model assets")
    files = {"POLICY_MANIFEST.json": write(root / "POLICY_MANIFEST.json", policy, raw=True)}
    for name in MODEL_ASSET_NAMES:
        relative = "policy/model_assets/" + name
        if inputs.pin_for(relative) != descriptor["model_assets"][name]:
            raise ValueError("input and original policy asset pins disagree")
        files["model_assets/" + name] = write(root / "model_assets" / name,
                                              inputs.load(relative), raw=True)
    metadata = {key: inputs.manifest[key] for key in
                ("model_family_generation", "bank_canonical_digest")}
    metadata["bank_pin"] = inputs.pin_for("train_bank.json")
    return {"schema": "hepta.copy5-fresh-config.v1", "scope": dict(scope),
            "policy_manifest_sha256": files["POLICY_MANIFEST.json"]["sha256"],
            "metadata": metadata, "files": files,
            "anchor": identity(read(anchor_file)), "raw_files_provided": False,
            "train_bank_provided": False, "native_binary_provided": False}


def read_fresh(root, config_file, config_sha, anchor_file, scope):
    from shared_capture_conditional_data_v1.bank_contract import MODEL_ASSET_NAMES
    raw = read(config_file)
    if identity(raw)["sha256"] != config_sha:
        raise ValueError("parent-frozen exact fresh configuration")
    config = decoded(raw)
    if (set(config) != {"schema", "scope", "policy_manifest_sha256", "metadata", "files",
            "anchor", "raw_files_provided", "train_bank_provided", "native_binary_provided"}
            or config["schema"] != "hepta.copy5-fresh-config.v1" or config["scope"] != scope
            or any(config[key] is not False for key in
                   ("raw_files_provided", "train_bank_provided", "native_binary_provided"))
            or identity(read(anchor_file)) != config["anchor"]
            or set(config["metadata"]) != {"model_family_generation", "bank_canonical_digest", "bank_pin"}):
        raise ValueError("same completed prefix, raw-free input view, and original lineage")
    root = Path(root)
    assets = root / "model_assets"
    if root.is_symlink() or assets.is_symlink():
        raise ValueError("one regular isolated fresh asset directory")
    if ({p.name for p in islice(root.iterdir(), 3)} != {"POLICY_MANIFEST.json", "model_assets"}
            or {p.name for p in islice(assets.iterdir(), 10)} != set(MODEL_ASSET_NAMES)):
        raise ValueError("exact bounded metadata/weights-only directory")
    expected = {"POLICY_MANIFEST.json"} | {"model_assets/" + n for n in MODEL_ASSET_NAMES}
    if set(config["files"]) != expected:
        raise ValueError("no raw, train labels, binary or extra fresh file")
    for name in sorted(expected):
        read(root / name, config["files"][name])
    if config["files"]["POLICY_MANIFEST.json"]["sha256"] != config["policy_manifest_sha256"]:
        raise ValueError("original policy manifest identity")
    return config


def retain_secondary(directory, label, error):
    from shared_capture_copy_catalog_qualification_v1.q_io import preserve_failure
    return preserve_failure(Path(directory) / (label + ".json"), error, {})
