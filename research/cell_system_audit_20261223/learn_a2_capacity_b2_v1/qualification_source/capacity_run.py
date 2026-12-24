"""Exactly six A2 CLI calls against independent, create-only size fixtures."""
import os
import pathlib
import resource
import signal
import subprocess
import time
import capacity_common as c
import fixtures
import verify

Q = 1 << 24


class CapacityRun:
    def __init__(self, root, binary, source_lineage, started_ns, deadline_ns, expiry_ms, transport):
        self.root, self.binary, self.lineage = root, binary, source_lineage
        self.started_ns, self.deadline_ns, self.expiry_ms = started_ns, deadline_ns, expiry_ms
        self.transport = c.checked_path(transport)
        self.rows, self.paddings = [], []
        self.confirmed, self.active, self.unverified = 0, None, None
        self.process_starts = 0
        self.inputs, self.units = root / "inputs", root / "units"
        for path in (self.inputs, self.units, self.transport):
            c.mkdir(path)
        c.require(len(str(self.transport)) <= 36, "short fixed private socket root")
        self.profile, self.heads = fixtures.shared(
            self.inputs, c.HERE / "PROTOCOL.json", c.HERE / "fixtures.py", time.time_ns() // 1_000_000)
        invalid = c.load(self.profile["path"])
        invalid["schema"] = "explicit.invalid.capacity.probe"
        self.invalid_profile = c.write(self.inputs / "INVALID_PROFILE.json", invalid)
        self.expected_head = c.read(self.heads["tie"]["path"], 65536)

    def checkpoint(self):
        c.require(time.monotonic_ns() < self.deadline_ns,
                  "one original180s includes all source verification and evidence")
        c.require(c.tree_size(self.root) < c.QUAL_CAP, "4GiB aggregate qualification logical output")

    def unit(self, name, size):
        original = c.sparse(self.units, name, size)
        self.paddings.append(original)
        c.write(self.root / (name + ".SPARSE.json"), original)
        return pathlib.Path(original["unit_root"])

    def input(self, name, mode, count, unit, binary, manifest_sha, profile):
        return fixtures.invocation(
            name, mode, count, {"kind": "file", "artifact": self.heads["tie"]},
            profile, binary_sha=binary["sha256"], manifest_sha=manifest_sha,
            unit=unit, transport=self.transport, deadline_ns=self.deadline_ns, expiry_ms=self.expiry_ms)

    def invoke(self, name, value, binary, kind):
        c.require(self.active is None and self.unverified is None and len(self.rows) < 6,
                  "single original child and no retry after unresolved evidence")
        self.checkpoint()
        planned = len(value["windows"])
        c.require(self.confirmed + planned <= 17, "fixed first-failure Reader upper bound")
        input_pin = c.write(self.inputs / (name + ".json"), value)
        before_bytes = c.tree_size(pathlib.Path(value["unit_output_directory"]))
        begin = {
            "name": name, "kind": kind, "input": input_pin, "binary": binary,
            "maximum_reader_attempts_before_actual_guard_check": planned,
            "reader_upper_if_first_failure": self.confirmed + planned,
            "pre_unit_logical_bytes": before_bytes, "attempt": 1,
            "started_ns": time.monotonic_ns(), "original_deadline_ns": self.deadline_ns,
        }
        c.write(self.root / (name + ".BEGIN.json"), begin)
        self.unverified = {"name": name, "reader_exact_count": None, "reader_upper_bound": planned}
        command = [binary["path"], "--input", input_pin["path"], "--input-sha256", input_pin["sha256"]]
        env = dict(os.environ)
        env.update({key: "1" for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS",
                                         "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")})
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        before_cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
        with (self.root / (name + ".stdout.log")).open("xb") as out, \
                (self.root / (name + ".stderr.log")).open("xb") as err:
            process = subprocess.Popen(command, stdout=out, stderr=err,
                                       env=env, start_new_session=True)
            self.process_starts += 1
            self.active = {"name": name, "pid": process.pid, "reader_upper_bound": planned}
            timed_out = False
            try:
                code = process.wait(timeout=max(0.001,
                    (self.deadline_ns - time.monotonic_ns()) / 1e9))
            except subprocess.TimeoutExpired:
                timed_out = True
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=5)
                code = process.returncode
            out.flush()
            err.flush()
            os.fsync(out.fileno())
            os.fsync(err.fileno())
        after_cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
        terminal = {
            "returncode": code, "timed_out": timed_out, "command": command, "attempt": 1,
            "ended_ns": time.monotonic_ns(),
            "child_cpu_seconds": after_cpu.ru_utime + after_cpu.ru_stime
                                 - before_cpu.ru_utime - before_cpu.ru_stime,
            "children_peak_rss_kib_not_additive": after_cpu.ru_maxrss,
            "reader_count_before_original_check": None,
        }
        c.write(self.root / (name + ".PROCESS.json"), terminal)
        self.active = None
        c.require(not timed_out, "original child timed out; partial retained, no retry")
        output = pathlib.Path(value["output_directory"])
        diagnostics = c.read(self.root / (name + ".stderr.log")).decode("utf-8", errors="replace")
        if kind == "reject_before_ledger":
            facts = verify.rejected(output, code, diagnostics, "unit output ceiling exceeded")
            c.require(not output.exists(), "aggregate cap rejected before creating invocation/BEGIN")
        elif kind == "accept_create_then_profile_reject":
            facts = verify.rejected(output, code, diagnostics, "profile schema")
            c.require(c.load(output / "INVOCATION.json") == value,
                      "actual original ledger admitted complete invocation")
            original_begin, result = c.load(output / "BEGIN.json"), c.load(output / "RESULT.json")
            c.require(original_begin["original_clock_contract"] == value["clock"]
                      and original_begin["maximum_reader_attempts"] == 1
                      and result["durable_stage_or_reader_begins"] == 0
                      and result["reader_confirmed_from_complete_receipts"] == 0
                      and result["reader_unknown_upper_bound"] == 0
                      and result["original_head_load_or_bind_attempts"] == 0
                      and "unit output ceiling exceeded" in result["output_accounting_error"],
                      "initial cap gate accepted; added ledger bytes fail terminal cap, no head/Reader")
            facts["initial_ledger_gate_accepted"] = True
            facts["terminal_cap_refusal_expected"] = True
        else:
            c.require(kind == "success" and code == 0, "actual new A2 successful child")
            facts = verify.successful(output, value, self.expected_head, Q // 2)
            self.confirmed += facts["reader_calls"]
            c.require(c.tree_size(pathlib.Path(value["unit_output_directory"])) <= c.CAP,
                      "successful actual entire unit remains inside new capacity")
        row = {"begin": begin, "process": terminal, "actual_facts": facts}
        self.rows.append(row)
        self.unverified = None
        c.write(self.root / (name + ".CHECK.json"), row)
        self.checkpoint()

    def run(self):
        old = self.lineage["old_binary"]
        new = self.lineage["new_binary"]
        roster = (
            ("old_reject", c.OLD_CAP + 1, old, c.OLD_SOURCE, "reject_before_ledger"),
            ("cap_minus", c.CAP - 1, new, c.NEW_SOURCE, "accept_create_then_profile_reject"),
            ("cap_exact", c.CAP, new, c.NEW_SOURCE, "accept_create_then_profile_reject"),
            ("cap_plus", c.CAP + 1, new, c.NEW_SOURCE, "reject_before_ledger"),
        )
        for name, length, binary, manifest, kind in roster:
            unit = self.unit(name, length)
            value = self.input(name, "owned_chunk", 1, unit, binary, manifest, self.invalid_profile)
            self.invoke(name, value, binary, kind)
        unit = self.unit("actual_chain", c.OLD_CAP + 1)
        for name, mode, count in (("actual_train", "train_batch", 16), ("actual_owned", "owned_chunk", 1)):
            value = self.input(name, mode, count, unit, new, c.NEW_SOURCE, self.profile)
            self.invoke(name, value, new, "success")
        c.require(len(self.rows) == self.process_starts == 6 and self.confirmed == 17
                  and self.active is None and self.unverified is None, "complete fixed six-child roster")
        for original in self.paddings:
            c.unchanged_sparse(original)
        c.require(sum(x["logical_bytes"] for x in self.paddings) == 1879048194,
                  "five independent original padding files, never truncated or deleted")
        return {"actual_a2_child_attempts": 6, "actual_successful_invocations": 2,
                "actual_expected_refusals": 4, "actual_reader_calls": self.confirmed,
                "actual_native_calls": 0, "unknown_reader_upper": 0,
                "original_v9_qualification_reexecuted": False, "official_data_rows": 0,
                "calls": self.rows, "original_sparse_files": self.paddings,
                "padding_logical_bytes": 1879048194,
                "padding_allocated_bytes": sum(x["allocated_blocks_512"] * 512 for x in self.paddings),
                "no_raw_padding_content_read_or_hash": True}
