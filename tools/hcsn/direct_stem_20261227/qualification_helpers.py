"""Actual-consumer measurements for independent functional qualification."""
import hashlib
from pathlib import Path
import time
import numpy as np
from .qualification_reference import block_reference, small_block_fixture_v1

HERE = Path(__file__).resolve().parent


def digest(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for piece in iter(lambda: stream.read(8*1024*1024), b""):
            result.update(piece)
    return result.hexdigest()


def source_pins():
    names = ("program.py", "consumer.py", "upstream/config.py", "upstream/model.py",
             "qualify.py", "qualification_helpers.py", "qualification_reference.py",
             "head_patch.py", "failure_recording.py", "qualification_protocol.json", "../foundation_20261227/artifacts.py")
    return {name: digest(HERE/name) for name in names}


def json_value(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {str(k): json_value(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [json_value(x) for x in value]
    return value


def close_report(left, right, atol=2e-4, rtol=2e-5):
    if left.keys() != right.keys():
        return dict(passed=False, reason="output key mismatch")
    details = {}
    for key in left:
        a, b = np.asarray(left[key]), np.asarray(right[key])
        valid = a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all()
        maximum = None
        if valid:
            error = abs(a.astype(np.float64)-b.astype(np.float64))
            maximum = float(np.max(error, initial=0.))
            valid = bool(np.all(error <= atol+rtol*abs(b.astype(np.float64))))
        details[key] = dict(passed=bool(valid), maximum_absolute_difference=maximum)
    return dict(passed=all(x["passed"] for x in details.values()),
                atol=atol, rtol=rtol, outputs=details)


def qualify_small_block():
    import torch
    from .upstream.config import HCSNConfig
    from .upstream.model import HCSNBlock
    fixture = small_block_fixture_v1()
    rng = torch.random.get_rng_state().clone()
    block = HCSNBlock(HCSNConfig(width=5, layers=2, input_dim=5),
                      device="meta", dtype=torch.float64)
    block.to_empty(device="cpu")
    block.requires_grad_(False)
    with torch.no_grad():
        for name, parameter in block.named_parameters():
            parameter.copy_(torch.from_numpy(fixture["weights"][name]))
    truth = block_reference(fixture, 512)
    initial = (torch.from_numpy(fixture["initial_boundary"]),
               torch.from_numpy(fixture["initial_ready"]))
    comparisons = {}
    with torch.no_grad():
        for mode in ("sequential", "parallel"):
            out, _, cache = block(torch.from_numpy(fixture["inputs"]), initial,
                                  return_cache=True, scan_mode=mode)
            got = dict(hidden=out.numpy(), boundary=cache["b"].numpy(),
                       ready=cache["ready"].numpy(), events=cache["events"].numpy())
            comparisons[mode] = close_report(got, truth, atol=3e-10, rtol=0.)
    unchanged = bool(torch.equal(rng, torch.random.get_rng_state()))
    return dict(passed=all(x["passed"] for x in comparisons.values()) and unchanged,
                comparisons=comparisons, cpu_rng_unchanged=unchanged, width=5, timesteps=4,
                integration_substeps=512, dtype="float64", device="cpu",
                independent_reference="scalar channels plus classical RK4, no affine scan")


def actual_inventory(model, expected):
    import torch
    records, pointers = [], []
    for name, parameter in model.named_parameters():
        records.append(dict(name=name, shape=list(parameter.shape), numel=parameter.numel(),
                            dtype=str(parameter.dtype), requires_grad=parameter.requires_grad))
        pointers.append(parameter.data_ptr())
    c = model.config
    formula = c.width*(c.input_dim+1)+4*c.layers*(c.width**2+c.width)
    formula += sum(spec["dim"]*(c.width+1) for spec in c.heads.values())
    actual = sum(x["numel"] for x in records)
    passed = actual == formula == expected and len(pointers) == len(set(pointers))
    passed = passed and not list(model.named_buffers())
    passed = passed and all(not p.requires_grad and p.grad is None and
                            p.device.type == "cpu" and p.dtype == torch.float32
                            for p in model.parameters())
    return dict(passed=bool(passed), actual_scalars=actual, independent_formula_scalars=formula,
                expected_scalars=expected, parameter_tensors=len(records),
                unique_nonaliased_tensor_starts=len(set(pointers)), buffers=0,
                f32_payload_bytes=4*actual, records=records, learned_from_data_claim=False)


def actual_hidden_bound(model):
    def row_norms(matrix):
        result = []
        for start in range(0, matrix.shape[0], 64):
            values = matrix[start:start+64].detach().cpu().numpy().astype(np.float64)
            result.extend(np.abs(values).sum(axis=1).tolist())
        return np.asarray(result)
    bound = row_norms(model.input_projection.weight)
    bound += abs(model.input_projection.bias.detach().cpu().numpy().astype(np.float64))
    initial = float(bound.max())
    layers = []
    for index, block in enumerate(model.blocks):
        row_norm = row_norms(block.out.weight)
        bias = abs(block.out.bias.detach().cpu().numpy().astype(np.float64))
        bound += abs(block.residual_scale)*(3.75*row_norm+bias)
        layers.append(dict(index=index, out_max_row_l1=float(row_norm.max()),
                           bound_after_layer=float(bound.max())))
    return dict(passed=bool(np.isfinite(bound).all() and bound.max() <= 8.),
                input_max_row_l1_plus_bias=initial,
                actual_coefficient_real_arithmetic_hidden_bound=float(bound.max()), layers=layers,
                input_box=[-1., 1.], b_and_ready_domain=[0., 1.],
                gated_boundary_absolute_bound=3.75, export_absolute_limit=8.,
                proof="Affine input row-L1 plus sum |residual_scale|*(3.75*out_row_L1+|out_bias|).",
                numerical_scope="Real arithmetic with actual stored F32 coefficients; measured roundoff separate.")


def pack_output(output):
    def array(tensor):
        return tensor.detach().cpu().numpy().copy()
    result = {"hidden": array(output["hidden"]),
              "state": np.stack([[array(b), array(a)] for b, a in output["state"]])}
    result.update({"head."+name: array(x) for name, x in output["heads"].items()})
    return result


def execute(model, inputs, scan_mode="sequential", state=None):
    import torch
    from .consumer import forward_checked
    device = next(model.parameters()).device
    started = time.perf_counter()
    tensor = torch.from_numpy(np.asarray(inputs, dtype=np.float32)).to(device)
    output = forward_checked(model, tensor, state=state, scan_mode=scan_mode)
    packed = pack_output(output)
    if device.type == "cuda":
        torch.cuda.synchronize(device)
    report = dict(wall_seconds=time.perf_counter()-started,
                  gradients_present=any(p.grad is not None for p in model.parameters()),
                  hidden_requires_grad=bool(output["hidden"].requires_grad),
                  finite=all(np.isfinite(v).all() for v in packed.values()),
                  state_min=float(packed["state"].min()), state_max=float(packed["state"].max()),
                  hidden_max_abs=float(abs(packed["hidden"]).max()))
    return packed, output["state"], report

