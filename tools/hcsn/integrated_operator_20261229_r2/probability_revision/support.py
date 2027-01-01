"""Source-bound legacy inputs, frozen features and probability evaluation."""
import hashlib
import io
import json
from pathlib import Path
import time
import zipfile

import numpy as np
import torch

from metrics import Metrics
from model import IntegratedHX, load_source
from run import collect_raw, normalize
from probability import probabilities

HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def array_digest(value):
    return hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)+"\n")


class LegacyInputs:
    """Verified own checkpoints only; no arbitrary checkpoint deserialization."""
    def __init__(self, archive, results, alice, protocol):
        for path, key in ((archive, "archive_sha256"), (results, "results_sha256"),
                          (alice, "alice_sha256"), (HERE.parent/"model.py", "model_sha256")):
            if digest(path) != protocol["legacy"][key]:
                raise ValueError("legacy identity changed: "+str(path))
        self.report = json.loads(Path(results).read_text())
        if not self.report["completed"] or not self.report["qualification"]["passed"]:
            raise ValueError("completed qualified legacy evidence required")
        for relative, expected in self.report["source_sha256"].items():
            if digest(HERE.parents[3]/relative) != expected:
                raise ValueError("qualified legacy dependency changed: "+relative)
        self.archive = zipfile.ZipFile(archive)
        if self.archive.testzip() is not None:
            raise ValueError("legacy archive CRC failure")
        self.results = self.report["results"]
        self.corpus = load_source("corpus")
        self.chapters, self.source = self.corpus.load_book(alice, protocol["legacy"]["alice_sha256"])
        with np.load(io.BytesIO(self.archive.read("private_science_results/PRIVATE_TRAIN_POOL.npz")), allow_pickle=False) as pool:
            self.x, self.y = pool["inputs"], pool["targets"]
        if list(self.x.shape) != protocol["legacy"]["pool"] or self.x.shape != self.y.shape:
            raise ValueError("frozen pool shape changed")
        for value, name in ((self.x, "input_array_sha256"), (self.y, "target_array_sha256")):
            if value.dtype.kind not in "iu" or array_digest(value.astype("<i8")) != self.results["train_pool"][name]:
                raise ValueError("frozen pool identity changed: "+name)
        reproduced = self.corpus.sample_batch(self.chapters, self.corpus.SPLITS["train"],
                                             np.random.default_rng(30001), 512, 32)
        if not all(np.array_equal(a, b) for a, b in zip((self.x, self.y), reproduced)):
            raise ValueError("archived pool does not reproduce from locked chapters and seed")

    def state(self, arm, seed):
        receipt = next(row for row in self.results["runs"] if row["arm"] == arm and row["seed"] == seed)
        data = self.archive.read(f"private_science_results/{arm}_{seed}.pt")
        if hashlib.sha256(data).hexdigest() != receipt["checkpoint_sha256"]:
            raise ValueError("legacy checkpoint hash changed")
        return torch.load(io.BytesIO(data), map_location="cpu", weights_only=True), receipt

    def model(self, arm, seed):
        state, receipt = self.state(arm, seed)
        torch.manual_seed(seed)
        model = IntegratedHX(width=8)
        model.load_state_dict(state, strict=True)
        model.eval().requires_grad_(False)
        return model, receipt

    def batches(self, split):
        if split == "train":
            return ((self.x[i:i+8], self.y[i:i+8]) for i in range(0, len(self.x), 8))
        return self.corpus.evaluation_batches(self.chapters, self.corpus.SPLITS[split], 8, 32)


def external_batches(body):
    values = np.frombuffer(body, dtype=np.uint8).astype(np.int64)
    windows = (len(values)-1)//32
    for start in range(0, windows, 8):
        offsets = np.arange(start, min(start+8, windows))*32
        indices = offsets[:, None]+np.arange(32)
        yield values[indices], values[indices+1]
    tail = windows*32
    if tail < len(values)-1:
        yield values[tail:-1][None, :], values[tail+1:][None, :]


@torch.no_grad()
def features(model, batches):
    began = time.perf_counter()
    raw, labels = collect_raw(model, batches)
    hidden = normalize(model, raw).numpy()
    y = labels.numpy()
    return (hidden, y), dict(seconds=time.perf_counter()-began, target_bytes=len(y),
        feature_sha256=array_digest(hidden), label_sha256=array_digest(y.astype("<i8")),
        cache_bytes=hidden.nbytes+y.nbytes)


def evaluate(field, cache, alpha, *, ridge=0.):
    hidden, labels = cache
    metrics = Metrics()
    raw_loss = correction = 0.
    floor = 1.
    largest_mass_error = 0.
    for start in range(0, len(labels), 2048):
        y = labels[start:start+2048]
        scores = hidden[start:start+2048]@field.T
        p = probabilities(scores, alpha)
        projected = (p-alpha/256)/(1-alpha)
        metrics.add(torch.from_numpy(np.log(p)), torch.from_numpy(y))
        raw_loss += float(np.sum(scores*scores)-2*scores[np.arange(len(y)), y].sum()+len(y))
        correction += float(np.sum((scores-projected)**2))
        floor = min(floor, float(p.min()))
        largest_mass_error = max(largest_mass_error, float(np.max(np.abs(p.sum(1)-1))))
    result = metrics.result()
    result.pop("centered_log_probability_mse")
    result.update(raw_probability_brier=raw_loss/len(labels),
        regularized_raw_objective=raw_loss/len(labels)+ridge*float(np.sum(field[:, :-1]**2)),
        mean_projection_correction_squared_l2=correction/len(labels),
        minimum_probability=floor, maximum_probability_mass_error=largest_mass_error)
    return result


def evaluate_logits(field, cache):
    hidden, labels = cache
    metrics = Metrics()
    for start in range(0, len(labels), 2048):
        metrics.add(torch.from_numpy(hidden[start:start+2048]@field.T),
                    torch.from_numpy(labels[start:start+2048]))
    return metrics.result()


def save_field(output, name, field):
    began = time.perf_counter()
    path = output/(name+".npz")
    if path.exists():
        raise FileExistsError(path)
    np.savez_compressed(path, field=field)
    return dict(filename=path.name, sha256=digest(path), bytes=path.stat().st_size,
        field_array_sha256=array_digest(field), serialization_seconds=time.perf_counter()-began)
