"""Independent local review checks. No Torch, real model/input, or remote execution."""
import copy
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import time
import types

import numpy as np

BASE = Path("/workspace/scratch/53fa14228509/repo/research/pft_boundary_solver_20261214/continuation_20261219/full_parameter_inverse")
DIAG = BASE / "precision_diagnostic"
AUDIT = Path("/workspace/scratch/53fa14228509/audit")
started = time.perf_counter()
source_pins = {}
saved_modules = {}


def check(value, reason):
    if not value:
        raise AssertionError(reason)


def load(name, path):
    raw = path.read_bytes()
    source_pins[str(path)] = hashlib.sha256(raw).hexdigest()
    module = types.ModuleType(name)
    module.__file__ = str(path)
    saved_modules[name] = sys.modules.get(name)
    sys.modules[name] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


algebra = load("diagnostic_math", DIAG / "diagnostic_math.py")
core = load("_independent_mode_core", DIAG / "diagnose_modes.py")
old_math = load("_independent_inverse_math", BASE / "inverse_math.py")
old_probe = load("_independent_original_probe", BASE / "full_parameter_probe.py") if False else None
protocol = json.loads((DIAG / "PROTOCOL.json").read_bytes())
source_pins[str(DIAG / "PROTOCOL.json")] = hashlib.sha256((DIAG / "PROTOCOL.json").read_bytes()).hexdigest()
checks = []

# A genuinely asymmetric F32 installation near binade boundaries, on a smooth
# two-output polynomial. The reference is evaluated analytically from u, not
# by copying the diagnostic's remainder formula.
parent = np.array([65536, 32768, 16384], dtype=np.float32)
direction = np.array([.005, .0025, .00125])
up = (parent.astype(np.float64) + direction).astype(np.float32).astype(np.float64) - parent
um = (parent.astype(np.float64) - direction).astype(np.float32).astype(np.float64) - parent
check(np.linalg.norm(up + um) > 0, "fixture did not produce installation asymmetry")
A = np.array([[2., -1., .3], [-.4, 1.5, 2.]])
H = np.array([[[3., .2, .5], [.2, 2., -.1], [.5, -.1, 1.]],
              [[1., -.3, .4], [-.3, 4., .7], [.4, .7, 2.]]])
f0 = np.array([-2., -3.])
quadratic = lambda u: np.einsum("i,aij,j->a", u, H, u)
fp, fm = f0 + A @ up + quadratic(up), f0 + A @ um + quadratic(um)
signed = algebra.signed_differences(f0, fp, fm, A @ up, A @ um, .001, up @ up, um @ um)
np.testing.assert_allclose(
    signed["vectors"]["even_remainder_after_installation_asymmetry_correction"],
    quadratic(up) + quadratic(um), atol=5e-16, rtol=1e-10)
check(np.linalg.norm(A @ (up + um)) > 10 * np.linalg.norm(quadratic(up) + quadratic(um)),
      "fixture should distinguish first-order asymmetry from quadratic contribution")
checks.append("actual asymmetric RN32 installations: corrected even term equals independent analytic quadratic remainder")

bias0, bias1 = np.array([.00003, -.00007]), np.array([.00008, -.00001])
account = algebra.mode_accounting(f0, f0 + bias0, fp, fp + bias1, A @ up)
np.testing.assert_allclose(account["vectors"]["same_grad_mode_remainder"], quadratic(up), atol=5e-16)
np.testing.assert_allclose(account["vectors"]["same_inference_mode_remainder"],
                           quadratic(up) + bias1 - bias0, atol=5e-16)
check(not account["curvature_bound_claim"], "unjustified curvature claim")
checks.append("nonconstant mode offset: same-mode and cross-mode algebra independently checked")


class Parameter:
    def __init__(self, value):
        self.value = value.copy()
        self.requires_grad = False
        self.grad = None
    def requires_grad_(self, value):
        self.requires_grad = value
        return self


class Observed:
    def __init__(self, value):
        self.value = value
    def detach(self):
        return self
    def cpu(self):
        return self
    def numpy(self):
        return self.value


class Identity:
    def __init__(self):
        self.saved = np.array([1., -2., .5], dtype=np.float32)
        self.parameters = {"weight": Parameter(self.saved)}
        self.buffer = np.array([7.], dtype=np.float32)
        self.saved_buffer = self.buffer.copy()
        self.restorations = []
        self.parent_sha = self.state_sha()
    def state_sha(self):
        return hashlib.sha256(self.parameters["weight"].value.tobytes() + self.buffer.tobytes()).hexdigest()
    def check_parent(self):
        check(np.array_equal(self.parameters["weight"].value, self.saved), "mock parent words not restored")
        check(np.array_equal(self.buffer, self.saved_buffer), "mock buffer words not restored")
        check(not self.parameters["weight"].requires_grad and self.parameters["weight"].grad is None,
              "mock metadata not restored")
        check(self.state_sha() == self.parent_sha, "mock parent hash not restored")
        return True
    def restore(self, reason):
        self.parameters["weight"].value[:] = self.saved
        self.parameters["weight"].requires_grad = False
        self.parameters["weight"].grad = None
        self.buffer[:] = self.saved_buffer
        self.check_parent()
        self.restorations.append({"reason": reason, "verified": True})
    @contextmanager
    def install(self, blocks, coefficients, name):
        self.check_parent()
        delta = old_math.block_direction(blocks["weight"], coefficients)
        installed, item = old_math.installation_block(self.saved, delta, blocks["weight"])
        item["name"] = "weight"
        self.parameters["weight"].value[:] = installed
        record = {"summary": old_math.summarize_installation([item]),
                  "installed_parameter_buffer_sha256": self.state_sha(), "restoration_verified": False}
        try:
            yield record
        finally:
            self.restore("after_arm:" + name)
            record["restoration_verified"] = True


def synthetic_run(mode):
    identity = Identity()
    J = np.array([[1., .5, -.3], [.1, 1.5, .8]], dtype=np.float64)
    blocks = {"weight": J}
    gram, _ = old_math.gram_from_blocks(blocks)
    old_values = np.array([-2., -3.])
    observed_calls = []
    class Probe:
        @staticmethod
        def file_sha(path):
            return hashlib.sha256(Path(path).read_bytes()).hexdigest()
        @staticmethod
        def save_arrays(path, arrays):
            with Path(path).open("xb") as stream:
                np.savez_compressed(stream, **arrays)
            return {"filename": Path(path).name, "sha256": Probe.file_sha(path)}
        @staticmethod
        def collect_observation(model, contexts, labels, prot, counts, stage, with_grad):
            check(identity.parameters["weight"].requires_grad == with_grad, "wrong mode flags")
            record = counts.setdefault("forward_stages", {}).setdefault(stage, {
                "calls_started": 0, "calls_completed": 0, "prompts_started": 0,
                "input_token_visits_started": 0})
            record["calls_started"] += 1
            record["prompts_started"] += len(contexts)
            record["input_token_visits_started"] += int(contexts.size)
            observed_calls.append((stage, identity.state_sha(), with_grad))
            if mode == "forward_failure" and stage == "epsilon_1e-3__inverse__plus/inference":
                identity.buffer[:] = 99
                raise RuntimeError("SYNTHETIC FORWARD FAILURE")
            u = identity.parameters["weight"].value.astype(np.float64) - identity.saved
            value = old_values + J @ u + np.array([u @ u, 2 * (u @ u)])
            if not with_grad:
                value += np.array([.0001, -.0002]) + .002 * (J @ u)
            record["calls_completed"] += 1
            return Observed(value), np.zeros((2, 2), dtype=np.float32)

    with tempfile.TemporaryDirectory(prefix="pft-mode-independent-", dir="/tmp") as temporary:
        folder = Path(temporary)
        parent_path = folder / "SYNTHETIC_PARENT.npz"
        np.savez(parent_path, observation_contexts=np.zeros((2, 128), dtype=np.int64),
                 observation_labels=np.array([285, 190], dtype=np.int64), observation_log_probs=old_values)
        arms = {}
        for name, epsilon in zip(protocol["old_inverse_arm_names"], protocol["epsilon_order"]):
            coeff = np.linalg.solve(gram, np.full(2, epsilon))
            with identity.install(blocks, coeff, name) as installed:
                state = installed["installed_parameter_buffer_sha256"]
            arms[name] = {"epsilon": epsilon, "method": "inverse", "evaluated": True,
                          "coefficients": coeff.tolist(),
                          "installation": {"installed_parameter_buffer_sha256": state},
                          "actual_log_probs": old_values.tolist()}
        identity.restorations.clear()
        old = {"state_identity": {"full_parameter_buffer_sha256": identity.parent_sha},
               "parent_artifact": {"sha256": Probe.file_sha(parent_path)},
               "parent_log_probs": old_values.tolist(), "gram": gram.tolist(), "arms": arms,
               "jacobian_artifacts": [{"name": "weight", "shape": [2, 3],
                                       "array_sha256": old_math.array_sha(J)}]}
        reference = {"complete": True, "parent_parameters_and_buffers_restored": True,
                     "source_manifest_sha256": protocol["reference_source_freeze_sha256"], "experiment": old}
        raw = json.dumps(reference).encode()
        registered = copy.deepcopy(protocol)
        registered["reference_result_sha256"] = hashlib.sha256(raw).hexdigest()
        def fake_jvp(model, identity, contexts, labels, blocks, gram, math_module, counts, baseline):
            unavailable = mode == "jvp_unavailable"
            counts["jvp"] = {"attempts": 1, "transform_calls_started": 1,
                "transform_calls_completed": int(not unavailable), "model_forwards_started": int(not unavailable),
                "model_forwards_completed": int(not unavailable), "prompts_started": 2 * int(not unavailable),
                "input_token_visits_started": 256 * int(not unavailable)}
            identity.restore("mock_jvp_finally")
            return {"status": "unavailable" if unavailable else "evaluated",
                    "parent_restored": True, "synthetic_only": True}
        original_jvp, metadata = core.jvp_attempt, core.precision_metadata
        core.jvp_attempt = fake_jvp
        core.precision_metadata = lambda torch: {"mock_only": True}
        try:
            model = types.SimpleNamespace(config=types.SimpleNamespace(_attn_implementation="eager"))
            if mode == "forward_failure":
                try:
                    core.run_diagnostic(model, identity, blocks, parent_path, raw, registered,
                                        Probe, old_math, folder / "new")
                except RuntimeError as error:
                    check(str(error) == "SYNTHETIC FORWARD FAILURE", "wrong error propagated")
                else:
                    raise AssertionError("failure swallowed")
                report = json.loads((folder / "new" / "DIAGNOSTIC_RESULT.json").read_bytes())
                check(not report["complete"] and report["status"] == "failed", "false completion")
                check(report["parent_parameters_and_buffers_restored"], "failure restoration unproven")
            else:
                report = core.run_diagnostic(model, identity, blocks, parent_path, raw, registered,
                                             Probe, old_math, folder / "new")
                check(report["forward_totals"]["calls_started"] == len(observed_calls) == 18, "wrong 18-forward schedule")
                check(report["forward_totals"]["prompts_started"] == 36 and
                      report["forward_totals"]["input_token_visits_started"] == 4608, "wrong token budget")
                check(len(report["points"]) == 6 and len(report["zero_artifacts"]) == 3, "missing signed point or zero pair")
                check(report["complete"] == (mode == "success"), "JVP status completion mismatch")
                check(report["fixed_observation_sections_complete"], "fixed observations not preserved")
                for first, second in zip(observed_calls[::2], observed_calls[1::2]):
                    check(first[1] == second[1] and first[2] and not second[2], "pair changed state/order")
                check(np.array_equal(report["zero_repeats"]["grad"]["baseline"], old_values), "baseline selected incorrectly")
            check(identity.check_parent(), "final parent not restored")
            check(hashlib.sha256(raw).hexdigest() == registered["reference_result_sha256"], "reference overwritten")
            return {"mode": mode, "ordinary_forwards_started": len(observed_calls),
                    "status": report["status"], "parent_restored": True}
        finally:
            core.jvp_attempt, core.precision_metadata = original_jvp, metadata


fake_torch = types.ModuleType("torch")
fake_torch.__version__ = protocol["required_torch"]
fake_torch.version = types.SimpleNamespace(cuda=None, hip=None)
fake_torch.get_num_threads = lambda: 4
fake_torch.get_num_interop_threads = lambda: 1
fake_torch.are_deterministic_algorithms_enabled = lambda: True
fake_torch.is_inference_mode_enabled = lambda: False
fake_transformers = types.ModuleType("transformers")
fake_transformers.__version__ = protocol["required_transformers"]
for name, module in (("torch", fake_torch), ("transformers", fake_transformers)):
    saved_modules[name] = sys.modules.get(name)
    sys.modules[name] = module
try:
    flows = [synthetic_run(mode) for mode in ("success", "jvp_unavailable", "forward_failure")]
    checks.extend([
        "actual diagnostic orchestration with synthetic model/probe: 18 forwards, 36 prompts, 4608 token visits and same-state grad/inference pairs",
        "unavailable mock JVP does not trigger fallback, preserves fixed 18 observations and remains incomplete",
        "candidate inference failure propagates, writes partial result, restores mock parameter/buffer/flag state",
    ])
finally:
    for name, previous in saved_modules.items():
        if previous is None:
            sys.modules.pop(name, None)
        else:
            sys.modules[name] = previous
for path, digest in source_pins.items():
    check(hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, "source changed during independent checks")
receipt = {"schema": "pft.precision-independent-local-checks.v1", "passed": True,
           "source_pins": source_pins, "checks": checks, "flows": flows,
           "real_torch_imported": False, "real_model_or_private_input_loaded": False,
           "remote_execution": False, "jvp_api_qualified": False,
           "scope": "independent analytic F32-asymmetry examples plus actual core orchestration under explicit mocks",
           "wall_seconds": time.perf_counter() - started}
out = AUDIT / "INDEPENDENT_PRECISION_DIAGNOSTIC_LOCAL_CHECKS.json"
with out.open("x") as stream:
    json.dump(receipt, stream, indent=2)
    stream.write("\n")
print(json.dumps(receipt))

