"""Explicit fixed IDX/data receiver adapter; no numeric import at module import."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import stat
import struct
import types

RAW_PINS = {
    "train-images-idx3-ubyte": (47040016, "ba891046e6505d7aadcbbe25680a0738ad16aec93bde7f9b65e87a2fc25776db", 2051, 60000),
    "train-labels-idx1-ubyte": (60008, "65a50cbbf4e906d70832878ad85ccda5333a97f0f4c3dd2ef09a8a9eef7101c5", 2049, 60000),
    "t10k-images-idx3-ubyte": (7840016, "0fa7898d509279e482958e8ce81c8e77db3f2f8254e26661ceb7762c4d494ce7", 2051, 10000),
    "t10k-labels-idx1-ubyte": (10008, "ff7bcfd416de33731a308c3f266cc351222c34898ecbeaf847f06e48f7ec33f2", 2049, 10000),
}
MANIFEST_BYTES = 650098
MANIFEST_SHA = "8ff293fd25a220c2a86378d61dcd0622b7ed264bc99a6358efe319ab032785bd"
SPLIT_COUNTS = {"train_indices": 53821, "validation_indices": 5979, "repair_indices": 200}
SPLIT_SHA = {
    "train_indices": "1cd8a11bf88a88d97624920c8bdf19e6e407bc12ad02638fea919b7158645f55",
    "validation_indices": "972e43ec1dc7a3de56d5647f7d30a3125b5c081af26d241ae03d4dcd4ff17700",
    "repair_indices": "6b2bb337520e6f5cd5211e9c633c896df716d56cf12ece04a3e7e750056ce28b",
}

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def original_file(path, size, expected_sha):
    path = Path(path)
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode), "input must be a regular non-symlink")
    need(info.st_size == size, "input length mismatch")
    raw = path.read_bytes()
    need(len(raw) == size and sha(raw) == expected_sha, "input SHA mismatch")
    return raw

def split_manifest(path):
    raw = original_file(path, MANIFEST_BYTES, MANIFEST_SHA)
    value = json.loads(raw)
    seen = set()
    for key, count in SPLIT_COUNTS.items():
        ids = value[key]
        need(isinstance(ids, list) and len(ids) == count, "split length")
        need(all(type(x) is int and 0 <= x < 60000 for x in ids), "split index domain")
        need(len(set(ids)) == count, "duplicate index within split")
        need(not seen.intersection(ids), "overlapping split")
        seen.update(ids)
        need(sha(json.dumps(ids).encode()) == SPLIT_SHA[key], "ordered split identity")
    need(seen == set(range(60000)) and value["test_count"] == 10000, "partition coverage")
    return value

class FixedIDX:
    def __init__(self, raw_root, manifest_path, torch, numpy, original_data_for, counters):
        self.root = Path(raw_root)
        need(self.root.is_absolute(), "raw root must be absolute")
        self.manifest = split_manifest(manifest_path)
        self.torch = torch
        self.numpy = numpy
        self.data_for = original_data_for
        self.counters = counters
        self.train_started = False
        self.test_started = False

    def _decode(self, name):
        size, expected_sha, magic, count = RAW_PINS[name]
        self.counters["IDX_decode_attempts"] += 1
        raw = original_file(self.root / name, size, expected_sha)
        got_magic, got_count = struct.unpack_from(">II", raw, 0)
        need((got_magic, got_count) == (magic, count), "IDX header mismatch")
        if magic == 2051:
            need(struct.unpack_from(">II", raw, 8) == (28, 28), "image dimensions")
            array = self.numpy.frombuffer(raw, dtype=self.numpy.uint8, offset=16).copy().reshape(count, 28, 28)
        else:
            array = self.numpy.frombuffer(raw, dtype=self.numpy.uint8, offset=8).copy()
        self.counters["IDX_files_decoded"] += 1
        self.counters["IDX_payload_bytes_decoded"] += array.nbytes
        return self.torch.from_numpy(array)

    def _data_for(self, ids, receiver):
        self.counters["original_data_for_attempts"] += 1
        result = self.data_for(ids, receiver)
        self.counters["original_data_for_returns"] += 1
        return result

    def load_train_splits_once(self):
        need(not self.train_started, "training IDX decode cannot be repeated")
        self.train_started = True
        data = self._decode("train-images-idx3-ubyte")
        labels = self._decode("train-labels-idx1-ubyte")
        need(bool(((labels >= 0) & (labels <= 9)).all()), "training label domain")
        original_receiver = types.SimpleNamespace(data=data, targets=labels)
        repair = self._data_for(self.manifest["repair_indices"], original_receiver)
        validation = self._data_for(self.manifest["validation_indices"], original_receiver)
        need(self.torch.bincount(repair[1], minlength=10).tolist() == [20] * 10, "repair class balance")
        self.counters["selected_train_images"] += 6179
        return {"repair": repair, "validation": validation}

    def load_test_once(self, execution_root, seal_descriptor, frozen_plan_sha256):
        need(not self.test_started, "test semantic decode cannot be repeated")
        self.test_started = True
        root = Path(execution_root)
        need(root.is_absolute(), "execution root must be absolute")
        need(set(seal_descriptor) == {"path", "bytes", "sha256"}, "seal descriptor shape")
        seal_path = Path(seal_descriptor["path"])
        need(seal_path.resolve(strict=True).is_relative_to(root.resolve(strict=True)), "seal outside execution")
        raw = original_file(seal_path, seal_descriptor["bytes"], seal_descriptor["sha256"])
        seal = json.loads(raw)
        need(seal["schema"] == "hepta.diagnosis-repair.global-selection-seal.v1", "seal schema")
        need(seal["frozen_plan_sha256"] == frozen_plan_sha256, "seal wrong frozen plan")
        need(seal["case_count"] == 9 and seal["proposal_slots"] == 324, "incomplete fixed panel")
        need(seal["validation_metric_returns"] == 324, "validation incomplete")
        need(seal["all_case_choices_finalized"] is True, "choices are not final")
        need(seal["test_evaluation_started"] is False, "seal already records test start")
        candidates = seal["candidate_heads"]
        need(isinstance(candidates, list) and len(candidates) == 324, "candidate closure")
        names = set()
        for entry in candidates:
            need(set(entry) == {"path", "bytes", "sha256"}, "candidate descriptor shape")
            path = Path(entry["path"])
            need(path.is_absolute() and path.resolve(strict=True).is_relative_to(root.resolve(strict=True)), "candidate escaped execution")
            need(str(path) not in names, "duplicate candidate path")
            names.add(str(path))
            original_file(path, entry["bytes"], entry["sha256"])
        self.counters["global_selection_seals_verified"] += 1
        data = self._decode("t10k-images-idx3-ubyte")
        labels = self._decode("t10k-labels-idx1-ubyte")
        need(bool(((labels >= 0) & (labels <= 9)).all()), "test label domain")
        receiver = types.SimpleNamespace(data=data, targets=labels)
        result = self._data_for(list(range(10000)), receiver)
        self.counters["test_semantic_decode_returns"] += 1
        return result

class FixedBatches:
    """A non-shuffling tensor slice sequence for the unchanged original metrics body."""
    def __init__(self, images, labels, logical_split, counters):
        need(logical_split in ("repair", "validation", "test"), "unknown logical split")
        expected = {"repair": 200, "validation": 5979, "test": 10000}[logical_split]
        need(len(images) == len(labels) == expected, "metric split count")
        need(tuple(images.shape[1:]) == (1, 28, 28), "metric image shape")
        self.images, self.labels = images, labels
        self.split = logical_split
        self.counters = counters

    def __iter__(self):
        prefix = "metric_" + self.split
        for start in range(0, len(self.labels), 1024):
            end = min(start + 1024, len(self.labels))
            self.counters[prefix + "_batch_yield_attempts"] += 1
            self.counters[prefix + "_rows_yielded"] += end - start
            yield self.images[start:end], self.labels[start:end]
            # Resumption occurs after the original metrics loop body completed.
            self.counters[prefix + "_batch_bodies_returned"] += 1

def original_metric_call(torch, original_metrics, model_factory, state, logical_split, pair, counters, prediction_writer):
    """Unchanged original metrics plus an observational, non-mutating output hook.

    The hook performs one additional argmax/finite check per batch, explicitly
    counted. It does not execute another forward and returns no replacement.
    """
    batches = FixedBatches(pair[0], pair[1], logical_split, counters)
    captured = []
    handles = []
    def observe(module, args, output):
        counters["metric_capture_attempts"] += 1
        need(output.ndim == 2 and output.shape[1] == 10 and bool(output.isfinite().all()), "finite ten-class output")
        pred = output.argmax(1).to(dtype=torch.uint8).detach().cpu().contiguous()
        captured.append(pred.numpy().tobytes())
        counters["metric_capture_argmax_returns"] += 1
    def observed_factory():
        counters["metric_model_factory_attempts"] += 1
        model = model_factory()
        counters["metric_model_factory_returns"] += 1
        handles.append(model.register_forward_hook(observe))
        return model
    receiver = types.SimpleNamespace(factory=observed_factory, validation=batches, test=batches)
    branch = "test" if logical_split == "test" else "validation"
    counters["metric_" + logical_split + "_attempts"] += 1
    try:
        result = original_metrics(receiver, state, branch)
        counters["metric_" + logical_split + "_returns"] += 1
    finally:
        for handle in handles:
            handle.remove()
    need(len(handles) == 1, "one original metric model")
    matrix = result["confusion_matrix"]
    expected = {"repair": 200, "validation": 5979, "test": 10000}[logical_split]
    need(len(matrix) == 10 and all(len(row) == 10 for row in matrix), "confusion shape")
    need(all(type(v) is int and v >= 0 for row in matrix for v in row), "confusion domain")
    raw = b"".join(captured)
    need(len(raw) == expected and all(x < 10 for x in raw), "recorded prediction extent")
    labels = pair[1].tolist()
    check = [[0] * 10 for _ in range(10)]
    for truth, predicted in zip(labels, raw):
        need(type(truth) is int and 0 <= truth < 10, "recorded true label domain")
        check[truth][predicted] += 1
    need(check == matrix and sum(sum(r) for r in matrix) == expected, "recorded prediction vs original metrics")
    pd = prediction_writer(raw)
    counters["prediction_vectors_persisted"] += 1
    counters["prediction_bytes_persisted"] += len(raw)
    counters["metric_" + logical_split + "_qualified_returns"] += 1
    result = dict(result)
    result["prediction_artifact"] = pd
    result["prediction_dtype"] = "|u1"
    result["prediction_shape"] = [expected]
    return result
