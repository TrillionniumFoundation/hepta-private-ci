"""Original Work objects, explicitly guarded at their retained hit entry."""
import time
from enclosure.arithmetic import Work, MAX_OPERATIONS, MAX_INTEGER_BITS
from protocol import SEEDS, BLOCK_WORK_CAP, TOTAL_WORK_CAP


class WorkBlocks:
    def __init__(self, absolute_deadline):
        if MAX_OPERATIONS != BLOCK_WORK_CAP or MAX_INTEGER_BITS != 4096:
            raise ValueError("original Work constants changed")
        self.deadline = absolute_deadline
        self.total = 0
        self.rows = []
        self.instances = []
        self.original_hits = []
        self.primary = None
        self.first_error = None
        self.rejected_before_parent = []

    def _record(self, error, stage):
        if self.primary is None:
            self.primary = error
            self.first_error = {"stage": stage, "type": type(error).__name__,
                                "message": None}
            try:
                self.first_error["message"] = str(error)
            except BaseException:
                self.first_error["message"] = "exception rendering failed"

    def open(self, seed):
        try:
            if self.primary is not None:
                raise RuntimeError("failed global work owner")
            position = len(self.rows)
            if position >= 2 or seed != SEEDS[position]:
                raise ValueError("fixed seed block order")
            if position and self.rows[-1]["complete"] is not True:
                raise RuntimeError("previous seed must complete before the next")
            remaining = self.deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("common science deadline before seed")
            work = Work(seconds=remaining)
            work.deadline = self.deadline
            original_hit = work.hit
            row = {"seed": seed, "complete": False, "calls": 0}
            self.rows.append(row)
            self.instances.append(work)
            self.original_hits.append(original_hit)

            def guarded_hit(kind, *integers):
                try:
                    if self.primary is not None:
                        raise RuntimeError("global work owner already failed")
                    reason = None
                    if time.monotonic() > self.deadline:
                        reason = "common science deadline"
                    elif work.total >= BLOCK_WORK_CAP:
                        reason = "predeclared seed work cap"
                    elif self.total >= TOTAL_WORK_CAP:
                        reason = "predeclared total work cap"
                    if reason is not None:
                        self.rejected_before_parent.append(
                            {"seed": seed, "kind": kind, "reason": reason,
                             "block_calls": work.total, "total_calls": self.total})
                        raise RuntimeError(reason)
                    self.total += 1
                    original_hit(kind, *integers)
                    row["calls"] = work.total
                except BaseException as error:
                    row["calls"] = work.total
                    self._record(error, "work_hit:" + str(seed))
                    raise

            work.hit = guarded_hit
            if type(work) is not Work:
                raise AssertionError("original Work class required")
            return work
        except BaseException as error:
            self._record(error, "open_seed")
            raise

    def finish(self, seed):
        try:
            if self.primary is not None or not self.rows or self.rows[-1]["seed"] != seed:
                raise RuntimeError("cannot complete failed or mismatched seed")
            if time.monotonic() > self.deadline:
                raise TimeoutError("common deadline before seed completion")
            self.rows[-1]["calls"] = self.instances[-1].total
            self.rows[-1]["complete"] = True
        except BaseException as error:
            self._record(error, "finish_seed")
            raise

    def fail(self, error, stage):
        self._record(error, stage)

    def report(self):
        return {"total_parent_hit_calls": self.total,
                "block_cap": BLOCK_WORK_CAP, "total_cap": TOTAL_WORK_CAP,
                "shared_absolute_deadline": self.deadline,
                "blocks": [{**row, "work": work.report()}
                           for row, work in zip(self.rows, self.instances)],
                "first_error": self.first_error,
                "rejected_before_parent": list(self.rejected_before_parent),
                "work_replacements_or_retries": 0}
