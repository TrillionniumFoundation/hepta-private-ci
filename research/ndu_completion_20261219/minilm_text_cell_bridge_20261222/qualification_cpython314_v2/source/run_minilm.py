"""Two fixed qualification stages over the original Owner7 and real worker-host crate."""
from pathlib import Path
from hashlib import sha256
import json
import os
import re
import sys
import time
import byte_inputs as bio
import build_profile
import worker_checks as checks
from minilm_guards import (ROOT, SOURCE, TREE, CACHE, BUILD, INTEGRATION, TARGET, TOOLCHAIN,
    read_json, put_json, record_error, source_snapshot, tree_snapshot, cache_snapshot,
    command_environment, completed_H, retain_lib, artifact_after, output_inventory, decode)
from minilm_disk import WorkerDisk
from byte_inputs import require

PURE = (
 "minilm_text_sequence_v1::tests::minilm_q24_exact_ties_signed_zero_and_subnormal",
 "minilm_text_sequence_v1::tests::minilm_q24_nonfinite_range_and_noncanonical_words_reject",
 "minilm_text_sequence_v1::tests::minilm_packet_preserves_full384_shared_allocation_and_raw_identity",
 "minilm_text_sequence_v1::tests::minilm_packet_scope_epoch_request_and_runtime_cannot_be_rebound",
 "minilm_text_sequence_v1::tests::minilm_packet_last_word_mismatch_and_dimension_truncation_reject",
 "minilm_text_sequence_v1::tests::minilm_packet_token_masks_profile_and_unreturned_forward_reject",
 "minilm_text_sequence_v1::tests::minilm_packet_external_pin_and_extra_field_reject",
 "minilm_text_sequence_v1::tests::minilm_packet_raw_text_and_source_selection_are_independent_exact_inputs",
)
REAL = ("sequence_reader_provider_v1::tests::host_tests::integration::async_host::"
        "cell_bridge::generation::minilm_real::"
        "minilm_two_real_packets_use_original_cell_and_single_completion")


def runtime_snapshot(deadline, result):
    expected, _ = read_json(SOURCE/"OWNER_RUNTIME.json", deadline)
    require(len(expected["files"]) == 15, "original_owner7_critical_count")
    for path, pin in expected["files"].items():
        actual, _, metadata = bio.read_file(path, deadline, 32 << 20)
        result[path] = {"pin": actual, "metadata": metadata}
        require(actual == pin, "original_owner7_current_critical:" + path)


def names(raw):
    text = raw.decode("utf-8")
    values = [line[:-6] for line in text.splitlines() if line.endswith(": test")]
    require(0 < len(values) <= 8192 and len(set(values)) == len(values),
            "complete_unique_registered_test_names")
    return values


def one_test(raw, name):
    text = raw.decode("utf-8")
    summary = re.findall(r"test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; "
                         r"(\d+) measured; (\d+) filtered out;", text)
    require(len(summary) == 1 and summary[0][:4] == ("1", "0", "0", "0")
            and text.count("test "+name+" ... ") == 1, "one_actual_exact_test_not_empty_filter")
    return {"name": name, "tests_run": 1, "passed": 1, "ignored": 0}


def build_stage(record, output, env, deadline, meter):
    argv = [str(TOOLCHAIN/"bin/cargo"), "test", "-p", "codex-hepta-infer-worker-host",
        "--lib", "--locked", "--offline", "--no-run", "--profile", "ci-test",
        "--target", "x86_64-unknown-linux-gnu", "-j1", "--message-format=json"]
    streams, _ = checks.command(argv, TREE/"codex-rs", env, output/"commands",
        "cargo_worker_host_lib", deadline, 1500, 16 << 20, meter)
    record["artifact"] = {}
    retain_lib(streams["stdout"], deadline, record["artifact"])
    exe = record["artifact"]["retained"]["path"]
    streams, _ = checks.command([exe, "--list", "--format", "terse"], TREE/"codex-rs",
        env, output/"commands", "list_all", deadline, 10, 1 << 20, meter)
    all_names = names(streams["stdout"])
    streams, _ = checks.command([exe, "--list", "--ignored", "--format", "terse"],
        TREE/"codex-rs", env, output/"commands", "list_ignored", deadline, 10, 1 << 20, meter)
    ignored = names(streams["stdout"])
    require(set(PURE) <= set(all_names) and not (set(PURE) & set(ignored))
            and REAL in all_names and REAL in ignored, "eight_normal_plus_one_ignored_registered")
    record["listing"] = {"all": all_names, "ignored": ignored}
    for index, name in enumerate(PURE):
        streams, _ = checks.command([exe, name, "--exact", "--nocapture", "--test-threads=1"],
            TREE/"codex-rs", env, output/"commands", "pure_%02d"%(index+1),
            deadline, 20, 1 << 20, meter)
        record["tests"].append(one_test(streams["stdout"], name))
    require(len(record["tests"]) == 8 and len(checks.OBSERVED) == 11,
            "exact_build_stage_work")


