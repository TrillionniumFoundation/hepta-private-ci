"""Frozen-profile primitives: one state per forward, typed failures, isolated episodes.

Importing this module creates no model, optimizer or environment.
"""
import hashlib
from collections import Counter

import numpy as np


class ModelNonfinite(RuntimeError):
    def __init__(self, stage, count):
        self.stage = str(stage)
        self.count = int(count)
        super().__init__(self.stage)


class ProfileContractError(RuntimeError):
    pass


class EpisodeContractError(RuntimeError):
    def __init__(self, prefix, cause):
        self.prefix = dict(prefix)
        self.cause_type = type(cause).__name__
        super().__init__(str(cause))


def array_identity(values):
    digest = hashlib.sha256()
    for name, array in sorted(values.items()):
        a = np.ascontiguousarray(array)
        digest.update(name.encode() + b"\0" + a.dtype.str.encode() + b"\0")
        digest.update(",".join(map(str, a.shape)).encode() + b"\0")
        digest.update(a.tobytes())
    return digest.hexdigest()


def input_row(value):
    a = np.asarray(value)
    if a.shape != (1, 197) or a.dtype != np.int64:
        raise ProfileContractError("inference requires exactly one int64 [1,197] row")
    return a


class NativePolicy:
    def __init__(self, fn, frozen_params):
        self.fn = fn
        self.params = frozen_params
        self.parameter_hash = array_identity(frozen_params)
        if any(a.dtype != np.float32 or not np.isfinite(a).all() for a in frozen_params.values()):
            raise ProfileContractError("native stored parameters must be finite F32")
        self.counts = Counter()
        self.last_trace = {}
        self.load_summary = {"nonfinite_parameters": 0, "parameter_hash": self.parameter_hash}

    def predict(self, x, capture=False):
        x = input_row(x)
        self.last_trace = {}
        self.counts["decision_attempts"] += 1
        self.counts["full_model_requested_rows"] += 1
        out = np.asarray(self.fn(x))
        self.counts["full_model_returned_rows"] += 1
        if out.shape != (1, 7) or out.dtype.kind != "f":
            raise ProfileContractError("native logits shape or dtype")
        if capture:
            self.last_trace["logits"] = np.ascontiguousarray(out).copy()
        bad = int((~np.isfinite(out)).sum())
        if bad:
            self.counts["nonfinite_decisions"] += 1
            raise ModelNonfinite("native.logits", bad)
        self.counts["valid_decisions"] += 1
        return out

    def seal_state(self):
        observed = array_identity(self.params)
        if observed != self.parameter_hash:
            raise ProfileContractError("native parameters mutated during evaluation")
        return {"parameters_unchanged": True, "parameter_hash": observed}


class TorchPolicy:
    MODULES = ("obj_emb", "col_emb", "state_emb", "word_emb", "instr",
               "conv1", "film1", "conv2", "film2", "fc", "ln", "head")

    def __init__(self, torch, policy_module, params, dtype):
        self.torch = torch
        self.policy_module = policy_module
        self.counts = Counter()
        self.module_counts = {name: Counter() for name in self.MODULES}
        self.last_trace = {}
        self.capture = False
        self.max_abs_finite_preLN = 0.0
        if any(a.dtype != np.float32 or not np.isfinite(a).all() for a in params.values()):
            raise ProfileContractError("stored source parameters must be finite F32")
        construction_rng_state = torch.get_rng_state().clone()
        construction_rng_hash = hashlib.sha256(construction_rng_state.numpy().tobytes()).hexdigest()
        try:
            torch.manual_seed(0)
            self.model = policy_module.build_policy(policy_module.config_from_params(params), params, dtype)
        finally:
            torch.set_rng_state(construction_rng_state)
        if self._rng_hash() != construction_rng_hash:
            raise ProfileContractError("CPU RNG was not restored after construction")
        self.model.requires_grad_(False)
        if self.model.training or self.model.ln.eps != 1e-5:
            raise ProfileContractError("frozen model eval/epsilon contract")
        self.parameter_hash = self._state_hash()
        self.rng_hash = self._rng_hash()
        parameter_bad = {
            name: int((~torch.isfinite(value)).sum().item())
            for name, value in self.model.state_dict().items()
        }
        self.load_summary = {
            "nonfinite_parameters": sum(parameter_bad.values()),
            "per_tensor_nonfinite": parameter_bad,
            "runtime_parameter_hash": self.parameter_hash,
            "dtype": str(dtype),
            "epsilon": self.model.ln.eps,
            "restored_CPU_RNG_sha256": self.rng_hash,
            "construction_CPU_RNG_restored": True,
            "lifecycle": "construct, qualify this endpoint alone, seal, remove hooks, release",
        }
        self.handles = []
        for name in self.MODULES:
            module = getattr(self.model, name)
            self.handles.append(module.register_forward_pre_hook(self._pre(name)))
            self.handles.append(module.register_forward_hook(self._post(name)))

    def _rng_hash(self):
        return hashlib.sha256(self.torch.get_rng_state().numpy().tobytes()).hexdigest()

    def _state_hash(self):
        return array_identity({
            name: value.detach().cpu().contiguous().numpy()
            for name, value in self.model.state_dict().items()
        })

    def _record(self, name, tensor):
        if self.capture:
            self.last_trace[name] = tensor.detach().cpu().contiguous().numpy().copy()

    def _finite(self, stage, tensor):
        if not isinstance(tensor, self.torch.Tensor):
            raise ProfileContractError("expected Tensor at " + stage)
        if not bool(self.torch.isfinite(tensor).all().item()):
            raise ModelNonfinite(stage, int((~self.torch.isfinite(tensor)).sum().item()))

    def _pre(self, name):
        def hook(module, args):
            self.module_counts[name]["entered"] += 1
            if len(args) != 1:
                raise ProfileContractError("unexpected module arguments: " + name)
            if name == "fc":
                self._record("preFC", args[0])
            self.module_counts[name]["input_checks"] += 1
            self._finite(name + ".input", args[0])
        return hook

    def _post(self, name):
        def hook(module, args, out):
            self.module_counts[name]["returned"] += 1
            if name == "fc":
                self._record("preLN", out)
            elif name == "ln":
                self._record("LN_output", out)
            elif name == "head":
                self._record("logits", out)
            self.module_counts[name]["output_checks"] += 1
            self._finite(name + ".output", out)
            if name == "fc":
                self.max_abs_finite_preLN = max(self.max_abs_finite_preLN, float(out.abs().max().item()))
            if name == "ln":
                self.counts["partial_LN_cache_requested_calls"] += 1
                y, mean, rstd = self.torch.native_layer_norm(args[0], module.normalized_shape,
                                                          module.weight, module.bias, module.eps)
                self.counts["partial_LN_cache_returned_calls"] += 1
                for label, tensor in (("LN_cache_output", y), ("LN_mean", mean), ("LN_rstd", rstd)):
                    self._record(label, tensor)
                    if not isinstance(tensor, self.torch.Tensor) or not bool(self.torch.isfinite(tensor).all().item()):
                        raise ProfileContractError("diagnostic LayerNorm cache is nonfinite: " + label)
                left = out.detach().contiguous().view(self.torch.uint8)
                right = y.detach().contiguous().view(self.torch.uint8)
                if out.dtype != y.dtype or out.shape != y.shape or not self.torch.equal(left, right):
                    raise ProfileContractError("standard LayerNorm and explicit cache output words differ")
        return hook

    def predict(self, x, capture=False):
        x = input_row(x)
        self.last_trace = {}
        self.capture = bool(capture)
        self.counts["decision_attempts"] += 1
        if self.load_summary["nonfinite_parameters"]:
            self.counts["parameter_load_rejected_decisions"] += 1
            self.counts["nonfinite_decisions"] += 1
            self.capture = False
            raise ModelNonfinite("parameter_cast", self.load_summary["nonfinite_parameters"])
        self.counts["full_model_requested_rows"] += 1
        try:
            with self.torch.inference_mode():
                out = self.model(self.torch.from_numpy(np.ascontiguousarray(x)))
                self.counts["full_model_returned_rows"] += 1
                if out.shape != (1, 7):
                    raise ProfileContractError("Torch logits shape")
                self._finite("model.logits", out)
                result = out.detach().to(self.torch.float64).cpu().numpy()
        except ModelNonfinite:
            self.counts["nonfinite_decisions"] += 1
            raise
        finally:
            self.capture = False
        self.counts["valid_decisions"] += 1
        return result

    def seal_state(self):
        if self._state_hash() != self.parameter_hash:
            raise ProfileContractError("Torch parameter/buffer mutation")
        if self._rng_hash() != self.rng_hash:
            raise ProfileContractError("Torch RNG state changed during evaluation")
        return {"parameters_unchanged": True, "Torch_RNG_unchanged": True,
                "runtime_parameter_hash": self.parameter_hash, "rng_hash": self.rng_hash}


def run_episode(D, policy, mission, seed, trace_actions=False, budget_check=None):
    """Same verifier/action rules as upstream D.rollouts, with one independently owned environment."""
    record = {
        "seed": int(seed), "mission": mission, "success": False, "length": 0,
        "n_pickups": 0, "decision_attempts": 0, "numerical_failure": False,
        "failure_stage": "", "failure_nonfinite_values": 0, "terminated": False,
        "truncated": False, "initial_row_sha256": None,
        "make_requested": 0, "make_returned": 0, "reset_requested": 0, "reset_returned": 0,
        "step_requested": 0, "step_returned": 0, "close_requested": 0, "close_returned": 0,
    }
    if trace_actions:
        record["actions"] = []
    env = None
    try:
        try:
            if budget_check is not None:
                budget_check()
            record["make_requested"] += 1
            env = D.make_env(mission)
            record["make_returned"] += 1
            record["reset_requested"] += 1
            obs = D.reset(env, int(seed))
            record["reset_returned"] += 1
            ids = D.encode_mission(obs["mission"])
            if D.decode_mission(ids[:2]) != " ".join(D.mission_verbs(mission)):
                raise ProfileContractError("mission grammar differs from fixed task")
            record.update(article=D.ARTICLES.index(D.VOCAB[ids[2]]),
                          obj_type=D.OLD_TYPES.index(D.VOCAB[ids[4]]),
                          obj_color=D.COLORS.index(D.VOCAB[ids[3]]))
            initial = D.obs_row(obs)
            record["initial_row_sha256"] = hashlib.sha256(initial.astype("<i8").tobytes()).hexdigest()
            for _ in range(D.MAX_STEPS):
                if budget_check is not None:
                    budget_check()
                x = np.ascontiguousarray(D.obs_row(obs)[None, :], dtype=np.int64)
                record["decision_attempts"] += 1
                try:
                    logits = np.asarray(policy.predict(x))
                except ModelNonfinite as exc:
                    record.update(numerical_failure=True, failure_stage=exc.stage,
                                  failure_nonfinite_values=exc.count)
                    return record
                if logits.shape != (1, len(D.ACTIONS)) or not np.isfinite(logits).all():
                    raise ProfileContractError("predictor violated finite decision contract")
                action = int(np.argmax(logits, axis=1)[0])
                if trace_actions:
                    record["actions"].append(action)
                record["step_requested"] += 1
                with D.quiet():
                    obs, reward, terminated, truncated, _ = env.step(action)
                record["step_returned"] += 1
                record["length"] += 1
                record["n_pickups"] += int(action == D.PICKUP)
                record["terminated"] = bool(terminated)
                record["truncated"] = bool(truncated)
                if terminated or truncated:
                    record["success"] = bool(terminated and reward > 0)
                    return record
            raise ProfileContractError("episode outlived the official maximum steps")
        finally:
            if env is not None:
                record["close_requested"] += 1
                env.close()
                record["close_returned"] += 1
    except Exception as exc:
        raise EpisodeContractError(record, exc) from exc


def records_to_arrays(records):
    fields = {
        "seeds": ("seed", np.int64), "success": ("success", np.bool_),
        "length": ("length", np.int64), "article": ("article", np.int64),
        "obj_type": ("obj_type", np.int64), "obj_color": ("obj_color", np.int64),
        "n_pickups": ("n_pickups", np.int64), "decision_attempts": ("decision_attempts", np.int64),
        "numerical_failure": ("numerical_failure", np.bool_),
        "failure_stage": ("failure_stage", "U64"),
        "failure_nonfinite_values": ("failure_nonfinite_values", np.int64),
        "initial_row_sha256": ("initial_row_sha256", "U64"),
        "terminated": ("terminated", np.bool_), "truncated": ("truncated", np.bool_),
    }
    for name in ("make_requested", "make_returned", "reset_requested", "reset_returned",
                 "step_requested", "step_returned", "close_requested", "close_returned"):
        fields[name] = (name, np.int64)
    return {name: np.asarray([r[key] for r in records], dtype=dtype)
            for name, (key, dtype) in fields.items()}
