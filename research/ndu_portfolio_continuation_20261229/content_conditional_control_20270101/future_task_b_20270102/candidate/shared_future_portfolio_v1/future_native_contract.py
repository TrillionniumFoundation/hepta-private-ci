"""Metadata crosslinks only: callers authenticate the actual new native execution."""
import copy
from shared_capture_conditional_selector_v1.return_contract import canonical, sha
from .future_bank import require

DESCRIPTOR_KEYS = {"schema", "binary", "build_freeze_sha256", "runner_source_generation",
    "native_qualification_sha256", "task_execution_profile_sha256", "maximum_groups",
    "maximum_group_seconds", "maximum_group_output_bytes", "protocol", "result_protocol",
    "authority"}
RECEIPT_KEYS = {"schema", "selector_source_generation", "query_sha256", "group_index",
    "group_count", "input_sha256", "output_sha256", "native_descriptor", "returncode",
    "native_completed_work", "process_receipt_sha256", "validation_receipt_sha256",
    "completed", "authority"}


def validate_descriptor(value):
    require(type(value) is dict and set(value) == DESCRIPTOR_KEYS,
            "explicit newly qualified native and Task B resource profile")
    result = copy.deepcopy(value)
    require(result["schema"] == "hepta.future-native-binding.v1" and
            result["authority"] == "DENY_ALL", "native is evidence, not owner authority")
    binary = result["binary"]
    require(type(binary) is dict and set(binary) == {"bytes", "sha256"} and
            type(binary["bytes"]) is int and 0 < binary["bytes"] <= 134_217_728,
            "actual new bounded binary identity")
    sha(binary["sha256"], "new native binary")
    for key in ("build_freeze_sha256", "runner_source_generation", "native_qualification_sha256",
                "task_execution_profile_sha256"):
        sha(result[key], key)
    require(type(result["maximum_groups"]) is int and result["maximum_groups"] == 6 and
            type(result["maximum_group_seconds"]) is int and result["maximum_group_seconds"] == 45
            and type(result["maximum_group_output_bytes"]) is int
            and result["maximum_group_output_bytes"] == 8_388_608,
            "Task B six-group scope is separate from earlier three-call qualification")
    require(result["protocol"] == "HEPTA_STOCHASTIC_FINITE_NDU_V1" and
            result["result_protocol"] == "HEPTA_STOCHASTIC_FINITE_NDU_RESULT_V1",
            "unchanged strict numeric ABI")
    return result


def validate_execution_receipt(receipt, descriptor, source, query_sha, index, groups, parsed):
    require(type(receipt) is dict and set(receipt) == RECEIPT_KEYS,
            "complete actual process and parser-validation crosslink")
    require(len(canonical(receipt)) <= 65536, "bounded native receipt")
    require(receipt["schema"] == "hepta.paired-future-native-execution.v1" and
            receipt["completed"] is True and receipt["authority"] == "DENY_ALL",
            "completed read-only native evidence")
    require(type(receipt["group_index"]) is int and type(receipt["group_count"]) is int
            and receipt["group_index"] == index and receipt["group_count"] == groups,
            "fixed complete group order")
    require(receipt["selector_source_generation"] == source and
            receipt["query_sha256"] == query_sha and
            receipt["input_sha256"] == parsed.input_sha256 and
            receipt["output_sha256"] == parsed.output_sha256,
            "new source, query and exact raw input/output identity")
    require(canonical(validate_descriptor(receipt["native_descriptor"])) == canonical(descriptor),
            "same new binary, build, qualifier and task execution budget")
    require(type(receipt["returncode"]) is int and receipt["returncode"] == 0 and
            type(receipt["native_completed_work"]) is int and
            receipt["native_completed_work"] == parsed.native_work,
            "successful process and all parsed numeric work")
    for key in ("process_receipt_sha256", "validation_receipt_sha256"):
        sha(receipt[key], "retained original " + key)
    return copy.deepcopy(receipt)
