"""Retain original metric returns without changing their numerical expressions.

The caller authenticates source, arrays, model, owner and the synchronous sink.
An emit acknowledgment is not an external durability or study-success receipt.
"""
from contextlib import contextmanager
from functools import wraps
import hashlib
import inspect
import time
import numpy as np

_ACTIVE = "_hepta_owned_metrics_active"
ROLES = (("it", 0, 2), ("ti", 2, 0), ("ia", 0, 1),
         ("ai", 1, 0), ("at", 1, 2), ("ta", 2, 1))


def bump(work, key, amount=1):
    old = work.get(key, 0)
    if type(old) is not int or old < 0:
        raise ValueError("nonnegative integer metric work counter")
    work[key] = old + amount


def original(namespace, name):
    value = namespace[name]
    base = inspect.unwrap(value)
    if not callable(value) or getattr(base, "__globals__", None) is not namespace:
        raise ValueError("source function must retain its authenticated namespace")
    return value


def array_pin(array):
    raw = array.tobytes(order="C")
    return dict(shape=list(array.shape), dtype=array.dtype.str, bytes=len(raw),
                sha256=hashlib.sha256(raw).hexdigest())


def embedding_copy(value, work):
    import torch
    if not isinstance(value, torch.Tensor) or value.dtype != torch.float32 or value.ndim != 2 or value.shape[1] != 16:
        raise ValueError("original two-dimensional F32 embedding")
    view = value.detach().cpu().contiguous().numpy()
    copy = np.array(view, dtype="<f4", order="C", copy=True)
    if copy.tobytes() != view.tobytes():
        raise ValueError("complete embedding words")
    bump(work, "metric_embedding_words_copied", copy.size)
    copy.flags.writeable = False
    return copy


@contextmanager
def retain_outputs(namespace, work, emit, budget):
    """Wrap collect/rank exactly once; yield caller-visible failure-prefix audit.

    Other reviewed wrappers may temporarily wrap these functions and restore them
    before exit. A second retain_outputs in the same namespace is rejected before
    any source call. Each wrapper returns the exact original object, not a copy.
    """
    if type(namespace) is not dict or type(work) is not dict or _ACTIVE in namespace:
        raise ValueError("fresh nonnested original metric namespace")
    saved = {key: original(namespace, key) for key in ("collect", "rank")}
    start_cpu, start_wall = time.process_time(), time.monotonic()
    token = object()
    audit = dict(prefix=[], matrices=[], namespace_restored=False,
                 completed=False, sink_ack_is_durability_proof=False)

    def publish(kind, record, acknowledged=None):
        audit["prefix"].append(dict(kind=kind, record=record))
        bump(work, "metric_emit_attempted")
        emit(kind, record)
        bump(work, "metric_emit_completed")
        if acknowledged is not None:
            acknowledged["emit_acknowledged"] = True
        budget()

    @wraps(saved["collect"])
    def collect(*args, **kwargs):
        budget(); bump(work, "metric_collect_calls_attempted")
        result = saved["collect"](*args, **kwargs)
        bump(work, "metric_collect_calls_returned")
        if not isinstance(result, (list, tuple)) or len(result) != 3:
            raise ValueError("complete original three-view collect return")
        arrays = [embedding_copy(x, work) for x in result]
        publish("COLLECT_RETURN", dict(embeddings=arrays, pins=[array_pin(x) for x in arrays]))
        if any(not np.isfinite(x).all() for x in arrays):
            raise ValueError("nonfinite original embedding retained")
        return result

    @wraps(saved["rank"])
    def rank(q, g, role, n):
        if type(role) is not str or type(n) is not int or n < 1:
            raise ValueError("original rank role and image count")
        budget()
        row = dict(role=role, query_rows=len(q), gallery_rows=len(g), image_rows=n,
                   score_entries_requested=len(q)*len(g), original_call_returned=False,
                   completed=False, opaque_partial_matrix_work=True, emit_acknowledged=False)
        audit["matrices"].append(row)
        bump(work, "metric_rank_calls_attempted")
        bump(work, "metric_score_entries_requested", row["score_entries_requested"])
        bump(work, "metric_rank_calls_opaque")
        result = saved["rank"](q, g, role, n)
        row["original_call_returned"] = True
        bump(work, "metric_rank_calls_returned")
        if not isinstance(result, np.ndarray) or result.dtype != np.dtype("<f8") or result.shape != (n, 4):
            raise ValueError("original F64 image-by-four rank return")
        copy = np.array(result, dtype="<f8", order="C", copy=True)
        if copy.tobytes() != result.tobytes(order="C"):
            raise ValueError("complete original rank words")
        copy.flags.writeable = False
        row.update(completed=True, opaque_partial_matrix_work=False, output=array_pin(copy))
        work["metric_rank_calls_opaque"] -= 1
        bump(work, "metric_rank_calls_completed")
        bump(work, "metric_score_entries_completed", row["score_entries_requested"])
        publish("RANK_RETURN", dict(matrix=dict(row), values=copy, pin=row["output"]), row)
        if not np.isfinite(copy).all():
            raise ValueError("nonfinite original rank retained")
        return result

    namespace[_ACTIVE] = token
    namespace.update(collect=collect, rank=rank)
    try:
        yield audit
        audit["completed"] = True
    finally:
        expected = namespace.get("collect") is collect and namespace.get("rank") is rank and namespace.get(_ACTIVE) is token
        namespace.update(saved)
        namespace.pop(_ACTIVE, None)
        audit["namespace_unchanged_before_restore"] = expected
        audit["namespace_restored"] = all(namespace.get(k) is v for k, v in saved.items()) and _ACTIVE not in namespace
        audit["body_cpu_seconds"] = time.process_time()-start_cpu
        audit["body_wall_seconds"] = time.monotonic()-start_wall
        if not expected or not audit["namespace_restored"]:
            audit["completed"] = False
            raise RuntimeError("original metric namespace changed or failed to restore")


def index_view(value, torch):
    if isinstance(value, np.ndarray) and value.dtype == np.dtype("<i8") and value.ndim == 1:
        return np.ascontiguousarray(value)
    if isinstance(value, torch.Tensor) and value.dtype == torch.int64 and value.ndim == 1:
        return value.detach().cpu().contiguous().numpy()
    raise ValueError("original NumPy/Torch int64 index vector")


def evaluate_full(net, namespace, sets, work, emit, budget):
    """Original collect -> six with actual encoder/head counters and raw sinks.

    Existing model hooks are preserved: fullBP's snapshot phase must suspend its
    training hooks. This helper owns no selection, filesystem or execution right.
    """
    import torch
    if torch.is_grad_enabled() or any(m.training for m in net.modules()):
        raise ValueError("outer eval/no-grad required")
    if len(sets) != 3 or _ACTIVE in namespace:
        raise ValueError("three original views and nonnested full evaluation")
    expected = [index_view(x, torch).copy() for x in sets]
    if any(not 1 <= len(x) <= 65536 for x in expected):
        raise ValueError("bounded original view rows")
    six = original(namespace, "six")
    old_feat = net.feat
    had_feat, raw_feat = "feat" in vars(net), vars(net).get("feat")
    modes = [(m, bool(m.training)) for m in net.modules()]
    offsets = [0, 0, 0]; pending = None; next_view = 0

    def tap(j, selected):
        if pending is None or j != pending["view"] or pending["seen"]:
            raise ValueError("one source feat per original forward")
        pending["seen"] = True
        if index_view(selected, torch).tobytes() != pending["indices"]:
            raise ValueError("source feat indices changed")
        bump(work, "metric_encoder_calls_attempted"); bump(work, "metric_encoder_rows_attempted", len(selected))
        value = old_feat(j, selected)
        bump(work, "metric_encoder_calls_completed"); bump(work, "metric_encoder_rows_completed", len(selected))
        if not isinstance(value, torch.Tensor) or value.dtype != torch.float32 or value.shape != (len(selected), 64):
            raise ValueError("original F32 feature shape")
        budget()
        bump(work, "metric_head_calls_attempted"); bump(work, "metric_head_rows_attempted", len(selected))
        return value

    class Calls:
        def __getattr__(self, name): return getattr(net, name)
        def __call__(self, j, selected):
            nonlocal pending, next_view
            budget()
            if type(j) is not int or j != next_view or not 0 <= j < 3 or pending is not None:
                raise ValueError("original sequential collect calls")
            stop = offsets[j] + min(32, len(expected[j])-offsets[j])
            if isinstance(selected, np.ndarray) != isinstance(sets[j], np.ndarray) or index_view(selected, torch).tobytes() != expected[j][offsets[j]:stop].tobytes() or stop == offsets[j]:
                raise ValueError("original same-container ordered32 batch")
            pending = dict(view=j, seen=False, indices=index_view(selected, torch).tobytes())
            bump(work, "metric_network_calls_attempted")
            try:
                output = net(j, selected)
                bump(work, "metric_network_calls_completed")
                if not pending["seen"] or output.shape != (len(selected), 16):
                    raise ValueError("original complete head output")
                bump(work, "metric_head_calls_completed"); bump(work, "metric_head_rows_completed", len(selected))
                offsets[j] = stop
                if stop == len(expected[j]): next_view += 1
                budget()
                return output
            finally:
                pending = None

    try:
        with retain_outputs(namespace, work, emit, budget) as audit:
            net.feat = tap
            embeddings = namespace["collect"](Calls(), sets, True)
            if offsets != [len(x) for x in expected] or next_view != 3:
                raise ValueError("complete original collect row coverage")
            bump(work, "metric_six_calls_attempted")
            metrics, directions = six(embeddings)
            bump(work, "metric_six_calls_completed")
            if len(audit["matrices"]) != 6 or [x["role"] for x in audit["matrices"]] != [x[0] for x in ROLES]:
                raise ValueError("original complete six-direction order")
            if any(index_view(x, torch).tobytes() != old.tobytes() for x, old in zip(sets, expected)):
                raise ValueError("original index sets mutated")
    finally:
        if had_feat: net.feat = raw_feat
        elif "feat" in vars(net): delattr(net, "feat")
        mode_same = all(bool(m.training) == old for m, old in modes)
        for m, old in modes: m.training = old
        if not mode_same or ("feat" in vars(net)) != had_feat or (had_feat and vars(net)["feat"] is not raw_feat):
            raise RuntimeError("original full-evaluation method/mode restoration")
    budget()
    return dict(metrics=metrics, directions=directions, embeddings=embeddings, audit=audit)
