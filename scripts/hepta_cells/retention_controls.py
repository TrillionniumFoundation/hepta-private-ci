"""Strong task-conditioned and retrieval controls for a numeric mechanism study."""

import copy
import hashlib
import json
import math
import os
from pathlib import Path

import numpy as np

from .semantic import LocalHead, _digest


TASKS = ("A", "B", "C")


def panel(seed, condition, task, split, *, rows, width=12):
    """Generate explicitly synthetic, disjoint source groups with observed routes.

    Tasks have either a shared linear law or three orthogonal linear laws. This
    tests factor capacity/interference; it is not semantic language learning.
    """
    if condition not in ("shared", "conflict") or task not in TASKS:
        raise ValueError("known condition and task required")
    if split not in ("train", "development", "confirmation"):
        raise ValueError("explicit data role required")
    if type(seed) is not int or not 0 <= seed < 2**32 or not 3 <= width <= 128:
        raise ValueError("bounded seed and feature width required")
    if type(rows) is not int or not 1 <= rows <= 4096:
        raise ValueError("bounded source-group count required")
    law_rng = np.random.default_rng(np.random.SeedSequence([seed, 5179]))
    laws, _ = np.linalg.qr(law_rng.normal(size=(width, 3)))
    identity = f"numeric-linear-v1:{seed}:{condition}:{task}:{split}"
    raw = hashlib.sha256(identity.encode()).digest()
    rng = np.random.default_rng(int.from_bytes(raw[:8], "big"))
    x = rng.normal(size=(rows, width))
    y = (
        x @ laws[:, :1]
        if condition == "shared"
        else x @ laws[:, TASKS.index(task) : TASKS.index(task) + 1]
    )
    keys = [hashlib.sha256(f"{identity}:{i}".encode()).hexdigest() for i in range(rows)]
    return dict(
        task=task,
        features=x,
        targets=y,
        keys=keys,
        synthetic=True,
        identity=identity,
        feature_identity="explicit-numeric-identity-v1",
    )


class Monolith:
    """One task-conditioned matrix with the same function class as split rank-1 heads.

    Every task observes its route. The matrix has width*task_count+task_count
    parameters; factored experts have task_count redundant scale parameters.
    This stronger baseline is not penalized with dummy parameters or dense calls.
    """

    def __init__(self, width, tasks=TASKS):
        self.tasks = tuple(tasks)
        self.weights = np.zeros((width, len(tasks)), dtype=np.float64)
        self.bias = np.zeros(len(tasks), dtype=np.float64)
        self.steps = np.zeros(len(tasks), dtype=np.int64)

    def head(self, task):
        index = self.tasks.index(task)
        return LocalHead(
            self.weights[:, index : index + 1], self.bias[index : index + 1]
        )

    def register_task(self, task, *, owner_task, layout="shared"):
        if task in self.tasks or owner_task not in self.tasks or len(self.tasks) >= 32:
            raise ValueError("new bounded observed context and existing owner required")
        result = copy.deepcopy(self)
        result.tasks += (task,)
        result.weights = np.column_stack((self.weights, np.zeros(len(self.weights))))
        result.bias = np.append(self.bias, 0.0)
        result.steps = np.append(self.steps, np.int64(0))
        return result

    @property
    def digest(self):
        return _digest(
            "hepta.retention-monolith.v1",
            self.tasks,
            self.weights.tobytes(),
            self.bias.tobytes(),
            self.steps.tobytes(),
        )

    @property
    def parameters(self):
        return self.weights.size + self.bias.size

    def step(self, task, features, targets, rate):
        head = self.head(task)
        error = head.predict(features) - targets
        updated = head.gradient_step(features, 2 * error / error.size, rate)
        result = copy.deepcopy(self)
        index = self.tasks.index(task)
        result.weights[:, index : index + 1] = updated.first
        result.bias[index : index + 1] = updated.bias
        result.steps[index] += 1
        cost = int(len(features) * head.first.size)
        return result, dict(
            forward_mac=cost, gradient_mac=cost, losses=[float(np.mean(error * error))]
        )

    def checkpoint(self, directory, *, cursor, plan_sha256):
        root = Path(directory)
        root.mkdir(exist_ok=False)
        statement = dict(
            schema="hepta.retention-monolith.v1",
            tasks=self.tasks,
            weights=self.weights.tolist(),
            bias=self.bias.tolist(),
            steps=self.steps.tolist(),
            cursor=cursor,
            plan_sha256=plan_sha256,
            bank_digest=self.digest,
        )
        raw = json.dumps(statement, sort_keys=True, allow_nan=False).encode()
        with (root / "manifest.json").open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        return hashlib.sha256(raw).hexdigest()

    @classmethod
    def restore(cls, directory, *, manifest_sha256, plan_sha256):
        raw = (Path(directory) / "manifest.json").read_bytes()
        if len(raw) > 1048576 or hashlib.sha256(raw).hexdigest() != manifest_sha256:
            raise ValueError("monolith manifest differs")
        data = json.loads(raw)
        if (
            data["schema"] != "hepta.retention-monolith.v1"
            or data["plan_sha256"] != plan_sha256
        ):
            raise ValueError("monolith schema or plan differs")
        result = cls(len(data["weights"]), tuple(data["tasks"]))
        for name in ("weights", "bias", "steps"):
            target = getattr(result, name)
            values = np.asarray(data[name], dtype=target.dtype)
            if values.shape != target.shape or not np.isfinite(values).all():
                raise ValueError("monolith state differs")
            setattr(result, name, values)
        if result.digest != data["bank_digest"]:
            raise ValueError("monolith checkpoint digest differs")
        return result, data["cursor"]


def tokens(features):
    """Fixed numeric quantization for lexical lookup, never a learned encoder."""
    return tuple(
        f"f{i}={int(np.clip(np.rint(v * 2), -9, 9))}" for i, v in enumerate(features)
    )


class Retrieval:
    """Exact KV, conventional BM25, or numeric nearest-record lookup by visible task."""

    def __init__(self, method):
        if method not in ("exact_kv", "bm25", "nearest_record"):
            raise ValueError("unknown retrieval control")
        self.method, self.records = method, {}

    def admit(self, data):
        task = data["task"]
        if task in self.records:
            raise ValueError("training records are admitted once per task")
        self.records[task] = dict(
            keys=list(data["keys"]),
            features=data["features"].copy(),
            targets=data["targets"].copy(),
        )

    def predict(self, data):
        record = self.records[data["task"]]
        lookup = {key: i for i, key in enumerate(record["keys"])}
        output, covered = [], []
        documents = [set(tokens(row)) for row in record["features"]]
        frequency = {
            word: sum(word in doc for doc in documents)
            for word in set().union(*documents)
        }
        for key, row in zip(data["keys"], data["features"]):
            index = lookup.get(key)
            if index is None and self.method == "nearest_record":
                index = int(np.argmin(np.sum((record["features"] - row) ** 2, axis=1)))
            elif index is None and self.method == "bm25":
                query = set(tokens(row))
                # All documents contain one token per feature: tf=1 and equal length.
                # Hence the k1=1.2, b=.75 BM25 term-frequency multiplier is exactly 1.
                scores = [
                    sum(
                        math.log(
                            1
                            + (len(documents) - frequency[w] + 0.5)
                            / (frequency[w] + 0.5)
                        )
                        for w in query & doc
                    )
                    for doc in documents
                ]
                index = int(np.argmax(scores))
            covered.append(index is not None)
            output.append(0.0 if index is None else float(record["targets"][index, 0]))
        return np.asarray(output)[:, None], np.asarray(covered)

    @property
    def stored_bytes(self):
        return sum(
            r["features"].nbytes
            + r["targets"].nbytes
            + sum(len(k.encode()) for k in r["keys"])
            for r in self.records.values()
        )
