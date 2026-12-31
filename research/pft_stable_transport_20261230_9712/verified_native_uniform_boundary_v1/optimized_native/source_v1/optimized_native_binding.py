"""Byte-snapshot and metadata bindings for one independent optimized native replay."""
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import zipfile

ROLES = {"input", "input_manifest", "candidate", "candidate_manifest", "construction_seal",
         "construction_public", "strict_public", "strict_operator", "global_freeze",
         "original_native_manifest", "original_parameter_archive", "native_source"}
INPUT_ARRAYS = {"base_ln_weight", "base_ln_bias", "base_w1", "base_b1", "a1", "b1",
                "base_w3", "base_b3", "a3", "b3", "marker_m", "h1", "native_z",
                "captured_h3", "captured_logits", "target_slots"}


def increment(trace, key, amount=1):
    trace["work"][key] = trace["work"].get(key, 0) + amount


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def parse_json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate_JSON_key")
            result[key] = value
        return result
    def reject(value):
        raise ValueError("nonfinite_JSON_literal")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject)


def spec(name, raw):
    return {"name": name, "bytes": len(raw), "sha256": sha(raw)}


def read_bound(path, expected, trace):
    increment(trace, "file_reads_attempted")
    path = Path(path)
    if not path.is_absolute() or path.name != expected["name"] or type(expected["bytes"]) is not int or not 0 < expected["bytes"] <= 16777216:
        raise ValueError("file_identity_invalid")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size != expected["bytes"]:
            raise ValueError("regular_single_link_bound_file_required")
        raw = stream.read(expected["bytes"] + 1)
        increment(trace, "file_bytes_read", len(raw))
        after = os.fstat(stream.fileno())
    identity = lambda st: (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
    if identity(before) != identity(after) or spec(path.name, raw) != expected:
        raise ValueError("file_bytes_or_version_changed")
    increment(trace, "file_reads_completed")
    return raw


def validate_protocol(protocol):
    if protocol.get("schema") != "hepta.optimized_native.protocol.v1":
        raise ValueError("wrong_independent_native_protocol")
    if set(protocol.get("source_files", {})) != {"core", "binding", "runner", "operator", "controls"}:
        raise ValueError("complete_source_roster_required")
    if set(protocol.get("files", {})) != ROLES:
        raise ValueError("complete_input_roster_required")
    if protocol.get("calls") != {"baseline_scorer_forwards": 6, "candidate_scorer_forwards": 6}:
        raise ValueError("fixed_six_plus_six_budget_required")
    if protocol.get("torch") != "2.13.0+cpu" or protocol.get("dtype") != "float32":
        raise ValueError("fixed_original_Torch_CPU_profile_required")
    if protocol.get("parameter_fields") != 10 or protocol.get("candidate_arrays") != 15:
        raise ValueError("complete_field_and_array_scope_required")
    for key in ["encoder_forwards", "new_candidates", "f64_reference_forwards", "production_writes"]:
        if type(protocol.get(key)) is not int or protocol[key] != 0:
            raise ValueError("read_only_original_scorer_scope_changed")
    if protocol.get("groups_concatenated_as_inputs") is not False or protocol.get("reconstruct_candidate") is not False:
        raise ValueError("no_concatenation_or_candidate_reconstruction")


def verify_documents(protocol, snapshots):
    documents = {role: parse_json(snapshots[role]) for role in ["input_manifest", "candidate_manifest", "construction_seal",
        "construction_public", "strict_public", "strict_operator", "original_native_manifest"]}
    manifest = documents["candidate_manifest"]
    seal = documents["construction_seal"]
    public = documents["construction_public"]
    strict = documents["strict_public"]
    operator = documents["strict_operator"]
    original = documents["original_native_manifest"]
    files = protocol["files"]
    if manifest.get("schema") != "hepta.rank2-piecewise.candidate-manifest.v1" or manifest.get("parent_id") != protocol["parent_id"]:
        raise ValueError("optimized_candidate_manifest_parent_mismatch")
    if manifest.get("candidate") != files["candidate"]:
        raise ValueError("candidate_NPZ_not_bound_by_manifest")
    if manifest.get("freeze_sha256") != files["global_freeze"]["sha256"] or seal.get("freeze_sha256") != manifest["freeze_sha256"]:
        raise ValueError("global_construction_freeze_mismatch")
    if seal.get("schema") != "hepta.rank2-piecewise.seal.v1" or seal.get("status") != "constructed_and_receivers_verified":
        raise ValueError("construction_not_sealed_and_qualified")
    for role in ["candidate", "candidate_manifest", "construction_public"]:
        matches = [row for row in seal["files"] if row.get("name") == files[role]["name"]]
        if matches != [files[role]]:
            raise ValueError("consumed_construction_artifact_not_sealed:" + role)
    if public.get("status") != "constructed_and_receivers_verified" or public.get("bound_bytes_unchanged") is not True:
        raise ValueError("construction_public_not_qualified")
    if public.get("new_candidates_attempted") != 1 or public.get("new_candidates_completed") != 1 or public.get("native_Torch_forwards") != 0:
        raise ValueError("single_constructed_never_native_candidate_required")
    if strict.get("schema") != "hepta.rank2-optimized-strict.result.v1" or strict.get("status") != "evaluated":
        raise ValueError("wrong_strict_metadata")
    for key in ["all_six_probability_admissions", "all_six_strict_argmax", "head_bitwise_matches_new_u_and_original_base_w",
                "unchanged_other_eight_fields", "bound_bytes_unchanged"]:
        if strict.get(key) is not True:
            raise ValueError("strict_prerequisite_not_passed:" + key)
    if strict.get("completed_interval_graph_groups") != 6 or strict.get("head_rule_trace", {}).get("verified") is not True:
        raise ValueError("strict_group_or_head_rule_gate_incomplete")
    if operator.get("exit_code") != 0 or operator.get("timed_out") is not False or operator.get("operator_error") is not None:
        raise ValueError("strict_operator_not_successful")
    if operator.get("freeze_sha256") != strict.get("freeze_sha256"):
        raise ValueError("strict_operator_freeze_mismatch")
    for name, role in [("candidate", "candidate"), ("manifest", "candidate_manifest"), ("seal", "construction_seal"),
                       ("result", "construction_public"), ("freeze", "global_freeze")]:
        if strict["new_artifact_sha256"].get(name) != files[role]["sha256"]:
            raise ValueError("strict_evidence_not_for_this_candidate:" + name)
    if strict["original_artifact_sha256"].get("input") != files["input"]["sha256"]:
        raise ValueError("strict_original_input_mismatch")
    if strict["original_artifact_sha256"].get("input_manifest") != files["input_manifest"]["sha256"]:
        raise ValueError("strict_original_input_manifest_mismatch")
    bound_input = documents["input_manifest"]["private_artifact"]
    if {"name": bound_input["filename"], "bytes": bound_input["bytes"], "sha256": bound_input["sha256"]} != files["input"]:
        raise ValueError("original_input_bytes_not_bound")
    if original.get("schema") != "hepta.joint_scale.actual_parameter_buffers.v1" or original.get("input_sha256") != files["input"]["sha256"]:
        raise ValueError("previous_original_parameter_manifest_mismatch")
    if original.get("original_arrays") != manifest.get("original_fields"):
        raise ValueError("original_ten_fields_differ_from_previous_native")
    if [row for row in original["archives"] if row["name"] == files["original_parameter_archive"]["name"]] != [files["original_parameter_archive"]]:
        raise ValueError("retained_original_archive_not_bound")
    return documents


def load_arrays(raw, expected, wanted, np, trace, role):
    increment(trace, role + "_NPZ_opens_attempted")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        info = archive.infolist()
        names = [row.filename for row in info]
        if len(info) > 64 or len(set(names)) != len(names) or sum(row.file_size for row in info) > 33554432:
            raise ValueError("NPZ_roster_or_size_cap_exceeded")
        if set(names) != {name + ".npy" for name in expected}:
            raise ValueError("NPZ_exact_manifest_member_roster_required")
    output = {}
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        increment(trace, role + "_NPZ_opens_completed")
        for key in sorted(wanted):
            increment(trace, role + "_array_decodes_attempted")
            value = archive[key].copy()
            increment(trace, role + "_array_decodes_completed")
            record = {"shape": list(value.shape), "dtype": str(value.dtype), "sha256": sha(np.ascontiguousarray(value).tobytes())}
            if record != expected[key] or value.dtype.byteorder == ">" or not np.isfinite(value).all():
                raise ValueError("loaded_array_not_bound_or_nonfinite:" + role + ":" + key)
            output[key] = value
            increment(trace, role + "_arrays_verified")
    return output
