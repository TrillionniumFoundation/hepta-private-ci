"""Six fixed public algebraic controls. No original data or checkpoint is opened."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys
import time
import types


def main():
    here = Path(__file__).resolve().parent
    protocol = json.loads((here / "PROTOCOL.declared.public.json").read_bytes())
    raw = (here / "representation_math.py").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == protocol["sources"]["representation_math.py"]["sha256"]
    assert hashlib.sha256(Path(__file__).read_bytes()).hexdigest() == protocol["unit_test"]["sha256"]
    math_tools = types.ModuleType("representation_math_controls")
    exec(compile(raw, str(here / "representation_math.py"), "exec"), math_tools.__dict__)
    import torch
    assert torch.__version__ == "2.9.1+cpu"
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.set_grad_enabled(False)
    started = time.monotonic()
    rng = torch.get_rng_state().clone()
    counter = lambda: {"frame_projection_SVDs": 0, "exact_kernel_certificates": 0, "floating_pair_projection_calls": 0}
    guard = lambda: math_tools.require(time.monotonic() - started < 30, "fixed public control deadline")
    w = torch.zeros((32, 64), dtype=torch.float64)
    w[:, :32] = torch.eye(32, dtype=torch.float64)
    before = math_tools.raw(torch, w)
    p, declaration = math_tools.projection(torch, w, 16, counter())
    assert declaration["rank"] == 16 and declaration["nullity"] == 0 and torch.equal(p, torch.eye(16, dtype=torch.float64))
    controls = ["partial_frame_identity_projection"]
    p, declaration = math_tools.projection(torch, w, 64, counter())
    expected = torch.diag(torch.tensor([1.] * 32 + [0.] * 32, dtype=torch.float64))
    assert declaration["rank"] == 32 and torch.equal(p, expected)
    controls.append("full_frame_known_kernel_projection")
    x = ((torch.arange(4096).double() % 11 - 5) / 8).repeat(64, 1)
    r = torch.full_like(x, .3)
    lengths = torch.tensor(([1, 16, 32, 33, 48, 64, 65, 95, 128, 129] * 7)[:64], dtype=torch.int64)
    candidates, _ = math_tools.interface_outputs(torch, w, x, r, lengths, counter(), guard)
    repaired, null = candidates["original_kernel_interface"], candidates["zero_kernel_interface"]
    for row, length in enumerate(lengths.tolist()):
        for col in range(length):
            assert repaired[row, col] == (r[row, col] if col % 64 < 32 else x[row, col])
            assert null[row, col] == (0 if col % 64 < 32 else x[row, col])
        assert torch.equal(repaired[row, length:], torch.zeros_like(repaired[row, length:]))
    controls.append("ragged_valid_prefix_no_padding_leakage")
    pair_w = w.clone()
    pair_w[:, 32:] = torch.eye(32, dtype=torch.float64)
    sx = torch.zeros_like(x)
    sx[:, :32], sx[:, 32:64] = .75, -.75
    sr = torch.zeros_like(x)
    sr[:, :64] = 1.
    valid = torch.full((64,), 64, dtype=torch.int64)
    candidates, observation = math_tools.interface_outputs(torch, pair_w, sx, sr, valid, counter(), guard)
    assert observation["repaired_clipped_coordinates"] > 0
    assert float((candidates["original_kernel_interface"][:, :64] - sx[:, :64]).square().mean()) <= float((sr[:, :64] - sx[:, :64]).square().mean())
    controls.append("orthogonal_repair_clipping_nondegrading")
    cert, _ = math_tools.exact_kernel_certificate(torch, w, torch.zeros(32, dtype=torch.float64), counter(), guard)
    assert cert["vector"] == [Fraction(0)] * 32 + [Fraction(1, 4)] + [Fraction(0)] * 31
    assert cert["average_pair_MSE_lower_bound"] == Fraction(1, 1024) and cert["floating_pair_projection_equal_bits"]
    mixed = w.clone()
    mixed[:, 32] = torch.arange(1, 33, dtype=torch.float64) / 64
    cert, _ = math_tools.exact_kernel_certificate(torch, mixed, torch.zeros(32, dtype=torch.float64), counter(), guard)
    assert cert["vector"] == [Fraction(-j, 256) for j in range(1, 33)] + [Fraction(1, 4)] + [Fraction(0)] * 31
    controls.append("two_independently_known_exact_kernel_certificates")
    ambiguous = w.clone()
    ambiguous[31, 31] = 64 * torch.finfo(torch.float64).eps
    try:
        math_tools.projection(torch, ambiguous, 64, counter())
    except ValueError as error:
        assert "ambiguous numerical" in str(error)
    else:
        raise AssertionError("ambiguous rank was not rejected")
    controls.append("fixed_rank_ambiguity_rejection")
    assert len(controls) == 6 and math_tools.raw(torch, w) == before and torch.equal(torch.get_rng_state(), rng)
    report = {"schema": "hepta.speech-representation.public-control.v1", "status": "PASSED", "controls": controls,
              "real_checkpoint_loads": 0, "real_samples": 0, "Predictor_calls": 0, "gradient_calls": 0,
              "wall_seconds": time.monotonic() - started, "source_sha256": hashlib.sha256(raw).hexdigest()}
    with (here / "UNIT_CONTROLS.public.json").open("x") as stream:
        json.dump(report, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
