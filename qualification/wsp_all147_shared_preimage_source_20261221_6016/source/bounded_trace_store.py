"""Create-only output store with fixed names, partial-write poison and readback.

Events are appended as8-byte records and synced at completed-state boundaries.
There is no claim that every individual intent survives abrupt machine loss.
Only actual retained bytes and complete readback records are reported.
"""
import hashlib
import os
import struct
from pathlib import Path
from io_support import need, encoded, pin_bytes
from state_trace_codec import encode_state, STATE_BYTES

LIMITS = {"GEOMETRY_DOMAINS.json": 65536, "ADMISSION.json": 131072,
    "EVENTS.bin": 524288, "STATE_PAGE_INDEX.json": 131072,
    "POLICY_SWITCHES.bin": 524288, "POLICY_SWITCH_SUMMARY.json": 131072,
    "ALL147_INVERSE_RESULT.json": 1048576, "RESULT.json": 262144,
    "EVIDENCE_MANIFEST.json": 131072,
    **{f"STATE_{page:02d}.bin": 1048576 for page in range(10)}}
TOTAL_CAP = 16 * 1024 * 1024
TERMINAL_RESERVE = 524288
EVENT_TAGS = {"state_started": 1, "fixed_parent_row_started": 2,
    "fixed_parent_row_completed": 3, "family_started": 4, "family_completed": 5,
    "state_completed": 6}


class BoundedStore:
    def __init__(self, root):
        self.root = Path(root)
        need(self.root.is_absolute() and self.root.resolve() == self.root and
             self.root.is_dir() and not any(self.root.iterdir()), "new empty fixed output directory")
        self.fds, self.lengths, self.complete, self.poison, self.hashers = {}, {}, {}, {}, {}
        self.total, self.event_rows = 0, 0

    def _open(self, name):
        need(name in LIMITS and name not in self.complete and name not in self.poison,
             "fixed uncompleted output; no retry of poisoned stream")
        if name not in self.fds:
            self.fds[name] = os.open(self.root / name,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
            self.lengths[name] = 0
            self.hashers[name] = hashlib.sha256()
        return self.fds[name]

    def append(self, name, raw, sync=False, terminal=False):
        need(type(raw) is bytes and raw, "nonempty exact output bytes")
        need(self.lengths.get(name, 0) + len(raw) <= LIMITS[name], "fixed per-file cap")
        cap = TOTAL_CAP if terminal else TOTAL_CAP - TERMINAL_RESERVE
        need(self.total + len(raw) <= cap, "complete byte cap with terminal reserve")
        fd = self._open(name)
        offset = 0
        try:
            while offset < len(raw):
                size = os.write(fd, raw[offset:])
                need(size > 0, "positive partial write")
                self.hashers[name].update(raw[offset:offset+size])
                offset += size
                self.lengths[name] += size
                self.total += size
            if sync:
                os.fsync(fd)
        except BaseException as exc:
            self.poison[name] = {"type": type(exc).__name__, "message": str(exc)[:512],
                                 "actual_bytes": self.lengths[name]}
            os.close(self.fds.pop(name))
            raise

    def seal(self, name):
        need(name in self.fds and name not in self.poison, "only a nonpoisoned stream may seal")
        fd = self.fds.pop(name)
        try:
            os.fsync(fd)
        except BaseException as exc:
            self.poison[name] = {"type": type(exc).__name__, "message": str(exc)[:512],
                                 "actual_bytes": self.lengths[name]}
            raise
        finally:
            os.close(fd)
        raw = (self.root / name).read_bytes()
        need(len(raw) == self.lengths[name], "whole saved stream readback length")
        pin = pin_bytes(raw)
        need(pin["sha256"] == self.hashers[name].hexdigest(), "all actually written bytes match whole readback")
        self.complete[name] = pin
        return pin

    def put(self, name, raw, terminal=False):
        need(name not in self.fds, "single output put is create-only")
        self.append(name, raw, sync=True, terminal=terminal)
        pin = self.seal(name)
        need(pin == pin_bytes(raw), "whole output readback equals the exact attempted bytes")
        return pin

    def json(self, name, value, terminal=False):
        return self.put(name, encoded(value), terminal)

    def begin_events(self):
        self.append("EVENTS.bin", b"S147EV01" + struct.pack("<II", 1, 8) + b"\0" * 16, sync=True)

    def event(self, event):
        kind, state = event["kind"], event["state"]
        need(kind in EVENT_TAGS and type(state) is int and 0 <= state < 319,
             "fixed compiler event and state")
        coordinate = event.get("coordinate", 65535)
        row = event.get("row", 255)
        need(type(coordinate) is int and (0 <= coordinate < 147 or coordinate == 65535)
             and type(row) is int and (0 <= row < 3 or row == 255), "bounded event axes")
        need((kind.startswith("family_") and coordinate != 65535 and row == 255) or
             (kind.startswith("fixed_parent_row_") and row != 255 and coordinate == 65535) or
             (kind in ("state_started", "state_completed") and coordinate == 65535 and row == 255),
             "exact event schema; no ignored fields")
        expected = {"kind", "state"} | ({"coordinate"} if coordinate != 65535 else set()) | ({"row"} if row != 255 else set())
        need(set(event) == expected, "lossless event namespace")
        self.append("EVENTS.bin", struct.pack("<BHHBH", EVENT_TAGS[kind], state, coordinate, row, 0),
                    sync=kind == "state_completed")
        self.event_rows += 1
        need(self.event_rows <= 63162, "full319 by95-family event maximum")

    def close_prefixes(self):
        for name in list(self.fds):
            try:
                self.seal(name)
            except BaseException as exc:
                self.poison.setdefault(name, {"type": type(exc).__name__, "message": str(exc)[:512],
                                              "actual_bytes": self.lengths.get(name, 0)})

    def manifest(self):
        return {"complete_readback_files": [{"path": n, **p} for n, p in sorted(self.complete.items())],
            "actual_written_bytes": self.total, "actual_file_lengths": dict(self.lengths),
            "poisoned_streams": dict(self.poison), "compiler_event_rows_written": self.event_rows,
            "complete_file_does_not_imply_complete_state_axis": True,
            "event_fsync_scope": "header and completed-state boundaries; no per-intent durability claim",
            "manifest_self_excluded": True}


class StateTracePages:
    def __init__(self, store, problem, geometry_rows, geometry_pin, work, policies):
        self.store, self.problem, self.geometry = store, problem, geometry_rows
        self.geometry_sha, self.work, self.policies = geometry_pin["sha256"], work, policies
        self.next_state, self.locations, self.pages = 0, [], {}

    def emit(self, record):
        state = record["state"]
        need(state == self.next_state, "original complete increasing state prefix")
        raw = encode_state(record, self.problem.states[state].h48_words,
                           self.geometry, self.geometry_sha)
        self.work.hit("state_trace_codec_roundtrips")
        self.work.hit("state_trace_family_records_encoded", 95)
        self.work.hit("state_trace_family_records_decoded", 95)
        self.work.hit("state_trace_geometry_record_visits", 294)
        page, within = divmod(state, 32)
        name = f"STATE_{page:02d}.bin"
        if within == 0:
            count = min(32, 319 - state)
            header = struct.pack("<8sHHII32s12x", b"S147PG01", 1, page, state, count,
                                 bytes.fromhex(self.geometry_sha))
            self.store.append(name, header, sync=True)
            self.pages[page] = {"path": name, "declared_first_state": state,
                                "declared_states": count, "completed_state_records": 0}
        offset = 64 + within * STATE_BYTES
        need(self.store.lengths[name] == offset, "no gap or overwritten state bytes")
        self.store.append(name, raw, sync=True)
        self.locations.append({"state": state, "path": name, "offset": offset,
                               "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
        self.pages[page]["completed_state_records"] += 1
        self.next_state += 1
        # Policy reconstruction consumes exactly the trace that was retained.
        # It does not bypass a failed page write or evaluate an additional head.
        self.policies.observe_state(record)
        if within == 31 or state == 318:
            self.pages[page]["pin"] = self.store.seal(name)

    def index(self):
        for page in self.pages.values():
            if page["path"] in self.store.complete:
                page["actual_prefix_pin"] = self.store.complete[page["path"]]
        return {"schema": "hepta.shared147.fixed-size-state-pages.v1",
            "geometry_sha256": self.geometry_sha, "state_record_bytes": STATE_BYTES,
            "shared_header_bytes": 4096, "family_record_bytes": 256,
            "nonempty_families_per_state": 95, "full_state_count": 319,
            "completed_state_records": self.next_state, "complete_full_state_axis": self.next_state == 319,
            "pages": [self.pages[p] for p in sorted(self.pages)], "locations": list(self.locations),
            "unindexed_partial_tail_is_not_a_completed_state": True,
            "reconstruction_requires_exact_GEOMETRY_DOMAINS_json": True}
