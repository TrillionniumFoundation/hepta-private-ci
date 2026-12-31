"""Full-model integration qualification; does not run the independent 49 checks."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import platform
import time
import traceback

import torch
from torch.nn import functional as F

from .adapter import OriginalIntegratedHX, StreamingIntegratedHX, UPSTREAM_PATH, UPSTREAM_SHA256

HERE = Path(__file__).resolve().parent
PROTOCOL = json.loads((HERE / "ADAPTER_PROTOCOL.json").read_text())
GENERATOR = torch.Generator().manual_seed(PROTOCOL["seed"])
F64 = torch.float64


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def flatten(value, prefix=""):
    if isinstance(value, dict):
        return {p: t for k, v in value.items() for p, t in flatten(v, f"{prefix}/{k}").items()}
    if isinstance(value, (tuple, list)):
        return {p: t for k, v in enumerate(value) for p, t in flatten(v, f"{prefix}/{k}").items()}
    if isinstance(value, torch.Tensor):
        return {prefix: value}
    raise TypeError(f"non-tensor comparison leaf {prefix}")


def compare(actual, expected, kind="value"):
    left, right = flatten(actual), flatten(expected)
    if left.keys() != right.keys():
        raise AssertionError("returned keys differ")
    atol, rtol = PROTOCOL["acceptance_atol_rtol"][kind]
    details = {}
    for key, a in left.items():
        b = right[key]
        if a.shape != b.shape or a.dtype != b.dtype or not bool(torch.isfinite(a).all() and torch.isfinite(b).all()):
            raise AssertionError(f"shape, dtype or finite-value mismatch: {key}")
        error = (a - b).abs()
        ratio = float((error / (atol + rtol * b.abs())).max().detach())
        details[key] = {"max_abs_error": float(error.max().detach()), "max_error_over_budget": ratio}
        if ratio > 1:
            raise AssertionError(f"{key}: {kind} error/budget {ratio}")
    return details


def model_pair(width, dt=.125):
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(PROTOCOL["seed"] + width)
        original, candidate = OriginalIntegratedHX(width), StreamingIntegratedHX(width)
    with torch.no_grad():
        original.feature_mean.copy_(torch.linspace(-.15, .15, 4 * width, dtype=F64))
        original.feature_scale.copy_(torch.linspace(.2, 1.4, 4 * width, dtype=F64))
    candidate.load_state_dict(original.state_dict(), strict=True)
    original.dt = candidate.dt = dt
    if [(k, list(v.shape), v.requires_grad) for k, v in original.named_parameters()] != [
            (k, list(v.shape), v.requires_grad) for k, v in candidate.named_parameters()]:
        raise AssertionError("trainable parameter contract differs")
    return original, candidate


def nonzero_state(batch, width, modes):
    return tuple(torch.rand(shape, generator=GENERATOR, dtype=F64) * .5 + .1 for shape in
                 ((batch, width), (batch, width), (batch, width, modes)))


def clone_state(state):
    return None if state is None else tuple(v.clone().requires_grad_() for v in state)


def compare_vjp(actual, expected, candidate_inputs, original_inputs):
    values = compare(actual, expected)
    left, right = flatten(actual), flatten(expected)
    cotangents = {k: torch.rand(v.shape, generator=GENERATOR, dtype=F64) * 2 - 1 for k, v in left.items()}
    a_loss = sum((v * cotangents[k]).sum() for k, v in left.items())
    b_loss = sum((v * cotangents[k]).sum() for k, v in right.items())
    a_grad = torch.autograd.grad(a_loss, tuple(candidate_inputs.values()))
    b_grad = torch.autograd.grad(b_loss, tuple(original_inputs.values()))
    gradients = compare(dict(zip(candidate_inputs, a_grad)), dict(zip(original_inputs, b_grad)), "gradient")
    return {"values": values, "gradients": gradients}


def forward_case(batch, length, width, dt, supplied_state, chunks=None):
    original, candidate = model_pair(width, dt)
    tokens = torch.randint(256, (batch, length), generator=GENERATOR)
    state = nonzero_state(batch, width, len(original.rates)) if supplied_state else None
    a_state, b_state = clone_state(state), clone_state(state)
    originals = {"tokens": tokens.clone(), "state": state}
    expected = original(tokens, b_state)
    if chunks is None:
        actual = candidate(tokens, a_state)
    else:
        cursor, carried, pieces = 0, a_state, []
        for size in chunks:
            piece = candidate(tokens[:, cursor:cursor + size], carried)
            carried = piece["state"]
            pieces.append(piece)
            cursor += size
        if cursor != length:
            raise AssertionError("chunk lengths do not cover sequence")
        actual = {key: (carried if key == "state" else torch.cat([p[key] for p in pieces], dim=1))
                  for key in pieces[0]}
    a_inputs, b_inputs = dict(candidate.named_parameters()), dict(original.named_parameters())
    if state is not None:
        a_inputs.update(zip(("initial_z", "initial_ready", "initial_q"), a_state))
        b_inputs.update(zip(("initial_z", "initial_ready", "initial_q"), b_state))
    result = compare_vjp(actual, expected, a_inputs, b_inputs)
    if not torch.equal(tokens, originals["tokens"]) or (state is not None and
            any(not torch.equal(x.detach(), y) for x, y in zip(a_state, state))):
        raise AssertionError("candidate mutated caller inputs")
    result["trainable_names"] = list(dict(candidate.named_parameters()))
    result["modes"] = len(candidate.rates)
    return result


def feature_case():
    original, candidate = model_pair(3)
    preact = torch.randn(2, 9, 3, generator=GENERATOR, dtype=F64)
    a_preact, b_preact = preact.clone().requires_grad_(), preact.clone().requires_grad_()
    state = nonzero_state(2, 3, len(original.rates))
    a_state, b_state = clone_state(state), clone_state(state)
    keys = ("preactivation", "initial_z", "initial_ready", "initial_q")
    return compare_vjp(candidate.features_from_preact(a_preact, a_state),
                       original.features_from_preact(b_preact, b_state),
                       dict(zip(keys, (a_preact, *a_state))), dict(zip(keys, (b_preact, *b_state))))


def checkpoint_case():
    original, candidate = model_pair(3, .5)
    snapshots = []
    for source, destination in ((original, candidate), (candidate, original)):
        stream = io.BytesIO()
        torch.save(source.state_dict(), stream)
        snapshots.append(hashlib.sha256(stream.getvalue()).hexdigest())
        stream.seek(0)
        with torch.no_grad():
            for value in destination.state_dict().values():
                value.fill_(float("nan"))
        destination.load_state_dict(torch.load(stream, weights_only=True), strict=True)
        left, right = destination.state_dict(), source.state_dict()
        if left.keys() != right.keys() or any(left[k].dtype != right[k].dtype or
                not torch.equal(left[k], right[k]) for k in left):
            raise AssertionError("strict state_dict roundtrip differs")
    tokens = torch.randint(256, (2, 9), generator=GENERATOR)
    state = nonzero_state(2, 3, len(original.rates))
    original.eval()
    candidate.eval()
    with torch.no_grad():
        output = compare(candidate(tokens, state), original(tokens, state))
    return {"serialized_sha256": snapshots, "destination_poisoned_before_loading": True,
            "state_dict_keys": list(original.state_dict()),
            "nonserialized_dt_set_separately": .5, "eval_continuation": output}


def optimizer_case(method):
    original, candidate = model_pair(3)
    if method["name"] == "bp_ce_head":
        for model in (original, candidate):
            model.embedding.weight.requires_grad_(False)
    tokens = torch.randint(256, (2, 8), generator=GENERATOR)
    labels = torch.randint(256, (2, 8), generator=GENERATOR)
    records, optimizers = [], []
    for model in (original, candidate):
        initial = {k: p.detach().clone() for k, p in model.named_parameters()}
        optimizer = torch.optim.Adam((p for p in model.parameters() if p.requires_grad), lr=method["lr"])
        if method["name"] == "bp_ce_head":
            with torch.no_grad():
                hidden = model.features_from_preact(model.embedding(tokens))["hidden"]
            logits = model.head(hidden)
        else:
            logits = model(tokens)["logits"]
        loss = F.cross_entropy(logits.reshape(-1, 256), labels.reshape(-1))
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        before = {k: p.grad.detach().clone() for k, p in model.named_parameters() if p.grad is not None}
        norm = torch.nn.utils.clip_grad_norm_(model.parameters(), method["gradient_clip_norm"], error_if_nonfinite=True)
        after = {k: p.grad.detach().clone() for k, p in model.named_parameters() if p.grad is not None}
        optimizer.step()
        changes = {k: float((p.detach() - initial[k]).square().sum()) for k, p in model.named_parameters()}
        if any((changes[k] <= 0) if p.requires_grad else (changes[k] != 0) for k, p in model.named_parameters()):
            raise AssertionError("unexpected trained/frozen parameter update")
        records.append({"loss": loss.detach(), "gradient_before_clip": before, "gradient_after_clip": after,
                        "clip_input_norm": norm, "model_state": model.state_dict(),
                        "optimizer_state": optimizer.state_dict()["state"]})
        optimizers.append(optimizer)
    gradient_keys = ("gradient_before_clip", "gradient_after_clip")
    results = {"values": compare({k: v for k, v in records[1].items() if k not in gradient_keys},
                                 {k: v for k, v in records[0].items() if k not in gradient_keys}),
               "gradients": compare({k: records[1][k] for k in gradient_keys},
                                    {k: records[0][k] for k in gradient_keys}, "gradient")}
    if optimizers[0].state_dict()["param_groups"] != optimizers[1].state_dict()["param_groups"]:
        raise AssertionError("optimizer parameter groups differ")
    with torch.no_grad():
        results["next_forward"] = compare(candidate(tokens), original(tokens))
    results["candidate_parameter_squared_changes"] = changes
    results["updates_per_model"] = 1
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    sources = [HERE / p for p in ("adapter.py", "qualify_adapter.py", "memory.py", "__init__.py", "ADAPTER_PROTOCOL.json")]
    hashes = {p.name: digest(p) for p in sources}
    (args.output / "sources").mkdir()
    for path in sources:
        (args.output / "sources" / path.name).write_bytes(path.read_bytes())
    torch.set_num_threads(1)
    started = time.monotonic()
    result = {"schema": "hepta.streaming-theta.full-model.qualification.v1", "python": platform.python_version(),
              "torch": torch.__version__, "device": "cpu", "torch_threads": 1, "seed": PROTOCOL["seed"],
              "upstream_sha256": digest(UPSTREAM_PATH), "source_sha256": hashes,
              "tolerances_atol_rtol": PROTOCOL["acceptance_atol_rtol"], "checks": []}

    def record(name, action):
        entry = {"name": name}
        try:
            entry.update(passed=True, details=action())
        except Exception as exc:
            entry.update(passed=False, error=str(exc), traceback=traceback.format_exc())
        result["checks"].append(entry)
        (args.output / "RESULT.partial.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")

    for batch, length, width, dt in PROTOCOL["forward_cases_batch_time_width_dt"]:
        for supplied_state in (False, True):
            record(f"full_B{batch}_T{length}_W{width}_dt{dt}_supplied_state{supplied_state}",
                   lambda b=batch, t=length, w=width, d=dt, s=supplied_state: forward_case(b, t, w, d, s))
    record("explicit_preactivation_entry_vjp", feature_case)
    chunk = PROTOCOL["chunk_case"]
    record("full_model_chunk_continuation_vjp", lambda: forward_case(
        chunk["batch"], chunk["length"], chunk["width"], .125, True, chunks=chunk["chunk_lengths"]))
    record("strict_bidirectional_checkpoint_and_eval_continuation", checkpoint_case)
    for method in PROTOCOL["optimizer_cases"]:
        record("one_actual_optimizer_update_" + method["name"], lambda m=method: optimizer_case(m))
    result["sources_unchanged"] = hashes == {p.name: digest(p) for p in sources}
    result["upstream_unchanged"] = digest(UPSTREAM_PATH) == UPSTREAM_SHA256
    result["wall_seconds_including_oracles_and_optimizer_steps"] = time.monotonic() - started
    result["passed"] = (all(c["passed"] for c in result["checks"]) and result["sources_unchanged"]
                        and result["upstream_unchanged"] and len(result["checks"]) == PROTOCOL["planned_check_count"])
    (args.output / "RESULT.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"passed": result["passed"], "checks": len(result["checks"]),
                      "failures": [c["name"] for c in result["checks"] if not c["passed"]]}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
