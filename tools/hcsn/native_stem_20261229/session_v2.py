"""Versioned lifecycle-safe local state for the retained HIA Q24 phase.

This module owns no runtime slot, model weights, distributed writer epoch or
CellStateOwner. The original HIA wrapper remains the only numerical forward.
"""

import _ctypes
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import threading

from tools.hcsn.foundation_20261227 import hia_phase_operator as native


SCHEMA = "hepta.hcsn.hia-phase.local-state.v1"
MAX_CHECKPOINT_BYTES = 16384
MAX_BATCH_STEPS = 4096
MAX_CURSOR = 2**63 - 1
WRAPPER_SHA256 = "97dde998d2218f29d33a57f532384c4ca18576855fa95478835b19076674deca"
DRIVER_SHA256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
RETAINED_V1_DRIVER_SHA256 = "844cfc64faf24a5df92d8874875d7e8c30ad2b8604bcc76c1666de9ecc521f0d"
REFERENCE_KEYS = {"checkpoint_sha256", "session_id", "branch_id", "generation",
                  "next_event_index"}
STATE_KEYS = {"schema", "kernel_binding", "session_id", "branch_id", "generation",
              "next_event_index", "state_words", "last_output_words", "forked_from"}


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _unique(pairs):
    result = {}
    for key, value in pairs:
        _require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def parse_json(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique,
                      parse_constant=lambda value: _require(False, "nonfinite JSON"))


def read_regular(path, limit=MAX_CHECKPOINT_BYTES):
    """Read a bounded regular artifact without following its final symlink."""
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as stream:
        before = os.fstat(stream.fileno())
        _require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                 and 0 < before.st_size <= limit,
                 "bounded single-link regular artifact required")
        raw = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
        _require(len(raw) == before.st_size and
                 (before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
                 (after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                 "artifact changed during read")
    return raw


def publish_new(path, raw):
    """Publish a new file with file/directory fsync; never replace a path."""
    path = Path(path)
    descriptor, temporary = tempfile.mkstemp(prefix=".hia-state-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            _require(stream.write(raw) == len(raw), "short artifact write")
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path, follow_symlinks=False)
    finally:
        os.unlink(temporary)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def _identifier(value):
    _require(type(value) is str and
             re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,95}", value) is not None,
             "session/branch identifier")


def _cursor(value):
    _require(type(value) is int and 0 <= value <= MAX_CURSOR, "bounded integer cursor")


def validate_reference(value):
    _require(type(value) is dict and set(value) == REFERENCE_KEYS,
             "checkpoint reference fields")
    _require(type(value["checkpoint_sha256"]) is str and
             re.fullmatch(r"[0-9a-f]{64}", value["checkpoint_sha256"]) is not None,
             "checkpoint digest")
    _identifier(value["session_id"])
    _identifier(value["branch_id"])
    _cursor(value["generation"])
    _cursor(value["next_event_index"])


def _profile_and_binding():
    wrapper = Path(native.__file__)
    _require(digest(wrapper.read_bytes()) == WRAPPER_SHA256,
             "frozen native wrapper identity differs")
    _require(digest(Path(__file__).read_bytes()) == DRIVER_SHA256,
             "driver source changed after import")
    raw = (wrapper.parent / "hia_phase/profile.json").read_bytes()
    _require(digest(raw) == native.PROFILE_SHA256, "frozen phase profile identity differs")
    profile = parse_json(raw)
    binding = dict(native_sha256=native.NATIVE_SHA256,
                   profile_sha256=native.PROFILE_SHA256,
                   table_sha256=profile["table_sha256"],
                   wrapper_source_sha256=WRAPPER_SHA256,
                   driver_source_sha256=DRIVER_SHA256,
                   abi="borrowed-readbuf-mutbuf-i64-i64-packed-u32-v1",
                   state_encoding="8-signed-i64-little-endian;Q24;iterations-unscaled")
    return profile, binding


def _state_words(words, profile):
    _require(type(words) is list and len(words) == 3 and
             all(type(value) is int for value in words), "three exact integer state words")
    x, v, boundary = words
    limit = profile["state_abs_limit"] * native.Q24
    _require(-limit <= x <= limit and -limit <= v <= limit and
             profile["boundary_low_q24"] <= boundary <= profile["boundary_high_q24"],
             "state outside frozen Q24 profile")


def _output_words(words, profile):
    _require(type(words) is list and len(words) == 8 and
             all(type(value) is int for value in words), "eight exact integer output words")
    _state_words(words[:3], profile)
    _require(words[3] == words[0] - words[2] and
             all(0 <= value <= native.Q24 for value in words[4:6]) and
             abs(words[6]) <= 32 and words[7] == profile["iterations"],
             "native output invariant")


def _validate_state(value, profile, binding):
    _require(type(value) is dict and set(value) == STATE_KEYS and value["schema"] == SCHEMA,
             "checkpoint state schema")
    _require(value["kernel_binding"] == binding, "checkpoint kernel/source binding differs")
    _identifier(value["session_id"])
    _identifier(value["branch_id"])
    _cursor(value["generation"])
    _cursor(value["next_event_index"])
    _state_words(value["state_words"], profile)
    if value["next_event_index"] == 0:
        _require(value["last_output_words"] is None, "initial state has no native output")
    else:
        _output_words(value["last_output_words"], profile)
        _require(value["last_output_words"][:3] == value["state_words"],
                 "checkpoint state/output mismatch")
    parent = value["forked_from"]
    if parent is None:
        _require(value["generation"] == 0, "root branch generation must be zero")
    else:
        validate_reference(parent)
        _require(parent["session_id"] == value["session_id"] and
                 parent["branch_id"] != value["branch_id"] and
                 parent["generation"] + 1 == value["generation"] and
                 parent["next_event_index"] <= value["next_event_index"],
                 "fork lineage mismatch")


class _ManagedPhase(native.HIAQ24Phase):
    """Keep the original numerical wrapper and own its loaded handle explicitly."""

    def __init__(self):
        self._lifetime_lock = threading.RLock()
        self._lifetime_closed = True
        self._library = None
        self._native = None
        self._temporary = None
        self._owned_handle = None
        try:
            super().__init__()
            self._owned_handle = self._library._handle
            self._lifetime_closed = False
        except BaseException:
            if self._owned_handle is None and self._library is not None:
                self._owned_handle = self._library._handle
            self.close()
            raise

    def step_words(self, *args):
        with self._lifetime_lock:
            if self._lifetime_closed:
                raise RuntimeError("native phase is closed")
            try:
                return super().step_words(*args)
            except BaseException:
                self.close()
                raise

    def close(self):
        with self._lifetime_lock:
            self._lifetime_closed = True
            self._native = None
            self._library = None
            handle, self._owned_handle = self._owned_handle, None
            temporary, self._temporary = self._temporary, None
            try:
                if handle is not None:
                    _ctypes.dlclose(handle)
            finally:
                if temporary is not None:
                    temporary.cleanup()


class NativeSession:
    """Serialized local continuation with optimistic event-cursor checks.

    A batch commits its copied state only after every native return passes.
    Native abort is process-fatal; a previously published checkpoint remains
    the recovery boundary. This object is not a distributed owner capability.
    """

    def __init__(self, *, session_id, branch_id, initial_words=None):
        profile, binding = _profile_and_binding()
        if initial_words is None:
            initial_words = [0, 0, (profile["boundary_low_q24"] +
                                    profile["boundary_high_q24"]) // 2]
        value = dict(schema=SCHEMA, kernel_binding=binding, session_id=session_id,
                     branch_id=branch_id, generation=0, next_event_index=0,
                     state_words=copy.deepcopy(initial_words), last_output_words=None,
                     forked_from=None)
        self._initialize(value, profile, binding)

    def _initialize(self, value, profile, binding):
        _validate_state(value, profile, binding)
        self._lock = threading.RLock()
        self._state = copy.deepcopy(value)
        self._profile, self._binding = profile, binding
        self._phase = _ManagedPhase()
        self._closed = False

    @classmethod
    def restore(cls, path, *, expected):
        """The expected reference comes from a separate caller-held receipt."""
        expected = copy.deepcopy(expected)
        validate_reference(expected)
        raw = read_regular(path)
        _require(digest(raw) == expected["checkpoint_sha256"], "checkpoint digest differs")
        value = parse_json(raw)
        _require(raw == encoded(value), "noncanonical checkpoint encoding")
        profile, binding = _profile_and_binding()
        _validate_state(value, profile, binding)
        _require(all(value[key] == expected[key] for key in REFERENCE_KEYS - {"checkpoint_sha256"}),
                 "checkpoint session/branch/generation/cursor differs")
        result = cls.__new__(cls)
        result._initialize(value, profile, binding)
        return result

    @classmethod
    def fork(cls, path, *, expected, branch_id):
        _identifier(branch_id)
        expected = copy.deepcopy(expected)
        validate_reference(expected)
        _require(branch_id != expected["branch_id"], "fork requires a new branch identifier")
        _require(expected["generation"] < MAX_CURSOR, "generation exhausted")
        result = cls.restore(path, expected=expected)
        result._state.update(branch_id=branch_id, generation=expected["generation"] + 1,
                             forked_from=copy.deepcopy(expected))
        return result

    @classmethod
    def fork_retained_v1(cls, path, *, expected, branch_id):
        """Explicitly fork a pinned old-driver checkpoint into this driver.

        The original checkpoint is never replaced. Its independent caller-held
        reference becomes forked_from; branch and generation must advance.
        """
        _identifier(branch_id)
        expected = copy.deepcopy(expected)
        validate_reference(expected)
        _require(branch_id != expected["branch_id"], "migration requires a new branch")
        _require(expected["generation"] < MAX_CURSOR, "generation exhausted")
        raw = read_regular(path)
        _require(digest(raw) == expected["checkpoint_sha256"], "checkpoint digest differs")
        value = parse_json(raw)
        _require(raw == encoded(value), "noncanonical checkpoint encoding")
        profile, binding = _profile_and_binding()
        old_binding = dict(binding)
        old_binding["driver_source_sha256"] = RETAINED_V1_DRIVER_SHA256
        _validate_state(value, profile, old_binding)
        _require(all(value[key] == expected[key]
                     for key in REFERENCE_KEYS - {"checkpoint_sha256"}),
                 "checkpoint session/branch/generation/cursor differs")
        value.update(
            kernel_binding=binding, branch_id=branch_id,
            generation=expected["generation"] + 1,
            forked_from=copy.deepcopy(expected),
        )
        result = cls.__new__(cls)
        result._initialize(value, profile, binding)
        return result

    def inspect(self):
        with self._lock:
            return copy.deepcopy(self._state)

    @property
    def native_calls(self):
        return self._phase.native_calls

    def _check_table(self):
        if digest(self._phase._table.raw) != self._binding["table_sha256"]:
            self.close()
            raise ValueError("native read-only table changed; session closed")

    def advance(self, controls, *, expected_next_event_index):
        with self._lock:
            _require(not self._closed, "session closed")
            _cursor(expected_next_event_index)
            _require(expected_next_event_index == self._state["next_event_index"],
                     "stale event cursor")
            _require(type(controls) in (list, tuple) and len(controls) <= MAX_BATCH_STEPS,
                     "bounded control batch required")
            controls = tuple(controls)
            _require(len(controls) <= MAX_BATCH_STEPS, "bounded control batch required")
            _require(expected_next_event_index + len(controls) <= MAX_CURSOR, "event cursor exhausted")
            prepared = []
            for pair in controls:
                _require(type(pair) in (list, tuple), "exact integer control pair")
                pair = tuple(pair)
                _require(len(pair) == 2 and all(type(value) is int for value in pair),
                         "exact integer control pair")
                drive, target = pair
                _require(abs(drive) <= self._profile["drive_abs_limit"] * native.Q24 and
                         self._profile["boundary_low_q24"] <= target <= self._profile["boundary_high_q24"],
                         "control outside frozen Q24 profile")
                prepared.append((drive, target))
            _require(_profile_and_binding()[1] == self._binding, "execution source binding changed")
            self._check_table()
            words = self._state["state_words"]
            outputs = []
            for drive, target in prepared:
                try:
                    words = list(self._phase.step_words(words, drive, target))
                    _output_words(words, self._profile)
                except BaseException:
                    self.close()
                    raise
                finally:
                    self._check_table()
                outputs.append(words)
            if outputs:
                self._state.update(state_words=words[:3], last_output_words=words.copy(),
                                   next_event_index=expected_next_event_index + len(outputs))
            return copy.deepcopy(outputs)

    def checkpoint(self, path, *, expected_next_event_index):
        with self._lock:
            _require(not self._closed, "session closed")
            _cursor(expected_next_event_index)
            _require(expected_next_event_index == self._state["next_event_index"], "stale event cursor")
            _require(_profile_and_binding()[1] == self._binding, "execution source binding changed")
            self._check_table()
            _validate_state(self._state, self._profile, self._binding)
            raw = encoded(self._state)
            _require(len(raw) <= MAX_CHECKPOINT_BYTES, "checkpoint too large")
            publish_new(path, raw)
            return dict(checkpoint_sha256=digest(raw), **{
                key: self._state[key] for key in REFERENCE_KEYS - {"checkpoint_sha256"}})

    def close(self):
        with self._lock:
            if not self._closed:
                self._closed = True
                self._phase.close()

    def __enter__(self):
        with self._lock:
            _require(not self._closed, "session closed")
            return self

    def __exit__(self, exception_type, exception, traceback):
        self.close()
