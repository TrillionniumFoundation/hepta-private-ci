"""Create-only stage originals, post-event receipts, and cumulative cost chain."""
import hashlib
import time
import traceback


JOURNAL_COUNTERS = ("journal_bytes_written", "journal_files_written", "journal_write_seconds",
    "journal_encode_seconds", "journal_raw_array_bytes", "journal_readback_bytes", "journal_readback_files",
    "journal_readback_seconds", "journal_completed_checkpoints")


class Evidence:
    def __init__(self, output, cost, journal, operations, limits, source_commit, source_sha):
        self.output, self.cost, self.journal = output, cost, journal
        self.operations, self.limits = operations, limits
        self.source_commit, self.source_sha = source_commit, source_sha
        self.previous, self.active, self.arrays = None, {}, {}
        self.point_raw_bytes = 0
        self.completed = []

    def write(self, path, value):
        began, cpu = time.perf_counter(), time.process_time()
        event = {"path": str(path), "status": "WRITE_ATTEMPTED"}
        try:
            raw = self.journal.encode(value)
            self.journal.write_new(path, raw, self.cost)
            self.journal.sync_directory(path.parent)
            observed = path.read_bytes()
            self.cost["journal_readback_bytes"] += len(observed)
            self.cost["journal_readback_files"] += 1
            if observed != raw:
                raise IOError("complete post-event bytes differ")
            event.update({"status": "DURABLE_READBACK", "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
            return event
        except BaseException as error:
            event.update({"status": "WRITE_FAILED_OR_PARTIAL", "error_type": type(error).__name__, "error": str(error)})
            self.active["post_write_failure"] = event
            raise
        finally:
            event["wall_seconds"] = time.perf_counter() - began
            event["CPU_seconds"] = time.process_time() - cpu
            for k in ("wall_seconds", "CPU_seconds"):
                name = "post_event_" + k
                self.cost[name] = self.cost.get(name, 0.0) + event[k]

    def begin_point(self, point):
        self.point_raw_bytes = 0
        directory = self.output / point
        directory.mkdir()
        self.journal.sync_directory(self.output)
        return directory

    def stage(self, directory, label, point, function, arrays=None):
        before = dict(self.cost)
        began, cpu = time.perf_counter(), time.process_time()
        self.arrays = {} if arrays is None else arrays
        self.active = {"point": point, "stage": label, "status": "INTENT_ATTEMPTED",
            "cost_before_stage": before, "original_previous": self.previous,
            "predictive_fits": 0, "finite_trials": 0, "future_queries": 0}
        intent = {"schema": "hepta.common-protection-stage-intent.v1", "point": point,
            "stage": label, "source_commit": self.source_commit, "source_manifest_sha256": self.source_sha,
            "previous": self.previous, "new_model_fit_or_finite_trial_authorized": False}
        # A failed INTENT constructor leaves active state here for the outer
        # failure handler. It must never overwrite that partial original path.
        step = self.journal.StepJournal(directory / label, intent, self.cost)
        op = self.operations(self.cost, self.arrays, self.active, self.limits.CAPS)
        value, failed = None, False
        try:
            value = function(op)
        except Exception as error:
            failed = True
            self.active.update({"status": "FAILED_STAGE_HOLD_POINT", "error_type": type(error).__name__,
                "error": str(error), "traceback": traceback.format_exc(), "retry_authorized": False})
        size = sum(a.nbytes for a in self.arrays.values())
        self.point_raw_bytes += size
        cap_error = size > self.limits.PER_CHECKPOINT_RAW_BYTES or self.point_raw_bytes > self.limits.PER_POINT_RAW_BYTES
        if cap_error:
            failed = True
            self.active.update({"status": "RAW_ARRAY_CAP_EXCEEDED", "checkpoint_raw_bytes": size,
                "point_raw_bytes": self.point_raw_bytes})
        self.active.update({"cumulative_cost_before_checkpoint": dict(self.cost),
            "stage_cost_before_checkpoint": {k: v - before.get(k, 0) for k, v in self.cost.items()},
            "wall_seconds_before_checkpoint": time.perf_counter() - began,
            "CPU_seconds_before_checkpoint": time.process_time() - cpu})
        saving, saving_cpu = time.perf_counter(), time.process_time()
        try:
            checkpoint = step.seal(self.active, self.arrays)
        except BaseException as error:
            self.active["checkpoint_failure"] = {"type": type(error).__name__, "error": str(error)}
            raise
        finally:
            self.cost["checkpoint_attempt_wall_seconds"] = self.cost.get("checkpoint_attempt_wall_seconds", 0.0) + time.perf_counter() - saving
            self.cost["checkpoint_attempt_CPU_seconds"] = self.cost.get("checkpoint_attempt_CPU_seconds", 0.0) + time.process_time() - saving_cpu
        post = {"schema": "hepta.common-protection-stage-post.v1", "point": point, "stage": label,
            "status": self.active["status"], "checkpoint": checkpoint, "previous": self.previous,
            "cumulative_cost_including_checkpoint_before_POST": dict(self.cost),
            "stage_cost_including_checkpoint_before_POST": {k: v - before.get(k, 0) for k, v in self.cost.items()},
            "wall_seconds_including_checkpoint_before_POST": time.perf_counter() - began,
            "CPU_seconds_including_checkpoint_before_POST": time.process_time() - cpu,
            "point_raw_bytes": self.point_raw_bytes, "automatic_retry": False}
        post_receipt = self.write(step.path / "POST.json", post)
        self.previous = {"manifest_sha256": checkpoint["manifest_sha256"], "post_sha256": post_receipt["sha256"]}
        entry = {"point": point, "stage": label, "status": self.active["status"],
            "checkpoint": checkpoint, "post_receipt": post_receipt}
        self.completed.append(entry)
        for array in self.arrays.values():
            array.flags.writeable = False
        self.arrays, self.active = {}, {}
        if cap_error:
            raise RuntimeError("frozen evidence raw-array cap exceeded; original return preserved")
        return value, failed, entry
