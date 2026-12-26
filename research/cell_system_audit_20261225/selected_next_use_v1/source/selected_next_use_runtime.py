"""One actual OwnedChunk call using the existing owner and unchanged phase ledger."""
import os
import pathlib
import stat
import time
import traceback
from bindings import require, pin, pinned, decode, put_json, checked_path
from invocations import actual_head_sha, caller_clock
from session_runtime import UnitSession
from phase import Phase, interval
from phase_finalize import finish
import runtime_measure as measure
import process_once
import raw_projection
from selected_next_use_contract import OPERATION, ORIGINALS, HEAD_SHA, UNIT, SEED


def owner_files(owner):
    """Bounded regular-file before/after observation; not an atomic snapshot."""
    root = checked_path(owner["owner_root"])
    require(root.is_dir(), "the actual pre-existing original artifact owner")
    result, total, entries = [], 0, 0
    def failed(error):
        raise error
    for directory, dirs, files in os.walk(root, followlinks=False, onerror=failed):
        entries += len(dirs) + len(files)
        require(entries <= 128, "bounded original owner inventory")
        for name in dirs:
            mode = (pathlib.Path(directory) / name).lstat().st_mode
            require(stat.S_ISDIR(mode), "no aliased original owner directory")
        for name in sorted(files):
            path = pathlib.Path(directory) / name
            before = path.lstat()
            require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
                    "no link or special file in original owner")
            original = pin(path, 1048576)
            after = path.lstat()
            fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_mode, s.st_nlink)
            require(fields(before) == fields(after), "same owner file around exact-byte observation")
            total += original["bytes"]
            require(total <= 8 * 1048576, "complete original owner byte cap")
            result.append({"pin": original, "identity": list(fields(after))})
    require(result, "nonempty original owner evidence")
    return sorted(result, key=lambda r: r["pin"]["path"])


class NextUseSession(UnitSession):
    def __init__(self, *, hard_deadline, compatibility_deadline, **kwargs):
        self._hard_deadline = hard_deadline
        self._compatibility_deadline = compatibility_deadline
        self._deadline_initialized = False
        self.once = False
        super().__init__(**kwargs)
        require(self._deadline_initialized and time.monotonic_ns() < self.deadline_ns,
                "initialization is inside the original 120-second interval")

    @property
    def deadline_ns(self):
        return self._hard_deadline

    @deadline_ns.setter
    def deadline_ns(self, value):
        require(not self._deadline_initialized and value == self._compatibility_deadline
                and self._hard_deadline < value, "one compatibility initializer, never a deadline extension")
        self._deadline_initialized = True

    def consume_once(self, context):
        require(not self.once, "no second attempt, resume, or replacement")
        self.once = True
        phase = Phase(self, OPERATION, 2, "next_use", reader_cap=1)
        self.inflight = phase.phase_id
        input_pin = None
        try:
            before_owner = owner_files(context["owner"])
            phase.receipts.append(put_json(phase.root / "OLD_OWNER_BEFORE.json", {
                "files": before_owner, "atomic_snapshot": False, "selection": ORIGINALS["owner_selection"]}, 65536))
            head = {"kind": "owner", "selection": ORIGINALS["owner_selection"]}
            require(actual_head_sha(head) == HEAD_SHA, "unchanged original selected head identity")
            sample = measure.clock()
            span = self.deadline_ns - sample["monotonic_ns"]
            require(0 < span <= 120_000_000_000, "one original 120-second deadline before assembly")
            value = {"schema": "hepta.research.har.a2-invocation.v1", "mode": "owned_chunk",
                     "unit_id": UNIT, "arm": "box_lsq", "seed": SEED, "learning_generation": 2,
                     "checkpoint_slot": "selected_next_use", "phase": "next_use", "ordinal": 1,
                     "invocation_id": OPERATION, "scope_id": self.config["study_id"] + "." + OPERATION + ".scope",
                     "run_id": self.config["study_id"] + "." + OPERATION + ".run",
                     "executable_sha256": self.config["a2_binary"]["sha256"],
                     "frozen_source_manifest_sha256": self.config["a2_source_manifest"]["sha256"],
                     "profile": self.config["profile"], "head": head, "windows": [context["window"]],
                     "clock": caller_clock(sample, span, span),
                     "output_directory": str(self.root / OPERATION), "unit_output_directory": str(self.root),
                     "transport_directory": str(self.transport / OPERATION)}
            require(not (self.root / OPERATION).exists() and not (self.transport / OPERATION).exists(),
                    "one fresh destination and transport; no old budget continuation")
            input_pin = put_json(self.root / (OPERATION + ".INPUT.json"), value, 1048576)
            actual = process_once.execute(directory=phase.root, executable_pin=self.config["a2_binary"],
                args=["--input", input_pin["path"], "--input-sha256", input_pin["sha256"]],
                deadline_ns=self.deadline_ns, context_pin=input_pin)
            phase.receipts.extend(actual["raw_receipts"])
            require(actual["result"]["status"] == "COMPLETE", "one actual A2 child completed in time")
            facts = raw_projection.original_invocation(input_pin, self.config["a2_qualification"],
                self.references["a2_retained_checker"], capacity_config=self.config)
            require(facts["invocation"] == value and facts["original_reader_count"] == 1,
                    "one fully checked original Reader call")
            phase.counts["reader_calls"] = interval(1, 1, 1, 1)
            phase.counts["reader_completed_records"] = 1
            readback_pin = pin(self.root / OPERATION / "ORIGINAL_OWNER_READBACK.json", 65536)
            readback = decode(pinned(readback_pin, 65536))
            require(readback["source_selection"] == ORIGINALS["owner_selection"]
                    and readback["before"] == readback["after"]
                    and readback["head_json_sha256"] == HEAD_SHA
                    and readback["bytes"] == context["owner"]["head"]["json_bytes"]
                    and readback["reader_calls"] == readback["native_calls"] == 0,
                    "real original ArtifactOwner CURRENT checked before and after its read")
            after_owner = owner_files(context["owner"])
            phase.receipts.append(put_json(phase.root / "OLD_OWNER_AFTER.json", {
                "files": after_owner, "atomic_snapshot": False, "selection": ORIGINALS["owner_selection"]}, 65536))
            require(before_owner == after_owner, "original owner files unchanged at both observations")
            call, expected = facts["calls"][0], context["expected_call"]
            require(call["score_q24"] == expected["score_q24"] and call["head"] == expected["head"]
                    and call["window_id"] == expected["window_id"]
                    and call["checkpoint"]["checkpoint_before"] == "0" * 64
                    and call["checkpoint"]["drive_q24"] == expected["checkpoint"]["drive_q24"]
                    and call["checkpoint"]["activation_q24"] == expected["checkpoint"]["activation_q24"],
                    "one fresh-state consumption equals its original score, not a new generalization result")
            phase.receipts.append(readback_pin)
        except BaseException:
            finish(self, phase, "FAILED", traceback.format_exc(), input_pin)
            raise
        receipt = finish(self, phase, "COMPLETE", input_pin=input_pin, verified=facts)
        return {"input": input_pin, "facts": facts, "cost": receipt, "old_owner_readback": readback_pin}
