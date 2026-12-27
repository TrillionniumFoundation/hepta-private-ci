"""Fsync each intended native delta and its observed validated return."""
import hashlib
import json
import math
import os
from pathlib import Path
import time

from native_updates import NativeUpdates, S, MIN, MAX, plasticity_delta


class JournaledNativeUpdates(NativeUpdates):
    def __init__(self, protocol, path):
        super().__init__(protocol)
        try:
            self.stream = Path(path).open("xb")
        except BaseException:
            super().close()
            raise
        self.sequence = 0
        self.completed = 0
        self.failed = False
        self.journal_hash = hashlib.sha256()
        self.journal_bytes = 0

    def append(self, row):
        data = (json.dumps(row, sort_keys=True, separators=(",", ":"),
                           allow_nan=False) + "\n").encode()
        self.stream.write(data)
        self.stream.flush()
        os.fsync(self.stream.fileno())
        self.journal_hash.update(data)
        self.journal_bytes += len(data)

    def delta(self, gradient):
        if self.failed:
            raise RuntimeError("Prior native operation is unresolved; no retry")
        if not math.isfinite(gradient) or abs(gradient) > self.protocol["gradient_absolute_limit"]:
            raise ValueError("Gradient outside frozen finite-model guard")
        raw = round(gradient * S)
        if not MIN <= raw <= MAX:
            raise OverflowError("Gradient outside signed Q32 input range")
        bound = self.protocol["delta_bound_q32"]
        args = (raw, -S, self.protocol["learning_rate_q32"], S, -bound, bound)
        expected = plasticity_delta(*args)
        self.sequence += 1
        request = {"sequence": self.sequence, "arguments": list(args),
                   "expected": expected, "input_gradient": gradient}
        try:
            self.append({**request, "phase": "intent", "monotonic_ns": time.monotonic_ns()})
            actual = super().delta(gradient)
            self.append({"sequence": self.sequence, "phase": "returned",
                         "value": actual, "monotonic_ns": time.monotonic_ns()})
        except BaseException:
            self.failed = True
            raise
        self.completed += 1
        return actual

    def receipt(self):
        result = super().receipt()
        result["journal"] = {"schema": "hepta.cell.native-call-journal.v1",
            "intent_sequences": self.sequence, "validated_return_sequences": self.completed,
            "all_intents_completed": not self.failed and self.sequence == self.completed,
            "bytes": self.journal_bytes, "sha256": self.journal_hash.hexdigest(),
            "durability": "flush and fsync before invocation and after validated return",
            "unresolved_intent_means": "native call may or may not have executed; do not retry or count as zero"}
        return result

    def close(self):
        try:
            self.stream.close()
        finally:
            super().close()
