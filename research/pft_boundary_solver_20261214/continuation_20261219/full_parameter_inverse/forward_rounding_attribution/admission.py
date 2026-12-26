"""Read-only admission of correction states and runtime source bindings."""
import hashlib
import importlib
import io
import json
import os
from pathlib import Path, PurePosixPath


def require(condition, message):
    if not condition:
        raise ValueError(message)


def regular(path):
    path = Path(path)
    require(path.is_absolute() and path.is_file(), "absolute regular file required")
    require(not any(item.is_symlink() for item in (path, *path.parents)), "symlink component rejected")
    return path.resolve()


def sha(path):
    with regular(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def artifact(path, relative_to=None):
    path = regular(path)
    return {"filename": str(path.relative_to(relative_to)) if relative_to else str(path),
            "sha256": sha(path), "file_bytes": path.stat().st_size}


def tree_bytes(root):
    root = Path(root)
    if not root.exists():
        return 0
    require(root.is_dir() and not root.is_symlink(), "regular output directory required")
    total = 0
    for path in root.rglob("*"):
        require(not path.is_symlink(), "output symlink rejected")
        if path.is_file():
            total += path.stat().st_size
        else:
            require(path.is_dir(), "nonregular output entry rejected")
    return total


def write_new(path, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    require(len(raw) <= 1024**2, "harness JSON exceeds one MiB")
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def bind_installed_sources(protocol, source_receipt):
    bound = {}
    for item in protocol["installed_transformers_sources"]:
        name = item["module"]
        expected = source_receipt["runtime_files"][name]
        module = importlib.import_module(name)
        path = regular(module.__file__)
        require(str(path) == expected["path"] == str(regular(item["path"])),
                "loaded module does not bind admitted source: " + name)
        require(path.stat().st_size == item["bytes"] == expected["bytes"] and
                sha(path) == item["sha256"] == expected["sha256"],
                "runtime source changed after import: " + name)
        bound[name] = {**expected, "module_file": str(path), "bound_after_import": True}
    return bound


def admit_record(root, item, records):
    relative = PurePosixPath(item["filename"])
    require(not relative.is_absolute() and ".." not in relative.parts and "\\" not in str(relative)
            and bool(relative.parts), "invalid historical artifact path")
    path = regular(Path(root) / str(relative))
    require(Path(root).resolve() in path.parents, "historical artifact escaped run directory")
    require(0 < item["file_bytes"] <= 8 * 1024**2, "historical artifact size outside admission limit")
    raw = path.read_bytes()
    require(len(raw) == item["file_bytes"] and hashlib.sha256(raw).hexdigest() == item["sha256"],
            "historical artifact bytes differ: " + str(relative))
    record = {"filename": str(path), "sha256": item["sha256"], "file_bytes": len(raw)}
    require(str(path) not in records or records[str(path)] == record, "conflicting artifact identity")
    records[str(path)] = record
    return raw


def prefixed(item):
    return {**item, "filename": "correction/" + item["filename"]}


def load_observation(root, item, records, vocabulary, expected_log_probs):
    import numpy as np
    raw = admit_record(root, item, records)
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        require(len(archive.files) == 2 and set(archive.files) == {"log_probs", "logits"},
                "historical observation keys differ")
        values, logits = archive["log_probs"].copy(), archive["logits"].copy()
    require(values.dtype == np.dtype("float64") and values.shape == (2,)
            and logits.dtype == np.dtype("float32") and logits.shape == (2, vocabulary),
            "historical observation dtype/shape differs")
    require(np.isfinite(values).all() and np.isfinite(logits).all(), "nonfinite historical observation")
    expected = np.asarray(expected_log_probs, dtype=np.float64)
    require(expected.shape == (2,) and values.tobytes() == expected.tobytes(),
            "historical JSON and NPZ log-probs differ")
    require(item.get("exact_readback_verified") is True and
            item.get("array_bytes") == values.nbytes + logits.nbytes,
            "historical observation readback metadata differs")
    values.flags.writeable = False
    logits.flags.writeable = False
    return {"log_probs": values, "logits": logits, "artifact": item}


def admit_correction(root, protocol, reference):
    import numpy as np
    root = Path(root)
    require(str(root) == protocol["correction_run_directory"], "fixed correction run directory required")
    records = {}
    result_path = regular(root / protocol["correction_result_filename"])
    result_raw = admit_record(root, {"filename": result_path.name, "file_bytes": result_path.stat().st_size,
                                    "sha256": protocol["correction_result_sha256"]}, records)
    result = json.loads(result_raw)
    require(result["schema"] == "pft.frozen-j-correction.execution-result.v1" and
            result["protocol_completed"] is True and result["parent_parameters_and_buffers_restored"] is True
            and result["initial_parent_state_verified"] is True, "completed restored correction protocol required")
    require(result["source_manifest_sha256"] == protocol["correction_source_freeze_sha256"]
            and result["reference_result_sha256"] == protocol["reference_result_sha256"],
            "correction reference/source identity differs")
    item = result["correction_result_artifact"]
    require(item["filename"] == "correction/CORRECTION_RESULT.json" and
            item["sha256"] == protocol["correction_core_result_sha256"] and
            item["file_bytes"] == protocol["correction_core_result_bytes"], "fixed correction core identity differs")
    core = json.loads(admit_record(root, item, records))
    parent_sha = reference["experiment"]["state_identity"]["full_parameter_buffer_sha256"]
    require(core["schema"] == "pft.frozen-j-correction.core-result.v1" and
            core["protocol_completed"] is True and core["parent_parameters_and_buffers_restored"] is True
            and core["parent_parameter_buffer_sha256"] == parent_sha
            and core["reference_result_sha256"] == protocol["reference_result_sha256"],
            "correction core provenance or parent state differs")
    names = protocol["old_inverse_arm_names"]
    require(set(core["arms"]) == set(result["summary"]["arms"]) == set(names),
            "exact historical arms required")
    gram = np.asarray(reference["experiment"]["gram"], dtype=np.float64)
    require(gram.shape == (2, 2) and np.isfinite(gram).all(), "original finite Gram required")
    parameter_names = [item["name"] for item in reference["experiment"]["jacobian_artifacts"]]
    points, coefficient_checks = [], []
    for arm, epsilon in zip(names, protocol["epsilon_order"]):
        history, compact = core["arms"][arm], result["summary"]["arms"][arm]
        require(history["epsilon"] == compact["epsilon"] == epsilon and len(history["points"]) == 12
                and len(compact["points"]) == 12 and history["parent_restored"] is True,
                "fixed twelve-point historical arm required; no fallback point")
        for index in protocol["point_indices"]:
            point, summary = history["points"][index], compact["points"][index]
            label = arm + "__point_%02d" % index
            for key in ("index", "label", "section_z", "dual_coefficients", "actual_log_probs",
                        "installed_parameter_buffer_sha256", "model_forward_completed", "parent_restored"):
                require(point[key] == summary[key], "historical core/summary point differs: " + key)
            require(point["index"] == index and point["label"] == label and
                    point["model_forward_completed"] is True and point["parent_restored"] is True
                    and point["state_before_install"] == parent_sha and
                    point["restored_parameter_buffer_sha256"] == parent_sha,
                    "fixed historical point identity/restoration differs")
            z, coefficients = (np.asarray(point[key], dtype=np.float64)
                               for key in ("section_z", "dual_coefficients"))
            require(z.shape == coefficients.shape == (2,) and np.isfinite(z).all()
                    and np.isfinite(coefficients).all(), "finite stored section/dual coordinates required")
            residual = float(np.linalg.norm(gram @ coefficients - z))
            threshold = protocol["stored_coefficient_residual_relative_tolerance"] * max(1.0, float(np.linalg.norm(z)))
            require(residual <= threshold, "stored coefficients fail fixed Gram check; no re-solve")
            coefficient_checks.append({"label": label, "residual": residual, "threshold": threshold})
            observation_item = prefixed(point["observation"]["artifact"])
            require(observation_item == summary["observation_artifact"] and
                    point["observation"]["parameter_buffer_sha256"] == point["installed_parameter_buffer_sha256"],
                    "historical observation/state identity differs")
            observed = load_observation(root, observation_item, records, protocol["vocabulary"], point["actual_log_probs"])
            install_item = prefixed(point["installation_details_artifact"])
            require(install_item == summary["installation_details_artifact"], "installation artifact identities differ")
            installation = json.loads(admit_record(root, install_item, records))
            require(installation["arm"] == label and installation["status"] == "installed"
                    and installation["restoration_verified"] is True and
                    installation["installed_parameter_buffer_sha256"] == point["installed_parameter_buffer_sha256"],
                    "historical full installation record differs")
            per_parameter = installation["summary"]["per_parameter"]
            require(len(per_parameter) == protocol["expected_parameter_tensors"] and
                    [item["name"] for item in per_parameter] == parameter_names and
                    all(item["exact_word_readback_verified"] is True for item in per_parameter),
                    "historical installation does not cover all exact parameter readbacks")
            points.append({"arm": arm, "index": index, "label": label, "section_z": z,
                "coefficients": coefficients,
                "expected_installed_parameter_buffer_sha256": point["installed_parameter_buffer_sha256"],
                "historical_log_probs": observed["log_probs"], "historical_logits": observed["logits"],
                "observation_artifact": observation_item, "installation_details": installation})
    controls = {}
    for name in ("parent_before", "parent_after"):
        entry = core[name]
        require(entry["parameter_buffer_sha256"] == parent_sha, "historical parent observation state differs")
        controls[name] = load_observation(root, prefixed(entry["artifact"]), records,
                                           protocol["vocabulary"], entry["log_probs"])
        require(entry["log_probs"] == result["summary"][name + "_log_probs"],
                "historical parent summary/core values differ")
    admission = {"schema": "pft.forward-rounding-attribution.historical-admission.v1",
        "correction_result_sha256": protocol["correction_result_sha256"],
        "correction_core_sha256": protocol["correction_core_result_sha256"],
        "records": list(records.values()), "selected_labels": [point["label"] for point in points],
        "historical_coefficient_checks": coefficient_checks, "new_section_linear_solves": 0,
        "arrays_loaded_before_model_load": True, "fixed_point_selection": [0, 11]}
    return {"result": result, "core": core, "points": points, **controls, "admission": admission}


def recheck_historical(admission):
    for item in admission["records"]:
        path = regular(item["filename"])
        require(path.stat().st_size == item["file_bytes"] and sha(path) == item["sha256"],
                "historical artifact changed during attribution: " + str(path))


def write_auxiliary(root, filename, value):
    root = Path(root)
    require(Path(filename).name == filename, "top-level auxiliary artifact required")
    raw = (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    require(len(raw) <= 1024**2, "harness artifact exceeds one MiB")
    current = tree_bytes(root) - tree_bytes(root / "attribution")
    require(current + len(raw) <= 3 * 1024**2, "harness auxiliary budget exceeded")
    with (root / filename).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
