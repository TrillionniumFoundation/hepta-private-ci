#!/usr/bin/env python3
"""One frozen artificial A2 qualification; zero automatic retry or data access.

This program is executable only after the parent has approved the exact source,
build receipt, environment, and this finite roster. It never builds a binary.
"""
import argparse
import copy
import hashlib
import json
import os
import pathlib
import resource
import signal
import struct
import subprocess
import sys
import time
import traceback

import fixtures
import verify

Q = 1 << 24
SUCCESS_READER_CALLS = 133
FIRST_FAILURE_TOTAL_READER_UPPER = 198
TOTAL_NS = 600_000_000_000
MAX_RSS = 2 * 1024 * 1024 * 1024
MAX_OUTPUT = 128 * 1024 * 1024


def write(path, value):
    return fixtures.write(path, value)


def tree_size(root):
    total = 0
    count = 0
    for current, directories, files in os.walk(root, followlinks=False):
        for name in directories + files:
            path = pathlib.Path(current) / name
            verify.require(not path.is_symlink(), "no evidence symlink")
            count += 1
            verify.require(count <= 131072, "bounded evidence entries")
        total += sum((pathlib.Path(current) / name).stat().st_size for name in files)
    return total


def cgroup_contract():
    rows = pathlib.Path("/proc/self/cgroup").read_text().splitlines()
    row = next(value for value in rows if value.startswith("0::"))
    group = pathlib.Path("/sys/fs/cgroup") / row[3:].lstrip("/")
    memory = (group / "memory.max").read_text().strip()
    quota, period = (group / "cpu.max").read_text().split()
    verify.require(memory != "max" and int(memory) <= MAX_RSS, "actual group RSS/memory cap")
    verify.require(quota != "max" and 0 < int(quota) <= int(period), "actual at-most-one CPU group quota")
    return {"actual_memory_max": int(memory), "actual_cpu_max": [int(quota), int(period)],
            "scope": "original inherited cgroup limits, not Python RSS sampling"}


def guard_sources(root, manifest, selected_hash):
    raw = verify.read(manifest, 1024 * 1024)
    verify.require(verify.sha(raw) == selected_hash, "frozen source manifest")
    value = json.loads(raw)
    verify.require(value["product_head"] == "555b6055d7ff17abf1e503821dd95f9839213511",
                   "published R1 source head")
    files = value["files"]
    for row in files:
        data = verify.read(pathlib.Path(root) / row["path"])
        verify.require(len(data) == row["bytes"] and verify.sha(data) == row["sha256"],
                       "frozen Rust source bytes")
    return {"manifest_sha256": selected_hash, "files": len(files), "product_head": value["product_head"]}


class Run:
    def __init__(self, args, root, initial):
        self.args, self.root, self.initial = args, root, initial
        self.started_ns = time.monotonic_ns()
        self.deadline_ns = self.started_ns + TOTAL_NS
        self.start_unix_ms = time.time_ns() // 1_000_000
        self.expiry_ms = self.start_unix_ms + TOTAL_NS // 1_000_000
        self.rows = []
        self.prepaid_success_calls = 0
        self.confirmed_calls = 0
        self.active = None
        self.unverified = None
        self.unit = root / "unit"
        self.unit.mkdir(mode=0o700)
        self.transport = pathlib.Path(args.transport_root)
        self.transport.mkdir(mode=0o700)
        verify.require(len(str(self.transport)) <= 36, "short private socket root")
        self.inputs = root / "inputs"
        self.inputs.mkdir(mode=0o700)
        self.profile, self.heads = fixtures.shared(
            self.inputs, pathlib.Path(__file__).with_name("PROTOCOL.json"),
            pathlib.Path(__file__).with_name("fixtures.py"), self.start_unix_ms)

    def input(self, name, mode, count, head, generation=1):
        return fixtures.invocation(
            name, mode, count, head, self.profile, self.args.binary_sha256,
            self.args.source_manifest_sha256, self.unit, self.transport,
            self.deadline_ns, self.expiry_ms, generation)

    def invoke(self, name, value, expected_score=None, expected_head=None, reject=False, rejection_reason=None):
        verify.require(self.active is None, "no retry after an outstanding process")
        verify.require(time.monotonic_ns() < self.deadline_ns, "original qualification deadline")
        verify.require(tree_size(self.root) < MAX_OUTPUT, "original aggregate output gate")
        planned = len(value["windows"])
        if not reject:
            self.prepaid_success_calls += planned
            verify.require(self.prepaid_success_calls <= SUCCESS_READER_CALLS, "fixed successful roster")
        pin = write(self.inputs / (name + ".json"), value)
        begin = {"name": name, "input": pin, "expected_rejection": reject,
                 "stage_or_reader_upper_bound": planned,
                 "qualification_total_upper_if_this_is_first_failure": self.confirmed_calls + planned,
                 "actual_start_ns": time.monotonic_ns(),
                 "original_deadline_ns": self.deadline_ns, "attempt_number": 1}
        verify.require(begin["qualification_total_upper_if_this_is_first_failure"]
                       <= FIRST_FAILURE_TOTAL_READER_UPPER, "whole finite physical-call bound")
        write(self.root / (name + ".BEGIN.json"), begin)
        self.unverified = {"name": name, "reader_exact_count": None, "reader_upper_bound": planned}
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        env = dict(os.environ)
        env.update({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
                    "NUMEXPR_NUM_THREADS": "1", "PYTHONDONTWRITEBYTECODE": "1"})
        with (self.root / (name + ".stdout.log")).open("xb") as out, \
                (self.root / (name + ".stderr.log")).open("xb") as err:
            process = subprocess.Popen([self.args.binary, "--input", str(pin["path"]),
                                        "--input-sha256", pin["sha256"]],
                                       stdout=out, stderr=err, env=env, start_new_session=True)
            self.active = {"name": name, "pid": process.pid, "reader_upper": planned, "process": process}
            timed_out = False
            try:
                returncode = process.wait(timeout=max(0.001, (self.deadline_ns - time.monotonic_ns()) / 1e9))
            except subprocess.TimeoutExpired:
                timed_out = True
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=5)
                returncode = process.returncode
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
        terminal = {"name": name, "returncode": returncode, "timed_out": timed_out,
                    "actual_end_ns": time.monotonic_ns(),
                    "child_cpu_seconds": (after.ru_utime + after.ru_stime) - (before.ru_utime + before.ru_stime),
                    "children_peak_rss_kib_not_additive": after.ru_maxrss,
                    "reader_count_before_artifact_check": None, "attempt_number": 1}
        write(self.root / (name + ".PROCESS.json"), terminal)
        self.active = None
        verify.require(not timed_out, "original deadline caused one retained failure, not retry")
        output = pathlib.Path(value["output_directory"])
        if reject:
            facts = verify.rejected(output, returncode, verify.read(self.root / (name + ".stderr.log")).decode("utf-8", errors="replace"), rejection_reason)
        else:
            verify.require(returncode == 0, "actual A2 child returned failure")
            facts = verify.successful(output, value, expected_head, expected_score)
            self.confirmed_calls += facts["reader_calls"]
        row = {"begin": begin, "process": terminal, "actual_facts": facts}
        self.rows.append(row)
        self.unverified = None
        write(self.root / (name + ".CHECK.json"), row)
        verify.require(tree_size(self.root) < MAX_OUTPUT, "aggregate original output ceiling")
        verify.require(time.monotonic_ns() < self.deadline_ns,
                       "original deadline includes complete artifact verification and CHECK write")
        return output

    def positives(self):
        head = lambda name: {"kind": "file", "artifact": self.heads[name]}
        raw = lambda name: pathlib.Path(self.heads[name]["path"]).read_bytes()
        for name, bias in [("low", Q // 4), ("high", 3 * Q // 4)]:
            value = self.input("train_" + name, "train_batch", 16, head(name))
            self.invoke("train_" + name, value, bias, raw(name))
        value = self.input("owned_tie_64", "owned_chunk", 64, head("tie"))
        self.invoke("owned_tie_64", value, Q // 2, raw("tie"))
        outputs = {}
        for name, bias in [("low", Q // 4), ("high", 3 * Q // 4)]:
            value = self.input("owned_" + name, "owned_chunk", 1, head(name))
            outputs[name] = self.invoke("owned_" + name, value, bias, raw(name))
        selection = fixtures.pin(outputs["low"] / "OWNER_HEAD_SELECTION.json")
        original_payload = raw("low")
        owner = {"kind": "owner", "selection": selection}
        value = self.input("original_readback", "owner_head_readback", 0, owner, generation=2)
        self.invoke("original_readback", value, Q // 4, original_payload)
        value = self.input("next_scope_use", "owned_chunk", 1, owner, generation=2)
        self.invoke("next_scope_use", value, Q // 4, original_payload)
        for name, sign, score in [("boundary_low", -1, 4), ("boundary_high", 1, Q - 4)]:
            for mode, count, prefix in [("train_batch", 16, "train_"), ("owned_chunk", 1, "owned_")]:
                phase = prefix + name
                value = self.input(phase, mode, count, head(name))
                value["windows"] = fixtures.boundary_windows(count, phase, sign)
                self.invoke(phase, value, score, raw(name))
        verify.require(self.confirmed_calls == SUCCESS_READER_CALLS, "133 actual original Reader calls")
        return selection

    def negatives(self, selection):
        """Each invalid input is fixed here before any result can be observed."""
        cases = [
            ("unknown_label_field", "label"), ("sixty_five_windows", "count"),
            ("duplicate_window", "duplicate"), ("bad_numeric_pin", "numeric"),
            ("wrong_boot", "boot"), ("wrong_time_namespace", "namespace"),
            ("expired_original_deadline", "expired"), ("renewed_unit_budget", "budget"),
            ("wrong_full_head_pin", "head_pin"), ("wrong_head_cell", "head_cell"),
            ("wrong_global_normalizer", "normalizer"), ("out_of_domain_bias", "bias"),
            ("wrong_head_width", "width"), ("wrong_producer_pin", "producer"),
            ("old_owner_manifest_drift", "owner_manifest"),
            ("old_owner_head_floor_drift", "owner_floor"), ("owner_wrong_unit", "owner_unit"),
            ("input_above_original_bound", "input_high"), ("input_below_original_bound", "input_low"),
        ]
        reasons = {
            "label": "unknown field", "count": "planned block at most sixty-four",
            "duplicate": "duplicate window in invocation", "numeric": "actual input bytes",
            "boot": "original boot", "namespace": "original time namespace",
            "expired": "reversed original deadline", "budget": "shared active budget",
            "head_pin": "actual artifact content", "head_cell": "fixed head metadata",
            "normalizer": "globally shared six encodings", "bias": "scientific bias domain",
            "width": "InvalidHead", "producer": "actual artifact content",
            "owner_manifest": "full original manifest projection", "owner_floor": "signature",
            "owner_unit": "original same-unit shared-profile selection",
            "input_high": "scientific input bound", "input_low": "scientific input bound",
        }
        for name, kind in cases:
            value = self.input(name, "owned_chunk", 1,
                               {"kind": "file", "artifact": self.heads["low"]})
            if kind == "label":
                value["label"] = 1
            elif kind == "count":
                value["windows"] = fixtures.windows(65, name)
            elif kind == "duplicate":
                value["windows"] *= 2
            elif kind == "numeric":
                value["windows"][0]["numeric_le_sha256"] = "01" * 32
            elif kind in ["input_high", "input_low"]:
                value["windows"][0]["values_q24"][0] = 349526 if kind == "input_high" else -349526
                raw = struct.pack("<192q", *value["windows"][0]["values_q24"])
                value["windows"][0]["numeric_le_sha256"] = hashlib.sha256(raw).hexdigest()
                value["windows"][0]["source_sha256"] = hashlib.sha256(b"fixed invalid-domain fixture " + raw).hexdigest()
            elif kind == "boot":
                value["clock"]["boot_id"] = "wrong-boot"
            elif kind == "namespace":
                value["clock"]["time_namespace"] = "time:[0]"
            elif kind == "expired":
                value["clock"]["deadline_monotonic_ns"] = value["clock"]["caller_monotonic_ns"] - 1
            elif kind == "budget":
                value["clock"]["remaining_unit_active_ns"] = 1_200_000_000_001
            elif kind == "head_pin":
                value["head"] = copy.deepcopy(value["head"])
                value["head"]["artifact"]["sha256"] = "02" * 32
            elif kind in ["head_cell", "normalizer", "bias", "width"]:
                document = verify.load(self.heads["low"]["path"])
                if kind == "head_cell":
                    document["cell_id"] = "different.cell"
                elif kind == "normalizer":
                    document["normalizer_digest"] = "03" * 32
                elif kind == "bias":
                    document["bias_q24"] = Q // 4 - 1
                else:
                    document["value_q24"].pop()
                value["head"] = {"kind": "file", "artifact": write(self.inputs / (name + ".head"), document)}
            elif kind == "producer":
                profile = verify.load(self.profile["path"])
                profile["parameter_producer_source"]["sha256"] = "04" * 32
                value["profile"] = write(self.inputs / (name + ".profile"), profile)
            else:
                original = verify.load(selection["path"])
                if kind == "owner_manifest":
                    original["manifests"][2]["training_code_digest"] = "05" * 32
                elif kind == "owner_floor":
                    original["current"]["head_digest"] = "06" * 32
                else:
                    original["unit_id"] = "different.unit"
                value["head"] = {"kind": "owner", "selection": write(self.inputs / (name + ".selection"), original)}
            self.invoke(name, value, reject=True, rejection_reason=reasons[kind])

    def summary(self, success, failure=None):
        source_after = guard_sources(self.args.source_root, self.args.source_manifest,
                                     self.args.source_manifest_sha256)
        output_bytes = tree_size(self.root)
        ended_ns = time.monotonic_ns()
        if success:
            verify.require(ended_ns < self.deadline_ns,
                           "original deadline includes terminal source and output checks")
        return {"schema": "hepta.research.har.a2-qualification.v1",
                "status": "PASS" if success else "FAIL", "failure": failure,
                "source_before": self.initial["source"], "source_after": source_after,
                "actual_environment": self.initial["environment"],
                "actual_binary": self.initial["binary"], "build_receipt": self.initial["build_receipt"],
                "fixed_expected_reader_calls_on_full_success": SUCCESS_READER_CALLS,
                "confirmed_reader_calls_from_original_checked_artifacts": self.confirmed_calls,
                "whole_first_failure_reader_upper_bound": FIRST_FAILURE_TOTAL_READER_UPPER,
                "phase_checks_completed": len(self.rows), "rows": self.rows,
                "original_started_ns": self.started_ns, "original_deadline_ns": self.deadline_ns,
                "actual_end_ns": ended_ns, "raw_output_bytes": output_bytes,
                "native_calls": 0, "dataset_rows": 0, "training_updates": 0,
                "new_attempts_after_failure": 0, "unverified_phase": self.unverified,
                "active_or_unknown_process": (
                    {k: v for k, v in self.active.items() if k != "process"} if self.active else None),
                "scientific_scope": "artificial interface/owner qualification, not HAR benefit or production authority"}


def main():
    verify.require(sys.flags.optimize == 0, "qualification rejects Python -O")
    parser = argparse.ArgumentParser()
    for name in ["binary", "binary-sha256", "source-root", "source-manifest",
                 "source-manifest-sha256", "build-receipt", "build-receipt-sha256",
                 "output", "transport-root"]:
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    root = pathlib.Path(args.output)
    root.mkdir(mode=0o700)
    initial = {"source": guard_sources(args.source_root, args.source_manifest, args.source_manifest_sha256),
               "environment": cgroup_contract(), "binary": fixtures.pin(args.binary),
               "build_receipt": fixtures.pin(args.build_receipt)}
    verify.require(initial["binary"]["sha256"] == args.binary_sha256
                   and initial["build_receipt"]["sha256"] == args.build_receipt_sha256,
                   "actual independently pinned binary and build receipt")
    build = verify.load(args.build_receipt)
    verify.require(build["status"] == "SUCCEEDED"
                   and build["source_manifest_sha256"] == args.source_manifest_sha256
                   and build["binary"]["sha256"] == args.binary_sha256
                   and build["product_head"] == initial["source"]["product_head"],
                   "one exact source-to-binary build receipt")
    write(root / "ADMISSION.json", initial)
    run = Run(args, root, initial)
    try:
        selection = run.positives()
        run.negatives(selection)
        verify.require(len(run.rows) == 30, "eleven positive invocations and nineteen rejections")
        summary = run.summary(True)
    except BaseException:
        failure = traceback.format_exc()
        try:
            summary = run.summary(False, failure)
        except BaseException:
            summary = {"status": "FAIL", "original_failure": failure,
                       "summary_failure": traceback.format_exc(),
                       "confirmed_reader_calls": run.confirmed_calls,
                       "partial_rows": run.rows, "no_retry": True}
        write(root / "RESULT.json", summary)
        raise
    write(root / "RESULT.json", summary)
    # The final RESULT write is included before this terminal success decision.
    # The outer wrapper separately gates its complete read-only verification
    # against this same original deadline; neither phase renews the budget.
    terminal_ns = time.monotonic_ns()
    on_time = terminal_ns < run.deadline_ns
    write(root / "TERMINAL_DEADLINE_GATE.json", {
        "status": "PASS" if on_time else "FAIL",
        "original_started_ns": run.started_ns, "original_deadline_ns": run.deadline_ns,
        "after_result_write_ns": terminal_ns, "original_result_status": summary["status"],
        "reader_reexecutions": 0,
    })
    verify.require(on_time, "original deadline includes final RESULT write")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        # Outer launch logs remain the final fallback if even the output root
        # cannot be created. Never overwrite an original science RESULT.
        try:
            index = sys.argv.index("--output")
            root = pathlib.Path(sys.argv[index + 1])
            if root.is_dir() and not (root / "RESULT.json").exists():
                write(root / "ENTRY_FAILURE.json", {
                    "status": "FAIL", "failure": traceback.format_exc(),
                    "reader_count": None, "native_calls": 0, "new_attempts": 0,
                    "scope": "entry/setup failed; inspect original BEGIN and process logs",
                })
        except BaseException:
            pass
        raise
