"""Deterministic CPU/F32 adapter engineering gate; no assets, training or sampling."""
import argparse
import ast
from dataclasses import asdict, is_dataclass
from fractions import Fraction
import hashlib
import importlib
import json
import math
from pathlib import Path
import platform
import struct
import sys
import time
import traceback
import types

PINS = {
    "muni_euler_field.py": "88bef75c7ab8212c34de31d0f51cf3405f484c68",
    "muni_finish_execution.py": "2e380e522a828b3a3d104eae350a8a2fe69c3ff2",
    "finish_budget.py": "a98a8f811ffd4295b7ae9dc4b674e40a09a74356"}
FLOW_PIN = "1a159225ca2c8322f024a24d00e5d55afc52e662"
PROFILES = (
    ("last_segment", 20, 4, 2, 1, 2, 1),
    ("budget", 9, 8, 2, 1, 2, 1),
    ("minimum", 5, 8, 2, 1, 2, 1),
    ("single_segment", 20, 1, 2, 1, 2, 1),
    ("both_guards", 8, 2, 2, 1, 2, 1),
    ("zero_fixed_cost", 4, 4, 0, 1, 1, 0),
    ("bank_exceeds_online_cap", 14, 4, 2, 1, 2, 3))
PRICES = {"init": Fraction(1, 50), "policy": Fraction(1, 100),
          "field": Fraction(1, 100), "output": Fraction(1, 200)}
RESULT = {"schema": "hepta.muni-finish-adapter.engineering.v1", "status": "running",
          "training": False, "natural_models_loaded": False, "random_draws": 0,
          "cuda_executed": False, "groups": {}}


def identity(path, expected=None):
    data = Path(path).read_bytes()
    row = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
           "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()}
    if expected is not None and row["git_blob"] != expected:
        raise AssertionError("frozen source mismatch: " + str(path))
    return row


def encode(value):
    if "torch" in globals() and isinstance(value, torch.Tensor):
        return {"shape": list(value.shape), "dtype": str(value.dtype), "values": encode(value.cpu().tolist())}
    if is_dataclass(value):
        return encode(asdict(value))
    if isinstance(value, dict):
        return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite": repr(value)}
    return value


def tensor_sha(value):
    return hashlib.sha256(value.detach().cpu().contiguous().numpy().tobytes()).hexdigest()


def arguments(steps, batch=1, scope="online", layout3=False, behavior=None):
    class Probe(torch.nn.Module):
        token_dim, num_classes, has_context = 768, 1, True

        def __init__(self):
            super().__init__()
            self.register_buffer("coeff", torch.tensor([.125, .25, .5, -.125], dtype=torch.float32))
            self.calls = []

        def forward(self, raw, grid_pos, t, y, context=None):
            self.calls.append({"context": context is not None, "time": t.tolist(), "labels": y.tolist()})
            assert tuple(grid_pos.shape) == (1, 2) and bool((grid_pos == 0).all())
            assert bool((y == 0).all()) and y.dtype == torch.long
            if behavior == "raise_unconditional" and context is None:
                raise RuntimeError("predeclared unconditional failure")
            if behavior == "mutate_raw":
                raw.add_(1)
            if behavior == "mutate_model":
                self.coeff[0].add_(1)
            a, b, c, d = self.coeff
            result = a * raw + c * t[:, None, None] + d
            if context is not None:
                result = result + b * context.reshape(raw.shape)
            return result * float("nan") if behavior == "nonfinite" else result

    model = Probe().eval().requires_grad_(False)
    j = torch.arange(768, dtype=torch.float32)
    offsets = torch.arange(batch, dtype=torch.float32)[:, None]
    initial = (((j.remainder(17) - 8) / 64)[None, :] + offsets / 32)[:, None, :]
    context = ((j.remainder(13) - 6) / 128)[None, :] + offsets / 64
    if layout3:
        context = context[:, None, :]
    mean, std = j.remainder(7) / 256, 1 + j.remainder(5) / 16
    values = {"initial": initial, "context": context, "mean": mean, "std": std}
    pins = {k: tensor_sha(v) for k, v in values.items()}
    pins["manifest"] = hashlib.sha256(b"fixed engineering inputs; no natural assets").hexdigest()
    expected = {"coeff": {"shape": [4], "dtype": "torch.float32",
                "sha256": hashlib.sha256(struct.pack("<4f", .125, .25, .5, -.125)).hexdigest()}}
    provenance = {"mode": "engineering_probe", "model_blob": "1" * 40,
                  "checkpoint_sha256": "2" * 64, "admission_sha256": "3" * 64}
    return dict(model=model, expected_state=expected, provenance=provenance,
                input_pins=pins, steps=steps, scope=scope, **values)


def session(*args, **kwargs):
    return F.FieldSession(**arguments(*args, **kwargs))


def exact_equal(a, b):
    error = float((a.to(torch.float64) - b.to(torch.float64)).abs().max())
    assert torch.equal(a, b), ("upstream F32 mismatch", error)
    return error


def reference_classes(path):
    def lift(value, pattern):
        assert pattern == "B -> B 1 1" and value.ndim == 1
        return value.reshape(-1, 1, 1)

    names = {"JiTFlowScheduler", "FlowSampler", "make_timestep_schedule"}
    parsed = ast.parse(Path(path).read_text())
    nodes = [n for n in parsed.body if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and n.name in names]
    assert {n.name for n in nodes} == names
    namespace = {"torch": torch, "nn": torch.nn, "math": math, "rearrange": lift}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), namespace)
    return namespace["JiTFlowScheduler"], namespace["FlowSampler"]


def conformance():
    rows = RESULT["groups"]["paid_field"] = []
    for steps, batch, layout3, indices in ((4, 2, False, range(4)), (4, 2, True, range(4)),
                                         (64, 1, False, (63,)), (1, 64, False, (0,))):
        s = session(steps, batch, "offline_bank", layout3)
        ref = arguments(steps, batch, "offline_bank", layout3)["model"]
        sampler = Sampler(Scheduler(noise_scale=1, pred_type="v"), steps=steps,
                          cfg_scale=4, cfg_rescale_phi=0, method="euler", schedule="linear")
        exact_equal(s.grid, sampler.make_timestep_grid(0, 1, torch.device("cpu")))
        row = {"steps": steps, "batch": batch, "layout3": layout3, "cases": [], "report": s.report}
        rows.append(row)
        state = s.initial.clone()
        for k in indices:
            RESULT["active"] = {"scope": "paid_field", "index": k, "state": state.clone(), "report": s.report}
            paid = s.query(state, k)
            finished, next_state = paid.at("finish"), paid.at("next")
            expected_finish = sampler.step(state, s.grid_pos, s.grid[k], s.grid[-1],
                ref, s.labels, torch.ones_like(s.labels), z_cond=s.context)
            expected_next = sampler.step(state, s.grid_pos, s.grid[k], s.grid[k + 1],
                ref, s.labels, torch.ones_like(s.labels), z_cond=s.context)
            before = dict(s.report["actual"])
            exact_equal(paid.at("finish"), finished)
            exact_equal(paid.at("next"), next_state)
            assert before == s.report["actual"]
            analytic_v = state.double() / 8 + float(s.grid[k]) / 2 - .125 + s.context.reshape(state.shape).double()
            analytic = state.double() + (1 - float(s.grid[k])) * analytic_v
            analytic_error = float((finished.double() - analytic).abs().max())
            row["cases"].append({"index": k, "analytic_error": analytic_error,
                "finish_sha256": tensor_sha(finished), "next_sha256": tensor_sha(next_state)})
            assert analytic_error <= 2e-6
            exact_equal(finished, expected_finish)
            exact_equal(next_state, expected_next)
            state = next_state
        calls, updates = len(s.model.calls), s.report["actual"]["euler_updates"]
        assert updates == sum(1 if k == steps - 1 else 2 for k in indices)
        terminal = s.query(state, steps)
        exact_equal(terminal.at("next"), state)
        exact_equal(terminal.at("finish"), state)
        assert len(s.model.calls) == calls and s.report["actual"]["euler_updates"] == updates
        assert calls == 2 * len(indices) and len(ref.calls) == 4 * len(indices)
        assert s.report["actual"]["backbone_sample_started"] == calls * batch
        s.seal()
        assert s.report["integrity_passed"]


def bank_and_online():
    rows = RESULT["groups"]["bank_and_online"] = []
    for name, *values in PROFILES:
        b = B.Budget(*values)
        topology = B.build_topology(b)
        r0 = b.total - b.init - b.field - b.output
        kmax = min(b.grid_steps - 1, r0 // (b.policy + b.field))
        assert topology.decisions == kmax and len(topology.terminals) == kmax + 1
        s = session(b.grid_steps, 2, "offline_bank")
        bank = E.build_bank(s, topology, B.Fees())
        row = {"profile": name, "bank_report": s.report, "online": []}
        rows.append(row)
        work = b.init + (kmax + 1) * (b.field + b.output)
        assert s.report["work_spent"] == work
        assert s.report["batch_sum_declared_work"] == 2 * work
        assert len(s.model.calls) == s.report["actual"]["backbone_started"] == 2 * (kmax + 1)
        assert s.report["actual"]["backbone_sample_started"] == 4 * (kmax + 1)
        assert s.report["actual"]["policy_callbacks"] == 0 and s.report["actual"]["output_transforms"] == kmax + 1
        assert s.report["actual"]["euler_updates"] == 2 * kmax + 1
        bank_fee = PRICES["init"] + (kmax + 1) * (PRICES["field"] + PRICES["output"])
        assert Fraction(s.report["fee_spent"]) == bank_fee
        if name == "bank_exceeds_online_cap":
            assert work > b.total and not s.report["inference_budget_caps_bank"]
        for k in range(kmax + 1):
            actual = session(b.grid_steps)
            observed = []
            def callback(o):
                observed.append(o)
                assert o.remaining_after_reserve == r0 - o.prefix_index * (b.policy + b.field)
                exact_equal(o.state, bank["prefix_states"][o.prefix_index][:1])
                exact_equal(o.context, bank["context"][:1])
                assert set(o.__dataclass_fields__) == {"state", "context", "prefix_index", "path_time", "remaining_after_reserve"}
                return 1.0 if o.prefix_index == k else 0.0
            result = E.rollout(actual, topology, B.Fees(), callback, [.5] * kmax, "4" * 64)
            policies = k + int(k < kmax)
            spent = b.init + b.output + (k + 1) * b.field + policies * b.policy
            fee = PRICES["init"] + PRICES["output"] + (k + 1) * PRICES["field"] + policies * PRICES["policy"]
            row["online"].append({"terminal": k, "report": actual.report,
                                  "output_sha256": tensor_sha(result["terminal_raw"][0])})
            exact_equal(result["terminal_raw"][0], bank["terminal_raw"][k][:1])
            assert actual.report["work_spent"] == spent and Fraction(actual.report["fee_spent"]) == fee
            assert len(observed) == policies == actual.report["actual"]["policy_callbacks"]
            assert len(actual.model.calls) == 2 * (k + 1)
            assert actual.report["actual"]["euler_updates"] == k + 1
            assert actual.report["actual"]["output_transforms"] == 1
            assert actual.report["joint_policy_log_probability"] == 0
        if kmax:
            actual = session(b.grid_steps)
            result = E.rollout(actual, topology, B.Fees(), lambda o: .25, [.75] * kmax, "4" * 64)
            assert abs(actual.report["joint_policy_log_probability"] - kmax * math.log(.75)) <= 1e-14
            exact_equal(result["terminal_raw"][0], bank["terminal_raw"][-1][:1])
            row["nondegenerate_forced_path"] = actual.report


def fixed_baselines():
    rows = RESULT["groups"]["fixed_baselines"] = []
    for steps in (1, 7, 25):
        s = session(steps)
        b = B.Budget(2 + 2 * steps + 1, steps, 2, 1, 2, 1)
        result = E.fixed_plan(s, B.build_topology(b), B.Fees(), steps - 1)
        ref = arguments(steps)["model"]
        sampler = Sampler(Scheduler(noise_scale=1, pred_type="v"), steps=steps, cfg_scale=4)
        state = s.initial.clone()
        for k in range(steps):
            state = sampler.step(state, s.grid_pos, s.grid[k], s.grid[k + 1],
                                 ref, s.labels, torch.ones_like(s.labels), z_cond=s.context)
        expected = state.squeeze(1) * s.std + s.mean
        rows.append({"steps": steps, "report": s.report, "output_sha256": tensor_sha(result["terminal_raw"][0])})
        exact_equal(result["terminal_raw"][0], expected)
        assert len(s.model.calls) == len(ref.calls) == 2 * steps
        assert s.report["actual"]["policy_callbacks"] == 0 and s.report["work_spent"] == b.total
        assert s.report["policy_bypassed"] and s.report["joint_policy_log_probability"] == 0


def failures():
    rows = RESULT["groups"]["retained_failures"] = []
    topology = B.build_topology(B.Budget(20, 4, 2, 1, 2, 1))
    for behavior, started, returned, completed in (
            ("raise_unconditional", 2, 1, 0), ("mutate_raw", 1, 1, 0),
            ("nonfinite", 1, 1, 0), ("mutate_model", 2, 2, 1),
            ("mutate_observation", 0, 0, 0), ("bad_probability", 0, 0, 0)):
        s = session(4, behavior=behavior)
        def callback(o):
            if behavior == "mutate_observation":
                o.state.add_(1)
            return float("nan") if behavior == "bad_probability" else 1.0
        try:
            E.rollout(s, topology, B.Fees(), callback, [.5] * topology.decisions, "4" * 64)
        except E.ExecutionFailure as exc:
            rows.append({"case": behavior, "report": exc.report, "partial": exc.partial})
            actual = exc.report["actual"]
            assert s.closed and exc.report["status"] == "failed"
            assert (actual["backbone_started"], actual["backbone_returned"], actual["field_completed"]) == (started, returned, completed)
            assert actual["policy_callbacks"] == 1 and len(s.model.calls) == started
            assert len(exc.partial["prefix_states"]) == 1
        else:
            raise AssertionError("expected retained execution failure: " + behavior)
    s = session(8)
    before = json.dumps(s.report, sort_keys=True)
    fees = B.Fees(init="0", policy="0", field="2/5", output="0")
    topology = B.build_topology(B.Budget(10, 8, 0, 9, 1, 0))
    try:
        E.fixed_plan(s, topology, fees, 3)
    except ValueError:
        assert json.dumps(s.report, sort_keys=True) == before and not s.closed and not s.model.calls
        rows.append({"case": "fee_rejected_before_begin", "report_unchanged": True})
    else:
        raise AssertionError("inadmissible fixed fee accepted")
    s.seal()
    s = session(8)
    topology = B.build_topology(B.Budget(5, 8, 2, 1, 2, 1))
    with torch.autocast("cpu", dtype=torch.bfloat16):
        try:
            E.rollout(s, topology, B.Fees(), lambda o: 1.0, [], "4" * 64)
        except E.ExecutionFailure as exc:
            rows.append({"case": "precision_changed_after_construction", "report": exc.report})
            assert not s.model.calls and exc.report["work_by_kind"]["field"] == 0
            assert exc.report["actual"]["policy_callbacks"] == 0
        else:
            raise AssertionError("autocast field execution accepted")


def domain():
    names = RESULT["groups"]["domain_rejections"] = []
    mutations = {
        "F64_state": lambda a: a.update(initial=a["initial"].double()),
        "requires_grad": lambda a: a["initial"].requires_grad_(True),
        "context_width": lambda a: a.update(context=a["context"][:, :-1]),
        "zero_std": lambda a: a["std"].zero_(),
        "model_training": lambda a: a["model"].train(),
        "state_pin": lambda a: a["expected_state"]["coeff"].update(sha256="0" * 64),
        "input_pin": lambda a: a["input_pins"].update(initial="0" * 64),
        "noninteger_grid": lambda a: a.update(steps=4.0)}
    for name, change in mutations.items():
        a = arguments(4)
        change(a)
        try:
            F.FieldSession(**a)
        except (TypeError, ValueError):
            names.append(name)
            assert not a["model"].calls
        else:
            raise AssertionError("invalid constructor admitted: " + name)
    for name, batch, scope in (("online_batch_two", 2, "online"), ("offline_batch_65", 65, "offline_bank")):
        try:
            session(1, batch, scope)
        except ValueError:
            names.append(name)
        else:
            raise AssertionError("invalid batch admitted")
    flags = F.precision(torch.device("cpu"))
    try:
        for mode in ("high", "medium"):
            torch.set_float32_matmul_precision(mode)
            try:
                F.precision(torch.device("cpu"))
            except (ValueError, RuntimeError):
                names.append("cpu_reduced_matmul_" + mode)
            else:
                raise AssertionError("reduced CPU precision admitted")
            torch.set_float32_matmul_precision("highest")
        torch.backends.mkldnn.matmul.fp32_precision = "bf16"
        try:
            F.precision(torch.device("cpu"))
        except (ValueError, RuntimeError):
            names.append("cpu_mixed_precision_override")
        else:
            raise AssertionError("mixed CPU precision admitted")
        torch.set_float32_matmul_precision("highest")
        torch.backends.cudnn.allow_tf32 = False
        F.precision(torch.device("cuda"))
        for key in ("matmul", "cudnn"):
            backend = torch.backends.cuda.matmul if key == "matmul" else torch.backends.cudnn
            backend.allow_tf32 = True
            try:
                F.precision(torch.device("cuda"))
            except (ValueError, RuntimeError):
                names.append("cuda_" + key + "_guard_without_cuda_execution")
            else:
                raise AssertionError("TF32 guard accepted forbidden flag")
            backend.allow_tf32 = False
            torch.set_float32_matmul_precision("highest")
    finally:
        torch.backends.cudnn.allow_tf32 = flags["cudnn_tf32"]
        torch.set_float32_matmul_precision(flags["matmul_precision"])
    assert F.precision(torch.device("cpu")) == flags


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--flow-source", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output)
    if output.exists():
        raise FileExistsError("refuse to replace an earlier engineering result")
    output.parent.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    base = Path(__file__).resolve().parent
    paths = {name: base / name for name in PINS}
    paths["upstream_flow.py"] = Path(args.flow_source)
    paths["verifier"] = Path(__file__)
    expected = dict(PINS, **{"upstream_flow.py": FLOW_PIN})
    try:
        if sys.flags.optimize or sys.byteorder != "little":
            raise RuntimeError("unoptimized little-endian reference required")
        RESULT["sources_before"] = {n: identity(p, expected.get(n)) for n, p in paths.items()}
        global torch, F, E, B, Scheduler, Sampler
        torch = importlib.import_module("torch")
        assert torch.get_default_dtype() == torch.float32
        torch.set_float32_matmul_precision("highest")
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        package = types.ModuleType("_muni_adapter_gate")
        package.__path__ = [str(base)]
        sys.modules[package.__name__] = package
        B = importlib.import_module(package.__name__ + ".finish_budget")
        F = importlib.import_module(package.__name__ + ".muni_euler_field")
        E = importlib.import_module(package.__name__ + ".muni_finish_execution")
        Scheduler, Sampler = reference_classes(args.flow_source)
        RESULT["runtime"] = {"python": platform.python_version(), "torch": torch.__version__,
                             "threads": torch.get_num_threads(), "python_optimization": sys.flags.optimize,
                             "explicit_fp32_setup": F.precision(torch.device("cpu"))}
        rng = torch.random.get_rng_state().clone()
        for function in (conformance, bank_and_online, fixed_baselines, failures, domain):
            function()
            output.write_text(json.dumps(encode(RESULT), indent=2, allow_nan=False) + "\n")
        assert torch.equal(rng, torch.random.get_rng_state())
        RESULT["status"] = "passed"
    except Exception as exc:
        if hasattr(exc, "partial"):
            RESULT["execution_partial"] = exc.partial
        RESULT.update(status="failed", error=type(exc).__name__ + ": " + str(exc), traceback=traceback.format_exc())
    finally:
        try:
            RESULT["sources_after"] = {n: identity(p, expected.get(n)) for n, p in paths.items()}
            if RESULT["sources_after"] != RESULT.get("sources_before"):
                RESULT.update(status="failed", source_identity_error=True)
        except Exception as exc:
            RESULT.update(status="failed", source_identity_error=str(exc))
        RESULT["elapsed_wall_seconds"] = time.perf_counter() - started
        output.write_text(json.dumps(encode(RESULT), indent=2, allow_nan=False) + "\n")
    print(json.dumps({"status": RESULT["status"], "groups": list(RESULT["groups"]),
                      "wall_seconds": RESULT["elapsed_wall_seconds"]}, allow_nan=False))
    return 0 if RESULT["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
