"""Bounded engineering checks, with no checkpoint training or heldout data."""
import time
import torch
from torch import nn
from torch.nn import functional as F


def run(base, helper, config, surgery, device):
    started = time.perf_counter()
    records = {"complete": False, "device": str(device), "toy_adamw": [],
               "projection_cases": [], "graph_checks": [],
               "scope": "engineering fixtures only; no scientific dataset/checkpoint"}
    settings = dict(config.OPTIMIZER)
    for chosen in ("primary", "mixed"):
        actual = [nn.Parameter(torch.tensor([.3, -.8, 1.1], device=device)),
                  nn.Parameter(torch.tensor([.2], device=device))]
        reference = [nn.Parameter(p.detach().clone()) for p in actual]
        shadow = surgery.ShadowAdamW(actual, settings, config.CLIP_NORM, ["generator.x", "generator.heads.x"])
        optimizer = torch.optim.AdamW(reference, **settings)
        for step in range(1, 5):
            g = [p.detach() * (.2 * step) + (.1 - step * .03) for p in actual]
            h = [actual[0].detach().flip(0) * 2, None]
            ref_grad = g if chosen == "primary" else [g[0] + .25 * h[0], g[1]]
            optimizer.zero_grad(set_to_none=True)
            for p, grad in zip(reference, ref_grad):
                p.grad = grad.clone()
            nn.utils.clip_grad_norm_(reference, 1, error_if_nonfinite=True, foreach=False)
            optimizer.step()
            candidates, audit = shadow.candidates(g, h, .25)
            shadow.apply(candidates[chosen])
            if not all(torch.equal(p, q) for p, q in zip(actual, reference)):
                raise AssertionError("shadow candidate differs from ordinary AdamW control")
            for p, q in zip(shadow.shadow[chosen], reference):
                left, right = shadow.optimizers[chosen].state[p], optimizer.state[q]
                if set(left) != set(right) or any(not torch.equal(left[k], right[k]) for k in left):
                    raise AssertionError("shadow moments/counter differ from native Torch AdamW")
            if audit["projected_extra_linearized_loss"] > 0:
                raise AssertionError("projection certificate failed")
        records["toy_adamw"].append({"applied": chosen, "steps": 4, "parameter_and_state_exact": True})
    none_parameter = nn.Parameter(torch.tensor([2.], device=device))
    zero_parameter = nn.Parameter(torch.tensor([2.], device=device))
    optimizer = torch.optim.AdamW([none_parameter, zero_parameter], lr=.1, weight_decay=.1,
                                  foreach=False, amsgrad=False)
    none_parameter.grad = None
    zero_parameter.grad = torch.zeros_like(zero_parameter)
    optimizer.step()
    if float(none_parameter.detach()) != 2 or not float(zero_parameter.detach()) < 2:
        raise AssertionError("None/zero decay distinction failed")
    if none_parameter in optimizer.state or zero_parameter not in optimizer.state:
        raise AssertionError("None/zero optimizer-state distinction failed")
    records["none_zero_semantics"] = {"none_skipped_decay_and_state": True,
                                      "zero_received_decay_and_state": True}
    # Explicit positive conflict makes projection-branch coverage deterministic.
    p = torch.tensor([1., 2., 3.], device=device)
    m = torch.tensor([2., 4., 8.], device=device)
    g = torch.tensor([1., 0., 0.], dtype=torch.float64, device=device)
    out, audit = surgery.project(p, m, g)
    if not torch.equal(out, torch.tensor([1., 4., 8.], device=device)):
        raise AssertionError("known half-space projection mismatch")
    records["projection_cases"].append({"case": "known_positive_conflict", **audit})
    gen = torch.Generator(device="cpu").manual_seed(950317)
    for dimension, scale, zero in ((3, 1., False), (37, 1., False), (10396, 1., False),
                                    (10396, 1e-20, False), (10396, 1., True)):
        p = torch.randn(dimension, generator=gen).to(device)
        m = (p + .003 * torch.randn(dimension, generator=gen).to(device)).float()
        g = torch.randn(dimension, generator=gen).to(device).double() * scale
        if zero:
            g.zero_()
        out, audit = surgery.project(p, m, g)
        actual_residual = torch.dot(g, out.double() - p.double())
        if float(actual_residual) > 0 or not bool(torch.isfinite(out).all()):
            raise AssertionError("rounded-candidate certificate failed")
        if zero and not torch.equal(out, m):
            raise AssertionError("zero-gradient projection changed mixed candidate")
        records["projection_cases"].append({"dimension": dimension, "gradient_scale": scale,
                                             "zero_gradient": zero, **audit})
    for mode in config.MODES:
        torch.manual_seed(950411)
        model = base.Generator(12, mode).to(device)
        auxiliary = nn.Linear(12, 12).to(device)
        for name, p in model.named_parameters():
            p.requires_grad_(config.generator_trainable(name))
        named = [("generator." + name, p) for name, p in model.named_parameters() if p.requires_grad]
        named += [("auxiliary." + name, p) for name, p in auxiliary.named_parameters()]
        parameters = [p for _, p in named]
        x = [torch.randn(4, d, device=device) for d in config.DIMS]
        token = torch.tensor([[0, 1, 2, 3], [1, 2, 3, 6], [2, 3, 0, 5], [3, 0, 1, 4]], device=device)
        y = [F.one_hot(token, 8).reshape(4, 32).float()]
        y += [torch.zeros(4, d, device=device) for d in config.DIMS[1:]]
        meter = helper.ReachableMeter(generator=model, auxiliary=auxiliary)
        state = model.initial(x)
        p = (1 - base.utility(state[2], y)).mean()
        logits = auxiliary(state[0][0]).reshape(-1, 3, 4)
        a = F.cross_entropy(logits.reshape(-1, 4), token[:, :3].reshape(-1))
        g = torch.autograd.grad(p + 0 * a, parameters, retain_graph=True)
        h = torch.autograd.grad(a, parameters, allow_unused=True)
        if any((value is None) != name.startswith("generator.heads.")
               for (name, _), value in zip(named, h)):
            raise AssertionError("auxiliary graph reaches unexpected parameter set")
        if any(bool(value.count_nonzero()) for (name, _), value in zip(named, g)
               if name.startswith("auxiliary.")):
            raise AssertionError("connected zero-CE native gradient is not zero")
        first = meter.snap()
        if first != {"forward_dense_macs": 4 * 10512,
                     "training_dense_macs": 4 * 34128, "linear_calls": 19}:
            raise AssertionError("actual two-backward Linear ledger mismatch")
        second = model.initial(x)
        pp = (1 - base.utility(second[2], y)).mean()
        aa = F.cross_entropy(auxiliary(second[0][0]).reshape(-1, 4), token[:, :3].reshape(-1))
        combined = torch.autograd.grad(pp + .25 * aa, parameters)
        decomposed = [gp + .25 * (torch.zeros_like(par) if hp is None else hp)
                      for par, gp, hp in zip(parameters, g, h)]
        difference = max(float((left - right).abs().max()) for left, right in zip(combined, decomposed))
        if not all(torch.allclose(left, right, atol=2e-6, rtol=2e-5)
                   for left, right in zip(combined, decomposed)):
            raise AssertionError("decomposed objective gradient disagrees with direct backward")
        records["graph_checks"].append({"mode": mode, "batch": 4,
                                         "decomposed_direct_gradient_max_abs": difference,
                                         "all_actual_hook_cost": meter.report()})
        meter.remove()
    records.update(complete=True, elapsed_seconds=time.perf_counter() - started,
                   scientific_data_or_checkpoint_used=False)
    return records
