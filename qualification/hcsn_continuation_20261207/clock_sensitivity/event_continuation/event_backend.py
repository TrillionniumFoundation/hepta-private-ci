"""New-input qualification adapter; the original fixture-only backend is unchanged."""
import json
from pathlib import Path
import sys
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "typed_backend"))
from capsule_backend import CapsuleBackend, source_module
from capsule_types import file_digest, physical_time, target_tick
from event_stream import EventHistoryV1, EventStreamV1, PERIOD_NS, canonical, sha
import state_codec


def adapter_pins():
    here = Path(__file__).resolve().parent
    paths = {n: here / n for n in ("event_stream.py", "state_codec.py", "event_backend.py", "worker.py")}
    paths.update({"typed_backend/" + n: here.parent / "typed_backend" / n
                  for n in ("capsule_types.py", "capsule_backend.py", "capsule_worker.py")})
    return {name: file_digest(path) for name, path in paths.items()}


class EventContinuationBackend:
    def __init__(self):
        self.backend = CapsuleBackend()
        self.restore_attempted = False
        self.advance_attempted = False
        self.failed = False
        self.stream = None

    def _begin_restore(self):
        if self.restore_attempted:
            raise ValueError("event_restore_already_attempted")
        self.restore_attempted = True
        self.failed = True

    def _check_clocks(self):
        for engine in self.backend.engines:
            now, period = physical_time(dict(engine.meta, tick=engine.tick))
            if (now != self.backend.time_ns or type(engine.meta["input_factor"]) is not int or
                    period * engine.meta["input_factor"] != PERIOD_NS or
                    (engine.meta["coordinate_stage"], engine.meta["populations"]) not in
                    (("base", 8), ("split", 9), ("merged", 8))):
                raise ValueError("event_input_clock_identity")
        if self.history.consumed_frames * PERIOD_NS != self.backend.time_ns:
            raise ValueError("event_history_clock_identity")

    def restore_origin(self, source_root, folder, anchor_path, expected, events, episode, members):
        self._begin_restore()
        b = self.backend
        b.restore(source_root, folder, anchor_path, expected)
        if file_digest(events) != b.contract["events_test_fixture_sha256"]:
            raise ValueError("original_event_fixture_identity")
        with np.load(events, allow_pickle=False) as data:
            self.stream = EventStreamV1.from_array(episode, tuple(members), data["raw"])
        self.history = EventHistoryV1.bind(expected["manifest_sha256"], self.stream, b.time_ns)
        b.contract["event_profile"] = {
            "schema": "hepta.appendable-population-input.research.v1", "adapter_sources": adapter_pins(),
            "input_identity": self.stream.identity(), "origin_checkpoint": expected,
            "origin_components": b.codec.components(b.contract),
            "origin_fixture_sha256": b.contract.pop("events_test_fixture_sha256"),
            "qualification": "new input mechanism only; old fixture qualification does not transfer",
        }
        self._check_clocks()
        self.failed = False

    def restore_event(self, source_root, folder, anchor_path, expected):
        self._begin_restore()
        began = time.perf_counter()
        b = self.backend
        try:
            if state_codec.identity(folder, anchor_path) != expected:
                raise ValueError("event_capsule_identity")
            manifest = json.loads(state_codec.read(Path(folder) / "MANIFEST.json", 4096))
            contract_bytes = state_codec.read(Path(folder) / "CONTRACT.json", 512 * 1024)
            if sha(contract_bytes) != manifest["CONTRACT.json"]:
                raise ValueError("event_contract_identity")
            contract = json.loads(contract_bytes)
            if (contract["event_profile"]["adapter_sources"] != adapter_pins() or
                    contract["event_profile"]["schema"] != "hepta.appendable-population-input.research.v1"):
                raise ValueError("event_adapter_sources_changed")
            root = Path(source_root).resolve()
            for name, expected_sha in contract["source_sha256"].items():
                path = (root / name).resolve()
                if not path.is_relative_to(root) or file_digest(path) != expected_sha:
                    raise ValueError("executed_source_changed:" + name)
            base = root / "qualification/hcsn_continuation_20261207/clock_sensitivity/structural_migration"
            b.codec = source_module("hepta_event_original_codec", base / "capsule.py")
            b.contract, arrays, self.history = state_codec.load(folder, anchor_path, expected, b.codec)
            observed = b.codec.components(b.contract)
            for name, value in b.contract["event_profile"]["origin_components"].items():
                if name not in ("clock", "state") and observed.get(name) != value:
                    raise ValueError("event_protected_origin_changed:" + name)
            stream = source_module("hepta_event_original_stream", base / "stream.py")
            for model in b.contract["models"]:
                prefix = model["id"] + "__"
                b.engines.append(stream.Engine(model, {n[len(prefix):]: a for n, a in arrays.items() if n.startswith(prefix)}))
            b.time_ns = self.history.consumed_frames * PERIOD_NS
            self._check_clocks()
            self.failed = False
        finally:
            b.restore_seconds += time.perf_counter() - began

    def advance(self, stream, target_ns):
        if self.failed or self.advance_attempted:
            raise ValueError("event_instance_not_available")
        self.advance_attempted = True
        self.failed = True
        began = time.perf_counter()
        b = self.backend
        try:
            self.history.admit(self.history.checkpoint_sha256, stream, b.time_ns, target_ns)
            ticks = [target_tick(dict(e.meta, tick=e.tick), target_ns) for e in b.engines]
            if stream.identity() != b.contract["event_profile"]["input_identity"] or any(
                    len(e.a["slow.value"]) != len(stream.members) for e in b.engines):
                raise ValueError("event_model_member_binding")
            raw = stream.raw()
            for engine, end in zip(b.engines, ticks):
                engine.advance(raw, end)
            b.time_ns = target_ns
            self.stream = stream
            self.failed = False
        finally:
            b.advance_seconds += time.perf_counter() - began

    def read(self, output):
        if self.failed:
            raise ValueError("event_instance_not_available")
        return self.backend.read(output)

    def save(self, output, stream):
        if self.failed:
            raise ValueError("event_instance_not_available")
        b = self.backend
        if self.stream is None:
            if self.history.stream_identity_sha256 != sha(canonical(stream.identity())) or self.history.prefix_sha256 != stream.prefix(self.history.consumed_frames):
                raise ValueError("event_read_history_changed")
        elif self.stream != stream:
            raise ValueError("event_save_input_changed")
        began = time.perf_counter()
        try:
            return state_codec.save(output, b, stream)
        finally:
            b.save_seconds += time.perf_counter() - began

    def cost(self):
        return self.backend.cost()
