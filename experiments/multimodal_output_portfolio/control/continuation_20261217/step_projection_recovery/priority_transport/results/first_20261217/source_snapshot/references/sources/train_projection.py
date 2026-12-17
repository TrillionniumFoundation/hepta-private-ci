"""One prospective trajectory; all heldout evaluation lives in the runner."""
import time
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F


def train_one(ctx, seed, mode, arm):
    c, h, b, s = ctx.c, ctx.h, ctx.b, ctx.s
    key = f"{seed}_{mode}_{arm}"
    model, auxiliary = ctx.load_model(seed, mode), ctx.new_auxiliary(seed)
    model.train()
    auxiliary.train()
    for name, parameter in model.named_parameters():
        parameter.requires_grad_(c.generator_trainable(name))
    generator_named = [(name, p) for name, p in model.named_parameters() if p.requires_grad]
    frozen_names = {name for name, p in model.named_parameters() if not p.requires_grad}
    named = [("generator." + name, p) for name, p in generator_named]
    named += [("auxiliary." + name, p) for name, p in auxiliary.named_parameters()]
    parameters = [p for _, p in named]
    if sum(p.numel() for p in parameters) != c.TRAINABLE_PARAMETERS:
        raise AssertionError("trainable parameter count mismatch")
    frozen_sha = h.state_hash(model.state_dict(), frozen_names)
    shadow = s.ShadowAdamW(parameters, c.OPTIMIZER, c.CLIP_NORM, [name for name, _ in named])
    diagnostic_model = ctx.load_model(seed, mode).eval()
    diagnostic_auxiliary = nn.Linear(12, 12).to(ctx.device).eval()
    diagnostic_model.requires_grad_(False)
    diagnostic_auxiliary.requires_grad_(False)
    diagnostic_named = dict(diagnostic_model.named_parameters())
    diagnostic_parameters = [diagnostic_named[name] for name, _ in generator_named]
    diagnostic_parameters += list(diagnostic_auxiliary.parameters())
    meter = h.ReachableMeter(generator=model, auxiliary=auxiliary,
                             diagnostic_generator=diagnostic_model,
                             diagnostic_auxiliary=diagnostic_auxiliary)
    ctx.meters.append(meter)
    record = {"key": key, "seed": seed, "mode": mode, "arm": arm,
              "complete": False, "selection_complete": False,
              "trainable_names": [name for name, _ in named],
              "frozen_generator_names": sorted(frozen_names),
              "trainable_parameters": c.TRAINABLE_PARAMETERS,
              "initial_generator_sha256": h.state_hash(model.state_dict()),
              "initial_auxiliary_sha256": h.state_hash(auxiliary.state_dict()),
              "frozen_parameter_sha256": frozen_sha,
              "applied_candidate": c.APPLY[arm]}
    candidates, trace, witnesses, diagnostic_rows = {}, [], {}, {}
    ctx.result["runs"].append(record)

    def retain(epoch):
        candidates[str(epoch)] = {
            "generator": h.cpu_tree(model.state_dict()),
            "auxiliary": h.cpu_tree(auxiliary.state_dict()),
            "generator_sha256": h.state_hash(model.state_dict()),
            "auxiliary_sha256": h.state_hash(auxiliary.state_dict())}

    def retain_outputs(prefix, state, logits, targets, truth, indices):
        primitive = b.losses(state[2], targets)
        q = (-primitive).exp()
        values = {"root_z": state[0][0], "aux_logits": logits,
                  "losses": primitive, "utility": .55 * q.mean(1) + .45 * q.prod(1),
                  "factors": truth, "indices": indices}
        values.update({f"prediction_{m}": value for m, value in enumerate(state[2])})
        for name, value in values.items():
            a = h.asarray(value).copy()
            if not np.isfinite(a).all():
                raise ArithmeticError("nonfinite finite-step output")
            diagnostic_rows[prefix + "__" + name] = a

    retain(0)
    b.sync(ctx.device)
    started, cpu_started = time.perf_counter(), time.process_time()
    try:
        step = 0
        for epoch in range(1, c.EPOCHS + 1):
            for begin in range(0, c.SPLITS["train"][0], c.BATCH):
                ctx.guard()
                step += 1
                idx = torch.tensor(ctx.permutations[seed][epoch - 1][begin:begin + c.BATCH],
                                   dtype=torch.long, device=ctx.device)
                xs, ys = [x[idx] for x in ctx.train[0]], [y[idx] for y in ctx.train[1]]
                truth = ctx.train[2][idx]
                before_counts = meter.snap()
                state = model.initial(xs)
                primitive = b.losses(state[2], ys)
                q = (-primitive).exp()
                utility = .55 * q.mean(1) + .45 * q.prod(1)
                primary_loss = (1 - utility).mean()
                logits = auxiliary(state[0][0]).reshape(-1, 3, 4)
                auxiliary_loss = F.cross_entropy(logits.reshape(-1, 4), truth.reshape(-1))
                if not bool(torch.isfinite(primary_loss + auxiliary_loss)):
                    raise ArithmeticError("nonfinite training loss")
                g = torch.autograd.grad(primary_loss + 0 * auxiliary_loss, parameters,
                                        retain_graph=True, allow_unused=False)
                ha = torch.autograd.grad(auxiliary_loss, parameters, allow_unused=True)
                if step == 1:
                    record["gradient_masks"] = {
                        name: {"native_non_none": gp is not None,
                               "auxiliary_non_none": hp is not None}
                        for (name, _), gp, hp in zip(named, g, ha)}
                    if any((hp is None) != name.startswith("generator.heads.")
                           for (name, _), hp in zip(named, ha)):
                        raise AssertionError("auxiliary backward active-set mismatch")
                    actual = b.difference(before_counts, meter.snap())
                    expected = {"forward_dense_macs": c.BATCH * 10512,
                                "training_dense_macs": c.BATCH * c.TRAIN_REQUEST_MAC,
                                "linear_calls": 19}
                    record["first_batch_reached_cost"] = actual
                    if actual != expected:
                        raise AssertionError("decomposed backward cost mismatch")
                is_diagnostic = step in c.DIAGNOSTIC_STEPS
                if is_diagnostic:
                    witness = {"before_parameters": s.flat(parameters, torch.float32).cpu(),
                               "native_gradient": [value.detach().cpu().clone() for value in g],
                               "auxiliary_gradient": [None if value is None else value.detach().cpu().clone()
                                                       for value in ha],
                               "shadow_before": h.cpu_tree(shadow.state_dict())}
                proposals, audit = shadow.candidates(g, ha, c.LAMBDA)
                if is_diagnostic:
                    prefix = f"s{step:04d}"
                    with torch.no_grad():
                        retain_outputs(prefix + "_before", state, logits, ys, truth, idx)
                        for kind, vector in proposals.items():
                            for p, value in zip(diagnostic_parameters, s.split(vector, diagnostic_parameters)):
                                p.copy_(value)
                            diagnostic_state = diagnostic_model.initial(xs)
                            diagnostic_logits = diagnostic_auxiliary(diagnostic_state[0][0]).reshape(-1, 3, 4)
                            retain_outputs(prefix + "_" + kind, diagnostic_state,
                                           diagnostic_logits, ys, truth, idx)
                    witness.update(candidates={k: v.detach().cpu().clone() for k, v in proposals.items()},
                                   shadow_after=h.cpu_tree(shadow.state_dict()), audit=audit)
                    witnesses[str(step)] = witness
                shadow.apply(proposals[c.APPLY[arm]])
                audit.update(epoch=epoch, batch=begin // c.BATCH, applied=c.APPLY[arm],
                             primary_loss=float(primary_loss.detach()),
                             auxiliary_loss=float(auxiliary_loss.detach()),
                             mean_utility=float(utility.detach().mean()),
                             primitive_losses=h.asarray(primitive.detach().mean(0)).tolist())
                trace.append(audit)
                if not bool(torch.isfinite(s.flat(parameters)).all()):
                    raise ArithmeticError("nonfinite actual parameter")
            if epoch in c.CANDIDATES:
                retain(epoch)
        if step != 320 or len(trace) != 320 or shadow.steps != 320:
            raise AssertionError("actual/shadow update count mismatch")
        if h.state_hash(model.state_dict(), frozen_names) != frozen_sha:
            raise AssertionError("frozen generator parameters changed")
        if set(candidates) != {str(e) for e in c.CANDIDATES} or set(witnesses) != {str(e) for e in c.DIAGNOSTIC_STEPS}:
            raise AssertionError("missing candidate or finite-step witness")
        expected_forward = (c.SPLITS["train"][0] * c.EPOCHS
                            + 3 * len(c.DIAGNOSTIC_STEPS) * c.BATCH) * 10512
        counts = meter.snap()
        if counts != {"forward_dense_macs": expected_forward,
                      "training_dense_macs": c.SPLITS["train"][0] * c.EPOCHS * c.TRAIN_REQUEST_MAC,
                      "linear_calls": 19 * (320 + 3 * len(c.DIAGNOSTIC_STEPS))}:
            raise AssertionError("trajectory actual cost disagrees with protocol")
        record.update(complete=True, actual_updates=step, shadow_adamw_steps=2 * step,
                      final_generator_sha256=h.state_hash(model.state_dict()),
                      final_auxiliary_sha256=h.state_hash(auxiliary.state_dict()))
    finally:
        b.sync(ctx.device)
        record.update(elapsed_seconds=time.perf_counter() - started,
                      cpu_process_seconds=time.process_time() - cpu_started,
                      actual_updates_completed=len(trace), hook_ledger=meter.report())
        weights_path = ctx.output / f"weights_{key}.pt"
        torch.save({"candidates": candidates, "current_generator": h.cpu_tree(model.state_dict()),
                    "current_auxiliary": h.cpu_tree(auxiliary.state_dict()),
                    "shadow_final": h.cpu_tree(shadow.state_dict()),
                    "contract_sha256": ctx.result["contract_sha256"],
                    "source_manifest_sha256": ctx.result["source_manifest_sha256"]}, weights_path)
        witness_path = ctx.output / f"step_witnesses_{key}.pt"
        torch.save({"names": [name for name, _ in named], "witnesses": witnesses}, witness_path)
        diagnostic_path = ctx.output / f"finite_step_raw_{key}.npz"
        np.savez_compressed(diagnostic_path, **diagnostic_rows)
        trace_path = ctx.output / f"training_{key}.json"
        h.save(trace_path, {"complete": record["complete"], "rows": trace})
        record.update(weights=h.file_record(weights_path), witnesses=h.file_record(witness_path),
                      finite_step_raw=h.file_record(diagnostic_path), trace=h.file_record(trace_path))
        meter.remove()
    return record
