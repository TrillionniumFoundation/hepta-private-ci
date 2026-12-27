"""One create-only bounded execution; no network, subprocess, or model acquisition."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time

INPUT_CAP = 4 << 20
JOURNAL_CAP = 4 << 20
STATE_CAP = 3 << 20
SUMMARY_CAP = 256 << 10
LOGICAL_CAP = 8 << 20
TOTAL_LOGICAL_CAP = 16 << 20
READ_CAP = 32 << 20
WRITE_CAP = (7 << 20) + SUMMARY_CAP


def need(test, rule):
    if not test:
        raise ValueError(rule)


def raw_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def metadata(v):
    return [str(v.st_dev), str(v.st_ino), str(v.st_mode), str(v.st_size),
            str(v.st_mtime_ns), str(v.st_ctime_ns)]


class IO:
    def __init__(self, start):
        self.start = start
        self.final = False
        self.work = {"read_calls": 0, "read_bytes": 0,
                     "write_calls": 0, "written_bytes": 0, "fsync_calls": 0}

    def tick(self):
        need(time.monotonic() - self.start <= (580 if self.final else 500),
             "shared_work_or_finalize_deadline")

    def bump(self, key, amount, cap):
        need(type(amount) is int and amount >= 0
             and self.work[key] + amount <= cap, "io_cap:" + key)
        self.work[key] += amount

    def read(self, path, cap):
        self.tick()
        path = Path(path)
        need(path.is_absolute() and path.resolve(strict=True) == path,
             "canonical_read_path")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            before = os.fstat(fd)
            need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap,
                 "bounded_regular_file")
            chunks, size = [], 0
            while True:
                self.tick()
                self.bump("read_calls", 1, 8192)
                piece = os.read(fd, min(65536, cap - size + 1))
                self.bump("read_bytes", len(piece), READ_CAP)
                size += len(piece)
                need(size <= cap, "read_overflow")
                if not piece:
                    break
                chunks.append(piece)
            after = os.fstat(fd)
            named = os.stat(path, follow_symlinks=False)
            need(metadata(before) == metadata(after) == metadata(named)
                 and size == before.st_size, "stable_complete_named_file")
            return b"".join(chunks), metadata(after)
        finally:
            os.close(fd)

    def write(self, fd, raw):
        position = 0
        while position < len(raw):
            self.tick()
            self.bump("write_calls", 1, 8192)
            count = os.write(fd, raw[position:position + 65536])
            need(0 < count <= min(65536, len(raw) - position), "positive_write")
            self.bump("written_bytes", count, WRITE_CAP)
            position += count

    def sync(self, fd):
        self.bump("fsync_calls", 1, 128)
        os.fsync(fd)

    def fresh_file(self, path, raw, cap):
        need(0 < len(raw) <= cap, "physical_output_cap")
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            self.write(fd, raw)
            self.sync(fd)
        finally:
            os.close(fd)
        returned, _ = self.read(path, cap)
        need(returned == raw, "full_output_readback")
        return pin(raw)


class Journal:
    def __init__(self, output, io, frames):
        self.output, self.io, self.frames = output, io, frames
        self.path = output / "result.frames"
        self.fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        self.work, self.members = {}, {}
        self.size, self.logical_bytes, self.poisoned = len(frames.MAGIC), 0, False
        self.pending = None
        try:
            self.io.write(self.fd, frames.MAGIC)
            self.io.sync(self.fd)
        except BaseException:
            os.close(self.fd)
            self.fd = None
            raise

    def save(self, name, value):
        self.io.tick()
        need(not self.poisoned and name not in self.members and len(self.members) < 64,
             "fresh_bounded_unpoisoned_logical_output")
        raw = value if type(value) is bytes else raw_json(value)
        self.pending = {"name": name, "pin": pin(raw), "returned_to_save": True,
                        "persisted": False}
        try:
            need(0 < len(raw) <= LOGICAL_CAP
                 and self.logical_bytes + len(raw) <= TOTAL_LOGICAL_CAP,
                 "logical_output_caps")
            frame, header = self.frames.encode_frame(
                name, raw, LOGICAL_CAP + 1, self.work)
            self.pending["compressed_frame_bytes"] = len(frame)
            need(self.size + len(frame) <= JOURNAL_CAP, "journal_physical_cap")
            self.io.write(self.fd, frame)
            self.io.sync(self.fd)
            self.size += len(frame)
            self.logical_bytes += len(raw)
            self.members[name] = pin(raw)
            self.pending.update(persisted=True, header=header)
            return pin(raw)
        except BaseException:
            self.poisoned = True
            raise

    def close_and_verify(self):
        if self.fd is not None:
            fd, self.fd = self.fd, None
            try:
                self.io.sync(fd)
            finally:
                os.close(fd)
        raw, _ = self.io.read(self.path, JOURNAL_CAP)
        if self.poisoned:
            return {"complete": False, "physical": pin(raw),
                    "complete_members": self.members,
                    "pending": self.pending, "partial_frame_may_remain": True}
        if not self.members:
            need(raw == self.frames.MAGIC, "empty_journal_exact_magic")
            return {"complete": True, "physical": pin(raw), "members": {}}
        decoded = self.frames.decode_archive(
            raw, self.members, LOGICAL_CAP + 1, TOTAL_LOGICAL_CAP + 1,
            self.io.tick, self.work)
        need(set(decoded) == set(self.members), "full_journal_decoded_inventory")
        return {"complete": True, "physical": pin(raw), "members": self.members,
                "logical_bytes": self.logical_bytes}

def narrow_limits():
    targets = ((resource.RLIMIT_CPU, 550, 560),
               (resource.RLIMIT_AS, 16 << 30, 16 << 30),
               (resource.RLIMIT_FSIZE, 4 << 20, 4 << 20),
               (resource.RLIMIT_NOFILE, 64, 64))
    rows = []
    for kind, soft_target, hard_target in targets:
        old_soft, old_hard = resource.getrlimit(kind)
        hard = hard_target if old_hard == resource.RLIM_INFINITY else min(old_hard, hard_target)
        soft = soft_target if old_soft == resource.RLIM_INFINITY else min(old_soft, soft_target)
        soft = min(soft, hard)
        resource.setrlimit(kind, (soft, hard))
        actual = resource.getrlimit(kind)
        need(actual == (soft, hard), "actual_narrowed_rlimit")
        rows.append({"resource": kind, "before": [old_soft, old_hard],
                     "actual": list(actual)})
    current_nice = os.getpriority(os.PRIO_PROCESS, 0)
    if current_nice < 15:
        os.nice(15 - current_nice)
    available = os.sched_getaffinity(0)
    need(bool(available), "nonempty_existing_cpuset")
    os.sched_setaffinity(0, {min(available)})
    need(len(os.sched_getaffinity(0)) == 1
         and os.getpriority(os.PRIO_PROCESS, 0) >= 15, "single_low_priority_cpu")
    return {"rlimits": rows, "nice": os.getpriority(os.PRIO_PROCESS, 0),
            "affinity": sorted(os.sched_getaffinity(0)),
            "python": sys.version, "executable": sys.executable}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-root", required=True)
    parser.add_argument("--output-root", required=True)
    parser.add_argument("--source-freeze-sha256", required=True)
    args = parser.parse_args()
    start, io = time.monotonic(), None
    state, summary, errors = {}, {"schema": "hepta.FIT240.grid-run-summary.v1"}, []
    journal = None
    output = Path(args.output_root)
    io = IO(start)
    def record_error(exc, stage):
        errors.append({"stage": stage, "class": type(exc).__name__,
                       "message": str(exc)[:512]})
        state["complete"] = False
        state["status"] = "incomplete"
        if state.get("first_error") is None:
            state["first_error"] = errors[-1]
    def alarm_handler(_number, _frame):
        raise TimeoutError("fixed_590_second_alarm")
    signal.signal(signal.SIGALRM, alarm_handler)
    signal.alarm(590)
    success, owned_output = False, False
    try:
        need(output.is_absolute() and output.parent.resolve(strict=True) == output.parent
             and not output.exists() and not output.is_symlink(), "fresh_output_namespace")
        output.mkdir(mode=0o700)
        owned_output = True
        limits = narrow_limits()
        summary["actual_process_limits"] = limits
        root = Path(args.input_root)
        need(root.is_absolute() and root.resolve(strict=True) == root, "canonical_input_root")
        freeze_raw, freeze_meta = io.read(root / "SOURCE_FREEZE.json", 1 << 20)
        need(hashlib.sha256(freeze_raw).hexdigest() == args.source_freeze_sha256,
             "fixed_external_source_freeze")
        freeze = json.loads(freeze_raw)
        need(freeze["schema"] == "hepta.FIT240.grid-safe-source-freeze.v1"
             and type(freeze["files"]) is dict and len(freeze["files"]) == 13,
             "fixed_13_python_sources")
        need(set(p.name for p in root.iterdir()) ==
             set(freeze["files"]) | {"SOURCE_FREEZE.json", "CAPTURE.json", "WEIGHTS.json"},
             "complete_16_member_input_namespace")
        before = {"SOURCE_FREEZE.json": {"pin": pin(freeze_raw), "metadata": freeze_meta}}
        for name, expected in sorted(freeze["files"].items()):
            need(Path(name).name == name and name.endswith(".py"), "flat_python_name")
            raw, observed = io.read(root / name, 1 << 20)
            need(pin(raw) == expected, "complete_source_pin:" + name)
            before[name] = {"pin": pin(raw), "metadata": observed}
        executing, _ = io.read(Path(__file__).resolve(strict=True), 1 << 20)
        need(pin(executing) == freeze["files"]["run_fit240_grid.py"],
             "executed_driver_equals_frozen_source")
        capture_raw, cm = io.read(root / "CAPTURE.json", INPUT_CAP)
        weights_raw, wm = io.read(root / "WEIGHTS.json", INPUT_CAP)
        before["CAPTURE.json"] = {"pin": pin(capture_raw), "metadata": cm}
        before["WEIGHTS.json"] = {"pin": pin(weights_raw), "metadata": wm}
        sys.path.insert(0, str(root))
        import task_cpu600_frames as frames
        from fit240_run import run_update
        journal = Journal(output, io, frames)
        journal.save("SOURCE_AND_INPUTS_BEFORE.json", before)
        journal.save("PROCESS_LIMITS.json", limits)
        run_update(capture_raw, weights_raw, pin(freeze_raw), journal.save,
                   start + 500, state)
        success = state.get("complete") is True
    except BaseException as exc:
        record_error(exc, state.get("current_phase", "startup"))
    finally:
        io.final = True
        if "before" in locals():
            after = {}
            try:
                for name, old in sorted(before.items()):
                    raw, observed = io.read(root / name, INPUT_CAP)
                    need(pin(raw) == old["pin"] and observed == old["metadata"],
                         "source_and_input_unchanged:" + name)
                    after[name] = {"pin": pin(raw), "metadata": observed}
                need(set(p.name for p in root.iterdir()) ==
                     set(before), "unchanged_final_input_namespace")
                summary["source_and_inputs_unchanged"] = True
                if journal is not None and not journal.poisoned:
                    journal.save("SOURCE_AND_INPUTS_AFTER.json", after)
            except BaseException as exc:
                success = False
                record_error(exc, "final_source_and_input_readback")
        if journal is not None:
            try:
                summary["journal"] = journal.close_and_verify()
                summary["journal_codec_work"] = journal.work
                if not summary["journal"]["complete"]:
                    success = False
            except BaseException as exc:
                success = False
                record_error(exc, "final_journal_readback")
        state["errors"] = errors
        state["all_failures_before_summary_retained"] = True
        state["complete"] = bool(success and state.get("complete"))
        summary["science_status"] = state.get("status", "startup_failed")
        summary["science_complete"] = state["complete"]
        summary["errors"] = errors
        summary["actual_release_or_production_adoption"] = False
        if owned_output and output.is_dir() and "frames" in locals():
            try:
                state_raw = raw_json(state)
                need(len(state_raw) <= LOGICAL_CAP
                     and len(state_raw) + (journal.logical_bytes if journal else 0)
                     <= TOTAL_LOGICAL_CAP, "state_and_aggregate_logical_cap")
                codec_work = {}
                frame, _ = frames.encode_frame(
                    "SCIENCE_STATE.json", state_raw, LOGICAL_CAP + 1, codec_work)
                physical = frames.MAGIC + frame
                state_pin = io.fresh_file(output / "state.frames", physical, STATE_CAP)
                checked = frames.decode_archive(
                    physical, {"SCIENCE_STATE.json": pin(state_raw)},
                    LOGICAL_CAP + 1, TOTAL_LOGICAL_CAP + 1, io.tick, codec_work)
                need(checked["SCIENCE_STATE.json"] == state_raw, "full_state_decode")
                summary["state"] = {"physical": state_pin, "logical": pin(state_raw),
                                    "codec_work": codec_work}
            except BaseException as exc:
                success = False
                summary["state_not_fully_persisted"] = True
                record_error(exc, "state_persistence")
        usage = resource.getrusage(resource.RUSAGE_SELF)
        summary["observed_child_cpu_seconds_before_summary"] = usage.ru_utime + usage.ru_stime
        summary["prefrozen_whole_child_CPU_cost_upper_seconds"] = 600
        summary["external_control_plane_cost_included"] = False
        summary["final_H_terminal_CPU_and_exit_acceptance_still_required"] = True
        summary["io_work_before_summary_write"] = dict(io.work)
        summary["elapsed_seconds_before_summary"] = time.monotonic() - start
        summary["complete_before_final_summary_write"] = bool(
            success and state.get("complete") and not errors
            and 0 < usage.ru_utime + usage.ru_stime <= 600)
        summary["unpersisted_tail_possible_on_external_kill"] = True
        try:
            need(owned_output and output.is_dir(), "owned_output_directory_exists")
            summary_raw = raw_json(summary)
            result_pin = io.fresh_file(output / "RUN_SUMMARY.json", summary_raw, SUMMARY_CAP)
            status = {"complete_before_stdout": summary["complete_before_final_summary_write"],
                      "summary": result_pin, "science_status": summary["science_status"],
                      "actual_new_update_count": state.get("updates_completed", 0),
                      "io_work_after_summary_readback": dict(io.work)}
            print(raw_json(status).decode("ascii"), flush=True)
        except BaseException:
            success = False
        signal.alarm(0)
    return 0 if success and not errors and summary.get(
        "complete_before_final_summary_write") else 2


if __name__ == "__main__":
    raise SystemExit(main())
