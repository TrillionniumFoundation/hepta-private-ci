"""Evaluate an authenticated readout through its original functions and caches.

This helper owns no provider, files, source authority or scientific selection.
It temporarily applies four F32 tensors, calls the supplied original functions,
and restores the complete original model even when evaluation fails.
"""
import hashlib
import inspect
import json
import math
import types
import time
import numpy as np
import torch

EDIT_NAMES = ("center", "head.0.weight", "head.1.weight", "head.2.weight")
EDIT_SHAPES = ((3, 64), (16, 64), (16, 64), (16, 64))
PROPOSAL_BYTES = 13056
ROLES = (("it", 0, 2), ("ti", 2, 0), ("ia", 0, 1),
         ("ai", 1, 0), ("at", 1, 2), ("ta", 2, 1))


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def words(value):
    if (not isinstance(value, torch.Tensor) or value.dtype != torch.float32
            or value.layout != torch.strided or not value.is_contiguous()):
        raise ValueError("contiguous F32 words required")
    array = value.detach().cpu().numpy()
    if array.dtype != np.dtype("<f4") or not np.isfinite(array).all():
        raise ValueError("finite little-endian F32 words required")
    return array.tobytes(order="C")


def layout():
    result = {"proj": (692, 64), "center": (3, 64), "pos": (8, 346)}
    for j, width in enumerate((48, 48, 7)):
        result.update({f"maps.{j}.weight": (346, width), f"maps.{j}.bias": (346,),
                       f"head.{j}.weight": (16, 64)})
    for j in range(2):
        result.update({f"cells.{j}.{k}": (12,) for k in ("at", "edges", "equity", "loss", "reset")})
        for k in ("inp", "fb"):
            result.update({f"cells.{j}.{k}.weight": (692, 346),
                           f"cells.{j}.{k}.bias": (692,)})
    return result


def state_pins(net, tick=None):
    state = net.state_dict(keep_vars=True)
    expected = layout()
    if set(state) != set(expected):
        raise ValueError("complete thirty-tensor model required")
    result = {}
    for name in sorted(state):
        if tuple(state[name].shape) != expected[name]:
            raise ValueError("original tensor shape")
        if tick is not None:
            tick("state_tensor_reads_attempted")
        raw = words(state[name])
        result[name] = dict(shape=list(expected[name]), **pin(raw))
        if tick is not None:
            tick("state_tensor_reads_completed", check=False)
            tick("state_words_read", len(raw)//4)
    if sum(p["bytes"] for p in result.values()) != 4190448:
        raise ValueError("original 1047612 F32 words")
    return result


def indices(value):
    if isinstance(value, np.ndarray):
        if (value.dtype != np.dtype("<i8") or value.ndim != 1
                or value.size == 0 or np.any(value < 0)):
            raise ValueError("nonempty original NumPy int64 indices")
        return torch.from_numpy(np.ascontiguousarray(value))
    if (not isinstance(value, torch.Tensor) or value.dtype != torch.int64
            or value.ndim != 1 or value.numel() == 0 or (value < 0).any().item()):
        raise ValueError("nonempty original int64 indices")
    return value.detach().cpu().contiguous()


def function(namespace, name):
    value = namespace[name]
    original = inspect.unwrap(value)
    if not callable(value) or getattr(original, "__globals__", None) is not namespace:
        raise ValueError("original function must retain its authenticated namespace")
    return value


def evaluate(net, namespace, caches, sets, original_state_pins, proposal, work,
             budget=lambda: None):
    """Return original six-direction outputs or a failure with restored state.

    Each cache has indices:int64[Nj] (NumPy or Torch) and features:float32[Nj,64].
    Their order must equal sets. No index sorting or encoder fallback is allowed.
    Proposal bytes are center, head0, head1, head2, all contiguous little-endian
    F32. None means KEEP. External source and panel authority remain the caller's.
    """
    cpu_start, wall_start = time.process_time(), time.monotonic()
    if (type(work) is not dict or any(type(v) is not int or v < 0 for v in work.values())):
        raise ValueError("mutable nonnegative integer external cost ledger required")
    start_work = dict(work)
    def tick(name, amount=1, check=True):
        work[name] = work.get(name, 0) + amount
        if check:
            budget()
    tick("head_evaluations_attempted", check=False)
    saved = targets = original_rank = None
    old_feat = None
    had_feat = False
    hooks = []
    feat_installed = False
    proposal_pin = None
    errors = []
    cache_before = []
    source_functions = {}
    restored = feat_restored = rank_restored = cache_unchanged = None
    pre_pins = trial_pins = final_pins = None
    result = None
    matrix_records = []
    try:
        budget()
        if (type(namespace) is not dict or type(net) is not namespace["ScaleNet"]
                or net.training or any(m.training for m in net.modules())
                or "forward" in net.__dict__ or net._forward_hooks or net._forward_pre_hooks):
            raise ValueError("unmodified original eval-mode forward required")
        source_functions = {name: function(namespace, name) for name in ("collect", "rank", "six")}
        pre_pins = state_pins(net, tick)
        tick("whole_state_word_checks", 1047612)
        if pre_pins != original_state_pins:
            raise ValueError("complete original model word commitments")
        targets = net.state_dict(keep_vars=True)
        saved = {name: value.detach().clone() for name, value in targets.items()}
        tick("state_words_snapshotted", 1047612)
        requires_grad = {name: value.requires_grad for name, value in targets.items()}
        device = targets["center"].device
        if (type(caches) not in (list, tuple) or len(caches) != 3
                or type(sets) not in (list, tuple) or len(sets) != 3):
            raise ValueError("three ordered caches and original index sets")
        ids = []
        for j in range(3):
            if set(caches[j]) != {"indices", "features"}:
                raise ValueError("complete cache indices and features only")
            expected = indices(sets[j])
            actual = indices(caches[j]["indices"])
            feature = caches[j]["features"]
            if (not torch.equal(actual, expected) or feature.device != device
                    or tuple(feature.shape) != (len(expected), 64)):
                raise ValueError("cache view identity, row order or device")
            raw = words(feature)
            ids.append(expected.clone())
            cache_before.append(dict(indices=pin(actual.numpy().tobytes()), features=pin(raw)))
            tick("cached_feature_words_checked", feature.numel())
        counts = [len(v) for v in ids]
        if counts[1] != counts[2] or any(n % counts[0] for n in counts[1:]):
            raise ValueError("original paired-panel view cardinalities")
        if proposal is not None:
            if type(proposal) is not bytes or len(proposal) != PROPOSAL_BYTES:
                raise ValueError("one complete 13056-byte readout proposal")
            proposal_pin = pin(proposal)
            values = np.frombuffer(proposal, dtype="<f4")
            if not np.isfinite(values).all():
                raise ValueError("finite proposal words")
            at = 0
            with torch.no_grad():
                for name, shape in zip(EDIT_NAMES, EDIT_SHAPES):
                    size = math.prod(shape)
                    update = torch.from_numpy(values[at:at+size].copy().reshape(shape)).to(device)
                    targets[name].copy_(update)
                    at += size
                    tick("proposal_tensor_writes_completed", check=False)
            tick("proposal_words_written", 3264)
        trial_pins = state_pins(net, tick)
        tick("whole_state_word_checks", 1047612)
        if proposal is not None:
            offset = 0
            for name, shape in zip(EDIT_NAMES, EDIT_SHAPES):
                extent = math.prod(shape)*4
                expected = dict(shape=list(shape), **pin(proposal[offset:offset+extent]))
                if trial_pins[name] != expected:
                    raise ValueError("proposal tensor words changed before forward")
                offset += extent
            tick("proposal_tensor_word_bindings_completed", 4)
        if any(trial_pins[n] != pre_pins[n] for n in pre_pins if n not in EDIT_NAMES):
            raise ValueError("proposal changed a protected model tensor")
        if proposal is None and trial_pins != pre_pins:
            raise ValueError("KEEP changed model words")
        cursor = [0, 0, 0]
        pending = None
        next_view = 0
        def pre_hook(module, args):
            nonlocal pending, next_view
            tick("cached_head_calls_attempted")
            if len(args) != 2:
                raise ValueError("original forward two-argument call")
            j, selected = args
            if type(j) is not int or not 0 <= j < 3 or j != next_view or pending is not None:
                raise ValueError("original collect view order")
            selected = indices(selected)
            start = cursor[j]
            stop = start + len(selected)
            if (len(selected) != min(32, counts[j]-start)
                    or not torch.equal(selected, ids[j][start:stop])):
                raise ValueError("original ordered batch32 indices")
            pending = (j, start, stop)
            tick("cached_head_rows_attempted", len(selected))
        def cached_feat(instance, j, selected):
            nonlocal pending
            if pending is None or pending[0] != j:
                raise ValueError("head must call the guarded cache once")
            _, start, stop = pending
            if cursor[j] != start or not torch.equal(indices(selected), ids[j][start:stop]):
                raise ValueError("cache read order")
            cursor[j] = stop
            tick("cached_feature_calls_completed")
            tick("cached_feature_rows_returned", stop-start)
            return caches[j]["features"][start:stop]
        def post_hook(module, args, output):
            nonlocal pending, next_view
            if pending is None:
                raise ValueError("missing cache read")
            j, start, stop = pending
            if cursor[j] != stop or tuple(output.shape) != (stop-start, 16):
                raise ValueError("original head output shape")
            words(output)
            tick("head_output_words_checked", output.numel())
            pending = None
            if stop == counts[j]:
                next_view += 1
            tick("cached_head_calls_completed", check=False)
            tick("cached_head_rows_completed", stop-start)
        had_feat = "feat" in net.__dict__
        old_feat = net.__dict__.get("feat")
        net.feat = types.MethodType(cached_feat, net)
        feat_installed = True
        hooks.append(net.register_forward_pre_hook(pre_hook))
        hooks.append(net.register_forward_hook(post_hook))
        tick("original_collect_calls_attempted")
        with torch.no_grad():
            embeddings = source_functions["collect"](net, sets, True)
        tick("original_collect_calls_completed")
        if cursor != counts or pending is not None or next_view != 3 or len(embeddings) != 3:
            raise ValueError("complete original collected rows")
        for j, v in enumerate(embeddings):
            if tuple(v.shape) != (counts[j], 16):
                raise ValueError("complete embedding extent")
            words(v)
        original_rank = namespace["rank"]
        def counted_rank(q, g, role, n):
            i = len(matrix_records)
            if (i >= 6 or (role, q is embeddings[ROLES[i][1]], g is embeddings[ROLES[i][2]], n)
                    != (ROLES[i][0], True, True, counts[0])):
                raise ValueError("original six directional call identity")
            row = dict(role=role, query_rows=len(q), gallery_rows=len(g),
                score_entries_requested=len(q)*len(g), completed=False,
                incomplete_matrix_work_unknown=True)
            matrix_records.append(row)
            tick("original_rank_calls_attempted")
            tick("score_entries_requested", row["score_entries_requested"])
            output = original_rank(q, g, role, n)
            if (not isinstance(output, np.ndarray) or output.shape != (n, 4)
                    or output.dtype != np.dtype("<f8") or not np.isfinite(output).all()):
                raise ValueError("original direction result")
            row.update(completed=True, incomplete_matrix_work_unknown=False)
            tick("original_rank_calls_completed", check=False)
            tick("score_entries_completed", row["score_entries_requested"])
            return output
        namespace["rank"] = counted_rank
        tick("original_six_calls_attempted")
        with torch.no_grad():
            metrics, directions = source_functions["six"](embeddings)
        tick("original_six_calls_completed")
        if len(matrix_records) != 6 or set(directions) != {r[0] for r in ROLES}:
            raise ValueError("complete six original directions")
        json.dumps(metrics, allow_nan=False)
        if state_pins(net, tick) != trial_pins:
            raise ValueError("evaluation changed model words")
        tick("whole_state_word_checks", 1047612)
        result = dict(metrics=metrics, directions=directions, embeddings=embeddings)
    except Exception as exc:
        errors.append(dict(phase="evaluation", type=type(exc).__name__, message=str(exc)[:256]))
    finally:
        for hook in hooks:
            try:
                hook.remove()
            except Exception as exc:
                errors.append(dict(phase="hook_restore", type=type(exc).__name__))
        if feat_installed:
            try:
                if had_feat:
                    net.feat = old_feat
                elif "feat" in net.__dict__:
                    del net.feat
                feat_restored = (("feat" in net.__dict__) == had_feat
                    and (not had_feat or net.__dict__["feat"] is old_feat))
            except Exception as exc:
                errors.append(dict(phase="feat_restore", type=type(exc).__name__))
                feat_restored = False
        if original_rank is not None:
            namespace["rank"] = original_rank
            rank_restored = namespace["rank"] is original_rank
        if saved is not None:
            try:
                current = net.state_dict(keep_vars=True)
                if set(current) != set(targets) or any(current[n] is not targets[n] for n in targets):
                    raise ValueError("model tensor identities changed")
                with torch.no_grad():
                    for name, value in targets.items():
                        value.copy_(saved[name])
                        value.requires_grad_(requires_grad[name])
                        tick("state_tensor_restores_completed", check=False)
                final_pins = state_pins(net, lambda name, amount=1, check=True: tick(name, amount, check=False))
                tick("restored_state_word_checks", 1047612, check=False)
                restored = final_pins == pre_pins
            except Exception as exc:
                restored = False
                errors.append(dict(phase="state_restore", type=type(exc).__name__, message=str(exc)[:256]))
        if len(cache_before) == 3:
            try:
                after = [dict(indices=pin(indices(c["indices"]).numpy().tobytes()),
                              features=pin(words(c["features"]))) for c in caches]
                cache_unchanged = after == cache_before
                if not cache_unchanged:
                    raise ValueError("read-only feature cache changed")
            except Exception as exc:
                cache_unchanged = False
                errors.append(dict(phase="cache_check", type=type(exc).__name__))
    good = (not errors and result is not None and restored is True
            and feat_restored is True and rank_restored is True and cache_unchanged is True)
    tick("head_evaluations_completed" if good else "head_evaluations_failed", check=False)
    receipt = dict(schema="hepta-cached-head-evaluation-v1", status="COMPLETED" if good else "FAILED",
        proposal=proposal_pin, proposal_supplied=proposal is not None, errors=errors,
        before_state=pre_pins, evaluated_state=trial_pins, restored_state=final_pins,
        all_state_restored=restored, instance_feat_restored=feat_restored,
        namespace_rank_restored=rank_restored, cache_unchanged=cache_unchanged,
        caches=cache_before, score_matrices=matrix_records,
        encoder_calls=0, parameters_written_to_original_files=0, optimizer_calls=0,
        original_source_authority_checked_here=False, original_panel_semantics_checked_here=False,
        external_numeric_profile_checked_here=False, external_owner_checked_here=False,
        elapsed_cpu_seconds=time.process_time()-cpu_start, elapsed_wall_seconds=time.monotonic()-wall_start,
        timing_scope="Function entry through restoration and cache checks; imports and outer packaging excluded.",
        rank_budget_is_not_preemptive=True,
        work={k: work[k]-start_work.get(k, 0) for k in work if work[k] != start_work.get(k, 0)})
    return dict(receipt=receipt, result=result if good else None)
