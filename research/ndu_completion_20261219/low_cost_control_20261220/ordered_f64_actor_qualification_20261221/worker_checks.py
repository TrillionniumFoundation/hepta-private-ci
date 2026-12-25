"""Completed-build gate and saved-reference comparisons without another model call."""
from pathlib import Path

from ieee_reference import exact, first_argmax, words
from qualification_common import completed, identity, read_json, require


def build_gate(path, args):
    root = Path(path).resolve()
    outer, outer_manifest = completed(root)
    cleanup = outer["descendant_cleanup"]
    require(outer["schema"] == "hepta.ordered-f64-actor.owned-stage.v1" and outer["phase"] == "build"
            and outer["source_freeze_sha256"] == args.freeze_sha256
            and outer["source_publication"] == args.publication
            and outer["actual_popen_wait_return"] == outer["kernel_expected_returncode"] == 0
            and outer["wait_confirmed"] is True and outer["timed_out"] is False
            and outer["output_complete"] is True and outer["journal_errors"] == []
            and outer["journal_close_confirmed"] is True
            and cleanup["complete"] is True and cleanup["final_waitid"] == "ECHILD"
            and cleanup["observed"] == [] and outer["identity_before"] == outer["identity_after"],
            "The build leader was truly waited and all owned descendants were closed")
    inner, inner_manifest = completed(root / "inner")
    require(outer["child_manifest"] == inner_manifest
            and outer["child_result"] == identity(root / "inner/RESULT.json")
            and inner["schema"] == "hepta.ordered-f64-actor.build.v1"
            and inner["publication"] == args.publication
            and inner["source_freeze_sha256"] == args.freeze_sha256
            and inner["identity_before"] == inner["identity_after"]
            and inner["native_calls"] == inner["model_calls"] == 0,
            "Actual wait binds the unchanged internal build and all artifact bytes")
    kernel = root / "inner/ordered_actor.so"
    helper = root / "inner/fenv_capture.so"
    kernel_identity, helper_identity = identity(kernel), identity(helper)
    require(kernel_identity == {"bytes": inner["hia_build"]["artifact_bytes"],
                                "sha256": inner["hia_build"]["artifact_sha256"]}
            and helper_identity == inner["capture_elf"], "Both exact resulting libraries")
    return kernel, kernel_identity, helper, helper_identity, dict(outer_manifest=outer_manifest,
        inner_manifest=inner_manifest, outer_result=identity(root / "RESULT.json"),
        inner_result=identity(root / "inner/RESULT.json"), actual_wait=0, echild=True)


def reference(case, abi_status, evaluate):
    if abi_status:
        result = dict(status=abi_status, output=None, products=0, additions=0, trace_words=[],
                      scope="independent owned ABI ranges; no Core invocation")
    else:
        result = evaluate(case["x"], case["parameters"], case["mask"], case.get("lengths", (768, 2328, 32)))
        result["scope"] = "independent exact dyadic sequential-RNE Core"
    if "expected_u64" in case:
        require(result["status"] == case["expected_u64"], "Predeclared microfixture full-u64 status")
    if result["status"] == 0:
        result_words = words(result["output"])
        if case.get("expected_scores") is not None:
            require(result_words[:3] == case["expected_scores"], "Explicit independent microfixture scores")
        if case.get("expected_action") is not None:
            require(result_words[3] == case["expected_action"], "Explicit independent microfixture first-tie action")
    return result


def case_record(case):
    return {key: value.hex() if type(value) is bytes else value for key, value in case.items()}


def reference_record(value):
    return {key: item.hex() if type(item) is bytes else item for key, item in value.items()}


def compare_legacy(case, status, actual_output):
    legacy = case.get("legacy")
    if legacy is None:
        return None
    result = dict(name=case["name"], group=case["group"], seed=case["seed"],
        source_rows=case["source_rows"], ordered_status=status,
        scope="saved reference only; no NumPy/generator/fallback invocation")
    if "saved_decision" not in legacy:
        result.update(legacy_integer_domain_status=legacy["status"],
            status_same_number=status == legacy["status"],
            status_semantics_equal=False, legacy_f64_logits_available=False,
            action_comparison_available=False)
        return result
    decision = legacy["saved_decision"]
    result.update(legacy_f64_logits_available=True, legacy=legacy,
        action_comparison_available=status == 0, original_softmax_action=legacy["original_softmax_action"],
        original_logit_argmax=legacy["original_logit_argmax"])
    if status != 0:
        return result
    require(type(actual_output) is bytes and len(actual_output) == 32, "Actual native output for saved comparisons")
    current = words(actual_output)
    saved = words(bytes.fromhex(decision["f64_logits_f64_le_hex"]))
    require(current[3] == first_argmax(current[:3], case["mask"]), "Returned action and actual current logits")
    result.update(ordered_output_hex=actual_output.hex(),
        logits_bitwise_equal=current[:3] == saved,
        ordered_action=current[3],
        action_diff_vs_original_softmax=current[3] != legacy["original_softmax_action"],
        action_diff_vs_saved_logit_argmax=current[3] != legacy["original_logit_argmax"],
        saved_softmax_vs_logit_argmax=legacy["original_softmax_action"] != legacy["original_logit_argmax"],
        exact_logit_differences=[{"numerator": (exact(a) - exact(b)).numerator,
                                 "denominator": (exact(a) - exact(b)).denominator}
                                for a, b in zip(current[:3], saved)])
    return result

