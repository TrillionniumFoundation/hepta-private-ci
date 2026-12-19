"""Semantic V3 preparation checks; stdlib only, no model or provider calls."""
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import time

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1")
MIB = 1024 ** 2
PINS = {
    "source_stage": {
        "bytes": 11023,
        "sha256": "7da83ddce9377660c8a89bb84f6e2de123e3bc02f397018672148afed3944244",
        "git_blob": "285ae36f481076fe582205b142960bbc7ccd4cab"
    },
    "dependency_install": {
        "bytes": 14250,
        "sha256": "4c942252eadd1c99f4657853721c17404edc1abb67f1d8a4d403d7bca29726c3",
        "git_blob": "110a2c8d5b7336fb2930ce6204e71fada9b3f927"
    },
    "actual_imports": {
        "bytes": 1983,
        "sha256": "9eca90b340a165359fd46350777d25d1fbb80fb22990669072d8b4155f6227e0",
        "git_blob": "95955c237e68747515843c7e21a43bd20e0f61be"
    },
    "wheel_plan": {
        "bytes": 19606,
        "sha256": "013c095d57360945af49b453cfe910f97fe887def85d15f6a0c4056dda23f0c8",
        "git_blob": "53b105f4246ef1d842ff2ee06d7f2671235384cf"
    },
    "portable_manifest": {
        "bytes": 28080,
        "sha256": "f7ca905a8426dfb62a4c67bd3c53350f7204048815bade98263ffa2d0075b00d",
        "git_blob": "d310f9f97328a2966270d38cffe7ffbf065721a9"
    },
    "assets": {
        "bytes": 10298,
        "sha256": "81452aab6cbb52588dc4ff859e05fd0d02be550e6a710f50135a388a88ad4fda",
        "git_blob": "51c9300cd19eb092f1cfc7501b0452948d0272de"
    }
}
VERSIONS = {
    "einops": "0.8.2",
    "filelock": "3.20.3",
    "fsspec": "2025.9.0",
    "jinja2": "3.1.6",
    "markupsafe": "3.0.3",
    "mpmath": "1.3.0",
    "networkx": "3.5",
    "numpy": "2.4.6",
    "pillow": "13.0.0",
    "setuptools": "80.9.0",
    "sympy": "1.14.0",
    "torch": "2.14.1+cpu",
    "torchvision": "0.29.2+cpu",
    "typing-extensions": "4.15.0"
}
INSTALL_SOURCE = {"bytes":11095,"git_blob":"36ea70010498bcdada55368e2a56ccc6150ac08b","sha256":"7bf3c620bb4526d40b9faaa5a11d3bb10ed9a545cea0a61dc15aa394787d3ddd"}
IMPORT_SOURCE = {"bytes":4188,"git_blob":"5d7ca4866f073b20fa74d50dfa6b3f47a8ddbe85","sha256":"e725591f643a262db65db15fd57b0653f13dbd1be142716cf3dc86e930d39104"}
ASSET_SOURCE = {"bytes":12555,"sha256":"eb7d4cb7fb8c2e5a0f95ea47da37c14ad54f17443b4fb04d08d9f6c58f3e4149","git_blob":"f8f003b14509b2c6fce2745d31f267627b0002b3"}
COMMON = {"bytes":8864,"git_blob":"67b78e9bdd7324b669fcddb787302b5ef1af2e93","sha256":"b8584781a91e088e9f882a6a57f2368afb590d3dfcae205d79699b8fcd80bc5c"}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def strict_json(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, "Duplicate JSON key")
            out[key] = value
        return out

    def real(word):
        value = float(word)
        need(math.isfinite(value), "Nonfinite JSON number")
        return value

    def constant(word):
        raise ValueError("Nonfinite JSON constant: " + word)

    return json.loads(raw, object_pairs_hook=pairs, parse_float=real, parse_constant=constant)


def signature(path):
    path = Path(path)
    info = path.lstat()
    need(path.is_absolute() and path.resolve() == path and stat.S_ISREG(info.st_mode)
         and info.st_uid == os.getuid() and info.st_nlink == 1, "Owned canonical ordinary file: " + str(path))
    return [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns]


def read(path, pin=None, cap=512 * 1024):
    before = signature(path)
    need(0 <= before[2] <= cap, "Bounded input: " + str(path))
    with Path(path).open("rb") as handle:
        raw = handle.read(cap + 1)
    need(len(raw) == before[2] and signature(path) == before, "Input changed: " + str(path))
    actual = identity(raw)
    if pin is not None:
        need(isinstance(pin, dict) and type(pin.get("bytes")) is int
             and pin["bytes"] > 0 and isinstance(pin.get("sha256"), str), "Complete external byte anchor")
        need(all(actual[key] == pin[key] for key in ("bytes", "sha256")), "Input byte identity: " + str(path))
        if "git_blob" in pin:
            need(actual["git_blob"] == pin["git_blob"], "Input Git blob: " + str(path))
    return raw


def descriptor(path, raw):
    return {"path": str(path), **identity(raw)}


def remaining(deadline):
    need(time.monotonic() < deadline, "Single admission deadline exhausted")


def verify(config_path, config_sha256, manifest_path, deadline):
    remaining(deadline)
    checked = []

    def record(path, pin=None):
        remaining(deadline)
        raw = read(path, pin)
        checked.append(descriptor(path, raw))
        return strict_json(raw)

    raw_config = read(config_path)
    need(identity(raw_config)["sha256"] == config_sha256, "Frozen final config SHA")
    checked.append(descriptor(config_path, raw_config))
    cfg = strict_json(raw_config)
    bindings = cfg["preparation_bindings"]
    need(bindings["schema"] == "muni-desktop-v3-semantic-preparation-bindings"
         and bindings["configuration_ready"] is True, "Pending preparation config cannot run")
    need(cfg["route"] == "cpu_reference", "Original CPU reference route")
    expected_paths = {
        "clip_checkpoint": str(ROOT / "assets/ViT-L-14.pt"),
        "muni_checkpoint": str(ROOT / "assets/muni_poe.pth"),
        "key_map": str(ROOT / "components/WEIGHT_MAP.json"), "inventory_root": str(ROOT / "inventory"),
        "muni_components_root": str(ROOT / "components"), "cursor_root": str(ROOT / "cursor"),
        "images_root": str(ROOT / "assets/small"), "stats_root": str(ROOT / "assets/small")}
    need(cfg["paths"] == expected_paths and cfg["scientific_output"] == str(ROOT / "science"),
         "Frozen relocation paths")
    science = ROOT / "science"
    need(not science.is_symlink() and (not science.exists() or
         (science.is_dir() and not any(science.iterdir()))), "No prior quality output")

    locations = {"source_stage": ROOT / "source_stage.json",
                 "dependency_install": ROOT / "dependencies_install_v3/receipt.json",
                 "assets": ROOT / "asset_transport_v1/receipt.json"}
    external_terminals = {}
    for name, path in locations.items():
        binding = bindings[name]
        need(binding["path"] == str(path), "Exact preparation path")
        need(type(binding["normal_terminal_exit_code"]) is int and binding["normal_terminal_exit_code"] == 0
             and binding["normal_terminal_verified_by_root"] is True, "Root must reconcile actual successful terminal")
        terminal = binding["normal_terminal_evidence"]
        terminal_path = ROOT / "admission_inputs_v3" / (name + ".terminal.json")
        need(terminal["path"] == str(terminal_path), "Fixed external terminal record path")
        terminal_raw = read(terminal_path, terminal, cap=64 * 1024)
        checked.append(descriptor(terminal_path, terminal_raw))
        external_terminals[name] = {"identity": identity(terminal_raw), "root_asserted_exit_code": 0,
                                   "bytes_verified_here": True, "service_semantics_requeried_here": False}

    manifest = record(manifest_path, PINS["portable_manifest"])
    stage = record(locations["source_stage"], PINS["source_stage"])
    need({k: bindings["source_stage"][k] for k in ("bytes", "sha256")} ==
         {k: PINS["source_stage"][k] for k in ("bytes", "sha256")}, "Actual source-stage binding")
    need(stage["schema"] == "muni-desktop-exact-source-stage-v1" and stage["complete"] is True
         and stage["errors"] == [] and stage["file_count"] == 42 and stage["decoded_source_bytes"] == 597103
         and stage["scientific19_unchanged"] is True and stage["scientific_code_imports"] == 0
         and stage["model_forwards"] == 0 and stage["portable_manifest"] == PINS["portable_manifest"]
         and stage["original_scientific_closure_git_blob"] == "e88cda304471862ef4fbf70d0c6b12cf3df0b7bc",
         "Actual complete original 42-source stage")
    expected = {row["path"]: {k: row[k] for k in ("bytes", "sha256", "git_blob")}
                for row in manifest["files"] + [manifest["immutable_loader"]]}
    actual = {row["path"]: {k: row[k] for k in ("bytes", "sha256", "git_blob")} for row in stage["files"]}
    need(len(expected) == len(actual) == len(stage["files"]) == 42 and actual == expected,
         "Stage exact file set and three identities")
    for name, pin in expected.items():
        remaining(deadline)
        path = ROOT / name
        need(path.is_relative_to(ROOT), "Source outside task")
        raw = read(path, pin)
        checked.append(descriptor(path, raw))

    dep = record(locations["dependency_install"], PINS["dependency_install"])
    need({k: bindings["dependency_install"][k] for k in ("bytes", "sha256")} ==
         {k: PINS["dependency_install"][k] for k in ("bytes", "sha256")}, "Actual V3 dependency binding")
    need(cfg["dependency_receipt"] == str(locations["dependency_install"]), "Legacy config points to V3 install")
    need(dep["schema"] == "muni-desktop-dependency-install-v3" and dep["complete"] is True
         and dep["source"] == INSTALL_SOURCE and dep["runtime"] == COMMON and dep["import_verifier"] == IMPORT_SOURCE
         and dep["model_forwards"] == dep["science_launches"] == 0 and dep["automatic_retry"] is False,
         "Actual complete reviewed dependency V3")
    commands = dep["commands"]
    need([row["label"] for row in commands] == ["install", "pip_check", "five_imports", "pip_freeze"]
         and all(row["started"] is True and type(row["returncode"]) is int and row["returncode"] == 0
                 and row["group_absent"] is True and row["cleanup_deadline_met"] is True for row in commands),
         "Install, pip check and five imports must all have actually succeeded")
    plan = record(ROOT / "dependencies_install_v3/frozen_wheels.json", PINS["wheel_plan"])
    imports = record(ROOT / "dependencies_install_v3/actual_imports.json", PINS["actual_imports"])
    need(dep["plan"] == PINS["wheel_plan"] and dep["actual_imports"] == PINS["actual_imports"]
         and dep["actual_imports_content"] == imports, "Same actual import/plan bytes")
    need(plan["schema"] == "muni-desktop-frozen-wheels-v1" and plan["complete"] is True
         and plan["quality_output_observed"] is False and plan["torch_fixed"] == "2.14.1+cpu"
         and plan["original_lock"]["git_blob"] == "289f1d16a94510d97255b08926dca12d01303c1f"
         and plan["original_lock"]["sha256"] == "3de3095b88055a3f36418d27e007c579f18bb4f04548ec84f0232b8cfb69184c",
         "Real resolved wheel plan preserves original CPU lock")
    wheels = {row["name"]: row for row in plan["wheels"]}
    installed = {row["name"]: row for row in dep["wheelhouse"]}
    need(len(plan["wheels"]) == len(wheels) == len(installed) == len(dep["wheelhouse"]) == 14
         and {name: row["version"] for name, row in wheels.items()} == VERSIONS
         and all(installed[name]["version"] == row["version"] and installed[name]["sha256"] == row["sha256"]
                 for name, row in wheels.items()), "All 14 actual locked wheels")
    need(imports["schema"] == "muni-five-real-imports-v1" and imports["complete"] is True and imports["errors"] == []
         and imports["installed_distribution_versions"] == VERSIONS and imports["prefix"] == str(ROOT / "venv")
         and imports["model_forwards"] == imports["scientific_outputs"] == 0
         and imports["torch_threads"] == imports["torch_interop_threads"] == 1
         and set(imports["packages"]) == {"torch", "torchvision", "numpy", "pillow", "einops"},
         "Five actual imports and all frozen installed versions")
    for name, item in imports["packages"].items():
        need(item["version"] == VERSIONS[name] and Path(item["module_path"]).is_relative_to(ROOT / "venv"),
             "Actual import from the ordinary task venv")
    need(imports["torchvision_requires_torch"]
         and all(row["fixed_torch_satisfies"] is True for row in imports["torchvision_requires_torch"]
                 if row["active"] is True), "Real torchvision metadata supports fixed Torch")

    need({k: bindings["assets"][k] for k in ("bytes", "sha256")} ==
         {k: PINS["assets"][k] for k in ("bytes", "sha256")}, "Actual complete asset receipt binding")
    assets = record(locations["assets"], PINS["assets"])
    need(assets["schema"] == "muni-desktop-fixed-public-assets-v1" and assets["complete"] is True
         and assets["errors"] == [] and assets["source"] == ASSET_SOURCE and assets["runtime"] == COMMON
         and assets["manifest"] == PINS["portable_manifest"] and assets["model_forwards"] == 0
         and assets["automatic_retries"] == assets["automatic_resumptions"] == 0, "Completed original asset job")
    by_path = {row["path"]: row for row in assets["assets"]}
    need(len(by_path) == len(assets["assets"]) == len(manifest["assets"]) == 12
         and set(by_path) == {row["path"] for row in manifest["assets"]}, "Exact twelve completed assets")
    asset_records, total, images = [], 0, 0
    for spec in manifest["assets"]:
        remaining(deadline)
        row, path = by_path[spec["path"]], ROOT / spec["path"]
        sig = signature(path)
        need(row["complete"] is True and row["expected_sha256"] == row["sha256"] == spec["sha256"]
             and row["expected_bytes"] == spec["bytes"] and row["original_public_url"] == spec["url"]
             and type(row["bytes"]) is int and sig[2] == row["bytes"] > 0, "Complete exact asset identity")
        if spec["bytes"] is None:
            need(row["bytes"] <= 8 * MIB, "Original per-image bound")
            images += row["bytes"]
        else:
            need(row["bytes"] == spec["bytes"], "Fixed intact weight/statistic size")
        total += row["bytes"]
        asset_records.append({"path": str(path), "bytes": row["bytes"], "sha256": row["sha256"],
                              "stat_before": sig})
    need(images <= 32 * MIB and total <= 2282180074 and total == assets["named_asset_bytes"]
         and images == assets["named_image_bytes"], "Original aggregate asset budget")
    route_pin = bindings["route_evidence"]
    need(route_pin["path"] == cfg["route_evidence"] == str(ROOT / "route_evidence.json"), "Frozen route evidence path")
    route = record(ROOT / "route_evidence.json", route_pin)
    need(route["selected_route"] == "cpu_reference" and route["quality_output_observed"] is False
         and route["normal_cloud_exact_asset_admitted"] is False, "Prospective cloud-priority route")
    remaining(deadline)
    return {"schema": "muni-preparation-semantics-v3", "complete": True, "checked_files": checked,
            "assets": asset_records, "expected_versions": VERSIONS, "expected_packages": imports["packages"],
            "source_files_checked": 42, "wheel_count": 14, "real_import_count": 5, "asset_count": 12,
            "external_terminals": external_terminals, "external_terminal_semantics_verified_by_root": True,
            "provider_or_H_calls_here": 0, "large_asset_rehash_delegated_to_original_admission": True,
            "model_forwards": 0, "scientific_outputs": 0}


def check_after(evidence, legacy, deadline):
    need(legacy["schema"] == "muni-natural-feature-admission-v1" and legacy["complete"] is True
         and legacy["quality_output_observed"] is False and legacy["errors"] == [], "Original admission must succeed")
    actual = {row["path"]: row for row in legacy["assets"]}
    need(len(actual) == len(legacy["assets"]), "No duplicate legacy asset descriptors")
    for row in evidence["assets"]:
        remaining(deadline)
        need(signature(row["path"]) == row["stat_before"], "Asset changed during admission")
        item = actual.get(row["path"], {})
        need(item.get("bytes") == row["bytes"] and item.get("sha256") == row["sha256"],
             "Original independent asset hashes must match completed transport")
    for row in evidence["checked_files"]:
        remaining(deadline)
        read(row["path"], row)
    return True
