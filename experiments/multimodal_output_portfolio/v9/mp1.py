"""Offline ADAPTIVE trace builder for hepta-ndu's research MP1 owner.

The budget is the immutable MP1 profile, not a hardware measurement. The caller
supplies the scores, executes kernels and hashes the actual latent/output bytes.
Replaying a trace checks selection and accounting, not neural execution.
"""

import hashlib
import math
import os
import re
import subprocess
from typing import Sequence

MODES = ("text", "audio", "image", "video")
ACTIONS = ("EMIT", *("REFINE_" + m for m in MODES))
DECODERS = (6656, 69632, 53248, 200704)
EMIT = sum(DECODERS)
REFINE = 8704
LIMIT = 2
INIT = 3584
BUDGET = 351232
COSTS = (EMIT,) + (REFINE,) * 4


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _hash(value: str) -> str:
    if (not isinstance(value, str) or not re.fullmatch("[0-9a-f]{64}", value)
            or value == "0" * 64):
        raise ValueError("MP1 requires nonzero lowercase SHA256")
    return value


def _four(values: Sequence[str]) -> tuple[str, ...]:
    hashes = tuple(values)
    if len(hashes) != 4:
        raise ValueError("expected four hashes in text, audio, image, video order")
    return tuple(map(_hash, hashes))


def _bundle(kind: bytes, hashes: tuple[str, ...]) -> str:
    domain = b"hepta.modality-portfolio." + kind + b".v1\0"
    return digest(domain + b"".join(map(bytes.fromhex, hashes)))


def _tsv(*fields) -> str:
    return "\t".join(map(str, fields))


class Trace:
    """Single ADAPTIVE session. Calls follow choose, acknowledge, then repeat."""

    def __init__(self, session_id: int, q_index: int, q_digest: str, latents: Sequence[str]):
        if type(session_id) is not int or not 0 < session_id < 2**64:
            raise ValueError("invalid MP1 session id")
        if type(q_index) is not int or not 0 <= q_index < 8:
            raise ValueError("invalid MP1 q index")
        self._sid = session_id
        self._latents = _four(latents)
        self._counts = [0] * 4
        self._remaining = BUDGET - INIT
        self._version = 0
        self._phase = "ready"
        self._pending = None
        self._requests = []
        self._responses = []
        self._record("INIT", (session_id, q_index, _hash(q_digest), BUDGET, INIT, LIMIT,
                              *DECODERS, *COSTS[1:], *self._latents, "ADAPTIVE", "-"))

    @property
    def remaining(self) -> int:
        return self._remaining

    @property
    def joint(self) -> str:
        return _bundle(b"latents", self._latents)

    @property
    def counts(self) -> tuple[int, ...]:
        return tuple(self._counts)

    @property
    def version(self) -> int:
        return self._version

    def _record(self, command, request, extra=()):
        self._requests.append(_tsv("MP1", command, *request))
        self._responses.append(_tsv("MP1", "OK", command, self._sid, self.version,
                                    self.remaining, sum(self.counts), *self.counts,
                                    self._phase, self.joint, *extra))

    def choose(self, values: Sequence[float]) -> int:
        """Return 0 for emit, 1..4 for refining the corresponding modality."""
        if self._phase != "ready":
            raise ValueError("not ready for a decision")
        scores = tuple(map(float, values))
        if len(scores) != 5 or not all(map(math.isfinite, scores)):
            raise ValueError("five finite scores required")
        can_refine = sum(self.counts) < LIMIT and self.remaining >= REFINE + EMIT
        if not can_refine and any(scores[1:]):
            raise ValueError("ineligible refinement scores must be zero")
        if self.remaining < EMIT:
            raise ValueError("insufficient emission reserve")
        selected = 0
        rows = []
        for i, score in enumerate(scores):
            rows.extend((ACTIONS[i], repr(score), COSTS[i]))
            if can_refine and score > scores[selected] + 1e-12:
                selected = i
        request = (self._sid, self.version, self.joint, *rows)
        self._version += 1
        self._remaining -= COSTS[selected]
        self._pending = selected
        if selected:
            self._counts[selected - 1] += 1
            self._phase = "await_refinement"
        else:
            self._phase = "await_outputs"
        self._record("CHOOSE", request, (ACTIONS[selected], scores[selected]))
        return selected

    def refined(self, latents: Sequence[str]) -> None:
        if self._phase != "await_refinement":
            raise ValueError("no pending refinement")
        hashes = _four(latents)
        for i, item in enumerate(hashes):
            if i + 1 != self._pending and item != self._latents[i]:
                raise ValueError("unrelated latent changed")
        action = ACTIONS[self._pending]
        self._latents = hashes
        self._phase = "ready"
        self._pending = None
        self._record("REFINED", (self._sid, self.version, action, *hashes))

    def emitted(self, outputs: Sequence[str]) -> None:
        if self._phase != "await_outputs":
            raise ValueError("no pending emission")
        hashes = _four(outputs)
        named = tuple(v for pair in zip(MODES, hashes) for v in pair)
        self._phase = "sealed"
        self._pending = None
        self._record("EMITTED", (self._sid, self.version, self.joint, *named),
                     (*named, _bundle(b"outputs", hashes)))

    def tsv(self) -> str:
        if self._phase != "sealed":
            raise ValueError("unfinished MP1 session")
        return "\n".join(self._requests) + "\n"

    def verify(self, stdout: str) -> None:
        """Check each state and acknowledgment, tolerating float spelling only."""
        self.tsv()
        actual = stdout.splitlines()
        if len(actual) != len(self._responses):
            raise ValueError("unexpected MP1 response count")
        for n, (got, expected) in enumerate(zip(actual, self._responses), 1):
            if expected.startswith("MP1\tOK\tCHOOSE\t"):
                got, _, v = got.rpartition("\t")
                expected, _, score = expected.rpartition("\t")
                if float(v) != float(score):
                    raise ValueError(f"selected score mismatch on row {n}")
            if got != expected:
                raise ValueError(f"MP1 response mismatch on row {n}")

    def replay(self, binary: str | os.PathLike[str]) -> str:
        completed = subprocess.run([os.fspath(binary)], input=self.tsv(), text=True,
                                   capture_output=True, timeout=30, check=True)
        self.verify(completed.stdout)
        return completed.stdout
