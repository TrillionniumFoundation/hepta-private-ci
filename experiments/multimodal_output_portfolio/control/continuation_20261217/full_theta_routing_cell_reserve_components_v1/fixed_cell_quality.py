"""Quality-only fixed-Hamilton-cell view over the unchanged joint bundle.

No global objective function is replaced. All original F32 neural calls and
captured references are made by the pinned joint_ndu_bundle module first.
Only the three legacy quality scalars receive detached PHYSICAL leaf masses.
"""
import torch
import joint_ndu_bundle as joint

SEMANTICS = "fixed-anchor-Hamilton-leaf-mass"


def replace_quality_outputs(bundle, references, anchor, check):
    check()
    joint.need(bundle.purpose == "quality" and bundle.vjp_calls == 0
               and bundle.actor_vjp_calls == 0, "quality-only replacement before all six VJPs")
    references.validate(anchor)
    joint.need(bundle.seed_sha256 == anchor["seed_sha"]
               and bundle.references_sha256 == references.content_sha256,
               "same captured complete current-anchor graph")
    joint.finite(bundle.full_leaf_qualities, torch.float64, (73, 4), "all live media qualities")
    joint.finite(bundle.legacy_proxy_mass, torch.float64, (73,), "old exact-anchor leaf mass values")
    original_outputs = bundle.quality_outputs
    joint.need(len(original_outputs) == 6, "three modalities times two quality families")
    frozen_mass = bundle.legacy_proxy_mass.detach()
    joint.need(not frozen_mass.requires_grad and frozen_mass.grad_fn is None
               and joint.words(frozen_mass) == joint.words(bundle.legacy_proxy_mass),
               "only probability derivative is detached; forward values remain identical")
    new_outputs, records = [], []
    for mode in (1, 2, 3):
        check()
        even = 2*(mode-1)
        new_outputs.append(original_outputs[even])
        media_scalar = (frozen_mass*bundle.full_leaf_qualities[:, mode]).sum()
        saved_reference = joint.constant(references.six_expectation_hex[even+1], ())
        joint.need(joint.words(media_scalar) == joint.words(saved_reference),
                   "same original ordered 73 products and sum at the current anchor")
        exact_anchor = anchor["exact_quality"][even+1]
        base = media_scalar.new_tensor(float(exact_anchor))
        value = base+(media_scalar-saved_reference)
        joint.need(value.requires_grad and joint.words(value) == joint.words(original_outputs[even+1]),
                   "same legacy scalar value, new fixed-mass media derivative")
        new_outputs.append(value)
        records.append(dict(modality=mode, physical_leaf_count=73,
                            mass_sha256=joint.sha(joint.words(frozen_mass)),
                            value_f64_hex=joint.words(value).hex(),
                            reference_f64_hex=joint.words(saved_reference).hex(),
                            probability_derivative_zero=True,
                            feedback_state_and_heads_attached=True))
    joint.need(all(new_outputs[2*i] is original_outputs[2*i] for i in range(3)),
               "continuous qualities retain the original entire graph")
    bundle.quality_outputs = tuple(new_outputs)
    bundle.report["quality_only_cell_view"] = dict(
        schema="quality-only-fixed-Hamilton-cell.v1", semantics=SEMANTICS,
        original_joint_probability_lift_retained_for_global_objectives=True,
        continuous_output_tensor_objects_preserved=True,
        legacy_quality_mass_detached=True, physical_leaves=73,
        new_neural_forwards=0, additional_scalar_products=219,
        references_recaptured=False, original_global_objective_source_modified=False,
        hard_codec_or_machine_derivative_claimed=False, records=records)
    check()
    return bundle


def check_fixed_mass_native_receipt(quality_index, gradients, native_receipt):
    """No extra reverse pass: inspect the already charged native legacy result."""
    joint.need(type(quality_index) is int and 0 <= quality_index < 6, "fixed six-VJP index")
    if quality_index % 2 == 0:
        return dict(legacy=False, extra_VJP_calls=0)
    by_name = {row["name"]: (gradient, row)
               for gradient, row in zip(gradients, native_receipt["blocks"])}
    records = []
    for name in ("policy_w", "policy_b"):
        gradient, receipt = by_name[name]
        joint.need(receipt["source"] == "structurally_unused_zero"
                   and bool((gradient == 0).all())
                   and joint.words(gradient) == bytes(gradient.numel()*8),
                   "fixed-mass media scalar does not depend on policy parameters")
        records.append(dict(name=name, bytes=gradient.numel()*8,
                            sha256=joint.sha(joint.words(gradient)),
                            source="structurally_unused_zero"))
    return dict(legacy=True, quality_index=quality_index, policy_blocks=records,
                full_feedback_chain_not_detached=True, extra_VJP_calls=0)
