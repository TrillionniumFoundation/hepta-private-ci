#!/usr/bin/env python3
"""NEW HOST-only scoped slot-10 writer, not a recovered historical generator.

Consumes the existing typed rebinding candidate and frozen edit request.
Success qualifies only a parameter/header source pair against the complete
HOST constant-export ABI. It grants no device, graph or adoption authority.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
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
SOURCE_SPECS = {
    "validator.py": (HOST + "/tools/prepare_readout_native_candidate.py", 27537,
        "dba4ccbbaa92ef96078fd57830510d3c69bd682ed6346e8338a7285182ccb042"),
    "original-parameters.c": (PREFIX +
        "/candidates/021/leased_stem_qnn_fp16_r5/parameters-r1/lsq_parameters.c", 910429,
        "992716785fa42f8787f1024ead421831a74d609e99621ae72e51ca7bce7dfd6c"),
    "original-r4-header.h": (
        "research/android-background-hcsn/hexagon-dense316-scalar-fp32-r4/scalar/adapter/lsq_model.h",
        2637, "a56223ef85d618f8a2f7def11547a2de14aad739370ce7bde4b95126c8c8cda7"),
    "constant-export.c": (HOST + "/source/export_original_native_bindings.c", 2716,
        "3de0a0f1a63eb417dbccd3c886b9666dbde802338bd893c891f81b1e9fe64f7f"),
}
BINDING_PIN = (158188, "3bbeed6a58717cc5271f8438085099dfe376e619a7f4104e9e4dcab947aad4f5")
HEAD_PIN = (7952, "936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929")
STEM_SHA = "101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6"
CORE_SHA = "58271c3b2e804d9e6724a97ed5aea2a0c21459144a26b5c234e58169ae4d8b09"
PLAN_SCHEMA = "hepta.phone-stem.native-rebinding-required.v1"
PLAN_KEYS = {
    "schema", "candidate_head_sha256", "candidate_binding_sha256", "candidate_binding_bytes",
    "original_native_parameters_sha256", "original_native_header_sha256",
    "original_native_binding_sha256", "original_phone_head_sha256", "stem_sha256",
    "core_payload_sha256", "learned_or_stem_f32_count", "additional_fixed_zero_bias_count",
    "state_f64_count", "same_original_native_bank_eligible", "new_runtime_generation_required",
    "new_native_parameter_binding_and_graphs_required", "phone_runtime_model_identity",
    "generator_source_or_invocation_available", "candidate_c_source_generated",
    "native_graphs_built", "generator_status", "wsp_utility", "wsp_observation_created",
    "training_and_heldout_labels_independently_proven", "device_heldout_pass",
    "atomic_adoption_implemented", "deployment_rollback_verified",
    "cold_start_continuation_verified", "business_adoption_allowed", "unresolved_gates",
}
FALSE_PLAN_FIELDS = (
    "same_original_native_bank_eligible", "generator_source_or_invocation_available",
    "candidate_c_source_generated", "native_graphs_built", "wsp_observation_created",
    "training_and_heldout_labels_independently_proven", "device_heldout_pass",
    "atomic_adoption_implemented", "deployment_rollback_verified",
    "cold_start_continuation_verified", "business_adoption_allowed",
)
HEAD_START = b"const float lsq_w10[1988] = {\n"
HEAD_DISPATCH = b" case 10: *w=lsq_w10;*b=lsq_b10;*rows=28;*cols=71;return LSQ_OK;\n"
FLOAT_LITERAL = re.compile(rb"-?0x[0-9a-f]+\.[0-9a-f]+p[+-][0-9]+f")
COMPILE_FLAGS = ("-std=c11", "-O0", "-fno-fast-math", "-ffp-contract=off",
                 "-Wall", "-Wextra", "-Werror")

class Refused(RuntimeError):
    pass

def need(ok, code):
    if not ok:
        raise Refused(code)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()

def regular(path, limit):
    path = Path(path)
    need(not path.is_symlink(), "SYMLINK_FILE_NOT_ACCEPTED")
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= limit,
             "REGULAR_BOUNDED_FILE_REQUIRED")
        raw = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
    need(len(raw) == before.st_size == after.st_size and len(raw) <= limit,
         "INPUT_CHANGED_OR_OVERSIZE")
    return raw

def verify(raw, pin, label):
    need((len(raw), sha(raw)) == pin, "PIN_MISMATCH:" + label)
    return {"bytes": len(raw), "sha256": sha(raw)}

def publish(path, raw):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())

def import_validator(raw, path):
    verify(raw, SOURCE_SPECS["validator.py"][1:], "PINNED_VALIDATOR")
    module = types.ModuleType("scoped_writer_pinned_validator")
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module

def validate_plan(m, raw):
    value = m.parse_json(raw)
    m.exact_keys(value, PLAN_KEYS)
    need(value["schema"] == PLAN_SCHEMA, "REBINDING_PLAN_SCHEMA")
    fixed = {
        "original_native_parameters_sha256": SOURCE_SPECS["original-parameters.c"][2],
        "original_native_header_sha256": SOURCE_SPECS["original-r4-header.h"][2],
        "original_native_binding_sha256": BINDING_PIN[1],
        "original_phone_head_sha256": HEAD_PIN[1], "stem_sha256": STEM_SHA,
        "core_payload_sha256": CORE_SHA,
        "generator_status": "MISSING_ORIGINAL_GENERATOR_NO_STUB_OR_GUESSED_REPLACEMENT",
    }
    for key, expected in fixed.items():
        need(value[key] == expected, "REBINDING_PLAN_FIXED_IDENTITY:" + key)
    for key, expected in (("candidate_binding_bytes", BINDING_PIN[0]),
                          ("learned_or_stem_f32_count", 39368),
                          ("additional_fixed_zero_bias_count", 56), ("state_f64_count", 316)):
        need(type(value[key]) is int and value[key] == expected,
             "REBINDING_PLAN_DIMENSION:" + key)
    for key in FALSE_PLAN_FIELDS:
        need(value[key] is False, "REBINDING_PLAN_AUTHORITY_OR_STATE:" + key)
    for key in ("new_runtime_generation_required", "new_native_parameter_binding_and_graphs_required"):
        need(value[key] is True, "REBINDING_PLAN_REQUIRED_GATE:" + key)
    need(value["phone_runtime_model_identity"] is None and value["wsp_utility"] is None,
         "REBINDING_PLAN_NO_RUNTIME_OR_UTILITY")
    need(value["unresolved_gates"] == list(m.UNRESOLVED_GATES), "REBINDING_PLAN_GATE_LIST")
    for key in ("candidate_head_sha256", "candidate_binding_sha256"):
        need(type(value[key]) is str and re.fullmatch("[0-9a-f]{64}", value[key]),
             "CANDIDATE_SHA256_FORMAT")
    return value

def validate_editor_report(m, raw, request_sha, head_sha):
    value = m.parse_json(raw)
    need(type(value) is dict and value.get("schema") == "hepta.phone-stem.frozen-edit-cli.v2",
         "ORIGINAL_EDITOR_REPORT_SCHEMA")
    for key in ("accepted", "candidate_written"):
        need(value.get(key) is True, "ORIGINAL_EDITOR_REPORT_NOT_ACCEPTED")
    for key in ("original_written", "business_adoption_allowed"):
        need(value.get(key) is False, "ORIGINAL_EDITOR_REPORT_AUTHORITY")
    need(value.get("request_sha256") == request_sha and
         value.get("original_sha256") == HEAD_PIN[1] and
         value.get("candidate_sha256") == head_sha and value.get("rejection_code") is None and
         type(value.get("exit_code")) is int and value["exit_code"] == 0,
         "ORIGINAL_EDITOR_REPORT_BINDING")
    return value

def overlay_sources(original_c, original_header, original_head, candidate_head):
    """Patch changed F32 literals only; retain the original math/dispatch bytes."""
    verify(original_c, SOURCE_SPECS["original-parameters.c"][1:], "ORIGINAL_C")
    verify(original_header, SOURCE_SPECS["original-r4-header.h"][1:], "ORIGINAL_HEADER")
    verify(original_head, HEAD_PIN, "ORIGINAL_HEAD")
    need(type(candidate_head) is bytes and len(candidate_head) == HEAD_PIN[0],
         "OVERLAY_HEAD_BYTES")
    need(original_c.count(HEAD_START) == 1 and original_c.count(HEAD_DISPATCH) == 1,
         "UNIQUE_ORIGINAL_HEAD_AND_DISPATCH_ANCHORS")
    start = original_c.index(HEAD_START) + len(HEAD_START)
    end = original_c.find(b"\n};", start)
    need(end > start, "ORIGINAL_HEAD_ARRAY_END")
    body = original_c[start:end]
    tokens = list(FLOAT_LITERAL.finditer(body))
    need(len(tokens) == 1988 and
         re.fullmatch(rb"[\s,]*", FLOAT_LITERAL.sub(b"", body)) is not None,
         "ORIGINAL_HEAD_LITERAL_LAYOUT")
    decoded = b"".join(struct.pack("<f", float.fromhex(t.group()[:-1].decode("ascii")))
                       for t in tokens)
    need(decoded == original_head, "ORIGINAL_C_TABLE_EQUALS_COMPILED_HEAD")
    pieces, cursor, changes = [], 0, []
    for index, token in enumerate(tokens):
        old_bits = original_head[4*index:4*index+4]
        new_bits = candidate_head[4*index:4*index+4]
        if old_bits == new_bits:
            continue
        row, col = divmod(index, 71)
        need(row in (21, 22, 23) and col not in (68, 69), "OVERLAY_PROTECTED_COORDINATE")
        value = struct.unpack("<f", new_bits)[0]
        need(math.isfinite(value), "OVERLAY_FINITE_F32")
        replacement = (value.hex() + "f").encode("ascii")
        need(struct.pack("<f", float.fromhex(replacement[:-1].decode("ascii"))) == new_bits,
             "OVERLAY_LITERAL_ROUNDTRIP")
        pieces.extend((body[cursor:token.start()], replacement))
        cursor = token.end()
        changes.append({"flat_index": index, "row": row, "column": col,
                        "old_u32": int.from_bytes(old_bits, "little"),
                        "new_u32": int.from_bytes(new_bits, "little"),
                        "old_literal": token.group().decode("ascii"),
                        "new_literal": replacement.decode("ascii"),
                        "original_start": start + token.start(), "original_end": start + token.end()})
    need(changes, "NO_STORED_WEIGHT_CHANGE")
    pieces.append(body[cursor:])
    new_body = b"".join(pieces)
    patched = original_c[:start] + new_body + original_c[end:]
    restored, shift, adjusted = patched, 0, []
    for change in changes:
        left = change["original_start"] + shift
        old = change["old_literal"].encode()
        new = change["new_literal"].encode()
        need(patched[left:left+len(new)] == new, "OVERLAY_NEW_SPAN")
        adjusted.append((left, new, old))
        shift += len(new) - len(old)
    for left, new, old in reversed(adjusted):
        restored = restored[:left] + old + restored[left+len(new):]
    need(restored == original_c, "OVERLAY_EXACT_INVERSE")
    head_sha = sha(candidate_head)
    anchor = ('#define LSQ_PHONE_HEAD_SHA "' + HEAD_PIN[1] + '"\n').encode()
    new_anchor = ('#define LSQ_PHONE_HEAD_SHA "' + head_sha + '"\n').encode()
    need(original_header.count(anchor) == 1 and
         original_header.count(b"#define LSQ_PHONE_HEAD_SHA ") == 1,
         "UNIQUE_ORIGINAL_HEADER_IDENTITY_ANCHOR")
    header = original_header.replace(anchor, new_anchor)
    need(header.replace(new_anchor, anchor) == original_header, "HEADER_EXACT_INVERSE")
    notice = (
        "/* NEW scoped slot-10 writer v1; not the recovered historical generator.\n"
        " * Only permitted phone-head literals differ in the retained original C body.\n"
        " * The historical comment below describes the unedited baseline only.\n"
        " * Candidate head SHA-256: " + head_sha + "\n"
        " * HOST source candidate only; no QNN graph, RuntimeGeneration or adoption.\n"
        " */\n").encode()
    return notice + patched, header, {
        "source_prefix_bytes": len(notice), "source_body_exact_inverse": True,
        "header_exact_inverse": True, "changed_literal_count": len(changes), "changes": changes,
    }

class Run:
    def __init__(self, repo, output, provenance):
        self.repo = repo.resolve(strict=True)
        parent = output.absolute().parent.resolve(strict=True)
        need(not parent.is_relative_to(self.repo), "OUTPUT_MUST_BE_OUTSIDE_CHECKOUT")
        need(output.name not in ("", ".", ".."), "OWNED_OUTPUT_NAME")
        self.root = parent / output.name
        self.root.mkdir(mode=0o700, exist_ok=False)
        self.work = self.root / "work"
        self.work.mkdir(mode=0o700)
        self.inputs = []
        self.record = {
            "schema": "hepta.new-scoped-native-parameter-writer.v1",
            "implementation_kind": "NEW_SCOPED_WRITER_NOT_RECOVERED_HISTORICAL_GENERATOR",
            "status": "STARTED", "host_passed": False, "global_pass": False,
            "candidate_provenance_label": provenance,
            "candidate_source_emitted": False, "source_files_modified": False,
            "original_inputs_unchanged": None, "commands": [],
            "original_editor_executed": False, "java_parser_executed": False,
            "editor_report_is_caller_provided": True, "signed_apk_accessed": False,
            "original_historical_generator_recovered": False,
            "qnn_graphs_built": False, "qnn_calls": 0, "phone_calls": 0,
            "dense_calls": 0, "runtime_generation_created": False,
            "runtime_generation_adopted": False, "old_native_bank_eligible": False,
            "atomic_adoption_implemented": False, "deployment_rollback_verified": False,
            "cold_start_continuation_verified": False,
            "training_or_heldout_ground_truth_proven": False,
            "wsp_observation_created": False, "wsp_utility": None,
            "cell_proposal_created": False, "business_adoption_allowed": False,
        }
        publish(self.root / "RUN-STARTED.json", encoded({
            "schema": self.record["schema"], "status": "STARTED_NOT_QUALIFIED",
            "pid": os.getpid(), "complete_marker_required": True,
        }))

    def snapshot(self, path, name, limit, expected=None):
        path = Path(path).absolute()
        raw = regular(path, limit)
        identity = {"bytes": len(raw), "sha256": sha(raw)}
        if expected is not None:
            verify(raw, expected, name)
        self.inputs.append({"path": str(path), **identity})
        copied = self.work / "inputs" / name
        publish(copied, raw)
        return raw, copied

    def source(self, name):
        relative, size, digest = SOURCE_SPECS[name]
        path = (self.repo / relative).resolve(strict=True)
        need(path.is_relative_to(self.repo), "SOURCE_OUTSIDE_CHECKOUT")
        return self.snapshot(path, name, size, (size, digest))

    def command(self, name, argv, cwd, timeout):
        stdout, stderr = self.work / (name + ".stdout"), self.work / (name + ".stderr")
        row = {"name": name, "argv": [str(v) for v in argv], "cwd": str(cwd),
               "timeout_seconds": timeout, "returncode": None, "timed_out": False,
               "started_monotonic_ns": time.monotonic_ns(), "replayed": False}
        self.record["commands"].append(row)
        env = {"PATH": os.defpath, "LANG": "C", "LC_ALL": "C",
               "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0"}
        with stdout.open("xb") as out, stderr.open("xb") as err:
            process = subprocess.Popen(row["argv"], cwd=cwd, env=env,
                                       stdout=out, stderr=err, start_new_session=True)
            row["pid"] = process.pid
            try:
                row["returncode"] = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                row["timed_out"] = True
                os.killpg(process.pid, signal.SIGKILL)
                row["returncode"] = process.wait(timeout=10)
            row["ended_monotonic_ns"] = time.monotonic_ns()
        out_raw, err_raw = regular(stdout, 32*1024*1024), regular(stderr, 32*1024*1024)
        row["stdout"] = {"path": str(stdout), "bytes": len(out_raw), "sha256": sha(out_raw)}
        row["stderr"] = {"path": str(stderr), "bytes": len(err_raw), "sha256": sha(err_raw)}
        need(not row["timed_out"], "COMMAND_TIMEOUT:" + name)
        need(row["returncode"] == 0, "COMMAND_FAILED:" + name)
        return out_raw

    def compile_export(self, name, compiler, parameters, header, helper, head_sha, m):
        directory = self.work / name
        directory.mkdir(mode=0o700)
        publish(directory / "lsq_parameters.c", parameters)
        publish(directory / "lsq_model.h", header)
        publish(directory / "export_bindings.c", helper)
        macros = self.command(name + "-header-macros", [
            compiler, "-dM", "-E", "-x", "c", directory / "lsq_model.h"], directory, 30)
        for macro, expected in (("LSQ_PHONE_HEAD_SHA", head_sha), ("LSQ_MODEL_SHA", STEM_SHA),
                                ("LSQ_CORE_PAYLOAD_SHA", CORE_SHA)):
            line = ('#define ' + macro + ' "' + expected + '"').encode()
            need(macros.splitlines().count(line) == 1, "COMPILED_HEADER_IDENTITY:" + macro)
        binary = directory / "constant-export"
        self.command(name + "-gcc", [compiler, *COMPILE_FLAGS, "-I", directory,
            directory / "export_bindings.c", directory / "lsq_parameters.c",
            "-o", binary, "-lm"], directory, 90)
        result = self.command(name + "-export", [binary], directory, 30)
        m.parse_binding(result)
        return result

    def unchanged(self):
        for identity in self.inputs:
            raw = regular(identity["path"], identity["bytes"])
            need(len(raw) == identity["bytes"] and sha(raw) == identity["sha256"],
                 "ORIGINAL_INPUT_CHANGED")
        return True

    def finish(self, code):
        try:
            self.record["original_inputs_unchanged"] = self.unchanged()
        except Exception as exc:
            self.record.update(original_inputs_unchanged=False, host_passed=False,
                               status="INPUT_CHANGED", error=str(exc))
            code = 3
        self.record["inputs"] = self.inputs
        self.record["exit_code"] = code
        result = encoded(self.record)
        publish(self.root / "RESULT.json", result)
        if code == 0 and self.record["host_passed"]:
            publish(self.root / "HOST-COMPLETE.json", encoded({
                "schema": "hepta.new-scoped-native-parameter-host-completion.v1",
                "host_parameter_source_verified": True, "result_sha256": sha(result),
                "global_pass": False, "qnn_graphs_built": False,
                "runtime_generation_created": False, "business_adoption_allowed": False,
            }))
        return code

def execute(run, args):
    writer_raw, _ = run.snapshot(Path(__file__).resolve(strict=True),
                                 "writer-self.py", 1024*1024)
    sources = {name: run.source(name)[0] for name in SOURCE_SPECS}
    m = import_validator(sources["validator.py"], run.work / "inputs" / "validator.py")
    for label, value in (("plan", args.plan_sha256), ("request", args.request_sha256)):
        need(type(value) is str and re.fullmatch("[0-9a-f]{64}", value), "FROZEN_SHA256:" + label)
    candidate_dir = args.candidate_dir.resolve(strict=True)
    plan_raw, _ = run.snapshot(candidate_dir / "REBINDING-REQUIRED.json",
                               "REBINDING-REQUIRED.json", 65536)
    need(sha(plan_raw) == args.plan_sha256, "FROZEN_PLAN_SHA")
    plan = validate_plan(m, plan_raw)
    request_raw, _ = run.snapshot(args.edit_request, "frozen-edit-request.json", 8*1024*1024)
    need(sha(request_raw) == args.request_sha256, "FROZEN_REQUEST_SHA")
    request = m.validate_edit_request(request_raw)
    candidate_head, _ = run.snapshot(candidate_dir / "phone-readout.candidate.f32le",
        "candidate-head.f32le", HEAD_PIN[0], (HEAD_PIN[0], plan["candidate_head_sha256"]))
    typed_binding, _ = run.snapshot(candidate_dir / "native-graph-rebuild-input.bindings.bin",
        "typed-candidate.bindings.bin", BINDING_PIN[0],
        (BINDING_PIN[0], plan["candidate_binding_sha256"]))
    typed = m.parse_binding(typed_binding)
    need(typed["slots"][10]["weight"] == candidate_head, "TYPED_BINDING_HEAD_EQUALITY")
    editor_raw, _ = run.snapshot(candidate_dir / "ORIGINAL-EDITOR-REPORT.json",
                                 "ORIGINAL-EDITOR-REPORT.json", 16*1024*1024)
    validate_editor_report(m, editor_raw, args.request_sha256, plan["candidate_head_sha256"])
    run.record["typed_input"] = {
        "plan_sha256": sha(plan_raw), "request_sha256": sha(request_raw),
        "editor_report_sha256": sha(editor_raw), "binding_sha256": sha(typed_binding),
        "phone_head_sha256": sha(candidate_head),
        "independent_training_or_heldout_attestation": False,
    }
    compiler = Path(shutil.which(args.cc) or args.cc).resolve(strict=True)
    compiler_raw = regular(compiler, 256*1024*1024)
    compiler_id = {"path": str(compiler), "bytes": len(compiler_raw), "sha256": sha(compiler_raw)}
    run.inputs.append(compiler_id)
    run.record["compiler"] = compiler_id
    version = run.command("gcc-version", [compiler, "--version"], run.work, 30)
    need(b"Free Software Foundation" in version, "GNU_GCC_REQUIRED")
    run.record["compiler"]["version_sha256"] = sha(version)
    baseline = run.compile_export("baseline", compiler, sources["original-parameters.c"],
        sources["original-r4-header.h"], sources["constant-export.c"], HEAD_PIN[1], m)
    run.record["original_binding"] = verify(baseline, BINDING_PIN, "ACTUAL_ORIGINAL_BINDING")
    baseline_parsed = m.parse_binding(baseline)
    original_head = baseline_parsed["slots"][10]["weight"]
    run.record["original_head"] = verify(original_head, HEAD_PIN, "ACTUAL_ORIGINAL_HEAD")
    norm = m.validate_head_delta(original_head, candidate_head, request["max_stored_update_norm"])
    delta = m.validate_candidate_binding_delta(baseline, typed_binding)
    parameters, header, patch = overlay_sources(sources["original-parameters.c"],
        sources["original-r4-header.h"], original_head, candidate_head)
    need(patch["changed_literal_count"] == delta["different_f32_count"],
         "PATCH_AND_FULL_BINDING_CHANGE_COUNT")
    actual = run.compile_export("candidate", compiler, parameters, header,
        sources["constant-export.c"], sha(candidate_head), m)
    actual_delta = m.validate_candidate_binding_delta(baseline, actual)
    need(actual == typed_binding, "COMPILED_CANDIDATE_EQUALS_COMPLETE_TYPED_BINDING")
    need(actual_delta == delta, "ACTUAL_AND_TYPED_DELTA_EQUALITY")
    need(m.parse_binding(actual)["slots"][10]["weight"] == candidate_head,
         "COMPILED_CANDIDATE_HEAD_EQUALITY")
    run.unchanged()
    writer_id = {"bytes": len(writer_raw), "sha256": sha(writer_raw)}
    source_identity = {
        "schema": "hepta.host-scoped-parameter-source-identity.v1",
        "identity_kind": "HOST_SOURCE_PAIR_ONLY_NOT_RUNTIME_GENERATION",
        "writer": writer_id,
        "baseline_parameters_sha256": SOURCE_SPECS["original-parameters.c"][2],
        "baseline_header_sha256": SOURCE_SPECS["original-r4-header.h"][2],
        "baseline_binding_sha256": BINDING_PIN[1], "stem_sha256": STEM_SHA,
        "core_payload_sha256": CORE_SHA,
        "parameters": {"bytes": len(parameters), "sha256": sha(parameters)},
        "header": {"bytes": len(header), "sha256": sha(header)},
        "binding": {"bytes": len(actual), "sha256": sha(actual)},
        "phone_head": {"bytes": len(candidate_head), "sha256": sha(candidate_head)},
    }
    identity = {
        **source_identity,
        "host_parameter_source_id": sha(b"HEPTA_NEW_SCOPED_PARAMETER_SOURCE_V1\n" +
                                       encoded(source_identity)),
        "old_native_bank_eligible": False, "new_graph_build_required": True,
        "phone_runtime_model_identity": None, "runtime_generation_created": False,
        "qnn_graphs_built": False, "business_adoption_allowed": False,
        "original_historical_generator_recovered": False,
    }
    need(identity["parameters"]["sha256"] != SOURCE_SPECS["original-parameters.c"][2] and
         identity["header"]["sha256"] != SOURCE_SPECS["original-r4-header.h"][2] and
         identity["binding"]["sha256"] != BINDING_PIN[1] and
         identity["phone_head"]["sha256"] != HEAD_PIN[1], "NEW_SOURCE_IDENTITIES_REQUIRED")
    outputs = {
        "candidate-source/lsq_parameters.c": parameters,
        "candidate-source/lsq_model.h": header,
        "candidate.bindings.bin": actual,
        "phone-readout.candidate.f32le": candidate_head,
        "SOURCE-OVERLAY.json": encoded(patch),
        "CANDIDATE-SOURCE-IDENTITY.json": encoded(identity),
    }
    artifact_ids = {}
    for name, raw in outputs.items():
        publish(run.root / name, raw)
        artifact_ids[name] = {"bytes": len(raw), "sha256": sha(raw)}
    run.record.update(
        status="HOST_PARAMETER_SOURCE_VERIFIED_NOT_DEPLOYABLE", host_passed=True,
        candidate_source_emitted=True, writer_source=writer_id, artifacts=artifact_ids,
        host_parameter_source_id=identity["host_parameter_source_id"],
        stored_f32_update_norm=norm, requested_max_stored_update_norm=request["max_stored_update_norm"],
        compiled_candidate_equals_typed_binding=True, source_overlay=patch,
        full_binary_delta={key: value for key, value in actual_delta.items() if key != "differences"},
        first_20_differences=actual_delta["differences"][:20],
        original_historical_generator_gap_retained=True,
        required_next_gates=[
            "candidate native bank/graphs must be rebuilt under new weights and model identity",
            "actual Java/Android parameters and RuntimeGeneration must bind the new model",
            "independent held-out precision, deadlines and cleanup qualification",
            "owner-controlled atomic adoption, failure rollback and cold-start continuation",
            "independent task outcomes and valid WSP/Cell observation authority",
        ],
    )
    return 0

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--candidate-dir", type=Path, required=True)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--edit-request", type=Path, required=True)
    parser.add_argument("--request-sha256", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--candidate-provenance",
                        choices=("synthetic-host-fixture", "caller-typed-candidate"), required=True)
    parser.add_argument("--cc", default="gcc")
    args = parser.parse_args(argv)
    run = None
    try:
        run = Run(args.repo_root, args.output_dir, args.candidate_provenance)
        code = execute(run, args)
    except Exception as exc:
        code = 2 if isinstance(exc, (Refused, ValueError)) or type(exc).__name__ == "Refused" else 3
        if run is not None:
            run.record.update(status="REFUSED", host_passed=False,
                              error=str(exc), error_type=type(exc).__name__)
        else:
            print(json.dumps({"status": "REFUSED_BEFORE_OUTPUT", "error": str(exc),
                              "host_passed": False, "global_pass": False}, sort_keys=True))
    if run is not None:
        code = run.finish(code)
        print(json.dumps({"status": run.record["status"], "host_passed": run.record["host_passed"],
                          "global_pass": False, "exit_code": code}, sort_keys=True))
    return code

if __name__ == "__main__":
    sys.exit(main())
