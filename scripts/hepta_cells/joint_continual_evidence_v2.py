"""Immutable panels, fit-artifact seals and explicit clocks for the v2 study."""

import hashlib
import json
import os
from pathlib import Path
import threading
import time

import numpy as np

from .component_types import digest
from .joint_continual_selection_v2 import POLICIES
from .joint_continual_support import save_pair
from .population_closure import write_json


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def clock():
    return dict(
        perf_counter_ns=time.perf_counter_ns(),
        process_time_ns=time.process_time_ns(),
        thread_time_ns=time.thread_time_ns(),
        pid=os.getpid(),
        thread_id=threading.get_ident(),
    )


def elapsed(start):
    end = clock()
    return dict(
        start=start,
        end=end,
        wall_seconds=(end["perf_counter_ns"] - start["perf_counter_ns"]) / 1e9,
        process_cpu_seconds=(end["process_time_ns"] - start["process_time_ns"]) / 1e9,
        thread_cpu_seconds=(end["thread_time_ns"] - start["thread_time_ns"]) / 1e9,
    )


def clock_sources():
    return dict(
        measured={
            name: vars(time.get_clock_info(name))
            for name in ("perf_counter", "process_time", "thread_time")
        },
        feedback="integer logical tick, independent of runtime timing",
        cpu_scope="process CPU includes all threads; overlapping case/arm process-clock spans must not be summed; thread CPU belongs to the recording thread",
    )


def validate_protocol(p):
    expected = dict(
        schema="hepta.joint-continual-protocol.v2",
        base_protocol_sha256="50ea4363fcfb9e059dfb97b38608e7b234e1615d89547257a9aec09e0ea423d4",
        development_seeds=[2026121931, 2026121932],
        confirmation_seeds=list(range(2026121941, 2026121949)),
        arms=list(POLICIES),
        primary_comparison="joint_minus_enumeration",
        enumeration_tie_break=["gate_nll", "changed_component_count", "mask_integer"],
        correlations=[-0.6, 0.0, 0.6],
        confirmation_families=["source_gaussian", "shifted_laplace"],
        phases=[0, 1, 2, 0],
        batches_per_phase=3,
        feedback_delay_batches=2,
        flush_pending_feedback=False,
        episode_length=6,
        hidden_dim=6,
        warmup_rows=64,
        train_rows=24,
        gate_rows=32,
        confirmation_rows=64,
        warmup_steps=64,
        mem_steps=8,
        pred_steps=8,
        mem_learning_rate=0.1,
        pred_learning_rate=0.01,
        gradient_clip=5.0,
        old_task_tolerance_nll=0.02,
        minimum_gate_improvement=1e-12,
    )
    if any(type(p.get(k)) is not type(v) or p[k] != v for k, v in expected.items()):
        raise ValueError("v2 protocol differs from the predeclared design")


class PanelArchive:
    def __init__(self, root, p, stage):
        if stage not in ("fit", "postseal"):
            raise ValueError("unknown panel retention stage")
        self.root, self.p, self.stage = Path(root), p, stage
        self.root.mkdir(parents=True, exist_ok=False)
        self.records = {}

    def retain(self, name, data, *, logical_tick, arm, sealed_sha256=None):
        if not name or any(
            c not in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in name
        ):
            raise ValueError("panel name must be a bounded local leaf")
        labelled = data["labels"] is not None
        if self.stage == "postseal" and not sealed_sha256:
            raise ValueError("post-seal labels require the all-model seal identity")
        if data["role"] == "confirmation" and self.stage != "postseal":
            raise ValueError("confirmation data cannot enter fit artifacts")
        if labelled and data["role"] in ("train", "gate"):
            deadline = data["batch"] + self.p["feedback_delay_batches"]
            if (
                data["clock"] is None
                or data["clock"] < deadline
                or logical_tick < deadline
            ):
                raise ValueError("retained label precedes the feedback deadline")
        arrays = {
            key: np.asarray(data[key])
            for key in ("features", "episodes", "labels")
            if data[key] is not None
        }
        if any(not np.isfinite(value).all() for value in arrays.values()):
            raise ValueError("nonfinite retained panel")
        array_records = {
            key: dict(
                shape=list(value.shape),
                dtype=str(value.dtype),
                sha256=hashlib.sha256(
                    np.ascontiguousarray(value).tobytes()
                ).hexdigest(),
            )
            for key, value in arrays.items()
        }
        metadata = {key: data[key] for key in ("role", "task", "batch", "clock")}
        content_digest = digest(dict(metadata=metadata, arrays=array_records))
        use = dict(
            arm=arm,
            logical_tick=logical_tick,
            clock=clock(),
            sealed_sha256=sealed_sha256,
        )
        if name in self.records:
            record = self.records[name]
            if (
                record["content_digest"] != content_digest
                or sha(self.root / record["file"]) != record["sha256"]
            ):
                raise ValueError("shared retained panel changed between uses")
            record["uses"].append(use)
        else:
            path = self.root / (name + ".npz")
            with path.open("xb") as stream:
                np.savez_compressed(stream, **arrays)
                stream.flush()
                os.fsync(stream.fileno())
            record = dict(
                name=name,
                file=path.name,
                sha256=sha(path),
                content_digest=content_digest,
                arrays=array_records,
                metadata=metadata,
                labelled=labelled,
                stage=self.stage,
                uses=[use],
            )
            self.records[name] = record
        return dict(name=name, sha256=record["sha256"], content_digest=content_digest)

    def finish(self, expected_names):
        if set(self.records) != set(expected_names):
            raise ValueError("retained panel set is incomplete or unexpected")
        path = self.root / "INDEX.json"
        write_json(
            path,
            dict(
                schema="hepta.joint-panels.v2",
                stage=self.stage,
                clock_sources=clock_sources(),
                panels=[self.records[k] for k in sorted(self.records)],
            ),
        )
        return dict(file=str(path), sha256=sha(path), count=len(self.records))


def save_model_pair(root, name, pair):
    row = save_pair(root, name, pair)
    row["mem_checkpoint_sha256"] = sha(Path(root) / (name + "-mem.npz"))
    return row


def seal_fit(root):
    root = Path(root)
    if any(p.stat().st_size for p in root.rglob("*.sqlite-wal")):
        raise ValueError("fit owner still has an uncollected WAL")
    files = [
        dict(
            path=str(path.relative_to(root)),
            sha256=sha(path),
            bytes=path.stat().st_size,
        )
        for path in sorted(root.rglob("*"))
        if path.is_file()
    ]
    write_json(
        root / "FIT_EVIDENCE.json",
        dict(schema="hepta.joint-fit-artifacts.v2", files=files),
    )
    return sha(root / "FIT_EVIDENCE.json")


def verify_fit(case):
    root = case["root"]
    if sha(root / "FIT_EVIDENCE.json") != case["fit_evidence_sha256"]:
        raise ValueError("fit evidence seal differs")
    rows = json.loads((root / "FIT_EVIDENCE.json").read_text())["files"]
    names = [r["path"] for r in rows]
    if not names or len(set(names)) != len(names):
        raise ValueError("empty or duplicated fit artifact manifest")
    for row in rows:
        path = (root / row["path"]).resolve()
        if (
            not path.is_relative_to(root.resolve())
            or path.stat().st_size != row["bytes"]
            or sha(path) != row["sha256"]
        ):
            raise ValueError("sealed fit artifact differs: " + row["path"])


def aggregate(reports, seeds, correlations, p):
    expected = {
        (seed, p["correlations"][rho]) for seed in seeds for rho in correlations
    }
    keys = [(r["seed"], r["correlation"]) for r in reports]
    if len(keys) != len(expected) or set(keys) != expected:
        raise ValueError("confirmation case set is incomplete or duplicated")
    if any(set(r["arms"]) != set(POLICIES) for r in reports):
        raise ValueError("confirmation arm set differs")
    result = []
    for seed in seeds:
        values = {
            arm: float(
                np.mean(
                    [
                        r["arms"][arm]["primary_nll"]
                        for r in reports
                        if r["seed"] == seed
                    ]
                )
            )
            for arm in POLICIES
        }
        if not np.isfinite(list(values.values())).all():
            raise ValueError("nonfinite primary score")
        result.append(
            dict(
                seed=seed,
                arms=values,
                joint_minus_enumeration=values["joint"] - values["enumeration"],
                joint_minus_sequential=values["joint"] - values["sequential"],
                enumeration_minus_sequential=values["enumeration"]
                - values["sequential"],
            )
        )
    return result
