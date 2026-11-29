#!/usr/bin/env python3
# Copyright 2026 Muvon Un Limited
# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""One finite source-bound AVText MCP qualification, including three owned crashes.

Plan performs zero model work. Run requires a separately reviewed immutable plan,
the exact new all-CI executable, the original checkpoint/tokens and real archived
NumPy goldens. No retry, training, production activation or replacement intent.
"""
import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import secrets
import select
import signal
import socket
import stat
import struct
import subprocess
import sys
import threading
import time
from types import SimpleNamespace

TRANSPORT_SHA = "8c2eb9a1405a2c4606a03800ada15de12bc8df70ea82a312b6b3a31e45d50391"
PROFILE = "avtext_lookup_text_flow_fold19008_v1"
SCHEMA = "hepta.avtext-derived.actual-mcp-qualification.v2"
PARENT_SHA = "255031c5ddab84733967a3dc595c6075dbfce0e4b1f912e50e03b311c466b94b"
PARENT_BYTES = 3262764
TOKEN_SHA = "58c99b4f1e59773a0275f774cb5e1c772f0acd0e65d73cef2bd037ff8ededf89"
PARENT_WORD_SHA = "b59040ed5105b9c3e74c8d16a8ca1e1f1d0fd645ed15cb912ac5a25cc2205eab"
CANDIDATE_WORD_SHA = "bc728ff4838e93d818dddd5d82cc502a6e8ec4338c63d55af18ed817f8ae8bc6"
TOKEN_I64_SHA = "21571f8119c7b86f61a5d737a76da4fb18c6a9fc011dcb2be477fbf85cc5668e"
BASELINE_SHA = "b5c2ac69d52cf6deb92bec6876dc0b8d3f70755f98d5ef24676a82e25a744032"
GOLDEN_CANDIDATE_SHA = "a725bed0675092b43ee22ceb7d6fa0f77f9b6da33ba163424da7fc823f28e8bb"
MARKER = b"\nHEPTA_AVTEXT_OWNED_EXE_IDENTITY_NEGATIVE_V1\n"
CASES = ("complete", "candidate_crash", "inverse_crash", "changed_executable")
BUDGET = {
    "server_starts": 6, "rpc_wire_calls": 40, "tool_calls": 27,
    "roundtrip_wire_calls": 5, "roundtrip_new_intents": 4,
    "recover_wire_calls": 12, "crash_attempts": 3,
    "complete_and_partial_forward_upper_bound": 12,
    "pure_compiler_upper_bound": 9, "training_steps": 0,
    "wall_seconds": 240, "server_cpu_seconds": 120,
    "server_address_space_bytes": 2 * 1024**3,
    "server_tokio_worker_threads": 2, "automatic_retry": False,
}
SUCCESS_COUNTS = {
    "server_starts": 6, "rpc_wire_calls": 38, "tool_calls": 26,
    "roundtrip_wire_calls": 5, "roundtrip_new_intents": 4,
    "recover_wire_calls": 11, "crash_attempts": 3,
}
transport_path = Path(__file__).resolve().with_name("transport_reference.py")
transport_raw = transport_path.read_bytes()
if hashlib.sha256(transport_raw).hexdigest() != TRANSPORT_SHA:
    raise ValueError("frozen transport source differs")
spec = importlib.util.spec_from_file_location("avtext_frozen_transport", transport_path)
t = importlib.util.module_from_spec(spec)
spec.loader.exec_module(t)
t.BUDGET = BUDGET
require, read, parse, digest = t.require, t.read, t.parse, t.digest


def private_dir(path):
    require(path.is_absolute() and path.resolve(strict=True) == path, "canonical directory")
    meta = path.lstat()
    require(stat.S_ISDIR(meta.st_mode) and meta.st_uid == os.geteuid()
            and stat.S_IMODE(meta.st_mode) == 0o700, "owned private directory")


def pin(path, cap=4 * 1024**2):
    raw = read(path, cap)
    return {"path": str(path), "bytes": len(raw), "sha256": digest(raw)}


def pinned(value, cap=4 * 1024**2):
    raw = read(value["path"], cap)
    require(len(raw) == value["bytes"] and digest(raw) == value["sha256"], "pinned input changed")
    return raw


def compact(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode()


def ci_check(path, binding):
    value = parse(read(path, 1024**2))
    require(value["source_commit"] == binding["source_commit"]
            and value["source_tree"] == binding["source_tree"], "CI source differs")
    runs = value["runs"]
    expected = {
        ("Hepta Runtime CI", "pull_request"), ("Repository Hygiene", "pull_request"),
        ("Native weight lifecycle worker", "pull_request"),
        ("AVText fixed lookup source qualification", "push"),
        ("Hepta Runtime CI", "push"), ("Repository Hygiene", "push"),
    }
    require(isinstance(runs, list) and len(runs) == len(expected)
            and {(row["name"], row["event"]) for row in runs} == expected,
            "all six exact-source normal workflow receipts required")
    for row in runs:
        require(row["status"] == "completed" and row["conclusion"] == "success"
                and row["head_sha"] == binding["source_commit"], "CI gate not successful")
        require(row["jobs"] and all(job["status"] == "completed" for job in row["jobs"]),
                "incomplete workflow job")
        if row["name"] == "Hepta Runtime CI" and row["event"] == "push":
            # The unchanged CI source gates this one job on pull_request.
            # The separate PR run below must execute both full lanes successfully.
            require({job["name"]: job["conclusion"] for job in row["jobs"]} == {
                "Rust exact-head validation": "success",
                "Rust prospective-merge validation": "skipped",
            }, "push CI differs from its original conditional job contract")
        else:
            require(all(job["conclusion"] == "success" for job in row["jobs"]),
                    "failed workflow job")
    main = [row for row in runs if row["name"] == "Hepta Runtime CI"
            and row.get("event") == "pull_request"]
    require(len(main) == 1, "one original PR CI run required")
    require({job["name"] for job in main[0]["jobs"]}
            == {"Rust exact-head validation", "Rust prospective-merge validation"},
            "both unchanged full CI lanes required")
    require(value["main_pr_run_id"] == main[0]["id"]
            and value["main_pr_run_attempt"] == main[0]["run_attempt"], "artifact CI run mismatch")
    return value


def binding_check(path):
    value = parse(read(path, 1024**2))
    require(value["schema"] == "hepta.avtext-derived.actual-source-binding.v1"
            and value["static_review_status"] == "PASS", "reviewed source binding required")
    for name in ("source_commit", "source_tree"):
        require(isinstance(value[name], str) and len(value[name]) == 40
                and set(value[name]) <= set("0123456789abcdef"), "Git identity required")
    for name in ("transaction_implementation_sha256", "evaluator_source_sha256",
                 "golden_checker_sha256"):
        require(isinstance(value[name], str) and len(value[name]) == 64
                and set(value[name]) <= set("0123456789abcdef"), "source digest required")
    require(value["generic_element_cap"] == 1024 and value["closed_derived_words"] == 19008,
            "closed source scope changed")
    return value


def elf(raw):
    require(len(raw) >= 64 and raw[:7] == b"\x7fELF\x02\x01\x01", "ELF64 little endian")
    fields = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    _, kind, machine, version, entry, phoff, _, _, size, psize, count, _, _, _ = fields
    require(kind in (2, 3) and machine == 62 and version == 1 and size == 64
            and psize == 56 and 0 < count <= 128, "bounded x86_64 ELF")
    require(phoff + count * psize <= len(raw), "program header extent")
    loads = []
    for i in range(count):
        ptype, flags, offset, va, _, length, memory, _ = struct.unpack_from(
            "<IIQQQQQQ", raw, phoff + i * psize)
        require(offset + length <= len(raw), "segment extent")
        if ptype == 1:
            require(memory >= length, "load segment extent")
            loads.append({"index": i, "offset": offset, "file_bytes": length,
                          "memory_bytes": memory, "virtual_address": va, "flags": flags,
                          "sha256": digest(raw[offset:offset + length])})
    require(loads, "load segments absent")
    return {"entry_point": entry, "elf_header_sha256": digest(raw[:64]),
            "program_headers_sha256": digest(raw[phoff:phoff + count * psize]),
            "load_segments": loads}


def actual_exe(server, path, expected):
    require(server.process.poll() is None, "owned server exited")
    proc = Path("/proc") / str(server.process.pid) / "exe"
    require(os.readlink(proc) == str(path), "actual executable path differs")
    fd = os.open(proc, os.O_RDONLY | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_size <= 512 * 1024**2,
                "bounded actual executable")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            body = stream.read(512 * 1024**2 + 1)
        after = os.fstat(fd)
        require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                "actual executable changed")
        require(digest(body) == expected, "actual executable SHA differs")
        return {"pid": server.process.pid, "path": str(path), "sha256": expected,
                "bytes": len(body)}
    finally:
        os.close(fd)


def plan(args):
    root = Path(args.root)
    private_dir(root)
    require(sys.platform == "linux", "Linux required")
    binding = binding_check(Path(args.binding))
    ci = ci_check(Path(args.ci_receipt), binding)
    identity = t.package_check(args.binary, args.package_manifest,
                               binding["source_commit"], binding["source_tree"])
    require(str(identity["ci_run_id"]) == str(ci["main_pr_run_id"])
            and str(identity["ci_run_attempt"]) == str(ci["main_pr_run_attempt"]),
            "wrong CI package run or attempt")
    require(digest(read(args.checker)) == binding["golden_checker_sha256"], "checker source differs")
    inputs = {name: pin(Path(getattr(args, name))) for name in
              ("parent", "tokens", "baseline", "candidate", "checker")}
    require(inputs["parent"]["sha256"] == PARENT_SHA
            and inputs["parent"]["bytes"] == PARENT_BYTES, "actual complete parent differs")
    require(inputs["tokens"]["sha256"] == TOKEN_SHA and inputs["tokens"]["bytes"] == 1728,
            "original fixed tokens differ")
    require(inputs["baseline"]["sha256"] == BASELINE_SHA
            and inputs["baseline"]["bytes"] == 3202905
            and inputs["candidate"]["sha256"] == GOLDEN_CANDIDATE_SHA
            and inputs["candidate"]["bytes"] == 94342, "real archived golden bytes required")
    for name in ("workspace", "state", "credentials", "evidence", "derived"):
        (root / name).mkdir(mode=0o700)
    for owner in ("a", "b"):
        t.write_bytes_once(root / "credentials" / ("operator-" + owner + ".token"),
                           secrets.token_hex(32).encode())
    parent = pinned(inputs["parent"])
    cases = {}
    for name in CASES:
        source = root / "workspace" / (name + ".safetensors")
        t.write_bytes_once(source, parent)
        cases[name] = {"name": name, "source_path": str(source), "source_sha256": PARENT_SHA}
    original = read(args.binary, 512 * 1024**2)
    derived = original + MARKER
    require(elf(original) == elf(derived) and digest(original) != digest(derived),
            "nonloaded marker changes loaded image")
    executable = root / "derived" / "hepta-runtime-nonloaded-marker"
    t.write_bytes_once(executable, derived, 0o700)
    derived_pin = {"path": str(executable), "sha256": digest(derived), "bytes": len(derived),
                   "load_identity": elf(original), "qualified_as_new_binary": False}
    policy = {"state_dir": str(root / "state"),
              "controller_workspace_roots": [str(root / "workspace")],
              "hosts": {"denied": {"ssh_target": "never-connect-avtext-research",
                "remote_state_dir": str(root / "no-remote"), "allow_execute": False,
                "allow_pty": False, "allow_write": False, "allow_job_network": False}}}
    policy_sha = t.write_once(root / "policy.json", policy)
    sockets = [socket.socket() for _ in range(6)]
    try:
        for sock in sockets:
            sock.bind(("127.0.0.1", 0))
        ports = [sock.getsockname()[1] for sock in sockets]
    finally:
        for sock in sockets:
            sock.close()
    value = {"schema": SCHEMA, "root": str(root), "binary": str(Path(args.binary)),
             "package_manifest": str(Path(args.package_manifest)), "identity": identity,
             "binding": pin(Path(args.binding)), "ci": pin(Path(args.ci_receipt)),
             "inputs": inputs, "cases": cases, "ports": ports, "budget": BUDGET,
             "policy_sha256": policy_sha, "derived_binary": derived_pin,
             "driver_sha256": digest(read(Path(__file__).resolve())),
             "transport_sha256": TRANSPORT_SHA, "model_forwards_during_plan": 0,
             "automatic_retry": False, "production_deployment": False}
    output = root / "plan.json"
    print(json.dumps({"plan": str(output), "sha256": t.write_once(output, value),
                      "model_forwards": 0, "optimizer_steps": 0}))


def load_plan(path):
    raw = read(path, private=True)
    value = parse(raw)
    root = Path(value["root"])
    private_dir(root)
    require(path == root / "plan.json" and value["schema"] == SCHEMA
            and value["budget"] == BUDGET, "wrong frozen plan")
    require(value["driver_sha256"] == digest(read(Path(__file__).resolve()))
            and value["transport_sha256"] == TRANSPORT_SHA, "frozen driver differs")
    binding = binding_check(Path(value["binding"]["path"]))
    require(pinned(value["binding"]) and pinned(value["ci"]), "source/CI bytes absent")
    ci = ci_check(Path(value["ci"]["path"]), binding)
    require(t.package_check(value["binary"], value["package_manifest"],
            binding["source_commit"], binding["source_tree"]) == value["identity"],
            "qualified package differs")
    require(str(value["identity"]["ci_run_id"]) == str(ci["main_pr_run_id"])
            and str(value["identity"]["ci_run_attempt"]) == str(ci["main_pr_run_attempt"]),
            "CI run or attempt differs")
    for name in ("workspace", "state", "credentials", "evidence", "derived"):
        private_dir(root / name)
    require(not any((root / "state").iterdir()), "new isolated state required")
    require(digest(read(root / "policy.json", private=True)) == value["policy_sha256"],
            "policy changed")
    require(len(value["ports"]) == 6 and len(set(value["ports"])) == 6
            and all(type(p) is int and 1024 <= p <= 65535 for p in value["ports"]),
            "distinct bounded loopback ports")
    tokens = {owner: read(root / "credentials" / ("operator-" + owner + ".token"),
                         private=True).decode("ascii") for owner in ("a", "b")}
    require(tokens["a"] != tokens["b"]
            and all(len(v) == 64 and set(v) <= set("0123456789abcdef")
                    for v in tokens.values()), "private credential shape")
    require(set(value["cases"]) == set(CASES), "intent set changed")
    for name in CASES:
        case = value["cases"][name]
        require(Path(case["source_path"]) == root / "workspace" / (name + ".safetensors")
                and case["source_sha256"] == PARENT_SHA
                and read(case["source_path"], 4 * 1024**2, private=True)
                    == pinned(value["inputs"]["parent"]), "owned parent differs")
    for item in value["inputs"].values():
        pinned(item)
    require(value["inputs"]["checker"]["sha256"] == binding["golden_checker_sha256"],
            "reviewed numeric checker changed")
    original = read(value["binary"], 512 * 1024**2)
    derived = pinned(value["derived_binary"], 512 * 1024**2)
    require(Path(value["derived_binary"]["path"]) == root / "derived/hepta-runtime-nonloaded-marker"
            and derived == original + MARKER and elf(derived) == elf(original)
            == value["derived_binary"]["load_identity"], "derived executable differs")
    return raw, value, root, tokens, binding


class Client(t.Client):
    def call(self, tool, arguments, denied=None):
        rec = self.server.recorder
        rec.reserve("tool_calls")
        kind = arguments.get("operation", {}).get("kind")
        if kind == "avtext_derived_roundtrip":
            rec.reserve("roundtrip_wire_calls")
        elif kind == "avtext_derived_recover":
            rec.reserve("recover_wire_calls")
        result = self.rpc("tools/call", {"name": tool, "arguments": arguments})
        message = "\n".join(row.get("text", "") for row in result.get("content", [])
                            if row.get("type") == "text")
        if denied is not None:
            require(result.get("isError") is True and denied in message,
                    "specific authenticated refusal absent")
            return {"isError": True, "text": message}
        require(not result.get("isError", False), "required native operation refused: " + message[:600])
        return parse(message)


def arguments(case, sid, operation):
    return {"session_id": sid, "parent_sha256": PARENT_SHA,
            "profile": PROFILE, "operation": operation}


def request(value, radius=200.0):
    return {"token_u16_hex": pinned(value["inputs"]["tokens"]).hex(),
            "maximum_update_l2_norm": radius}


def outer(value):
    require(value["schema"] == "hepta.rea.session-avtext-derived.v1"
            and value["fixed_scope"] == PROFILE and value["generic_edit_cap_unchanged"] == 1024,
            "wrong typed native scope")
    for key in ("production_eligible", "accepted_for_activation",
                "global_ndu_optimality_verified", "new_prediction_capability_verified",
                "automatic_retry", "background_crash_recovery"):
        require(value[key] is False, "unsupported native scope")
    return value["result"]


def effects(root):
    rows = {}
    for name in ("weight-artifacts-v1", "weight-cohort-journal-v1"):
        base = root / "state" / name
        if not os.path.lexists(base):
            rows[name] = {"kind": "absent"}
            continue
        stack = [base]
        while stack:
            path = stack.pop()
            before = path.lstat()
            require(len(rows) < 4096 and path.resolve(strict=True) == path
                    and not stat.S_ISLNK(before.st_mode), "effect inventory boundary")
            row = {"dev": before.st_dev, "ino": before.st_ino, "mode": stat.S_IMODE(before.st_mode),
                   "uid": before.st_uid, "links": before.st_nlink, "mtime_ns": before.st_mtime_ns,
                   "ctime_ns": before.st_ctime_ns}
            if stat.S_ISDIR(before.st_mode):
                private_dir(path)
                children = sorted(path.iterdir())
                row.update(kind="directory", children=[p.name for p in children])
                stack.extend(children)
            else:
                raw = read(path, 4 * 1024**2, private=True)
                row.update(kind="file", bytes=len(raw), sha256=digest(raw))
            after = path.lstat()
            require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                    == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                    "effect changed during observation")
            rows[str(path.relative_to(root / "state"))] = row
    return rows


def journal(root, prepared):
    return root / "state" / "weight-cohort-journal-v1" / prepared["journal_id"]


def phases(root, prepared):
    directory = journal(root, prepared)
    result = {}
    for phase in ("parent", "candidate", "restored"):
        for kind in ("charge", "result"):
            name = "avtext-" + phase + "-" + kind + ".json"
            path = directory / name
            result[name] = pin(path) if path.exists() else None
    return result


def saved(root, prepared, value, binding):
    directory = journal(root, prepared)
    body = read(directory / "avtext-intent.json", 512 * 1024, private=True)
    original = parse(body)
    seal = parse(read(directory / "avtext-intent-seal.json", private=True))
    require(original["journal_id"] == prepared["journal_id"] == seal["journal_id"]
            and original["plan_sha256"] == prepared["plan_sha256"] == seal["plan_sha256"],
            "original journal or plan differs")
    plan = original["plan"]
    require(plan["implementation_sha256"] == binding["transaction_implementation_sha256"]
            and plan["evaluator_source_sha256"] == binding["evaluator_source_sha256"]
            and plan["running_executable_sha256"] == value["identity"]["binary_sha256"],
            "original executable or source differs")
    require(plan["parent"] == prepared["parent_function"]
            and plan["candidate"] == prepared["candidate_function"]
            and original["expires_unix_ms"] - original["created_unix_ms"] == 60000,
            "complete functions or original window differs")
    return original, seal, digest(body)


def live(original, minimum=0.0):
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    now = time.clock_gettime_ns(time.CLOCK_BOOTTIME)
    wall = time.time_ns() // 1000000
    stamp = original["native_boot_clock"]
    require(boot == stamp["boot_id"] and now >= stamp["boottime_nanoseconds"]
            and wall >= original["created_unix_ms"], "original clocks moved backward")
    remaining = min(60 - (now - stamp["boottime_nanoseconds"]) / 1e9,
                    (original["expires_unix_ms"] - wall) / 1000)
    require(remaining > minimum, "original dual-clock window expired")
    return {"remaining_seconds": remaining, "boot_id": boot,
            "boottime_nanoseconds": now, "wall_unix_ms": wall}


def checked_functions(prepared, binding):
    for role, graph, word_sha in (("parent", "original_active", PARENT_WORD_SHA),
            ("candidate", "conditional_zero_shift_predictive", CANDIDATE_WORD_SHA)):
        actual = prepared[role + "_function"]
        expected = {"schema": "hepta.avtext.fixed-text-function.v1",
            "artifact_sha256": actual["artifact_sha256"], "tensor_words_sha256": word_sha,
            "graph": graph, "request_route": "explicit_fixed_text_72x12_v1",
            "initial_state_contract": "fixed_law_reset_step0_twelve_ticks_no_live_state_v1",
            "input_i64_sha256": TOKEN_I64_SHA,
            "evaluator_source_sha256": binding["evaluator_source_sha256"]}
        require(actual == expected and len(actual["artifact_sha256"]) == 64
                and set(actual["artifact_sha256"]) <= set("0123456789abcdef"),
                "fixed complete function differs")
    require(prepared["parent_function"]["artifact_sha256"] == PARENT_SHA,
            "fixed original parent differs")


def remove_owned_source(case, value):
    path = Path(case["source_path"])
    root = Path(value["root"])
    require(path == root / "workspace" / (case["name"] + ".safetensors")
            and read(path, 4 * 1024**2, private=True) == pinned(value["inputs"]["parent"]),
            "owned source changed before its intentional deletion")
    path.unlink()


def prepare(client, case, value, binding):
    opened = client.call("rea_model_session_open",
                         {"path": case["source_path"], "expected_sha256": PARENT_SHA})
    sid = opened["session_id"]
    root = client.server.recorder.root
    before = effects(root)
    started = time.monotonic()
    result = outer(client.call("rea_model_session_weight", arguments(case, sid,
                    {"kind": "avtext_derived_prepare", "request": request(value)})))
    wall = time.monotonic() - started
    require(effects(root) == before and result["status"] == "PLAN_READY"
            and result["compiler_forward_calls"] == 0 and result["gradient_steps"] == 0
            and result["labels_read"] == 0 and result["journal_written"] is False
            and result["artifact_published"] is False and not journal(root, result).exists(),
            "preparation exceeded pure scope")
    checked_functions(result, binding)
    return sid, result, wall


def roundtrip_args(case, sid, prepared, value):
    return arguments(case, sid, {"kind": "avtext_derived_roundtrip",
                     "request": request(value), "expected_journal_id": prepared["journal_id"]})


def recovery_args(case, sid, prepared):
    return arguments(case, sid, {"kind": "avtext_derived_recover",
                     "journal_id": prepared["journal_id"],
                     "expected_plan_sha256": prepared["plan_sha256"]})


def artifact(root, receipt, expected_sha, prepared, restored):
    aid = receipt["artifact_id"]
    require(isinstance(aid, str) and aid.startswith("wc1_") and len(aid) == 68,
            "closed artifact identity")
    directory = root / "state" / "weight-artifacts-v1" / aid
    model_path = directory / "model.safetensors"
    require(receipt["artifact_path"] == str(model_path) and receipt["sha256"] == expected_sha,
            "artifact receipt path or SHA differs")
    raw = read(model_path, 4 * 1024**2, private=True)
    require(len(raw) == PARENT_BYTES and digest(raw) == expected_sha, "actual artifact differs")
    manifest = parse(read(directory / "manifest.json", 512 * 1024, private=True))
    require(manifest["schema"] == "hepta.weight.avtext-derived-compact.v1"
            and manifest["artifact_id"] == aid and manifest["target_sha256"] == expected_sha
            and manifest["original_plan_sha256"] == prepared["plan_sha256"]
            and manifest["original_journal_id"] == prepared["journal_id"]
            and manifest["inverse"] is restored, "compact manifest identity differs")
    unsigned = dict(manifest)
    del unsigned["artifact_id"]
    require(aid == "wc1_" + digest(compact(unsigned)), "actual manifest commitment differs")
    capsule = manifest["function_capsule"]
    require(capsule == receipt["function_capsule"]
            and capsule["function"] == prepared["parent_function" if restored else "candidate_function"]
            and capsule["parent_function"] == prepared["parent_function"]
            and capsule["role"] == ("restored" if restored else "candidate")
            and capsule["normal_or_production_route_activated"] is False
            and capsule["live_state_captured"] is False, "full function capsule differs")
    require(receipt["changed_words"] == 19008 and receipt["members"] == 12
            and receipt["source_modified"] is False and receipt["incumbent_pointer_modified"] is False,
            "artifact scope differs")
    return raw, manifest


def inverse(root, case, prepared, result, value, binding):
    require(result["journal_id"] == prepared["journal_id"]
            and result["plan_sha256"] == prepared["plan_sha256"]
            and result["complete_function_inverse_verified"] is True
            and result["transaction_implementation_sha256"] == binding["transaction_implementation_sha256"]
            and result["running_executable_sha256"] == value["identity"]["binary_sha256"],
            "complete original function inverse absent")
    original, seal, intent_sha = saved(root, prepared, value, binding)
    require(result["attempt_sha256"] == seal["attempt_sha256"], "original attempt seal differs")
    restored, manifest = artifact(root, result["inverse"], PARENT_SHA, prepared, True)
    require(restored == pinned(value["inputs"]["parent"]), "inverse differs from every original byte")
    require(manifest["parent_artifact_id"] == result["candidate"]["artifact_id"],
            "inverse lineage differs")
    candidate, cm = artifact(root, result["candidate"],
                             prepared["candidate_function"]["artifact_sha256"], prepared, False)
    expected = bytearray(restored)
    header_bytes = struct.unpack_from("<Q", restored)[0]
    header = parse(restored[8:8 + header_bytes])
    count = 0
    expected_names = [f"mixer.{layer}.{suffix}" for layer in range(6)
                      for suffix in ("output.bias", "read.weight")]
    require([member["extent"]["name"] for member in cm["members"]] == expected_names,
            "fixed twelve-member order differs")
    for member in cm["members"]:
        extent = member["extent"]
        name = extent["name"]
        decl = header[name]
        offset = 8 + header_bytes + decl["data_offsets"][0]
        require(extent["file_offset"] == offset
                and extent["byte_length"] == decl["data_offsets"][1] - decl["data_offsets"][0],
                "actual tensor byte extent differs")
        layer = int(name.split(".")[1])
        require(0 <= layer < 6, "fixed layer")
        if name == "mixer." + str(layer) + ".output.bias":
            indices = list(range(96))
        else:
            require(name == "mixer." + str(layer) + ".read.weight", "unexpected tensor")
            indices = [row * 80 + group * 5 + channel for row in range(96)
                       for group in range(16) for channel in (1, 2)]
        pairs = bytes.fromhex(member["before_after_hex"])
        require(len(pairs) == len(indices) * 8, "compact pair extent differs")
        for j, index in enumerate(indices):
            address = offset + index * 4
            before, after = pairs[8*j:8*j+4], pairs[8*j+4:8*j+8]
            require(restored[address:address+4] == before, "retained parent word differs")
            expected[address:address+4] = after
            count += 1
    require(count == 19008 and bytes(expected) == candidate, "candidate escaped exact fixed word edits")
    return original, seal, intent_sha


def phase_auth(root, prepared, result, value, binding, role):
    original, seal, _ = saved(root, prepared, value, binding)
    row = next(row for row in result["phase_ledger"]["phases"] if row["phase"] == role)
    path = journal(root, prepared) / ("avtext-" + role + "-result.json")
    raw = read(path, 256 * 1024, private=True)
    phase = parse(raw)
    expected_function = prepared["candidate_function" if role == "candidate" else "parent_function"]
    charge = parse(read(path.with_name("avtext-" + role + "-charge.json"), private=True))
    for obj in (phase, charge):
        require(obj["journal_id"] == prepared["journal_id"]
                and obj["plan_sha256"] == prepared["plan_sha256"]
                and obj["attempt_sha256"] == seal["attempt_sha256"]
                and obj["phase"] == role, "phase or charge original identity differs")
    require(charge["function"] == expected_function and charge["nonrefundable"] is True
            and charge["maximum_forward_calls"] == 1 and charge["partial_replay_allowed"] is False,
            "original phase charge differs")
    require(phase["completed"] is True and phase["within_original_deadline"] is True
            and phase["error"] is None and phase["observation"]["function"] == expected_function
            and row["result_path"] == str(path) and row["result_sha256"] == digest(raw)
            and row["complete_forward_observed"] is True and row["charged"] is True,
            "complete externally bound phase absent")
    require(expected_function["evaluator_source_sha256"] == binding["evaluator_source_sha256"],
            "phase evaluator source differs")
    return pin(path), seal


def golden(rec, prepared, result, value, binding, label, single=False):
    checker = value["inputs"]["checker"]["path"]
    require(digest(read(checker)) == binding["golden_checker_sha256"], "checker changed")
    output = rec.evidence_root / (label + "-golden.json")
    argv = [sys.executable, "-I", "-B", checker,
            "--baseline-npz", value["inputs"]["baseline"]["path"], "--output", str(output)]
    if single:
        phase, seal = phase_auth(rec.root, prepared, result, value, binding, "restored")
        argv += ["--single-phase-role", "restored", "--single-phase", phase["path"],
                 "--single-phase-sha256", phase["sha256"],
                 "--expected-journal-id", prepared["journal_id"],
                 "--expected-plan-sha256", prepared["plan_sha256"],
                 "--expected-attempt-sha256", seal["attempt_sha256"],
                 "--expected-evaluator-source-sha256", binding["evaluator_source_sha256"]]
    else:
        argv += ["--candidate-npz", value["inputs"]["candidate"]["path"]]
        for role in ("parent", "candidate", "restored"):
            phase, _ = phase_auth(rec.root, prepared, result, value, binding, role)
            argv += ["--" + role + "-phase", phase["path"], "--" + role + "-sha256", phase["sha256"]]
    started = time.monotonic()
    done = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
                          timeout=min(20, rec.remaining_seconds()), env=dict(os.environ))
    rec.record(label + "-golden-process.json",
               {"argv": argv, "exit_code": done.returncode,
                "stdout_utf8": done.stdout.decode("utf-8"), "stderr_utf8": done.stderr.decode("utf-8"),
                "wall_seconds": time.monotonic() - started, "new_model_forwards": 0})
    require(done.returncode == 0 and output.exists(), "independent golden checker failed")
    checked = parse(read(output, 1024**2))
    require(checked.get("passed") is True, "independent full-array comparison failed")
    return pin(output)


class PublicationWatch(t.PublicationWatch):
    def boundary(self, candidate_id, inverse_mode, deadline):
        seen = []
        while time.monotonic() < deadline:
            ready, _, _ = select.select([self.fd], [], [], min(.2, max(0, deadline-time.monotonic())))
            if not ready:
                continue
            body = os.read(self.fd, 65536)
            offset = 0
            while offset + 16 <= len(body):
                _, mask, _, length = struct.unpack_from("iIII", body, offset)
                name = body[offset+16:offset+16+length].split(b"\0", 1)[0].decode()
                offset += 16 + length
                require(not mask & 0x4000, "publication event overflow")
                if not mask & 0x80 or not name.startswith("wc1_"):
                    continue
                seen.append(name)
                require(len(seen) <= 2 and seen[0] == candidate_id,
                        "publication escaped original intent")
                if not inverse_mode or len(seen) == 2:
                    return name, seen
        raise TimeoutError("single publication window missed; no replacement attempt")


def crash(server, client, case, sid, prepared, value, binding, inverse_mode=False):
    rec = server.recorder
    rec.reserve("crash_attempts")
    rec.reserve("roundtrip_new_intents")
    store = rec.root / "state" / "weight-artifacts-v1"
    watcher = PublicationWatch(store)
    outcome = {}
    def send():
        try:
            outcome["response"] = client.call("rea_model_session_weight",
                                              roundtrip_args(case, sid, prepared, value))
        except BaseException as error:
            outcome["transport_error"] = {"type": type(error).__name__, "message": str(error)}
    thread = threading.Thread(target=send, daemon=True)
    thread.start()
    try:
        aid, names = watcher.boundary(prepared["candidate_artifact_id"], inverse_mode,
                                     time.monotonic() + min(60, rec.remaining_seconds()))
        require(server.process.poll() is None, "owned server exited before publication")
        os.killpg(server.process.pid, signal.SIGSTOP)
        t.wait_for_owned_stop(server.process, time.monotonic() + min(5, rec.remaining_seconds()))
        original, seal, intent_sha = saved(rec.root, prepared, value, binding)
        before = phases(rec.root, prepared)
        manifest = parse(read(store / aid / "manifest.json", 512 * 1024, private=True))
        require(manifest["original_plan_sha256"] == prepared["plan_sha256"]
                and manifest["original_journal_id"] == prepared["journal_id"]
                and manifest["inverse"] is inverse_mode, "captured publication differs")
        require(before["avtext-restored-charge.json"] is None
                and before["avtext-restored-result.json"] is None, "restored work already started")
        inverse_ids = []
        for path in sorted(store.glob("wc1_*/manifest.json")):
            row = parse(read(path, 512 * 1024, private=True))
            if row["parent_artifact_id"] == prepared["candidate_artifact_id"]:
                inverse_ids.append(row["artifact_id"])
        if inverse_mode:
            require(inverse_ids == [aid]
                    and manifest["target_sha256"] == PARENT_SHA
                    and not (rec.root / "state" / "weight-cohort-journal-v1"
                             / manifest["request_id"] / "outcome.json").exists(),
                    "post-inverse pre-outcome boundary missed")
        else:
            require(aid == prepared["candidate_artifact_id"] and not inverse_ids,
                    "post-candidate pre-inverse boundary missed")
        boundary = {"case": case["name"], "publication_names": names, "artifact_id": aid,
                    "inverse_mode": inverse_mode, "inverse_ids_before_kill": inverse_ids,
                    "intent_sha256": intent_sha, "attempt_sha256": seal["attempt_sha256"],
                    "phase_files": before, "original_window": {k: original[k] for k in
                    ("created_unix_ms", "expires_unix_ms", "native_boot_clock")},
                    "live_original_clocks": live(original), "owned_pid": server.process.pid,
                    "SIGSTOP_observed": True, "automatic_retry": False}
        rec.record(case["name"] + "-crash-boundary.json", boundary)
        server.stop(kill=True)
        require(server.process.returncode == -signal.SIGKILL, "real SIGKILL not observed")
        thread.join(timeout=10)
        require(not thread.is_alive() and "transport_error" in outcome and "response" not in outcome,
                "RPC was not interrupted at the required boundary")
        rec.record(case["name"] + "-crash-transport.json", outcome)
        return boundary
    finally:
        watcher.close()
        if server.process.poll() is None:
            server.stop(kill=True)
        thread.join(timeout=10)


def tamper_refusal(client, case, sid, prepared, path, mutate, substring, label):
    rec = client.server.recorder
    original = read(path, 512 * 1024, private=True)
    altered = parse(original)
    mutate(altered)
    body = compact(altered)
    require(body != original, "negative mutation has no effect")
    def replace(raw):
        fd = os.open(path, os.O_WRONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.truncate()
            stream.flush()
            os.fsync(stream.fileno())
    try:
        replace(body)
        before = effects(rec.root)
        refused = client.call("rea_model_session_weight", recovery_args(case, sid, prepared),
                              denied=substring)
        after = effects(rec.root)
        require(before == after, "refused tamper changed retained effects")
        rec.record(label + ".json", {"before": before, "after": after, "refusal": refused,
                                    "original_sha256": digest(original), "tampered_sha256": digest(body)})
    finally:
        replace(original)
        require(read(path, 512 * 1024, private=True) == original, "negative-control restoration failed")


def retained_counts(root):
    rows = []
    base = root / "state" / "weight-cohort-journal-v1"
    for path in sorted(base.glob("*/avtext-intent.json")) if base.exists() else []:
        directory = path.parent
        phases_observed = []
        for role in ("parent", "candidate", "restored"):
            charge = directory / ("avtext-" + role + "-charge.json")
            result = directory / ("avtext-" + role + "-result.json")
            done = parse(read(result, 256*1024, private=True)) if result.exists() else None
            phases_observed.append({"role": role, "charged": charge.exists(),
                "durable_complete_result": bool(done and done["completed"]),
                "partial_work_unknown": charge.exists() and not bool(done and done["completed"]),
                "result_sha256": digest(read(result, 256*1024, private=True)) if done else None})
        rows.append({"journal_id": directory.name, "phases": phases_observed})
    require(len(rows) <= 4, "extra original intent")
    return rows


def run(args):
    raw, value, root, tokens, binding = load_plan(Path(args.plan))
    rec = t.Recorder(root, value, tokens)
    servers, cases, cleanup = [], {}, []
    status, failure = "FAIL_OR_INCOMPLETE", None
    rec.record("run-intent.json", {"plan_sha256": digest(raw), "started_unix_ns": time.time_ns(),
                                 "budget": BUDGET, "automatic_retry": False})
    def start(index, label, owner="a", derived=False):
        binary = value["derived_binary"]["path"] if derived else value["binary"]
        view = SimpleNamespace(root=rec.root, evidence_root=rec.evidence_root,
            tokens=rec.tokens, plan={**rec.plan, "binary": binary},
            reserve=rec.reserve, record=rec.record, remaining_seconds=rec.remaining_seconds)
        server = t.Server(view, label, owner, value["ports"][index])
        servers.append(server)
        expected = value["derived_binary"]["sha256"] if derived else value["identity"]["binary_sha256"]
        rec.record(label + "-actual-exe.json", actual_exe(server, Path(binary), expected))
        return server, Client(server, "main")
    def begin(client, name):
        case = value["cases"][name]
        sid, prepared, wall = prepare(client, case, value, binding)
        item = {"session_id": sid, "prepared": prepared, "standalone_prepare_rpc_wall_seconds": wall}
        cases[name] = item
        rec.record(name + "-prepared.json", item)
        return case, sid, prepared
    def recover(client, name, boundary=None, single=False, changed=False):
        case, item = value["cases"][name], cases[name]
        sid, prepared = item["session_id"], item["prepared"]
        before = phases(root, prepared)
        original, _, _ = saved(root, prepared, value, binding)
        clock_before = None
        if boundary:
            try:
                clock_before = {"live": True, "observation": live(original, 1.0)}
            except ValueError as error:
                clock_before = {"live": False, "error": str(error)}
        # Even an expired original clock must not suppress the exact inverse.
        # Native source gating alone decides whether a new restored phase is allowed.
        result = outer(client.call("rea_model_session_weight", recovery_args(case, sid, prepared)))
        item["observed_recovery_before_checks"] = result
        if clock_before is not None:
            rec.record(name + "-original-clock-before-recovery.json", clock_before)
        _, _, intent_sha = inverse(root, case, prepared, result, value, binding)
        if boundary:
            require(clock_before["live"], "inverse completed, but original live-window qualification failed")
        require(result["new_compilations_in_this_call"] == 0, "recovery recompiled")
        after = phases(root, prepared)
        for key in before:
            if not key.startswith("avtext-restored-") or changed:
                require(before[key] == after[key], "recovery replayed an original charged phase")
        if boundary:
            require(intent_sha == boundary["intent_sha256"], "recovery changed original intent")
        if changed:
            require(before == after and after["avtext-restored-charge.json"] is None
                    and result["status"] == "RESTORED_WITHOUT_COMPLETE_QUALIFICATION"
                    and any(row["stage"] == "restored_forward"
                            and "saved AVText source or executable differs" in row["error"]
                            for row in result["errors"]), "specific executable drift refusal absent")
            live(original)
        elif single:
            item["golden"] = golden(rec, prepared, result, value, binding, name, single=True)
        item["recovery"] = result
        rec.record(name + "-recovery.json", result)
        return result
    def repeat_recovery(client, name):
        case, item = value["cases"][name], cases[name]
        before = effects(root)
        result = outer(client.call("rea_model_session_weight",
                recovery_args(case, item["session_id"], item["prepared"])))
        require(effects(root) == before and result == item["recovery"],
                "repeated recovery changed effects or immutable receipt")
        rec.record(name + "-repeat-recovery.json", result)
    try:
        first, client = start(0, "a-complete")
        case, sid, prepared = begin(client, "complete")
        before = effects(root)
        zero = outer(client.call("rea_model_session_weight", arguments(case, sid,
                    {"kind": "avtext_derived_prepare", "request": request(value, 0.0)})))
        after = effects(root)
        require(zero["status"] == "ABSTAIN_EXACT_RADIUS" and zero["journal_written"] is False
                and zero["artifact_published"] is False and after == before,
                "zero-radius preparation did not abstain")
        rec.record("zero-radius-negative.json", {"before": before, "after": after, "result": zero})
        bad = request(value)
        words = bytearray.fromhex(bad["token_u16_hex"])
        words[:2] = ((int.from_bytes(words[:2], "little") + 1) % 60).to_bytes(2, "little")
        bad["token_u16_hex"] = words.hex()
        before = effects(root)
        refused = client.call("rea_model_session_weight", arguments(case, sid,
                    {"kind": "avtext_derived_compile", "request": bad}),
                    denied="fixed text cohort identity differs")
        after = effects(root)
        require(after == before, "changed tokens affected state")
        rec.record("changed-token-negative.json", {"before": before, "after": after,
                                                    "refusal": refused})
        rec.reserve("roundtrip_new_intents")
        result = outer(client.call("rea_model_session_weight",
                                   roundtrip_args(case, sid, prepared, value)))
        inverse(root, case, prepared, result, value, binding)
        require(result["status"] == "VERIFIED_OBSERVED_TEXT_AND_RESTORED"
                and result["restored_output_bit_identical_on_fixed_text"] is True
                and result["new_compilations_in_this_call"] == 1 and result["errors"] == [],
                "complete numerical or lifecycle qualification failed")
        cases["complete"]["roundtrip"] = result
        cases["complete"]["golden"] = golden(rec, prepared, result, value, binding, "complete")
        before_phases = phases(root, prepared)
        repeated = outer(client.call("rea_model_session_weight",
                                     roundtrip_args(case, sid, prepared, value)))
        require(phases(root, prepared) == before_phases
                and repeated["new_compilations_in_this_call"] == 0, "roundtrip replayed phase")
        cases["complete"]["recovery"] = repeated
        repeat_recovery(client, "complete")
        def move_window(v):
            v["created_unix_ms"] += 1000
            v["expires_unix_ms"] += 1000
        tamper_refusal(client, case, sid, prepared, journal(root, prepared) / "avtext-intent.json",
                       move_window, "immutable original seal", "original-window-tamper")
        tamper_refusal(client, case, sid, prepared, journal(root, prepared) / "avtext-result.json",
                       lambda v: v["result"].update(status="TAMPERED"),
                       "complete sealed result", "final-receipt-tamper")
        first.stop()
        remove_owned_source(case, value)
        second, client = start(1, "a-cold-and-candidate-crash")
        before = effects(root)
        cold = outer(client.call("rea_model_session_weight", recovery_args(case, sid, prepared)))
        inverse(root, case, prepared, cold, value, binding)
        require(effects(root) == before and not Path(case["source_path"]).exists(),
                "cold recovery changed effects or recreated source")
        rec.record("complete-cold-recovery.json", cold)
        case, sid, prepared = begin(client, "candidate_crash")
        boundary = crash(second, client, case, sid, prepared, value, binding)
        cases["candidate_crash"]["boundary"] = boundary
        remove_owned_source(case, value)
        third, client = start(2, "a-candidate-recover-and-inverse-crash")
        recover(client, "candidate_crash", boundary, single=True)
        repeat_recovery(client, "candidate_crash")
        case, sid, prepared = begin(client, "inverse_crash")
        boundary = crash(third, client, case, sid, prepared, value, binding, inverse_mode=True)
        cases["inverse_crash"]["boundary"] = boundary
        remove_owned_source(case, value)
        fourth, client = start(3, "a-inverse-recover-and-executable-crash")
        recover(client, "inverse_crash", boundary, single=True)
        repeat_recovery(client, "inverse_crash")
        case, sid, prepared = begin(client, "changed_executable")
        boundary = crash(fourth, client, case, sid, prepared, value, binding)
        cases["changed_executable"]["boundary"] = boundary
        remove_owned_source(case, value)
        fifth, client = start(4, "a-changed-executable", derived=True)
        recover(client, "changed_executable", boundary, changed=True)
        repeat_recovery(client, "changed_executable")
        fifth.stop()
        require(all(server.process.poll() is not None for server in servers),
                "A process remained live before foreign-owner check")
        sixth, client = start(5, "b-other-owner", owner="b")
        before = effects(root)
        item = cases["complete"]
        client.call("rea_model_session_weight",
            recovery_args(value["cases"]["complete"], item["session_id"], item["prepared"]),
            denied="model session does not match its owner, current policy, schema or identity")
        require(effects(root) == before, "foreign owner changed effects")
        sixth.stop()
        require(rec.counts == SUCCESS_COUNTS, "required finite operation omitted or added")
        rec.remaining_seconds()
        status = "PASS"
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error)}
    finally:
        acceptance_wall = time.monotonic() - rec.started
        cleanup_start = time.monotonic()
        for server in reversed(servers):
            try:
                server.stop(kill=status != "PASS")
            except BaseException as error:
                cleanup.append({"label": server.label, "type": type(error).__name__,
                                "message": str(error)})
        if cleanup:
            status = "FAIL_OR_INCOMPLETE"
        try:
            ledger = retained_counts(root)
        except BaseException as error:
            ledger = None
            cleanup.append({"stage": "final_phase_census", "type": type(error).__name__,
                            "message": str(error)})
            status = "FAIL_OR_INCOMPLETE"
        completed = sum(p["durable_complete_result"] for row in ledger for p in row["phases"]) if ledger is not None else None
        charged = sum(p["charged"] for row in ledger for p in row["phases"]) if ledger is not None else None
        result = {"schema": SCHEMA + ".result", "status": status, "failure": failure,
            "cleanup_errors": cleanup, "plan_sha256": digest(raw), "identity": value["identity"],
            "source_binding": value["binding"], "counts": rec.counts, "budget": BUDGET,
            "cases": cases, "original_phase_census": ledger,
            "durable_complete_forward_results": completed, "nonrefundable_phase_charges": charged,
            "actual_total_forward_calls_claimed_exact": False,
            "source_control_flow_forward_upper_bound": 3 * rec.counts["roundtrip_new_intents"],
            "full_protocol_forward_upper_bound": 12, "full_protocol_pure_compiler_upper_bound": 9,
            "optimizer_steps": 0, "training_steps": 0, "automatic_retry": False,
            "acceptance_wall_seconds": acceptance_wall,
            "owned_cleanup_wall_seconds": time.monotonic() - cleanup_start,
            "deadline_is_cooperative": True, "production_deployment": False,
            "quality_gain_verified": False, "global_ndu_optimality_verified": False,
            "scope": "Exact already-observed fixed TEXT72x12 derivation, function inverse and crash lifecycle; no AV or held-out quality claim."}
        path = rec.evidence_root / "RESULT.json"
        result_sha = rec.record("RESULT.json", result)
        print(json.dumps({"status": status, "result": str(path), "sha256": result_sha,
                          "failure": failure, "cleanup_errors": cleanup}))
    return 0 if status == "PASS" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    p = sub.add_parser("plan")
    for name in ("root", "binary", "package-manifest", "ci-receipt", "binding",
                 "parent", "tokens", "baseline", "candidate", "checker"):
        p.add_argument("--" + name, required=True)
    p = sub.add_parser("run")
    p.add_argument("--plan", required=True)
    args = parser.parse_args()
    return plan(args) if args.action == "plan" else run(args)


if __name__ == "__main__":
    sys.exit(main())
