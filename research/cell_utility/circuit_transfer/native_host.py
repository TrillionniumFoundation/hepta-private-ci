"""Use only in the trusted local host, with explicitly approved sanitized callbacks."""
from hashlib import sha256
from pathlib import Path

import numpy as np

from host_hia import Readout
from teachers import moments, prefix, require
from host import controller as original

HOST_PIN = "71a18e25bb97ebda8bb4cf4977153262391d8a2bc10c62bea757ef95342dc030"


class NativeController(original.Controller):
    """Drop-in research backend with unchanged storage, leases, input schema and termination."""

    def __init__(self, path, domain, *, readout, **options):
        require(sha256(Path(original.__file__).read_bytes()).hexdigest() == HOST_PIN, "host version")
        require(type(readout) is Readout and readout.classes == len(prefix.ACTIONS[domain]), "profile")
        self._decision = readout
        super().__init__(path, domain, **options)

    def start(self, source, group, trial, *, learn=None, shadow=None, expected=None):
        return NativeSession(self, source, group, trial, learn, shadow, expected)


class NativeSession(original._Session):
    """Mirror the pinned host event transitions. HIA is the only ranking path."""

    def _readout(self, total, kind):
        x = np.array((*self._prefix.before(kind), 1), dtype=np.int64)
        part = total[x[0]]
        if part[64, 64] == 0:
            return None
        # Only the requested role. No persistent cache survives owner revocation.
        solution = moments.solve(part[:, :65], part[:, 65:])
        coefficients = np.array(moments.quantize(solution), dtype=np.int64)
        return self._host._decision.decide(x, coefficients)

    def push(self, event):
        try:
            with self._host._transaction():
                self._active()
                _, _, total, version = self._host._store._read()
                require(version == self._version, "stale model")
                item = original._copy_event(event, self._domain)
                if self._events and item == self._events[-1]:
                    return self._last
                require(item["seq"] == len(self._events), "callback sequence")
                previous = self._events[-1]["kind"] if self._events else None
                kind = item["kind"]
                if kind == "user":
                    require(previous in (None, "assistant"), "user order")
                    self._prefix.observe_user(" ".join(item["cues"]))
                elif kind == "assistant":
                    require(previous in (None, "tool", "user"), "assistant order")
                    action = prefix.ACTIONS[self._domain].index(item["action"])
                    self._prefix.observe_action(action, item["parallel"])
                else:
                    require(previous in ("assistant", "tool") and self._prefix.last != 0, "tool order")
                self._events.append(item)
                self._last = None
                if self._shadow and not self._replay and kind != "assistant":
                    choice = self._readout(total, kind)
                    if choice is not None:
                        label = prefix.ACTIONS[self._domain][choice]
                        self._last = original.Suggestion(label, item["seq"], version)
                return self._last
        except BaseException:
            self.cancel()
            raise
