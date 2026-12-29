"""Single-use six-initialization qualification; importing does not start a model."""
from contextlib import contextmanager
import hashlib
import json
import platform
import time

import numpy as np
import torch

from tools.hcsn.ndu_same_forward_20261228.evidence import (
    canonical, observe_case_model_work, tensor_pin,
)
from .attempt import InitialStateNduAttempt, _public_root_keys
from .control import NduProfile, finite_range
from .validation_support import Work, error_row, fresh_oracle, numeric_parameters

INPUT_SHA256 = "b6ab10a7f65405bd7b05553178e034a4be2d9ec037e8a840be5003fa0663ed28"
_USED = False
_LAST = None


def snapshot():
    return None if _LAST is None else json.loads(canonical(_LAST))


def run_once(input_bytes, source_freeze_sha256):
    global _USED, _LAST
    if _USED:
        raise RuntimeError("entry_already_consumed")
    _USED = True
    start = time.monotonic()
    work = Work()
    result = {
        "schema": "hepta.initial-state-ndu.validation-result.v1",
        "complete": False, "entry_attempts": 1, "scientific_replays": 0,
        "first_error": None, "cleanup_errors": [], "checks": [], "cases": [],
        "current_case": None, "model_work": {}, "models": work.rows,
        "source_freeze_sha256": source_freeze_sha256,
        "scope": "fixed finite feature model; no physical law, media quality, or native account",
    }
    _LAST = result
    cfg = None

    def checkpoint():
        if cfg is not None and time.monotonic() - start > cfg["caps"]["cooperative_seconds"]:
            raise RuntimeError("cooperative_time_cap")

    def check(label, passed, observed=None):
        checkpoint()
        if len(result["checks"]) >= 256:
            raise RuntimeError("check_cap")
        row = {"id": label, "pass": bool(passed), "observed": observed}
        result["checks"].append(row)
        if not row["pass"]:
            raise AssertionError(label)

    def refusal(label, action, token):
        try:
            action()
        except (ValueError, RuntimeError) as error:
            check(label, token in str(error), error_row(label, error))
        else:
            check(label, False, "expected refusal did not occur")

    @contextmanager
    def case(label):
        checkpoint()
        row = {"label": label, "complete": False, "first_error": None}
        result["cases"].append(row)
        result["current_case"] = label
        try:
            yield row
            checkpoint()
            row["complete"] = True
        except BaseException as error:
            row["first_error"] = error_row(label, error)
            for item in work.rows:
                if item["label"] == label and item["first_error"] is None:
                    item["first_error"] = dict(row["first_error"])
            if result["first_error"] is None:
                result["first_error"] = dict(row["first_error"])
            raise
        finally:
            observe_case_model_work(result, row, work.summary)

    def target(label, mode, initial_state, candidate_gradient=None):
        model, row = work.new_model(label, initial_state)
        if candidate_gradient is not None:
            with torch.no_grad():
                for name, parameter in model.named_parameters():
                    if candidate_gradient[name] is not None:
                        parameter.add_(candidate_gradient[name], alpha=cfg["candidate_step"])
            row["candidate_parameter_pins"] = numeric_parameters(model)
        profile = NduProfile(mode=mode, **cfg["profile"])
        owner = InitialStateNduAttempt(model, profile, source_freeze_sha256)
        work.attach(row, owner)
        owner.capture(features, observed)
        checkpoint()
        owner.value()
        checkpoint()
        return model, row, owner

    def compare_gradients(label, actual, expected):
        check(label + ".names", sorted(actual) == cfg["parameter_names"])
        check(label + ".oracle_names", sorted(expected) == [
            name for name in cfg["parameter_names"] if expected.get(name) is not None])
        records = []
        result[label + "_gradient_comparison"] = records
        for name in cfg["parameter_names"]:
            left, right = actual.get(name), expected.get(name)
            record = {"name": name, "target_present": left is not None,
                      "oracle_present": right is not None}
            if left is None or right is None:
                passed = left is None and right is None
            else:
                delta = float((left - right).abs().max())
                record["max_abs_hex"] = delta.hex()
                record["target"] = tensor_pin(left)
                record["oracle"] = tensor_pin(right)
                passed = (tuple(left.shape) == tuple(right.shape)
                          and bool(torch.isfinite(left).all())
                          and bool(torch.isfinite(right).all())
                          and torch.allclose(left, right, **cfg["gradient_tolerance"]))
            records.append(record)
            check(label + ".gradient." + name, passed, record.get("max_abs_hex"))

    try:
        if not isinstance(input_bytes, bytes) or len(input_bytes) > 16_384:
            raise ValueError("input_bytes_cap")
        if hashlib.sha256(input_bytes).hexdigest() != INPUT_SHA256:
            raise ValueError("fixed_input_digest")
        cfg = json.loads(input_bytes)
        if (type(source_freeze_sha256) is not str or len(source_freeze_sha256) != 64
                or any(c not in "0123456789abcdef" for c in source_freeze_sha256)):
            raise ValueError("source_freeze_digest")
        runtime = cfg["runtime"]
        torch.set_num_threads(runtime["threads"])
        result["environment"] = {"python": platform.python_version(),
                                 "torch": str(torch.__version__), "numpy": np.__version__,
                                 "threads": torch.get_num_threads(), "device": "cpu",
                                 "dtype": "float64", "grad_enabled": torch.is_grad_enabled()}
        check("runtime", all(result["environment"][key] == runtime[key]
                             for key in ("python", "torch", "numpy", "threads", "device", "dtype"))
              and result["environment"]["grad_enabled"])
        features = torch.tensor(cfg["fixture"]["feature_numerators"],
                                dtype=torch.float64).reshape(4, 4, 4)
        features = features / cfg["fixture"]["feature_denominator"]
        observed = torch.tensor(cfg["fixture"]["observed"], dtype=torch.int64)
        result["input_pins"] = {"features": tensor_pin(features), "observed": tensor_pin(observed)}
        duplicate = features[:2].clone()
        duplicate[1, 0] = duplicate[0, 0]
        refusal("duplicate_public_root", lambda: _public_root_keys(
            duplicate, torch.tensor([0, 0], dtype=torch.int64)), "repeated_public_root")
        refusal("out_of_domain_terminal", lambda: finite_range(
            torch.tensor([-4.25], dtype=torch.float64), "domain"), "domain")

        with case("policy_target"):
            policy_model, policy_row, policy_owner = target("policy_target", "policy", None)
            initial_state = {name: value.detach().clone()
                             for name, value in policy_model.state_dict().items()}
            initial_numeric = numeric_parameters(policy_model)
            check("parameter_names", sorted(initial_state) == cfg["parameter_names"])
            check("parameter_words", sum(value.numel() for value in initial_state.values()) == 13046)
            policy_owner.backward()
            checkpoint()
            policy_gradient = policy_owner.gradients()
            policy_gradient_pins = {name: tensor_pin(value) for name, value in policy_gradient.items()}
            result["policy_gradient_pins"] = policy_gradient_pins
            policy_report = policy_owner.report()
            policy_value = float.fromhex(policy_report["root_value_hex"])
            check("policy.owner_consumed", policy_report["stage"] == "CONSUMED")
            check("policy.actor_nonzero", any(bool(policy_gradient[name].abs().sum() > 0)
                                              for name in ("actor.weight", "actor.bias")))
            check("policy.parameters_unchanged", numeric_parameters(policy_model) == initial_numeric)
            mutated = policy_owner.report()
            mutated["profile"]["mode"] = "corrupt"
            mutated["parameter_binding"]["parameters"][0]["sha256"] = "corrupt"
            check("report_deep_separation", policy_owner.report() == policy_report)
            gradient_copy = policy_owner.gradients()
            gradient_copy["actor.bias"][0].add_(1.0)
            check("gradient_copy_separation",
                  tensor_pin(policy_owner.gradients()["actor.bias"]) == tensor_pin(policy_gradient["actor.bias"]))
            before_replay = dict(work.summary())
            refusal("replay_value", policy_owner.value, "attempt_state_reject")
            refusal("replay_backward", policy_owner.backward, "attempt_state_reject")
            refusal("replay_capture", lambda: policy_owner.capture(features, observed), "attempt_state_reject")
            check("replay_no_model_work", work.summary() == before_replay)

        with case("policy_oracle"):
            policy_oracle_model, policy_oracle_row = work.new_model("policy_oracle", initial_state)
            policy_oracle, policy_oracle_gradient = fresh_oracle(
                policy_oracle_model, policy_oracle_row, features, observed,
                NduProfile(mode="policy", **cfg["profile"]))
            check("policy.oracle_fresh", policy_oracle_model is not policy_model)
            check("policy.oracle_same_numeric",
                  policy_oracle_row["numeric_parameters_after"] == initial_numeric)
            check("policy.root_oracle", math_isclose(policy_value, policy_oracle["mean_root"]))
            compare_gradients("policy", policy_gradient, policy_oracle_gradient)

        with case("soft_target"):
            soft_model, soft_row, soft_owner = target(
                "soft_target", "normalized_bellman", initial_state)
            soft_owner.backward()
            checkpoint()
            soft_gradient = soft_owner.gradients()
            soft_report = soft_owner.report()
            soft_value = float.fromhex(soft_report["root_value_hex"])
            check("soft.owner_consumed", soft_report["stage"] == "CONSUMED")
            check("soft.actor_absent", soft_gradient["actor.weight"] is None
                  and soft_gradient["actor.bias"] is None)
            check("soft.parameters_unchanged", numeric_parameters(soft_model) == initial_numeric)

        with case("soft_oracle"):
            soft_oracle_model, soft_oracle_row = work.new_model("soft_oracle", initial_state)
            soft_oracle, soft_oracle_gradient = fresh_oracle(
                soft_oracle_model, soft_oracle_row, features, observed,
                NduProfile(mode="normalized_bellman", **cfg["profile"]))
            check("soft.oracle_fresh", soft_oracle_model is not soft_model)
            check("soft.oracle_same_numeric", soft_oracle_row["numeric_parameters_after"] == initial_numeric)
            check("soft.root_oracle", math_isclose(soft_value, soft_oracle["mean_root"]))
            check("soft.oracle_actor_absent", "actor.weight" not in soft_oracle_gradient
                  and "actor.bias" not in soft_oracle_gradient)
            compare_gradients("soft", soft_gradient, soft_oracle_gradient)

        with case("policy_candidate"):
            check("candidate.gradient_source_unchanged",
                  {name: tensor_pin(value) for name, value in policy_gradient.items()} == policy_gradient_pins)
            candidate_model, candidate_row, candidate_owner = target(
                "policy_candidate", "policy", initial_state, policy_gradient)
            candidate_report = candidate_owner.report()
            candidate_value = float.fromhex(candidate_report["root_value_hex"])
            result["candidate"] = {
                "step_hex": float(cfg["candidate_step"]).hex(),
                "old_J_pi_hex": policy_value.hex(), "new_J_pi_hex": candidate_value.hex(),
                "actual_difference_hex": (candidate_value - policy_value).hex(),
                "positive_observed": candidate_value > policy_value,
                "positive_gain_required": False, "natural_improvement_claim": False,
            }
            check("candidate.fresh_model", candidate_model is not policy_model)
            check("candidate.new_owner", candidate_owner is not policy_owner)
            check("candidate.one_forward_no_backward",
                  candidate_report["forward_attempts"] == 1
                  and candidate_report["backward_attempts"] == 0)
            check("candidate.finite_value", -4.0 <= candidate_value <= 0.0)
            for name, parameter in candidate_model.named_parameters():
                expected = initial_state[name].clone()
                expected.add_(policy_gradient[name], alpha=cfg["candidate_step"])
                check("candidate.update." + name, torch.equal(parameter.detach(), expected))
            check("candidate.old_parameters_unchanged", numeric_parameters(policy_model) == initial_numeric)

        with case("parameter_mutation_refusal"):
            failure_model, failure_row = work.new_model("parameter_mutation_refusal", initial_state)
            failure_owner = InitialStateNduAttempt(
                failure_model, NduProfile(mode="normalized_bellman", **cfg["profile"]),
                source_freeze_sha256)
            work.attach(failure_row, failure_owner)
            failure_owner.capture(features, observed)
            with torch.no_grad():
                failure_model.actor.bias[0].add_(1.0 / 16.0)
            refusal("parameter_mutation_refused", failure_owner.value, "parameter_or_module_binding_changed")
            failure_report = failure_owner.report()
            check("mutation.failed_with_original_prefix", failure_report["stage"] == "FAILED"
                  and failure_report["forward_completed"] == 1
                  and failure_report["backward_attempts"] == 0
                  and failure_report["first_error"]["phase"] == "value")
            check("mutation.all_hooks_removed", failure_report["hook_installed"] == 28
                  and failure_report["hook_removed"] == 28)
            first_error = dict(failure_report["first_error"])
            before = dict(work.summary())
            refusal("mutation.no_replay", failure_owner.value, "attempt_state_reject")
            check("mutation.first_error_stable", failure_owner.report()["first_error"] == first_error)
            check("mutation.no_extra_work", work.summary() == before)

        check("all_models_distinct", len({id(model) for model in work.models}) == 6)
        check("exact_work", work.summary() == cfg["expected_work"], work.summary())
        check("six_cases_complete", len(result["cases"]) == 6
              and all(row["complete"] for row in result["cases"]))
        linear_total = sum(sum(row.get("owner", row)["linear_attempts"].values())
                           for row in work.rows)
        check("linear_work", linear_total == 684, linear_total)
        check("all_hooks_released", all(
            row.get("owner", {}).get("hook_installed", row.get("hooks_installed")) == 28
            and row.get("owner", {}).get("hook_removed", row.get("hooks_removed")) == 28
            for row in work.rows))
        per_model = {}
        for row in work.rows:
            own = row.get("owner", {})
            per_model[row["label"]] = [
                own.get("forward_attempts", 0) + row["oracle_forward_attempts"],
                own.get("backward_attempts", 0) + row["oracle_backward_attempts"]]
        check("per_model_work", per_model == cfg["per_model_work"], per_model)
        ids = [row["id"] for row in result["checks"]] + ["assertion_manifest"]
        check("assertion_manifest", len(ids) == len(set(ids))
              and sorted(ids) == sorted(cfg["expected_assertion_ids"]))
        result["complete"] = True
        result["current_case"] = None
    except BaseException as error:
        result["complete"] = False
        if result["first_error"] is None:
            result["first_error"] = error_row(result["current_case"] or "entry", error)
        raise
    finally:
        result["elapsed_ns"] = int((time.monotonic() - start) * 1_000_000_000)
        result["checks_completed"] = len(result["checks"])
        try:
            result["model_work"] = work.summary()
        except BaseException as error:
            result["cleanup_errors"].append(error_row("final_model_work", error))
            result["complete"] = False
            if result["first_error"] is None:
                result["first_error"] = error_row("final_model_work", error)
                raise
    encoded = canonical(result)
    if len(encoded) > cfg["caps"]["result_json_bytes"]:
        result["complete"] = False
        error = RuntimeError("result_json_cap")
        result["first_error"] = error_row("result", error)
        raise error
    return json.loads(encoded)


def math_isclose(left, right):
    # Independent scalar oracle is an approximate floating comparison, not an enclosure.
    import math
    return math.isclose(left, right, rel_tol=3e-7, abs_tol=3e-11)
