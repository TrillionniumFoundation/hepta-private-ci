"""Full FP64 backend; no SparseCheckpoint, Q24 encoding or adoption capability."""
from dataclasses import asdict
import copy
import importlib.util
import io
import json
from pathlib import Path
import sys
import time
import numpy as np

from capsule_types import ArrayArtifact, CapsuleIdentity, file_digest, physical_time, target_tick


def source_module(name, path):
    sys.path.insert(0, str(Path(path).parent))
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CapsuleBackend:
    def __init__(self):
        self._restore_attempted = False
        self.engines = []
        self.restore_seconds = 0.0
        self.advance_seconds = 0.0
        self.read_seconds = 0.0
        self.save_seconds = 0.0

    def restore(self, source_root, folder, anchor_path, expected):
        began = time.perf_counter()
        try:
            if self._restore_attempted:
                raise ValueError("restore_already_attempted")
            self._restore_attempted = True
            source_root, folder = Path(source_root).resolve(), Path(folder)
            if (file_digest(anchor_path) != expected["anchor_sha256"] or
                    file_digest(folder / "MANIFEST.json") != expected["manifest_sha256"]):
                raise ValueError("typed_checkpoint_file_identity")
            manifest = json.loads((folder / "MANIFEST.json").read_text())
            if set(manifest) != {"CONTRACT.json", "arrays.npz"} or any(
                    file_digest(folder / name) != sha for name, sha in manifest.items()):
                raise ValueError("typed_checkpoint_file_integrity")
            contract = json.loads((folder / "CONTRACT.json").read_text())
            # Validate source bytes before importing any numerical backend code.
            for name, sha in contract["source_sha256"].items():
                path = (source_root / name).resolve()
                if not path.is_relative_to(source_root) or file_digest(path) != sha:
                    raise ValueError("executed_source_changed:" + name)
            base = source_root / "qualification/hcsn_continuation_20261207/clock_sensitivity"
            self.codec = source_module("hepta_coordinate_capsule", base / "structural_migration/capsule.py")
            self.contract, arrays, anchor = self.codec.load(folder, anchor_path, expected["anchor_sha256"])
            identity = CapsuleIdentity.from_verified(folder, anchor_path, anchor)
            if identity.record() != expected:
                raise ValueError("typed_checkpoint_identity_changed")
            stream = source_module("hepta_coordinate_stream", base / "structural_migration/stream.py")
            for meta in self.contract["models"]:
                prefix = meta["id"] + "__"
                values = {n[len(prefix):]: a for n, a in arrays.items() if n.startswith(prefix)}
                self.engines.append(stream.Engine(meta, values))
            times = {physical_time(e.meta)[0] for e in self.engines}
            if len(times) != 1:
                raise ValueError("inconsistent_physical_checkpoint_time")
            self.time_ns = times.pop()
            self.identity = identity
            return identity
        finally:
            self.restore_seconds += time.perf_counter() - began

    def advance(self, events_path, target_ns):
        began = time.perf_counter()
        try:
            if file_digest(events_path) != self.contract["events_test_fixture_sha256"]:
                raise ValueError("continuation_event_identity")
            with np.load(events_path, allow_pickle=False) as events:
                raw = events["raw"]
            targets = [target_tick(dict(e.meta, tick=e.tick), target_ns) for e in self.engines]
            if any(t > raw.shape[1] * e.meta["input_factor"] for e, t in zip(self.engines, targets)):
                raise ValueError("event_stream_clock_extent")
            for engine, tick in zip(self.engines, targets):
                engine.advance(raw, tick)
            self.time_ns = target_ns
        finally:
            self.advance_seconds += time.perf_counter() - began

    def read(self, output):
        began = time.perf_counter()
        try:
            arrays = {}
            for engine in self.engines:
                arrays.update({engine.meta["id"] + "__" + n: a for n, a in engine.read().items()})
            buffer = io.BytesIO()
            np.savez_compressed(buffer, **arrays)
            payload = buffer.getvalue()
            path = Path(output) / "READOUT.npz"
            with path.open("xb") as stream:
                if stream.write(payload) != len(payload):
                    raise OSError("incomplete_readout_write")
            record = ArrayArtifact("hepta.population-readout.fp64.v1", path.name,
                                   file_digest(path), len(payload),
                                   {n: self.codec.array_record(a) for n, a in arrays.items()})
            return asdict(record)
        finally:
            self.read_seconds += time.perf_counter() - began

    def save(self, output):
        began = time.perf_counter()
        try:
            contract = copy.deepcopy(self.contract)
            models, arrays = [], {}
            for engine in self.engines:
                meta, values = engine.export()
                models.append(meta)
                arrays.update({meta["id"] + "__" + n: a for n, a in values.items()})
            contract["models"] = models
            contract["checkpoint_seconds"] = models[0]["tick"] * models[0]["dt"]
            contract["resume_checkpoints"] = []
            output = Path(output)
            anchor = self.codec.save(output / "capsule", contract, arrays)
            self.codec.write(output / "ANCHOR.json", anchor)
            return CapsuleIdentity.from_verified(output / "capsule", output / "ANCHOR.json", anchor).record()
        finally:
            self.save_seconds += time.perf_counter() - began

    def cost(self):
        return dict(state_steps=sum(e.steps for e in self.engines),
                    kernel_attempts=sum(e.kernel_attempts for e in self.engines),
                    kernel_calls=sum(e.kernel_calls for e in self.engines),
                    kernel_seconds=sum(e.kernel_seconds for e in self.engines),
                    restore_seconds=self.restore_seconds, advance_seconds=self.advance_seconds,
                    read_seconds=self.read_seconds,
                    save_seconds=self.save_seconds, new_fits=0, new_scientific_population=0)
