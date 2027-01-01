"""Bounded exact head-key compatibility gate; no Tensor value operations."""
import hashlib
import json
from pathlib import Path
import sys
import traceback
POLICY = {
    "schema": "hepta.pythia14m.strict-head-schema-policy.v2",
    "expected_head_key": "lm_head.weight",
    "allowed_legacy_head_key": "embed_out.weight",
    "accepted_modes": ["identity", "unique_legacy_head_rename"],
    "expected_state_dtype": "torch.float32",
    "checkpoint_dtypes": ["torch.float16", "torch.float32"],
    "tensor_count_cap": 256, "key_character_cap": 256,
    "only_key_renaming": True, "tensor_objects_preserved": True,
    "strict_state_load": True,
    "official_model_source_sha256":
        "9368cb5bdcbc5703193a1e7c5ac0aa22ea6d167878ad8e09c31f185e668fe6ae",
    "official_conversion_mapping_sha256":
        "6e4085f1c941c55b4d12cdddcbb6134a683fe3639af853988bcb1c026ac2d88c",
    "all_tensor_finiteness_checked_by_this_helper": False,
    "raw_header_duplicate_keys_checked_by_this_helper": False,
    "raw_header_parser": "fixed safetensors.load_file, not reimplemented",
}
DETAIL_CAP = 262144

def encoded(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False,
                       indent=2, allow_nan=False) + "\n").encode()

def require(value, name):
    if not value:
        raise ValueError(name)

def write_record(path, data):
    with Path(path).open("xb") as stream:
        stream.write(data)
    return {"path": Path(path).name, "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}

def tensor_schema(state, tensor_type, label, report):
    require(isinstance(state, dict), label + "_must_be_tensor_dictionary")
    require(0 < len(state) <= POLICY["tensor_count_cap"], label + "_tensor_count")
    require(all(type(k) is str and 0 < len(k) <= POLICY["key_character_cap"]
                for k in state), label + "_key_contract")
    rows = {}
    report[label + "_inspections_attempted"] = 0
    report[label + "_inspections_completed"] = 0
    report[label + "_schema"] = rows
    for name in sorted(state):
        report[label + "_inspections_attempted"] += 1
        value = state[name]
        require(isinstance(value, tensor_type), label + "_non_tensor")
        shape = tuple(value.shape)
        require(len(shape) <= 4 and all(type(n) is int and 0 < n <= 50304
                                       for n in shape), label + "_shape_contract")
        require(value.device.type == "cpu" and str(value.layout) == "torch.strided",
                label + "_device_or_layout")
        rows[name] = {"shape": list(shape), "dtype": str(value.dtype),
                      "device": "cpu", "layout": "torch.strided"}
        report[label + "_inspections_completed"] += 1
    return rows

def admit_checkpoint(model, checkpoint, tensor_type, policy, out, result):
    report = {"schema": "hepta.pythia14m.strict-load-schema-record.v2",
              "status": "checking", "policy": POLICY,
              "mapping_attempted": 0, "mapping_completed": 0,
              "mapping_object_checks": 0, "tensor_value_operations": 0,
              "tensor_hash_operations": 0}
    result["loader_schema"] = report
    try:
        require(policy == POLICY, "loader_policy_does_not_match_frozen_rule")
        head = model.get_output_embeddings()
        require(getattr(model, "lm_head", None) is head,
                "output_head_registered_module_identity")
        report["registered_head_module"] = "lm_head"
        require(getattr(head, "weight", None) is not None
                and getattr(head, "bias", None) is None, "output_head_module")
        named = list(model.named_parameters(remove_duplicate=False))
        require(len(named) <= POLICY["tensor_count_cap"]
                and len({k for k, _ in named}) == len(named), "named_parameter_roster")
        names = [k for k, v in named if v is head.weight]
        require(names == [POLICY["expected_head_key"]], "head_parameter_identity_or_alias")
        head_key = names[0]
        report["actual_output_parameter_key"] = head_key
        report["actual_output_parameter_alias_count"] = len(names)
        expected = tensor_schema(model.state_dict(), tensor_type, "expected", report)
        actual = tensor_schema(checkpoint, tensor_type, "checkpoint", report)
        require(head_key in expected and expected[head_key]["shape"] == [50304, 128],
                "head_state_shape")
        require(all(r["dtype"] == POLICY["expected_state_dtype"]
                    for r in expected.values()), "expected_state_not_f32")
        require(all(r["dtype"] in POLICY["checkpoint_dtypes"]
                    for r in actual.values()), "checkpoint_dtype_not_lossless_f16_or_f32")
        missing = sorted(set(expected) - set(actual))
        unexpected = sorted(set(actual) - set(expected))
        report["unmapped_missing_keys"] = missing
        report["unmapped_unexpected_keys"] = unexpected
        old = POLICY["allowed_legacy_head_key"]
        if not missing and not unexpected:
            mode, remap = "identity", {k: k for k in actual}
        else:
            require(missing == [head_key] and unexpected == [old]
                    and old not in expected and head_key not in checkpoint,
                    "difference_is_not_the_unique_approved_head_rename")
            mode = "unique_legacy_head_rename"
            remap = {k: head_key if k == old else k for k in actual}
        require(len(set(remap.values())) == len(remap), "mapped_key_collision")
        require(set(remap.values()) == set(expected), "mapped_key_roster")
        report["mode"] = mode
        report["key_mapping"] = remap
        report["shape_mismatches"] = [
            {"checkpoint_key": k, "model_key": dest,
             "checkpoint_shape": actual[k]["shape"], "model_shape": expected[dest]["shape"]}
            for k, dest in remap.items() if actual[k]["shape"] != expected[dest]["shape"]]
        require(not report["shape_mismatches"], "checkpoint_model_shape_mismatch")
        report["dtype_copy_semantics"] = {
            k: actual[k]["dtype"] + " -> " + expected[dest]["dtype"]
            for k, dest in remap.items()}
        report["mapping_attempted"] = 1
        mapped = {dest: checkpoint[k] for k, dest in remap.items()}
        for k, dest in remap.items():
            require(mapped[dest] is checkpoint[k], "mapping_changed_tensor_object")
            report["mapping_object_checks"] += 1
        report["mapping_completed"] = 1
        report["status"] = "admitted_before_strict_copy"
        return mapped, head_key, head
    except Exception as error:
        report["status"] = "rejected_before_strict_copy"
        report["rejection"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        result["loader_schema_record"] = write_record(
            Path(out) / "LOAD_SCHEMA.private.json", encoded(report))

def load_checkpoint_strict(model, checkpoint, tensor_type, policy, out, result, loads):
    mapped, key, head = admit_checkpoint(model, checkpoint, tensor_type, policy, out, result)
    loads["strict_state_load_attempted"] += 1
    loaded = model.load_state_dict(mapped, strict=True)
    loads["strict_state_load_completed"] += 1
    result["strict_load_keys"] = {"missing": list(loaded.missing_keys),
                                 "unexpected": list(loaded.unexpected_keys)}
    require(not loaded.missing_keys and not loaded.unexpected_keys,
            "strict_load_returned_unmatched_keys")
    return key, head

def record_exception(error, out, result):
    message = str(error).encode("utf-8", "backslashreplace")
    stack = "".join(traceback.format_exception(error)).encode("utf-8", "backslashreplace")
    detail = {"schema": "hepta.pythia14m.exception-detail.v2",
              "type": type(error).__name__, "phase": result.get("phase"),
              "original_message_bytes": len(message),
              "original_message_sha256": hashlib.sha256(message).hexdigest(),
              "original_traceback_bytes": len(stack),
              "original_traceback_sha256": hashlib.sha256(stack).hexdigest()}
    budget = DETAIL_CAP
    while True:
        detail["message"] = message[:budget].decode("utf-8", "replace")
        detail["traceback"] = stack[:budget].decode("utf-8", "replace")
        detail["truncated"] = len(message) > budget or len(stack) > budget
        data = encoded(detail)
        if len(data) <= DETAIL_CAP:
            break
        budget //= 2
    try:
        result["failure_detail"] = {**write_record(
            Path(out) / "EXCEPTION.private.json", data), "persisted": True,
            "truncated": detail["truncated"]}
    except Exception as write_error:
        result["failure_detail"] = {"persisted": False,
            "write_error_type": type(write_error).__name__, "truncated": detail["truncated"]}
        try:
            sys.stderr.write(data.decode())
            sys.stderr.flush()
            result["failure_detail"]["stderr_fallback_completed"] = True
        except Exception as log_error:
            result["failure_detail"]["stderr_fallback_completed"] = False
            result["failure_detail"]["stderr_error_type"] = type(log_error).__name__

