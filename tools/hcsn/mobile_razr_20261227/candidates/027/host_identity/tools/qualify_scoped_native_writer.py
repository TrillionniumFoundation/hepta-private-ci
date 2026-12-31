#!/usr/bin/env python3
"""Portable HOST qualification for the NEW scoped parameter writer.

Uses exact original C/header/helper and the original readout editor.
All labels and adversarial mutations are explicitly synthetic. No APK, QNN,
phone, inference task, actual business outcome or adoption is exercised.
The frozen one-target editor branch uses stdlib; its multi-target NumPy branch
and the full APK wrapper runtime qualification are outside this suite.
"""
import argparse
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import signal
import stat
import struct
import subprocess
import sys
import time
import types

PREFIX = "tools/hcsn/mobile_razr_20261227"
HOST = PREFIX + "/candidates/027/host_identity"
WRITER_PATH = HOST + "/tools/write_scoped_native_parameters.py"
WRITER_PIN = (27530, "511743a970412856b2e892eaf5e7cb406f48b73d4194414dce41eac5763f6d8f")
EDITOR_SPECS = (
    ("source/checked_edit.py", 6638,
     "a4ca599fe6787edd116256ad67a7a6b5918706d290c669d8070682ffcd794824"),
    ("source/masked_readout.py", 12248,
     "39919c5be52324cc6e77d387b05cebf3f2bed6bf9b7ea7646b2972c3e6e87f0c"),
    ("tools/propose_edit.py", 6289,
     "3127afa524a048a64706f48428b810c8354a64c88550284f8ee821f7f53ed555"),
    ("requirements.txt", 13,
     "223e707367991159ca079d2ba375cc2bb7b0eae8e8be7ed837b76b0985ec5182"),
)

def check(ok, message="CHECK_FAILED"):
    if not ok:
        raise RuntimeError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()

def raw_file(path, limit):
    check(not path.is_symlink(), "SYMLINK_INPUT")
    with path.open("rb") as stream:
        st = os.fstat(stream.fileno())
        check(stat.S_ISREG(st.st_mode) and 0 <= st.st_size <= limit, "BOUNDED_INPUT")
        raw = stream.read(limit + 1)
    check(len(raw) == st.st_size and len(raw) <= limit, "CHANGED_OR_OVERSIZED_INPUT")
    return raw

def save(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())

def load_module(raw, path, name):
    module = types.ModuleType(name)
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module

def must_refuse(fn, expected=None):
    try:
        fn()
    except Exception as exc:
        check(type(exc).__name__ == "Refused", "WRONG_EXCEPTION:" + type(exc).__name__)
        if expected is not None:
            check(expected in str(exc), "WRONG_REFUSAL:" + str(exc))
        return
    raise RuntimeError("ACCEPTED_INVALID_INPUT")

class Qualification:
    def __init__(self, repo, output):
        self.repo = repo.resolve(strict=True)
        parent = output.absolute().parent.resolve(strict=True)
        check(not parent.is_relative_to(self.repo), "OUTPUT_MUST_BE_OUTSIDE_CHECKOUT")
        self.root = parent / output.name
        self.root.mkdir(mode=0o700, exist_ok=False)
        self.sources = []
        self.record = {
            "schema": "hepta.new-scoped-native-parameter-writer-host-qualification.v1",
            "scope": "HOST_PARAMETER_SOURCE_AND_SYNTHETIC_FIXTURES",
            "passed": False, "global_pass": False, "cases": [], "commands": [],
            "actual_original_c_compiled": False, "actual_original_editor_executed": False,
            "synthetic_targets_and_mutations": True, "real_task_training": False,
            "java_executed": False, "signed_apk_accessed": False,
            "qnn_graphs_built": False, "phone_calls": 0, "qnn_calls": 0,
            "runtime_generation_created": False, "business_adoption_allowed": False,
            "wsp_utility": None, "source_checkout_modified": False,
        }

    def source(self, relative, pin):
        path = (self.repo / relative).resolve(strict=True)
        check(path.is_relative_to(self.repo), "SOURCE_OUTSIDE_REPOSITORY")
        raw = raw_file(path, pin[0])
        check((len(raw), sha(raw)) == pin, "SOURCE_PIN:" + relative)
        self.sources.append({"path": str(path), "bytes": len(raw), "sha256": sha(raw)})
        return raw

    def command(self, name, argv, cwd, timeout=120):
        folder = self.root / "commands" / ("%03d-" % len(self.record["commands"]) + name)
        folder.mkdir(parents=True)
        row = {"name": name, "argv": [str(v) for v in argv], "cwd": str(cwd),
               "timeout_seconds": timeout, "returncode": None, "timed_out": False,
               "started_monotonic_ns": time.monotonic_ns(), "replayed": False}
        self.record["commands"].append(row)
        env = {"PATH": os.defpath, "LANG": "C", "LC_ALL": "C",
               "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0"}
        with (folder / "stdout").open("xb") as out, (folder / "stderr").open("xb") as err:
            process = subprocess.Popen(row["argv"], cwd=cwd, env=env,
                                       stdout=out, stderr=err, start_new_session=True)
            try:
                row["returncode"] = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                row["timed_out"] = True
                os.killpg(process.pid, signal.SIGKILL)
                row["returncode"] = process.wait(timeout=10)
        row["ended_monotonic_ns"] = time.monotonic_ns()
        for key in ("stdout", "stderr"):
            data = raw_file(folder / key, 32*1024*1024)
            row[key] = {"path": str(folder/key), "bytes": len(data), "sha256": sha(data)}
        check(not row["timed_out"], "COMMAND_TIMEOUT:" + name)
        return row["returncode"], raw_file(folder / "stdout", 32*1024*1024)

    def case(self, name, fn, scope):
        try:
            fn()
            self.record["cases"].append({"name": name, "passed": True, "scope": scope})
        except Exception as exc:
            self.record["cases"].append({"name": name, "passed": False, "scope": scope,
                                         "error": str(exc), "error_type": type(exc).__name__})

    def export(self, name, c_source, header, helper, compiler, expect_exit=0):
        directory = self.root / "exports" / name
        directory.mkdir(parents=True)
        for filename, content in (("lsq_parameters.c", c_source), ("lsq_model.h", header),
                                   ("export.c", helper)):
            save(directory / filename, content)
        executable = directory / "constant-export"
        rc, _ = self.command(name + "-gcc", [compiler, "-std=c11", "-O0", "-fno-fast-math",
            "-ffp-contract=off", "-Wall", "-Wextra", "-Werror", "-I", directory,
            directory / "export.c", directory / "lsq_parameters.c", "-o", executable, "-lm"],
            directory, 90)
        check(rc == 0, "ACTUAL_GCC_FAILED:" + name)
        rc, raw = self.command(name + "-export", [executable], directory, 30)
        check(rc == expect_exit, "ACTUAL_EXPORT_EXIT:" + name)
        return raw

def replace_head(binding, head, m):
    check(len(head) == 7952, "FIXTURE_HEAD_LENGTH")
    offset = 316
    for slot, (rows, cols) in enumerate(zip(m.ROWS, m.COLS)):
        offset += 16
        if slot == 10:
            return binding[:offset] + head + binding[offset+rows*cols*4:]
        offset += (rows*cols + rows)*4
    raise RuntimeError("FIXTURE_SLOT10_MISSING")

def slot_offset(slot, kind, m):
    offset = 316
    for current, (rows, cols) in enumerate(zip(m.ROWS, m.COLS)):
        offset += 16
        if current == slot:
            return offset + (rows*cols*4 if kind == "bias" else 0)
        offset += (rows*cols + rows)*4
    raise RuntimeError("FIXTURE_SLOT")

def run_suite(q, args):
    writer_raw = q.source(WRITER_PATH, WRITER_PIN)
    writer_path = q.root / "source" / "write_scoped_native_parameters.py"
    save(writer_path, writer_raw)
    w = load_module(writer_raw, writer_path, "new_scoped_writer_under_test")
    sources = {name: q.source(spec[0], spec[1:]) for name, spec in w.SOURCE_SPECS.items()}
    m = w.import_validator(sources["validator.py"], q.root / "source" / "pinned-validator.py")
    for relative, size, digest in EDITOR_SPECS:
        raw = q.source(PREFIX + "/phone_readout_editor/" + relative, (size, digest))
        save(q.root / "editor" / relative, raw)
    compiler = Path(shutil.which(args.cc) or args.cc).resolve(strict=True)
    compiler_raw = raw_file(compiler, 256*1024*1024)
    q.record["compiler"] = {"path": str(compiler), "bytes": len(compiler_raw),
                            "sha256": sha(compiler_raw)}
    q.record["python"] = {"version": sys.version, "executable": sys.executable}
    q.record["editor_runtime_scope"] = "FROZEN_ONE_TARGET_STDLIB_BRANCH_ONLY"
    q.record["multi_target_numpy_branch_executed"] = False
    baseline = q.export("original", sources["original-parameters.c"],
        sources["original-r4-header.h"], sources["constant-export.c"], compiler)
    w.verify(baseline, w.BINDING_PIN, "ACTUAL_ORIGINAL_BINDING")
    original_head = m.parse_binding(baseline)["slots"][10]["weight"]
    w.verify(original_head, w.HEAD_PIN, "ACTUAL_ORIGINAL_HEAD")
    q.record.update(actual_original_c_compiled=True,
                    baseline_binding={"bytes": len(baseline), "sha256": sha(baseline)},
                    original_head={"bytes": len(original_head), "sha256": sha(original_head)})
    q.case("actual_original_C_reproduces_pinned_binding_and_head",
           lambda: check(sha(baseline) == w.BINDING_PIN[1] and sha(original_head) == w.HEAD_PIN[1]),
           "real GCC and exact published constants; no phone readback")

    features = [0.0]*71
    features[70] = 1.0
    target, mask = [None]*28, [False]*28
    target[21], mask[21] = 1.0, True
    request = {
        "schema": "hepta.phone-stem.frozen-edit-request.v2",
        "original_sha256": w.HEAD_PIN[1], "features": [features],
        "targets": [target], "mask": [mask], "protection": [[False]*28],
        "training_episode_ids": ["synthetic-scoped-writer-training-1"],
        "validation": [{"episode_id": "synthetic-scoped-writer-heldout-1",
            "features": features, "expected_head": 21, "candidate_heads": [21, 22, 23],
            "minimum_score": 0.8, "minimum_margin": 0.1, "protected_heads": [22, 23]}],
        "max_stored_update_norm": 2.0,
    }
    # Fixture IDs do not establish statistical independence or phone effects.
    request_bytes = encoded(request)
    request_path = q.root / "editor-input" / "request.json"
    head_path = q.root / "editor-input" / "original-head.f32le"
    save(request_path, request_bytes)
    save(head_path, original_head)
    editor_candidate = q.root / "editor-input" / "candidate.f32le"
    editor_report_path = q.root / "editor-input" / "editor-report.json"
    rc, _ = q.command("original-editor-synthetic-target", [
        sys.executable, "-I", q.root / "editor/tools/propose_edit.py",
        "--request", request_path, "--request-sha256", sha(request_bytes),
        "--original", head_path, "--candidate", editor_candidate,
        "--report", editor_report_path], q.root, 120)
    check(rc == 0, "ORIGINAL_EDITOR_SYNTHETIC_FIXTURE_REFUSED")
    candidate_head = raw_file(editor_candidate, 7952)
    editor_report = m.parse_json(raw_file(editor_report_path, 16*1024*1024))
    w.validate_editor_report(m, encoded(editor_report), sha(request_bytes), sha(candidate_head))
    norm = m.validate_head_delta(original_head, candidate_head, 2.0)
    q.record["actual_original_editor_executed"] = True
    q.record["editor_fixture"] = {
        "scope": "SYNTHETIC_ONE_TARGET_API_FIXTURE", "request_sha256": sha(request_bytes),
        "candidate_sha256": sha(candidate_head), "stored_update_norm": norm,
        "ground_truth_or_heldout_independence_proven": False,
    }
    q.case("actual_original_editor_generates_separate_synthetic_candidate",
           lambda: check(raw_file(head_path, 7952) == original_head and candidate_head != original_head),
           "real original editor; synthetic target and validation labels")
    typed_binding = replace_head(baseline, candidate_head, m)
    m.validate_candidate_binding_delta(baseline, typed_binding)

    def plan_for(head, binding):
        return {
            "schema": w.PLAN_SCHEMA, "candidate_head_sha256": sha(head),
            "candidate_binding_sha256": sha(binding), "candidate_binding_bytes": len(binding),
            "original_native_parameters_sha256": w.SOURCE_SPECS["original-parameters.c"][2],
            "original_native_header_sha256": w.SOURCE_SPECS["original-r4-header.h"][2],
            "original_native_binding_sha256": w.BINDING_PIN[1],
            "original_phone_head_sha256": w.HEAD_PIN[1], "stem_sha256": w.STEM_SHA,
            "core_payload_sha256": w.CORE_SHA, "learned_or_stem_f32_count": 39368,
            "additional_fixed_zero_bias_count": 56, "state_f64_count": 316,
            "same_original_native_bank_eligible": False, "new_runtime_generation_required": True,
            "new_native_parameter_binding_and_graphs_required": True,
            "phone_runtime_model_identity": None, "generator_source_or_invocation_available": False,
            "candidate_c_source_generated": False, "native_graphs_built": False,
            "generator_status": "MISSING_ORIGINAL_GENERATOR_NO_STUB_OR_GUESSED_REPLACEMENT",
            "wsp_utility": None, "wsp_observation_created": False,
            "training_and_heldout_labels_independently_proven": False, "device_heldout_pass": False,
            "atomic_adoption_implemented": False, "deployment_rollback_verified": False,
            "cold_start_continuation_verified": False, "business_adoption_allowed": False,
            "unresolved_gates": list(m.UNRESOLVED_GATES),
        }

    def fixture(name, head=candidate_head, binding=typed_binding, request_value=None,
                plan_updates=None, report_updates=None, raw_plan=None):
        directory = q.root / "fixtures" / name
        directory.mkdir(parents=True)
        request_value = copy.deepcopy(request if request_value is None else request_value)
        request_raw = encoded(request_value)
        plan = plan_for(head, binding)
        plan.update(plan_updates or {})
        plan_raw = encoded(plan) if raw_plan is None else raw_plan
        report = copy.deepcopy(editor_report)
        report.update(request_sha256=sha(request_raw), candidate_sha256=sha(head))
        report.update(report_updates or {})
        # Negative fixtures deliberately change caller metadata; they are not
        # presented as fresh executions of the original editor.
        for filename, raw in (
            ("REBINDING-REQUIRED.json", plan_raw), ("phone-readout.candidate.f32le", head),
            ("native-graph-rebuild-input.bindings.bin", binding),
            ("ORIGINAL-EDITOR-REPORT.json", encoded(report)), ("request.json", request_raw)):
            save(directory / filename, raw)
        return directory, sha(plan_raw), sha(request_raw)

    def invoke(name, data, expected=0, expected_error=None, output=None):
        directory, plan_sha, request_sha = data
        destination = q.root / ("writer-" + name) if output is None else output
        rc, _ = q.command("writer-" + name, [sys.executable, "-I", writer_path,
            "--repo-root", q.repo, "--candidate-dir", directory, "--plan-sha256", plan_sha,
            "--edit-request", directory/"request.json", "--request-sha256", request_sha,
            "--output-dir", destination, "--candidate-provenance", "synthetic-host-fixture",
            "--cc", compiler], q.root, 360)
        check(rc == expected, "WRITER_EXIT:" + name + ":" + str(rc))
        if output is not None:
            return destination, None
        result = m.parse_json(raw_file(destination/"RESULT.json", 4*1024*1024))
        check(result["global_pass"] is False and result["business_adoption_allowed"] is False)
        check(result["qnn_calls"] == result["phone_calls"] == 0)
        check(result["runtime_generation_created"] is False and result["qnn_graphs_built"] is False)
        if expected == 0:
            check(result["host_passed"] is True and result["original_inputs_unchanged"] is True)
            marker = m.parse_json(raw_file(destination/"HOST-COMPLETE.json", 65536))
            check(marker["result_sha256"] == sha(raw_file(destination/"RESULT.json", 4*1024*1024)))
        else:
            check(result["host_passed"] is False and not (destination/"HOST-COMPLETE.json").exists())
            check(not (destination/"candidate-source").exists(), "FAILED_CANDIDATE_PUBLISHED")
            if expected_error is not None:
                check(expected_error in result["error"], "WRONG_CLI_REFUSAL:" + result["error"])
        return destination, result

    valid_fixture = fixture("accepted-original-editor")
    def accepted_cli():
        destination, result = invoke("accepted", valid_fixture)
        actual = raw_file(destination/"candidate.bindings.bin", w.BINDING_PIN[0])
        check(actual == typed_binding, "ALL_158188_BYTES_MUST_MATCH")
        m.validate_candidate_binding_delta(baseline, actual)
        identity = m.parse_json(raw_file(destination/"CANDIDATE-SOURCE-IDENTITY.json", 65536))
        check(identity["identity_kind"] == "HOST_SOURCE_PAIR_ONLY_NOT_RUNTIME_GENERATION")
        check(identity["phone_head"]["sha256"] == sha(candidate_head))
        check(identity["old_native_bank_eligible"] is False and
              identity["phone_runtime_model_identity"] is None)
        check(result["writer_source"]["sha256"] == WRITER_PIN[1])
        check(any(x["sha256"] == WRITER_PIN[1] and x["path"] == str(writer_path)
                  for x in result["inputs"]), "WRITER_SELF_SNAPSHOT_REQUIRED")
        q.record["accepted_writer_output"] = {
            "path": str(destination), "result_sha256": sha(raw_file(destination/"RESULT.json", 4*1024*1024)),
            "host_parameter_source_id": identity["host_parameter_source_id"],
            "binding_sha256": sha(actual), "old_native_bank_eligible": False,
        }
    q.case("full_writer_CLI_compiles_original_and_candidate_and_checks_complete_ABI",
           accepted_cli, "actual GCC and original editor; synthetic labels, no Android/Java qualification")

    def all_permitted_bits():
        head = bytearray(original_head)
        allowed = [row*71+col for row in (21,22,23) for col in range(71) if col not in (68,69)]
        for index in allowed:
            word = int.from_bytes(head[4*index:4*index+4], "little")
            head[4*index:4*index+4] = (word ^ 1).to_bytes(4, "little")
        for index, word in zip(allowed[:5], (0x80000000, 1, 0x80000001, 0x7f7fffff, 0xff7fffff)):
            head[4*index:4*index+4] = word.to_bytes(4, "little")
        head = bytes(head)
        check(all(head[4*i:4*i+4] != original_head[4*i:4*i+4] for i in allowed))
        m.validate_head_delta(original_head, head, 1e40)
        expected = replace_head(baseline, head, m)
        c_source, header, changes = w.overlay_sources(sources["original-parameters.c"],
            sources["original-r4-header.h"], original_head, head)
        actual = q.export("all-207-permitted", c_source, header, sources["constant-export.c"], compiler)
        check(actual == expected and changes["changed_literal_count"] == 207)
        delta = m.validate_candidate_binding_delta(baseline, actual)
        check(delta["different_f32_count"] == 207 and delta["core_header_bits_equal"])
        q.record["all_207_fixture"] = {
            "scope": "SYNTHETIC_BIT_MUTATIONS_NOT_EDITOR_TRAINING",
            "changed_f32_count": 207, "binding_sha256": sha(actual),
            "negative_zero_subnormals_max_finite_exercised": True,
            "full_binary_equality": True, "old_native_bank_eligible": False,
        }
    q.case("all_207_allowed_coefficients_roundtrip_through_real_GCC",
           all_permitted_bits, "synthetic exact-bit edge cases; actual C export, no training claim")

    def bad_head(name, index, word, expected_error):
        head = bytearray(candidate_head)
        head[4*index:4*index+4] = word.to_bytes(4, "little")
        head = bytes(head)
        data = fixture(name, head=head, binding=replace_head(baseline, head, m))
        invoke(name, data, expected=2, expected_error=expected_error)
    q.case("protected_untrained_head_row_refused",
           lambda: bad_head("untrained-row", 0, 1, "PROTECTED_HEAD_BYTES_CHANGED"),
           "synthetic adversarial candidate/report; real writer gate")
    for col in (68, 69):
        q.case("protected_column_%d_signed_zero_refused" % col,
               lambda col=col: bad_head("column-%d" % col, 21*71+col, 0x80000000,
                                       "PROTECTED_HEAD_BYTES_CHANGED"),
               "signed-zero bit difference must not pass numeric equality")
    q.case("nonfinite_candidate_refused",
           lambda: bad_head("nonfinite", 21*71, 0x7f800000, "BINDING_FINITE_F32"),
           "synthetic infinity in allowed coordinate still refused")

    def reject_fixed_binding(name, slot, kind):
        binding = bytearray(typed_binding)
        binding[slot_offset(slot, kind, m)] ^= 1
        must_refuse(lambda: m.validate_candidate_binding_delta(baseline, bytes(binding)),
                    "EDIT_CHANGED_FIXED_NATIVE_PARAMETERS")
    for slot, kind in ((0, "weight"), (0, "bias"), (9, "weight")):
        q.case("fixed_slot_%d_%s_binary_change_refused" % (slot, kind),
               lambda slot=slot, kind=kind: reject_fixed_binding("fixed", slot, kind),
               "exact original full-binary delta validator with otherwise valid head change")
    for slot in (9, 10):
        def signed_bias(slot=slot):
            binding = bytearray(typed_binding)
            offset = slot_offset(slot, "bias", m)
            binding[offset:offset+4] = (0x80000000).to_bytes(4, "little")
            must_refuse(lambda: m.parse_binding(bytes(binding)), "GRAPH_READOUT_POSITIVE_ZERO_BIAS")
        q.case("slot_%d_native_bias_negative_zero_refused" % slot, signed_bias,
               "positive-zero F32 bit identity")
    def all_f64_words():
        for index in range(36):
            binding = bytearray(typed_binding)
            binding[28+index*8] ^= 1
            must_refuse(lambda binding=binding:
                m.validate_candidate_binding_delta(baseline, bytes(binding)),
                "CHANGED_HEAD_MUST_INVALIDATE_OLD_BANK")
    q.case("all_36_config_and_memory_F64_words_protected", all_f64_words,
           "36 separate binary mutations with the valid edited head retained")

    def edited_first_literal(declaration, is_f64=False, negative_zero=False):
        source = sources["original-parameters.c"]
        check(source.count(declaration) == 1)
        start = source.index(declaration) + len(declaration)
        import re
        token = re.search(rb"-?0x[0-9a-f]+\.[0-9a-f]+p[+-][0-9]+f?", source[start:])
        check(token is not None)
        old = token.group()
        if negative_zero:
            check(float.fromhex(old[:-1].decode()) == 0.0)
            new = b"-0x0.0p+0f"
        else:
            number = float.fromhex((old if is_f64 else old[:-1]).decode())
            fmt = "<d" if is_f64 else "<f"
            bits = int.from_bytes(struct.pack(fmt, number), "little") ^ 1
            changed = struct.unpack(fmt, bits.to_bytes(8 if is_f64 else 4, "little"))[0]
            new = (changed.hex() + ("" if is_f64 else "f")).encode()
        left, right = start+token.start(), start+token.end()
        return source[:left] + new + source[right:]

    def compiled_core_mutation():
        bad = edited_first_literal(b"const double lsq_config[6] = {\n", is_f64=True)
        actual = q.export("invalid-core-config", bad, sources["original-r4-header.h"],
                          sources["constant-export.c"], compiler)
        check(actual[:316] != baseline[:316], "ACTUAL_F64_CHANGE_REQUIRED")
        must_refuse(lambda: m.validate_candidate_binding_delta(baseline,
            replace_head(actual, candidate_head, m)), "CHANGED_HEAD_MUST_INVALIDATE_OLD_BANK")
    q.case("actual_GCC_core_config_mutation_refused", compiled_core_mutation,
           "real compiled counterexample; no source-only comparison")

    def compiled_slot0_mutation():
        bad = edited_first_literal(b"const float lsq_w0[2048] = {\n")
        actual = q.export("invalid-slot0", bad, sources["original-r4-header.h"],
                          sources["constant-export.c"], compiler)
        must_refuse(lambda: m.validate_candidate_binding_delta(baseline,
            replace_head(actual, candidate_head, m)), "EDIT_CHANGED_FIXED_NATIVE_PARAMETERS")
    q.case("actual_GCC_slot0_mutation_refused", compiled_slot0_mutation,
           "real compiled fixed-weight counterexample")

    def compiled_negative_bias():
        bad = edited_first_literal(b"const float lsq_b10[28] = {\n", negative_zero=True)
        partial = q.export("invalid-negative-zero-bias", bad, sources["original-r4-header.h"],
                           sources["constant-export.c"], compiler, expect_exit=2)
        check(len(partial) < w.BINDING_PIN[0], "PARTIAL_EXPORT_EXPECTED")
        must_refuse(lambda: m.parse_binding(partial), "BINDING_BYTE_LENGTH")
    q.case("actual_GCC_negative_zero_bias_exits_nonzero_and_partial_export_refused",
           compiled_negative_bias, "real C exporter exit 2; partial bytes never qualify")

    q.case("unchanged_head_is_not_a_new_candidate",
           lambda: invoke("unchanged", fixture("unchanged", head=original_head, binding=baseline),
                          expected=2, expected_error="NO_STORED_WEIGHT_CHANGE"),
           "synthetic adversarial accepted-report claim; actual unchanged bytes refused")
    over_budget = copy.deepcopy(request)
    over_budget["max_stored_update_norm"] = norm/2
    q.case("actual_stored_F32_L2_budget_enforced_by_writer",
           lambda: invoke("over-budget", fixture("over-budget", request_value=over_budget),
                          expected=2, expected_error="ACTUAL_STORED_F32_L2_BUDGET"),
           "same real editor candidate against a smaller caller budget; no new training")
    q.case("old_bank_eligibility_claim_refused",
           lambda: invoke("old-bank", fixture("old-bank",
                          plan_updates={"same_original_native_bank_eligible": True}),
                          expected=2, expected_error="REBINDING_PLAN_AUTHORITY_OR_STATE"),
           "no adoption through caller metadata")
    utility_request = copy.deepcopy(request)
    utility_request["wsp_utility"] = 1.0
    q.case("caller_utility_in_edit_request_refused",
           lambda: invoke("utility", fixture("utility", request_value=utility_request),
                          expected=2, expected_error="UNKNOWN_OR_MISSING_FIELDS"),
           "no WSP utility conversion from parameter or NPU evidence")
    q.case("editor_report_business_authority_refused",
           lambda: invoke("report-authority", fixture("report-authority",
                          report_updates={"business_adoption_allowed": True}),
                          expected=2, expected_error="ORIGINAL_EDITOR_REPORT_AUTHORITY"),
           "caller report cannot authorize phone use")
    q.case("stale_candidate_binding_digest_refused",
           lambda: invoke("stale-binding", fixture("stale-binding",
                          plan_updates={"candidate_binding_sha256": "0"*64}),
                          expected=2, expected_error="PIN_MISMATCH:typed-candidate"),
           "SHA-frozen typed input identity")
    duplicate = b'{"schema":"duplicate",'+encoded(plan_for(candidate_head, typed_binding))[1:]
    q.case("duplicate_plan_JSON_key_refused",
           lambda: invoke("duplicate-plan", fixture("duplicate-plan", raw_plan=duplicate),
                          expected=2),
           "duplicate keys do not overwrite identity or authority gates")

    def symlink_fixture():
        data = fixture("symlink")
        path = data[0]/"phone-readout.candidate.f32le"
        path.unlink()
        path.symlink_to(editor_candidate)
        invoke("symlink", data, expected=2, expected_error="SYMLINK_FILE_NOT_ACCEPTED")
    q.case("symlink_candidate_input_refused", symlink_fixture,
           "owned adversarial fixture only; original input unchanged")
    def existing_output():
        destination = q.root/"preexisting-output"
        destination.mkdir()
        save(destination/"sentinel", b"preserve-existing-output\n")
        invoke("preexisting-output", valid_fixture, expected=3, output=destination)
        check(raw_file(destination/"sentinel", 100) == b"preserve-existing-output\n")
        check(sorted(x.name for x in destination.iterdir()) == ["sentinel"])
    q.case("preexisting_output_preserved_without_replay", existing_output,
           "real CLI refusal before output ownership")

    q.case("modified_original_C_pin_refused",
           lambda: must_refuse(lambda: w.overlay_sources(sources["original-parameters.c"]+b"\n",
              sources["original-r4-header.h"], original_head, candidate_head), "PIN_MISMATCH:ORIGINAL_C"),
           "new writer requires exact original source identity")
    bad_header = sources["original-r4-header.h"].replace(b"LSQ_STATE 316", b"LSQ_STATE 317")
    q.case("modified_original_header_pin_refused",
           lambda: must_refuse(lambda: w.overlay_sources(sources["original-parameters.c"],
              bad_header, original_head, candidate_head), "PIN_MISMATCH:ORIGINAL_HEADER"),
           "state ABI is not silently replaced")
    def source_inputs_unchanged():
        for identity in q.sources:
            raw = raw_file(Path(identity["path"]), identity["bytes"])
            check(len(raw) == identity["bytes"] and sha(raw) == identity["sha256"])
        check(raw_file(head_path, 7952) == original_head)
        check(raw_file(editor_candidate, 7952) == candidate_head)
    q.case("all_original_source_and_editor_inputs_unchanged", source_inputs_unchanged,
           "real post-run SHA verification")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--cc", default="gcc")
    args = parser.parse_args()
    q = None
    code = 1
    try:
        q = Qualification(args.repo_root, args.output_dir)
        q.record["runner_source"] = {
            "bytes": Path(__file__).stat().st_size,
            "sha256": sha(raw_file(Path(__file__).resolve(), 1024*1024)),
        }
        run_suite(q, args)
        check(len(q.record["cases"]) == 29, "EXPECTED_29_MEANINGFUL_CASES")
        q.record["passed"] = all(case["passed"] for case in q.record["cases"])
        code = 0 if q.record["passed"] else 1
    except Exception as exc:
        if q is None:
            print(json.dumps({"passed": False, "error": str(exc)}))
            return 1
        q.record.update(passed=False, fatal_error=str(exc), fatal_error_type=type(exc).__name__)
    q.record["sources"] = q.sources
    q.record["case_count"] = len(q.record["cases"])
    q.record["failed"] = [case["name"] for case in q.record["cases"] if not case["passed"]]
    q.record["exit_code"] = code
    save(q.root/"RESULT.json", encoded(q.record))
    print(json.dumps({"passed": q.record["passed"], "case_count": q.record["case_count"],
                      "failed": q.record["failed"], "fatal_error": q.record.get("fatal_error"),
                      "global_pass": False}, sort_keys=True))
    return code

if __name__ == "__main__":
    sys.exit(main())
