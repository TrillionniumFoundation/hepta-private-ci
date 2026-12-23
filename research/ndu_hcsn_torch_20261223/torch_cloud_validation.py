"""Standard-library gates for a complete frozen Torch qualification archive."""
import hashlib
import io
import json
from pathlib import PurePosixPath
import zipfile

COUNTS = dict(numerical_cases=96, finite_difference_directions=336,
              finite_difference_stencils=1344, structure_cases=20,
              invalid_cases=35, expected_evidence_cases=493)


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def unique_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate JSON key: "+key)
            result[key] = value
        return result
    def nonfinite(value):
        raise ValueError("Nonfinite JSON token: "+value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite)


def checked_zip(raw, wrapped=False):
    archive = zipfile.ZipFile(io.BytesIO(raw))
    try:
        names = archive.namelist()
        if len(names) != len(set(names)) or archive.testzip() is not None:
            raise ValueError("Archive duplicate member or CRC failure")
        for name in names:
            p = PurePosixPath(name)
            if p.is_absolute() or ".." in p.parts or p.as_posix() != name:
                raise ValueError("Unsafe archive member")
        manifest = unique_json(archive.read("FILE_MANIFEST.json"))
        if wrapped:
            manifest = manifest["files"]
        if set(manifest) != set(names)-{"FILE_MANIFEST.json"}:
            raise ValueError("Archive manifest member set differs")
        for name, expected in manifest.items():
            if identity(archive.read(name)) != expected:
                raise ValueError("Archive member identity differs: "+name)
        return archive, manifest
    except BaseException:
        archive.close()
        raise


def environment_gate(observed, expected):
    if observed.get("python") != expected["python"]:
        raise ValueError("Actual scientific Python version differs")
    if observed.get("actual_torch_version") != expected["packages"]["torch"]:
        raise ValueError("Actual Torch version differs")
    if (observed.get("torch_compiled_cuda") is not None
            or observed.get("computation_device") != "cpu"):
        raise ValueError("Expected the installed CPU-only Torch build")
    actual = observed.get("actual_modules", {})
    for name, version in expected["packages"].items():
        entry = actual.get(name, {})
        if (observed.get("package_versions", {}).get(name) != version
                or entry.get("version") != version
                or type(entry.get("module_file_bytes")) is not int
                or entry["module_file_bytes"] <= 0
                or not isinstance(entry.get("module_file_sha256"), str)
                or len(entry["module_file_sha256"]) != 64):
            raise ValueError("Actual import identity differs or is missing: "+name)
    return actual


def completed_science(raw, delivery, config):
    if identity(raw) != {k: delivery["archive"][k] for k in ("bytes", "sha256")}:
        raise ValueError("Scientific archive receipt differs")
    archive, manifest = checked_zip(raw)
    with archive:
        status = unique_json(archive.read("QUALIFICATION_STATUS.json"))
        if status.get("completed") is not True:
            raise ValueError("Scientific execution incomplete; preserve its prefix")
        for key, count in COUNTS.items():
            if type(status.get(key)) is not int or status[key] != count:
                raise ValueError("Scientific coverage differs: "+key)
        if (status.get("complete_evidence") is not True
                or status.get("evidence", {}).get("logical_cases") != 493):
            raise ValueError("Lossless evidence coverage differs")
        index = unique_json(archive.read("EVIDENCE_INDEX.json"))
        if len(index) != 493:
            raise ValueError("Evidence index must contain all 493 cases")
        paths = set()
        for name, entry in index.items():
            path = entry["path"]
            if path != "arrays/"+name+".npz" or path in paths:
                raise ValueError("Evidence case path differs")
            if manifest.get(path) != {k: entry[k] for k in ("bytes", "sha256")}:
                raise ValueError("Evidence case identity differs")
            paths.add(path)
        if {n for n in manifest if n.startswith("arrays/")} != paths:
            raise ValueError("Unindexed or missing evidence files")
        groups = {"numerical", "finite_difference", "structure", "invalid"}
        if set(status.get("semantic_groups", {})) != groups:
            raise ValueError("Semantic groups differ")
        for group in groups:
            result = unique_json(archive.read(group.upper()+"_RESULTS.json"))
            if result.get("passed") != status["semantic_groups"][group]:
                raise ValueError("Group status differs: "+group)
        before = unique_json(archive.read("ENVIRONMENT_BEFORE.json"))
        after = unique_json(archive.read("ENVIRONMENT_AFTER.json"))
        entries = environment_gate(before, config["environment"])
        if entries != environment_gate(after, config["environment"]):
            raise ValueError("Scientific import entry identities changed")
        for name, expected in config["scientific_sources"].items():
            if manifest.get("execution_source/"+name) != expected:
                raise ValueError("Retained scientific source differs: "+name)
        if manifest.get("execution_source/SOURCE_CLOSURE.json") != config["source_manifest"]:
            raise ValueError("Retained scientific source manifest differs")
        if identity(archive.read("VJP_PREREQUISITE.json")) != config["vjp_audit"]["raw_identity"]:
            raise ValueError("Retained prerequisite differs")
        models = unique_json(archive.read("MODEL_INPUT_IDENTITIES.json"))
        expected_models = [[s, a, 4] for s in (1103, 2207, 3301)
                           for a in ("phase_fixed", "phase_trainable")]
        if (models.get("selected_model_keys") != expected_models
                or models.get("decoded_dataset_keys") != ["x", "id"]
                or models.get("no_labels_targets_validation_or_test_decoded") is not True
                or len(models.get("selected_original_train_ids", [])) != 8):
            raise ValueError("Predeclared model/input boundary differs")
        if set(status.get("invariants", {})) != {
                "input_models_physics_unchanged", "source_unchanged",
                "original_archives_unchanged"}:
            raise ValueError("Scientific immutability gates are absent")
        gates = {"actual_import_versions_match_distribution", "torch_threads_one",
                 "torch_interop_threads_one", "deterministic_algorithms",
                 "cpu_autocast_disabled", "requested_blas_threads_one",
                 "observed_blas_threads_one_or_unavailable"}
        if any(set(status.get(k, {})) != gates for k in ("runtime_before", "runtime_after")):
            raise ValueError("Scientific runtime gates are absent")
        passed = status.get("passed") is True
        if (delivery.get("completed") is not True
                or delivery.get("scientific_passed") is not passed
                or delivery.get("artifact_cap_bytes") != 33554432
                or delivery.get("within_cap") is not (len(raw) <= 33554432)
                or delivery.get("original_archive_preserved") is not True
                or delivery["archive"].get("members") != len(manifest)+1
                or delivery["archive"].get("crc_passed") is not True):
            raise ValueError("Scientific delivery receipt is inconsistent")
        if passed != all(all(status[k].values()) for k in (
                "semantic_groups", "invariants", "runtime_before", "runtime_after")):
            raise ValueError("Overall scientific status is inconsistent")
        return dict(completed=True, scientific_passed=passed, coverage=COUNTS,
                    evidence=status["evidence"], scientific_archive=identity(raw),
                    scientific_members=len(manifest)+1, qualified_import_entries=entries,
                    environment_before=before, environment_after=after)
