"""Artificial B1 admission fixtures only; no imports of scientific modules.

The wrapper supplies the two real runtime samples. Every file created here is
explicit synthetic metadata or inert bytes. This is not an A2 qualification,
curator dataset, scientific GO, parameter candidate, or model output.
"""
import copy
import hashlib
import json
import os
import pathlib
import stat

MODE = "fixed_assets_prospective_B1"
FIXTURE = "ARTIFICIAL_ADMISSION_ONLY_NOT_A_FORMAL_STUDY"
ORIGIN_REJECTIONS = (
    "clock_domain", "time_namespace", "boot_identity", "controller_start_ticks",
    "controller_parent", "cgroup_identity", "cpu_regression", "legacy_mode",
    "historical_unknown_to_zero",
)
ASSET_CASES = ("artificial_copy", "create_only_repeat", "wrong_origin_digest")


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def make_dir(path):
    path = pathlib.Path(path)
    path.mkdir(mode=0o700)
    sync_dir(path.parent)
    return path


def raw_bytes(path, cap=4 * 1048576):
    path = pathlib.Path(path)
    require(path.is_absolute() and not path.is_symlink(), "ordinary absolute fixture/source path")
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and 0 <= before.st_size <= cap, "bounded independent file")
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    require(len(raw) == before.st_size and
            (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            "original unchanged during read")
    return raw


def file_pin(path, cap=4 * 1048576):
    raw = raw_bytes(path, cap)
    return {"path": str(pathlib.Path(path)), "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest()}


def write_bytes(path, raw):
    path = pathlib.Path(path)
    require(type(raw) is bytes and len(raw) <= 4 * 1048576, "small fixture or evidence only")
    require(path.parent.is_dir() and not path.exists(), "create-only artifact")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    sync_dir(path.parent)
    return file_pin(path)


def write_json(path, value):
    return write_bytes(path, (json.dumps(value, sort_keys=True, indent=2,
                       allow_nan=False) + "\n").encode("utf-8"))


def read_json(pin):
    require(file_pin(pin["path"]) == pin, "actual retained JSON pin")
    return json.loads(raw_bytes(pin["path"]))


def immutable_check(originals):
    for original in originals:
        require(file_pin(original["path"]) == original, "original fixture/source bytes unchanged")


def create_history(root):
    root = make_dir(root)
    reports = []
    for name in ("synthetic_a1_har_scope", "synthetic_a2_scope"):
        reports.append(write_json(root / (name + ".json"), {
            "schema": "hepta.synthetic.scope-report.v1", "fixture_scope": FIXTURE,
            "name": name, "actual_historical_costs_measured": False,
            "synthetic_unknown_cost_ns": None, "actual_A2_PASS_claimed": False,
        }))
    value = {
        "schema": "hepta.learn.har.a4-historical-costs.b1", "accounting_mode": MODE,
        "fixture_scope": FIXTURE, "actual_historical_coverage_claimed": False,
        "raw_to_result_complete": False, "historical_total_active_ns": None,
        "historical_unknown_replaced_with_zero": False, "history_inventory_exhaustive": False,
        "original_scope_reports": reports, "known_failure_originals_retained": True,
        "conditional_run_is_not_total_historical_cost": True,
        "known_failure_flag_scope": "synthetic unknown reports only; never real historical coverage",
    }
    inventory = write_json(root / "HISTORY.json", value)
    return {"inventory": inventory, "reports": reports, "value": value,
            "originals": [*reports, inventory]}


def origin_config(source_root, history):
    return {
        "accounting_mode": MODE,
        "accounting_contract": file_pin(pathlib.Path(source_root) / "protocol/ACCOUNTING_B1.json"),
        "historical_cost_inventory": history["inventory"],
        "fixture_scope": FIXTURE,
    }


def origin_variant(name, root, config, origin, after, history):
    """Change a copied fixture field; never mutate the original real samples."""
    require(name in ORIGIN_REJECTIONS, "fixed origin rejection roster")
    conf, first, last = copy.deepcopy(config), copy.deepcopy(origin), copy.deepcopy(after)
    if name == "clock_domain":
        first["clock_id"] += "|SYNTHETIC_FOREIGN_CLOCK"
    elif name == "time_namespace":
        first["time_namespace"] += ".synthetic_foreign"
    elif name == "boot_identity":
        first["boot_id"] += ".synthetic_foreign"
    elif name == "controller_start_ticks":
        first["controller"]["identity"]["value"] += ".synthetic_foreign"
    elif name == "controller_parent":
        first["controller"]["parent_pid"] += 1
    elif name == "cgroup_identity":
        first["cgroup"] += "/synthetic_foreign"
    elif name == "cpu_regression":
        first["cpu_usage_ns"] = last["cpu_usage_ns"] + 1000
    elif name == "legacy_mode":
        conf["accounting_mode"] = "legacy_prior_complete_v3"
    elif name == "historical_unknown_to_zero":
        value = copy.deepcopy(history["value"])
        value["historical_total_active_ns"] = 0
        conf["historical_cost_inventory"] = write_json(
            pathlib.Path(root) / "HISTORY_WRONGLY_ZERO.json", value)
    return conf, first, last


def _inert(root, role):
    return write_json(root / (role.replace(".", "_") + ".fixture.json"), {
        "schema": "hepta.synthetic.inert-asset.v1", "fixture_scope": FIXTURE,
        "role": role, "status": "NOT_QUALIFIED_NOT_EXECUTABLE_NOT_A2_PASS",
        "model_results": None,
    })


def create_asset_fixture(root, source_root):
    """Return complete FilePin roles for assets(), never for admit_study()."""
    root = make_dir(root)
    originals_root = make_dir(root / "originals")
    receiver = make_dir(root / "receiver")
    roles = {}
    originals = []
    for role in ("python", "a2_source_manifest", "a2_qualification", "baseline_dependencies"):
        roles[role] = _inert(originals_root, role)
        originals.append(roles[role])
    encodings = {}
    for role in ("encoder", "tokenizer", "normalizer", "quantization", "preprocessing", "adapter"):
        encodings[role] = _inert(originals_root, "encoding." + role)
        originals.append(encodings[role])
    libraries = {}
    for role in ("eligibility", "update"):
        libraries[role] = _inert(originals_root, "library." + role)
        originals.append(libraries[role])
    # These are intentionally nonexistent. A successful real assets() call
    # cannot have opened their payloads; no official path is used.
    deferred = {}
    for name in ("sealed/E.inputs.jsonl", "sealed/E.labels.jsonl"):
        raw = ("ABSENT_SYNTHETIC_PAYLOAD:" + name + "\n").encode()
        deferred[name] = {
            "path": str(originals_root / ("ABSENT_" + name.replace("/", "_"))),
            "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
        }
    curator = write_json(originals_root / "CURATOR_METADATA.fixture.json", {
        "schema": "hepta.synthetic.curator-metadata.v1", "fixture_scope": FIXTURE,
        "status": "ARTIFICIAL_METADATA_ONLY_NOT_CURATOR_PASS",
        "outputs": deferred, "normalizer": encodings["normalizer"],
    })
    originals.append(curator)
    origin = write_bytes(originals_root / "INERT_READER.fixture",
                         b"INERT ARTIFICIAL BYTES; NOT ELF; DO NOT EXECUTE\n")
    originals.append(origin)
    destination = {**origin, "path": str(receiver / "assets/INERT_READER.fixture")}
    config = {
        **roles, "a2_binary": destination, "curator_result": curator,
        "encoding_files": encodings, "libraries": libraries,
        "source_manifest": file_pin(pathlib.Path(source_root) / "SOURCE_MANIFEST_B1.json"),
        "accounting_mode": MODE, "fixture_scope": FIXTURE,
    }
    role_pins = {key: config[key] for key in (
        "python", "a2_binary", "a2_source_manifest", "a2_qualification",
        "baseline_dependencies", "curator_result")}
    role_pins.update({"encoding." + k: v for k, v in encodings.items()})
    role_pins.update({"library." + k: v for k, v in libraries.items()})
    value = {
        "schema": "hepta.learn.har.a4-frozen-assets.b1", "accounting_mode": MODE,
        "fixture_scope": FIXTURE, "source_manifest": config["source_manifest"],
        "role_pins": role_pins,
        "decision_basis": {"curator_result": curator,
                          "A2_qualification": config["a2_qualification"],
                          "formal_training_or_V_E_utility_observed": False},
        "original_asset_creation_costs_complete": False,
        "materializations": [{"role": "a2_binary", "origin": origin, "destination": destination}],
        "deferred_data_outputs": deferred, "deferred_normalizer": encodings["normalizer"],
    }
    manifest = write_json(originals_root / "ASSET_MANIFEST.fixture.json", value)
    originals.append(manifest)
    config["frozen_asset_manifest"] = manifest
    return {"root": root, "receiver": receiver, "config": config, "manifest_value": value,
            "origin": origin, "destination": destination, "deferred": deferred,
            "originals": originals}
