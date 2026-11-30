"""Capture original collect/forward returns, then replay its readout from exact caches.

The caller authenticates model/collect/preprocessing and supplies the original
eval/no-grad numerical environment. No training mode or grad mode is changed.
This module does not grant model, dataset, source or execution-owner authority.
"""
import hashlib
import time
import numpy as np


def charge(work, name, count=1):
    work[name] = work.get(name, 0) + count


def words(value, torch, work):
    if not isinstance(value, torch.Tensor) or value.dtype != torch.float32 or value.ndim != 2:
        raise ValueError("original two-dimensional F32 tensor required")
    source = value.detach().cpu().contiguous().numpy()
    if source.dtype != np.dtype("<f4") or not np.isfinite(source).all():
        raise ValueError("finite little-endian F32 cache words")
    copied = np.array(source, dtype="<f4", order="C", copy=True)
    if copied.tobytes() != source.tobytes():
        raise ValueError("complete cache word copy differs")
    charge(work, "cache_copy_bytes_verified", copied.nbytes)
    copied.flags.writeable = False
    return copied


def identity(array):
    raw = array.tobytes(order="C")
    return dict(shape=list(array.shape), dtype=array.dtype.str, bytes=len(raw),
                sha256=hashlib.sha256(raw).hexdigest())



def index_view(value, torch):
    if isinstance(value,np.ndarray) and value.dtype==np.dtype("<i8") and value.ndim==1:
        return np.ascontiguousarray(value)
    if isinstance(value,torch.Tensor) and value.dtype==torch.int64 and value.ndim==1:
        return value.detach().cpu().contiguous().numpy()
    raise ValueError("original NumPy <i8 array or Torch int64 index vector")


def cache_and_replay(model, sets, collect, *, work, prefix, emit, budget):
    """Call the original collect(net, sets, True) exactly twice.

    The first call keeps the original feat return and stock forward. The second
    supplies the copied feature words to that same stock forward. Every complete
    feature/embedding return is copied and emitted before advancing the chunk.
    emit is a trusted synchronous sink; callback return is not durability proof.
    prefix belongs to the caller and preserves copied returns after exceptions.
    """
    import torch
    if work or prefix:
        raise ValueError("fresh cache phase; no hidden continuation")
    if model.training or torch.is_grad_enabled():
        raise ValueError("outer-owned eval/no-grad environment required")
    if len(sets) != 3:
        raise ValueError("three original one-dimensional int64 index sets")
    expected = [index_view(x,torch).copy() for x in sets]
    lengths = [len(x) for x in sets]
    if any(not 1 <= n <= 65536 for n in lengths):
        raise ValueError("three independently bounded original view index sets")
    if (tuple(model.center.shape) != (3, 64) or model.center.dtype != torch.float32 or len(model.head) != 3
            or any(tuple(h.weight.shape) != (16, 64) or h.weight.dtype != torch.float32 for h in model.head)):
        raise ValueError("original three-view 64-to-16 model")
    index_pins = [identity(x) for x in expected]
    captured = [[] for _ in range(3)]
    embedded = [[] for _ in range(3)]
    started_cpu, started_wall = time.process_time(), time.monotonic()
    work.update(feature_calls_attempted=0, feature_calls_completed=0,
                feature_rows_attempted=0, feature_rows_completed=0,
                stock_head_calls_attempted=0, stock_head_calls_completed=0,
                stock_head_rows_attempted=0, stock_head_rows_completed=0,
                replay_head_calls_attempted=0, replay_head_calls_completed=0,
                replay_head_rows_attempted=0, replay_head_rows_completed=0,
                feature_cache_reads_completed=0, original_collect_calls_attempted=0,
                original_collect_calls_completed=0, model_call_attempts=0,
                model_call_completions=0, cache_copy_bytes_verified=0,
                sink_calls_attempted=0, sink_calls_completed=0,
                encoder_gradient_calls=0, optimizer_updates=0,
                actual_source_authority_checked_here=False, complete=False,
                numerical_environment=dict(training=bool(model.training), grad_enabled=bool(torch.is_grad_enabled()),
                    autocast_cpu=bool(torch.is_autocast_enabled("cpu")), autocast_cuda=bool(torch.is_autocast_enabled("cuda"))),
                body_cost_scope="After imports/index validation/copies through feat restoration; outer whole-process cost required")
    had_instance_feat = "feat" in vars(model)
    saved_instance_feat = vars(model).get("feat")
    original_feat = model.feat
    original_forward = model.forward
    active = None
    offsets = [0, 0, 0]
    phase = "capture"

    def publish(kind, j, offset, array):
        record = dict(kind=kind, phase=phase, view=j, row_start=offset,
                      row_end=offset+len(array), tensor=array, pin=identity(array))
        prefix.append(record)
        charge(work, "sink_calls_attempted")
        emit(record, dict(work))
        charge(work, "sink_calls_completed")
        budget()

    def tap(j, idx):
        if active is None or j != active["view"] or active["feat_seen"]:
            raise ValueError("one original feat return per stock forward")
        active["feat_seen"] = True
        count = len(idx)
        if phase == "capture":
            charge(work, "feature_calls_attempted")
            charge(work, "feature_rows_attempted", count)
            z = original_feat(j, idx)
            charge(work, "feature_calls_completed")
            charge(work, "feature_rows_completed", count)
            array = words(z, torch, work)
            if array.shape != (count, 64):
                raise ValueError("original feature shape")
            captured[j].append(dict(array=array, device=z.device, offset=active["offset"]))
            publish("FEATURE_RETURN", j, active["offset"], array)
        else:
            item = captured[j][active["chunk"]]
            if item["offset"] != active["offset"]:
                raise ValueError("original feature chunk order")
            z = torch.from_numpy(np.array(item["array"], copy=True)).to(item["device"])
            if words(z, torch, work).tobytes() != item["array"].tobytes():
                raise ValueError("device feature restore changed words")
            charge(work, "feature_cache_reads_completed")
        family = "stock" if phase == "capture" else "replay"
        charge(work, family+"_head_calls_attempted")
        charge(work, family+"_head_rows_attempted", count)
        return z

    class OriginalCalls:
        def __getattr__(self, name):
            return getattr(model, name)

        def __call__(self, j, idx):
            nonlocal active
            budget()
            if type(j) is not int or not 0 <= j < 3 or active is not None:
                raise ValueError("original nonrecursive view call")
            if isinstance(idx,np.ndarray) != isinstance(sets[j],np.ndarray):
                raise ValueError("original index container type changed")
            offset = offsets[j]
            count = min(32, lengths[j]-offset)
            got = index_view(idx,torch)
            if count <= 0 or len(idx) != count or got.tobytes() != expected[j][offset:offset+count].tobytes():
                raise ValueError("original ordered32 chunk differs")
            active = dict(view=j, offset=offset, chunk=offset//32, feat_seen=False)
            charge(work, "model_call_attempts")
            try:
                result = model(j, idx)
                charge(work, "model_call_completions")
                if not active["feat_seen"]:
                    raise ValueError("stock forward did not consume one feature")
                family = "stock" if phase == "capture" else "replay"
                charge(work, family+"_head_calls_completed")
                charge(work, family+"_head_rows_completed", count)
                array = words(result, torch, work)
                if array.shape != (count, 16):
                    raise ValueError("original embedding shape")
                if phase == "capture":
                    embedded[j].append(array)
                elif array.tobytes() != embedded[j][offset//32].tobytes():
                    raise ValueError("same32 original head replay differs by F32 word")
                publish("EMBEDDING_RETURN", j, offset, array)
                offsets[j] += count
                return result
            finally:
                active = None

    try:
        model.feat = tap
        for current in ("capture", "replay"):
            phase = current
            offsets[:] = [0, 0, 0]
            charge(work, "original_collect_calls_attempted")
            output = collect(OriginalCalls(), sets, True)
            charge(work, "original_collect_calls_completed")
            if offsets != lengths or not isinstance(output, (list, tuple)) or len(output) != 3:
                raise ValueError("complete original collect result")
            for j, result in enumerate(output):
                array = words(result, torch, work)
                expected_words = np.concatenate(embedded[j], axis=0)
                if array.shape != (lengths[j], 16) or array.tobytes() != expected_words.tobytes():
                    raise ValueError("original collect concatenation changed words")
            budget()
        for x, old in zip(sets, index_pins):
            if identity(index_view(x,torch)) != old:
                raise ValueError("original indices mutated during cache")
        features = [np.concatenate([x["array"] for x in view], axis=0) for view in captured]
        embeddings = [np.concatenate(view, axis=0) for view in embedded]
        for j, array in enumerate(features):
            if array.tobytes() != b"".join(x["array"].tobytes() for x in captured[j]):
                raise ValueError("complete feature-cache concatenation differs")
            array.flags.writeable = False
            embeddings[j].flags.writeable = False
        features_pins = [identity(x) for x in features]
        embeddings_pins = [identity(x) for x in embeddings]
        if model.training or torch.is_grad_enabled():
            raise ValueError("outer eval/no-grad environment changed")
        if getattr(model.forward, "__func__", model.forward) is not getattr(original_forward, "__func__", original_forward):
            raise ValueError("original forward identity changed")
        budget()
    finally:
        if had_instance_feat:
            model.feat = saved_instance_feat
        else:
            delattr(model, "feat")
        work["body_cpu_seconds"] = time.process_time()-started_cpu
        work["body_wall_seconds"] = time.monotonic()-started_wall
        work["feat_attribute_restored"] = ("feat" in vars(model)) == had_instance_feat and (
            not had_instance_feat or vars(model)["feat"] is saved_instance_feat)
    if not work["feat_attribute_restored"]:
        raise ValueError("original feat attribute restoration")
    budget()
    work["complete"] = True
    return dict(features=features, embeddings=embeddings, indices=index_pins, view_rows=lengths,
                features_pins=features_pins, embeddings_pins=embeddings_pins,
                same_chunk32_original_head_bit_parity=True,
                source_and_checkpoint_authenticated_here=False,
                callback_ack_is_durability_proof=False, work=dict(work))
