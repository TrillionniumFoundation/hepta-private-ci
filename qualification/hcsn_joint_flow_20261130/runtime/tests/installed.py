"""Exercise the installed wheel outside both native and packaged source trees."""
import copy
import importlib.metadata as md
import json
import math
from pathlib import Path
import sys

import numpy as np
import scipy
import torch
import hepta_continuous_spiking as h

EXPECTED_VENV = Path(sys.prefix)
assert Path(h.__file__).resolve().is_relative_to(EXPECTED_VENV)
assert not any(("qualification/" in entry or "/src/" in entry) for entry in sys.path)
torch.set_num_threads(1)
native = torch.load(sys.argv[1], weights_only=True)


def maxerr(a, b):
    return (a.detach() - b.detach()).abs().max().item()


def state_error(a, b):
    return max(maxerr(x, y) for row, ref in zip(a, b) for x, y in zip(row, ref))


def loss(model, x):
    y, _ = model(x)
    w = y.new_tensor([[.6, -.9], [-.4, .7], [.8, .4], [-.2, -.5], [.65, -.25], [.9, .4]])
    return (y[-1] * w).sum()


def fail_edit(call):
    try:
        call()
    except h.InfeasibleReadoutEdit as exc:
        return str(exc)
    raise AssertionError("An infeasible edit was accepted")


def slice_rows(rows, indices):
    return tuple(type(row)(*(item[indices] for item in row)) for row in rows)


def run(dtype):
    key = str(dtype)
    data = native[key]
    torch.manual_seed(4572)
    model = h.HeptaContinuousSpikingNetwork(3, 3, 2, layers=2, atoms=6, dtype=dtype)
    assert model.risk_channel == "american_put" and len(model.cells) == 2
    checkpoint = model.state_dict()
    assert all(torch.equal(value, data["weights"][name]) if isinstance(value, torch.Tensor)
               else value == data["weights"][name] for name, value in checkpoint.items())
    model.load_state_dict(data["weights"])
    wrong = h.HeptaContinuousSpikingNetwork(3, 3, 2, layers=2, atoms=6, dtype=dtype, risk_channel="credit_loss")
    try:
        wrong.load_state_dict(checkpoint)
    except ValueError:
        pass
    else:
        raise AssertionError("Cross-contract checkpoint accepted")
    x = data["x"].detach().clone().requires_grad_()
    y, state = model(x)
    peek = h.final_features(model, state)
    native_logits_error = maxerr(y, data["logits"])
    native_state_error = state_error(state, data["state"])
    features_error = maxerr(model.head(peek), y[-1])
    assert native_logits_error == native_state_error == features_error == 0
    carry = None
    chunks = []
    for block in (x[:1], x[1:5], x[5:8], x[8:]):
        out, carry = model(block, carry)
        chunks.append(out)
    stream_error = maxerr(torch.cat(chunks), y)
    assert stream_error == state_error(carry, state) == 0
    try:
        wrong(x[:1], state)
    except TypeError:
        pass
    else:
        raise AssertionError("Cross-contract streaming state accepted")

    # Reuse identical physical initial parameters. A cotangent from the final
    # head reaches the input, first layer, transmitted wall, and both local gains.
    observable = torch.arange(y[-1].numel(), device=x.device, dtype=dtype).reshape_as(y[-1]) / 10
    differentiated = (x, *(cell.force_logits for cell in model.cells))
    complete_grad = torch.autograd.grad((y[-1]*observable).sum(), differentiated)
    chunked_grad = torch.autograd.grad((chunks[-1][-1]*observable).sum(), differentiated)
    split_grad_error = max(maxerr(a, b) for a, b in zip(complete_grad, chunked_grad))
    assert split_grad_error == 0
    objective = loss(model, x)
    objective.backward()
    tracked = [('inputs', x, x.grad, None)]
    for layer, cell in enumerate(model.cells):
        for channel in (0, 1):
            tracked.append((f"force{layer}_{channel}", cell.force_logits, cell.force_logits.grad, channel))
        tracked.append((f"input_projection{layer}", cell.input_projection.weight,
                        cell.input_projection.weight.grad, None))
    finite = {}
    for label, param, grad, column in tracked:
        region = grad if column is None else grad[:, column]
        loc = np.unravel_index(int(torch.argmax(region.abs())), tuple(region.shape))
        index = tuple(int(i) for i in loc) if column is None else (loc[0], column)
        analytic = grad[index].item()
        assert math.isfinite(analytic) and abs(analytic) > 1e-8, (label, analytic)
        # In fp32 small upstream gradients disappear under direct subtraction.
        # Use the same rounded coefficients in an fp64 audit copy of this layer
        # stack, as well as a separately reported own-dtype central difference.
        lifted = copy.deepcopy(model).double()
        xx = x.detach().double().clone()
        p = xx if label == "inputs" else (
            lifted.cells[int(label[5])].force_logits if label.startswith("force")
            else lifted.cells[int(label[-1])].input_projection.weight)
        def central(net, inp, par, step):
            with torch.no_grad():
                original = par[index].item()
                par[index] = original + step
                pplus = par[index].item()
                high = loss(net, inp).item()
                par[index] = original - step
                pminus = par[index].item()
                low = loss(net, inp).item()
                par[index] = original
                return (high-low)/(pplus-pminus)
        fd = central(lifted, xx, p, 2e-5)
        own = central(model, x, param, .02 if dtype == torch.float32 else 2e-5)
        abs_error = abs(fd-analytic)
        assert abs_error < (6e-6 if dtype == torch.float32 else 5e-9) + 1e-4 * abs(fd)
        if dtype == torch.float64:
            assert abs(own-analytic) < 5e-9 + 1e-4*abs(analytic)
        else:
            assert abs(own-analytic) < 3e-4 + .012*abs(analytic)
        finite[label] = {"autograd": analytic, "central_in_model_dtype": own, "central_fp64": fd}
    x.grad = None
    model.zero_grad(set_to_none=True)
    # Isolate interlayer boundary explicitly with one differentiable tape.
    lower = model.cells[0].initial_state(len(x[0]))
    upper = model.cells[1].initial_state(len(x[0]))
    wires = []
    for frame in x:
        lower = model.cells[0].step(frame, lower)
        wires.append(lower.log_boundary)
        upper = model.cells[1].step(wires[-1], upper)
    upper_loss = upper.refractory.sum() + upper.equity.sum()/20
    wire_grads = torch.autograd.grad(upper_loss, wires)
    wire_l1 = [g.abs().sum().item() for g in wire_grads]
    assert min(wire_l1) > 0

    edits, keeps = slice_rows(state, [0, 1]), slice_rows(state, [2, 3])
    pristine = {k: v.detach().clone() for k, v in model.named_parameters()}
    desired = y[-1, :2].detach() + y.new_tensor([[.012, -.008], [-.007, .016]])
    ref_keep = y[-1, 2:4].detach()
    edited = h.edited_readout(model, edits, desired, protected_state=keeps)
    changed, after = edited(x)
    error_target = maxerr(changed[-1, :2], desired)
    error_keep = maxerr(changed[-1, 2:4], ref_keep)
    tol = 2e-6 if dtype == torch.float32 else 2e-12
    assert max(error_target, error_keep) < tol
    assert state_error(after, state) == 0
    restored = h.HeptaContinuousSpikingNetwork(3, 3, 2, layers=2, atoms=6, dtype=dtype)
    restored.load_state_dict(edited.state_dict())
    assert maxerr(restored(x)[0], changed) == 0
    assert all(torch.equal(value, pristine[name]) for name, value in model.named_parameters())
    assert all(torch.equal(pristine[name], value) for name, value in edited.named_parameters()
               if not name.startswith("head."))
    # Independent min-norm system with all affine constraints stacked, solved by NumPy.
    f = peek.detach().cpu().double().numpy()
    stack = np.column_stack((f[:4], np.ones(4)))
    theta = np.column_stack((model.head.weight.detach().double().numpy(), model.head.bias.detach().double().numpy()))
    residuals = np.vstack((desired.detach().double().numpy()-stack[:2]@theta.T, np.zeros((2,2))))
    delta_ref = np.linalg.lstsq(stack, residuals, rcond=1e-12)[0]
    newtheta = np.column_stack((edited.head.weight.detach().double().numpy(), edited.head.bias.detach().double().numpy()))
    minnorm_error = float(np.max(np.abs((newtheta-theta).T-delta_ref)))
    assert minnorm_error < (1e-6 if dtype == torch.float32 else 1e-11), minnorm_error

    duplicate = slice_rows(state, [0, 0])
    identical = desired[0].expand(2,-1)
    consistent = h.edited_readout(model, duplicate, identical)
    assert maxerr(consistent.head(h.final_features(consistent, duplicate)), identical) < tol
    failures = {"overlap": fail_edit(lambda: h.edited_readout(model, edits, desired, protected_state=edits)),
                "contradiction": fail_edit(lambda: h.edited_readout(model, duplicate, desired)),
                "norm_budget": fail_edit(lambda: h.edited_readout(model, edits, desired, max_update_norm=1e-9))}
    # An edit separated from a protected observation by O(1e-9) features is
    # numerically unattainable even if the caller disables the absolute norm budget.
    near_x = x.detach()[:, :1].clone()
    near_x[-1,0,0] += 1e-8
    _, near = model(near_x)
    origin = slice_rows(state, [0])
    failures["near_protected"] = fail_edit(lambda: h.edited_readout(
        model, near, desired[:1], protected_state=origin, max_update_norm=1e14))
    assert all(torch.equal(value, pristine[name]) for name, value in model.named_parameters())
    # More protected rows than features. Feed actual trajectories to that path.
    gen = torch.Generator().manual_seed(8765)
    dense_x = torch.randn(9, 32, 3, generator=gen, dtype=dtype)
    dense_y, dense_state = model(dense_x)
    fully_covered = slice_rows(dense_state, [15, 29])
    failures["fully_protected"] = fail_edit(lambda: h.edited_readout(
        model, fully_covered, dense_y[-1, [15, 29]].detach()+.1, protected_state=dense_state))
    # A zero-displacement requirement on protected rows permits a no-op.

    no_edit = h.edited_readout(model, edits, y[-1,:2].detach(), protected_state=edits)
    assert maxerr(no_edit(x)[0], y) < tol
    return {"native_logits_max_abs":native_logits_error, "native_state_max_abs":native_state_error,
            "stream_logits_max_abs":stream_error,"stream_gradient_max_abs":split_grad_error, "native_head_feature_max_abs":features_error,
            "finite_differences":finite, "wall_gradient_l1_range":[min(wire_l1),max(wire_l1)],
            "target_max_abs":error_target,"protected_max_abs":error_keep,
            "minimum_norm_oracle_max_abs":minnorm_error,"rejections":failures,
            "untargeted_heldout_logit_change":maxerr(changed[-1,4:],y[-1,4:])}


result = {"python":sys.version.split()[0], "torch":torch.__version__, "scipy":scipy.__version__,
          "numpy":np.__version__, "wheel_version":md.version("hepta-continuous-spiking"),
          "isolated_interpreter":sys.flags.isolated == 1, "loaded_from_venv":True,
          "seed":4572, "device":"cpu", "torch_threads":torch.get_num_threads(),
          "geometry":{"time":11,"batch":6,"inputs":3,"width":3,"outputs":2,"layers":2,"atoms":6},
          "float64":run(torch.float64),"float32":run(torch.float32)}
Path(sys.argv[2]).write_text(json.dumps(result, indent=2)+"\n")
