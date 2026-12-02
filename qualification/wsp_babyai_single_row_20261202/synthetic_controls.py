"""Synthetic contract controls: no Minigrid construction and no neural model inference."""
import contextlib
from collections import Counter
import types

import numpy as np


def run(engine, D):
    cases = []
    made = []
    mode = {"name": "valid"}

    class Env:
        def __init__(self, mission):
            self.mission, self.t, self.closed = mission, 0, False
        def observation(self):
            row = np.zeros(197, np.int64)
            row[0], row[1] = self.t, self.seed
            return {"mission": " ".join(D.mission_verbs(self.mission))+" a red ball", "row": row}
        def reset(self, seed):
            self.seed, self.t = int(seed), 0
            return self.observation()
        def step(self, action):
            if mode["name"] == "environment_error":
                raise OSError("synthetic environment error")
            self.t += 1
            done = self.t == 2 and mode["name"] != "horizon"
            return self.observation(), 1.0 if done else 0.0, done, False, {}
        def close(self):
            self.closed = True
            if mode["name"] == "close_error":
                raise OSError("synthetic close error")

    def make_env(mission):
        env = Env(mission)
        made.append(env)
        return env

    scope = dict(D.rollouts.__globals__)
    scope.update(make_env=make_env, reset=lambda env, seed: env.reset(seed),
                 obs_row=lambda obs: obs["row"], quiet=contextlib.nullcontext, MAX_STEPS=3)
    proxy = types.SimpleNamespace(**scope)
    upstream = types.FunctionType(D.rollouts.__code__, scope, "synthetic_original_rollouts",
                                  D.rollouts.__defaults__, D.rollouts.__closure__)

    class Policy:
        def predict(self, x):
            engine.input_row(x)
            if mode["name"] == "numeric" and int(x[0, 1]) == 1:
                raise engine.ModelNonfinite("synthetic.actual_output", 1)
            if mode["name"] == "diagnostic":
                raise engine.ProfileContractError("synthetic cache contract")
            if mode["name"] == "shape":
                return np.zeros((1, 6))
            logits = np.zeros((1, 7))
            if x[0, 0] == 0:
                logits[0, D.PICKUP] = 1
            # At step one all logits tie: first-index argmax must be action zero.
            return logits

    fields = ("seeds", "success", "length", "article", "obj_type", "obj_color", "n_pickups")
    keys = ("seed", "success", "length", "article", "obj_type", "obj_color", "n_pickups")
    for mission in ("old", "new"):
        mode["name"] = "valid"
        p = Policy()
        record = engine.run_episode(proxy, p, mission, 7, trace_actions=True)
        old = upstream(p.predict, mission, [7])
        for field, key in zip(fields, keys):
            assert getattr(old, field).tolist() == [record[key]], field
        assert record["actions"] == [D.PICKUP, 0]
        assert record["step_requested"] == record["step_returned"] == 2
        assert record["close_requested"] == record["close_returned"] == 1
        cases.append({"name": "upstream_valid_"+mission, "passed": True})

    mode["name"] = "numeric"
    first = engine.run_episode(proxy, Policy(), "old", 1)
    second = engine.run_episode(proxy, Policy(), "old", 2)
    assert first["numerical_failure"] and not first["success"]
    assert first["length"] == first["step_requested"] == first["step_returned"] == 0
    assert first["decision_attempts"] == first["failure_nonfinite_values"] == 1
    assert first["close_returned"] == 1 and second["success"]
    arrays = engine.records_to_arrays([first, second])
    assert arrays["failure_nonfinite_values"].tolist() == [1, 0]
    assert arrays["numerical_failure"].tolist() == [True, False]
    cases.append({"name": "nonfinite_isolates_one_seed_and_preserves_counts", "passed": True})

    for name, cause in (("shape", "ProfileContractError"), ("diagnostic", "ProfileContractError"),
                        ("environment_error", "OSError"), ("close_error", "OSError"),
                        ("horizon", "ProfileContractError")):
        mode["name"] = name
        try:
            engine.run_episode(proxy, Policy(), "new", 3)
        except engine.EpisodeContractError as exc:
            assert exc.cause_type == cause
            assert exc.prefix["close_requested"] == 1
            assert exc.prefix["close_returned"] == (0 if name == "close_error" else 1)
            if name == "environment_error":
                assert exc.prefix["step_requested"] == 1 and exc.prefix["step_returned"] == 0
            if name == "horizon":
                assert exc.prefix["length"] == 3
        else:
            raise AssertionError("unexpected success: "+name)
        cases.append({"name": name+"_aborts_contract_not_model_failure", "passed": True})
    mode["name"] = "horizon"
    try:
        upstream(Policy().predict, "old", [8])
    except D.E14Error:
        cases.append({"name": "upstream_horizon_also_contract_error", "passed": True})
    else:
        raise AssertionError("upstream horizon semantics")

    for value in (np.zeros((2, 197), np.int64), np.zeros((1, 197), np.float64)):
        try:
            engine.input_row(value)
        except engine.ProfileContractError:
            pass
        else:
            raise AssertionError("input shape/dtype guard")
    cases.append({"name": "single_integer_row_required", "passed": True})

    # Exercise the actual LayerNorm hook's exception boundary with in-memory fake
    # tensors. These are NumPy values, not a neural layer invocation.
    class Tensor:
        def __init__(self, value):
            self.value = np.asarray(value)
        @property
        def shape(self):
            return self.value.shape
        @property
        def dtype(self):
            return self.value.dtype
        def all(self):
            return Tensor(self.value.all())
        def sum(self):
            return Tensor(self.value.sum())
        def item(self):
            return self.value.item()
        def __invert__(self):
            return Tensor(~self.value)
        def detach(self):
            return self
        def contiguous(self):
            return Tensor(np.ascontiguousarray(self.value))
        def view(self, dtype):
            return Tensor(self.value.view(dtype))
    for name, standard, cache, expected in (
            ("actual_nonfinite", [np.nan], [0.0], engine.ModelNonfinite),
            ("diagnostic_nonfinite", [1.0], [np.nan], engine.ProfileContractError),
            ("diagnostic_word_mismatch", [1.0], [2.0], engine.ProfileContractError)):
        fake = types.SimpleNamespace(Tensor=Tensor, uint8=np.uint8,
            isfinite=lambda v: Tensor(np.isfinite(v.value)),
            equal=lambda a, b: np.array_equal(a.value, b.value),
            native_layer_norm=lambda *args, value=cache: (
                Tensor(np.asarray(value, np.float32)), Tensor([0.0]), Tensor([1.0])))
        policy = object.__new__(engine.TorchPolicy)
        policy.torch, policy.capture, policy.last_trace = fake, False, {}
        policy.counts = Counter()
        policy.module_counts = {"ln": Counter()}
        module = types.SimpleNamespace(normalized_shape=(1,), weight=None, bias=None, eps=1e-5)
        try:
            policy._post("ln")(module, (Tensor([1.0]),), Tensor(np.asarray(standard, np.float32)))
        except expected:
            pass
        else:
            raise AssertionError("LayerNorm failure classification: "+name)
        assert policy.counts["partial_LN_cache_requested_calls"] == (0 if name == "actual_nonfinite" else 1)
        cases.append({"name": name+"_typed_boundary", "passed": True})
    for env in made:
        if not env.closed:
            mode["name"] = "valid"
            env.close()
    return {"status": "PASS", "cases": cases, "synthetic_environment_objects": len(made),
            "actual_Minigrid_worlds": 0, "neural_model_forward_calls": 0,
            "optimizer_steps": 0, "all_synthetic_environments_closed": all(e.closed for e in made)}
