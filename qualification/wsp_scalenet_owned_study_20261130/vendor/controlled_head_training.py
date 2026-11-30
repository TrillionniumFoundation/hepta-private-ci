"""Controlled CPU head training with the original source-defined loss body."""
import hashlib
import time
import types
import numpy as np
import affine_readout as R

OBJECTIVE_SEGMENT = dict(bytes=192, sha256="3bef856170ed2f91412303308224a9a0e0d000f753a7291f09d3d1f54328e098")


def cpu_objective(original, definition):
    import torch
    from torch.nn import functional as F
    if (not isinstance(original, types.FunctionType) or original.__name__ != "objective"
            or original.__closure__ is not None or original.__defaults__ is not None
            or definition["name"] != "objective" or definition["kind"] != "FunctionDef"
            or definition["definition_segment"] != OBJECTIVE_SEGMENT
            or original.__globals__.get("torch") is not torch
            or original.__globals__.get("F") is not F):
        raise ValueError("original source-defined objective and exact definition record")
    globals_copy = dict(original.__globals__)
    globals_copy["dev"] = torch.device("cpu")
    bound = types.FunctionType(original.__code__, globals_copy, original.__name__)
    if bound.__code__ is not original.__code__:
        raise ValueError("unchanged original objective code")
    return bound


def digest(array):
    return hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def run_trial(features, centers, heads, *, objective, objective_definition,
              group, seed, budget, emit, prefix, work):
    """512 fixed AdamW updates; emit0/32/128/512. All fitting uses TRAIN only."""
    import torch
    from torch.nn import functional as F
    if work or prefix or group not in ("centers_only", "heads_only", "centers_and_heads") or type(seed) is not int or seed not in (0, 1, 2):
        raise ValueError("fresh fixed group/seed; no hidden continuation")
    _, c, a = R.inputs(features, centers, heads)
    if c.shape != (3, 64) or a.shape != (3, 16, 64) or any(x.shape != (2048, 64) for x in features):
        raise ValueError("same2048 paired TRAIN features and original readout")
    if torch.get_num_threads() != 1:
        raise ValueError("one owned CPU training thread")
    loss_fn = cpu_objective(objective, objective_definition)
    original_pins = [digest(x) for x in [*features, centers, heads]]
    original_rng = torch.get_rng_state().clone()
    started_cpu, started_wall = time.process_time(), time.monotonic()
    work.update(steps_started=0, optimizer_updates=0, gradient_calls_attempted=0,
        gradient_calls_completed=0, head_forward_calls_attempted=0,
        head_forward_calls_completed=0, head_rows_attempted=0, head_rows_completed=0,
        objective_calls_attempted=0, objective_calls_completed=0,
        score_matrix_entries_completed=0, directional_ce_entries_completed=0,
        clipping_calls_completed=0, emitted_steps=[], last_loss=None,
        encoder_forwards=0, encoder_gradients=0, group=group, seed=seed,
        training_device="cpu", training_threads=1, complete=False,
        original_loss_code_reused=True, original_source_authenticated_here=False,
        original_full_training_trajectory_reproduced=False, cpu_loss_device_override=True)
    try:
        budget()
        z = [torch.from_numpy(np.array(x, dtype="<f4", copy=True)) for x in features]
        c = torch.from_numpy(c.astype("<f4"))
        a = torch.from_numpy(a.astype("<f4"))
        parameters = []
        if group != "heads_only":
            c = torch.nn.Parameter(c); parameters.append(c)
        if group != "centers_only":
            a = torch.nn.Parameter(a); parameters.append(a)
        optimizer = torch.optim.AdamW(parameters, lr=.002, betas=(.9, .999),
            eps=1e-8, weight_decay=.01, foreach=False)
        rng = np.random.default_rng(seed)
        def snapshot(step):
            candidate = R.stored(c.detach().numpy(), a.detach().numpy())
            record = dict(step=step, candidate=candidate,
                work=dict(work, emitted_steps=[*work["emitted_steps"], step]))
            prefix.append(record)
            with torch.no_grad():
                emit(record)
            work["emitted_steps"].append(step)
            budget()
        snapshot(0)
        with torch.enable_grad():
            for step in range(1, 513):
                budget()
                if (step-1) % 32 == 0:
                    permutation = rng.permutation(2048)
                offset = ((step-1) % 32)*64
                ix = torch.from_numpy(permutation[offset:offset+64])
                work["steps_started"] += 1
                optimizer.zero_grad(set_to_none=True)
                output = []
                for j, x in enumerate(z):
                    work["head_forward_calls_attempted"] += 1
                    work["head_rows_attempted"] += len(ix)
                    output.append(F.normalize(F.linear(x[ix]-c[j], a[j]), dim=1, eps=1e-7))
                    work["head_forward_calls_completed"] += 1
                    work["head_rows_completed"] += len(ix)
                    budget()
                work["objective_calls_attempted"] += 1
                loss = loss_fn(output)
                work["objective_calls_completed"] += 1
                work["score_matrix_entries_completed"] += 3*len(ix)**2
                work["directional_ce_entries_completed"] += 6*len(ix)**2
                if not torch.isfinite(loss):
                    raise ValueError("nonfinite original contrastive loss")
                work["last_loss"] = float(loss.detach())
                work["gradient_calls_attempted"] += 1
                loss.backward()
                work["gradient_calls_completed"] += 1
                torch.nn.utils.clip_grad_norm_(parameters, 1., error_if_nonfinite=True, foreach=False)
                work["clipping_calls_completed"] += 1
                optimizer.step()
                work["optimizer_updates"] += 1
                if step in (32, 128, 512):
                    snapshot(step)
        if [digest(x) for x in [*features, centers, heads]] != original_pins:
            raise ValueError("original input cache or parameters changed")
        if not torch.equal(torch.get_rng_state(), original_rng):
            raise ValueError("CPU head trial unexpectedly changed global RNG")
        budget()
        work["complete"] = True
    finally:
        torch.set_rng_state(original_rng)
        work["global_cpu_rng_restored"] = torch.equal(torch.get_rng_state(), original_rng)
        work["body_cpu_seconds"] = time.process_time()-started_cpu
        work["body_wall_seconds"] = time.monotonic()-started_wall
        work["cost_scope"] = "After input/profile checks; whole owned process remains externally required."
    return dict(work)
