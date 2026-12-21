"""Fixed real-model bundle verification callable; ROOT alone executes.

Eight exact accepted-half contexts, two forwards each, no optimization, no new
checkpoint, no heldout and no feasibility reclassification. The enclosing
ROOT-reviewed carrier admits pinned files and enforces CPU/wall/memory/output
limits before calling verify_fixed. This file is not a standalone launch script.
"""
import math
import torch
import joint_ndu_bundle as api
import saved_forward_tangent as tangent

PROFILE_NAMES = {"mean": "mean", "ndu": "implicit_cubic_q8over9"}


def exact_pair(value):
    return [str(value.numerator), str(value.denominator)]


def compare_original_value(adjoint, anchor, assessment):
    arm, context = adjoint["arm"], anchor["context"]
    value = api.F.from_float(adjoint["value"])
    if arm == "resource":
        mass = [api.fraction(q) for q in assessment["laws"]["legacy_hamilton16"]["leaf_probabilities"][context]]
        expected = sum((p*(api.F(19,64)-api.F((10,15,19)[d],64))
                        for p,d in zip(mass,anchor["depths"])), api.F(0))
        lower, upper = expected, expected
    else:
        row = assessment["laws"]["legacy_hamilton16"]["profiles"][PROFILE_NAMES[arm]]["root_public_classes"][context]
        api.need(row["contexts"] == [context], "original contextwise root classes")
        lower, upper = map(api.fraction, row["value_interval"])
    tolerance = api.F(1,1 << 40)*(1+max(abs(value),abs(lower),abs(upper)))
    passed = abs(value-lower) <= tolerance and abs(value-upper) <= tolerance
    return dict(arm=arm, context=context, binary64_value=exact_pair(value),
                original_lower=exact_pair(lower), original_upper=exact_pair(upper),
                tolerance=exact_pair(tolerance), passed=passed,
                new_exact_inverse_searches=0, new_policy=False)


def verify_fixed(model, packets, anchors, assessment, check, write_blob, write_json, progress,
                 verify_forward_containers):
    api.need(type(progress) is dict and not progress and len(packets) == len(anchors) == 8,
             "fresh fixed eight-context functional request")
    before, layout = model.checkpoint()
    api.need(api.sha(before) == api.HALF and tuple(p["video_id"] for p in packets) == api.TRAIN_IDS
             and all(a["seed_sha"] == api.HALF and a["context"] == c
                     for c,a in enumerate(anchors))
             and len({a["root"] for a in anchors}) == 8, "accepted partial checkpoint and public cohort")
    api.need(all(p["split"] == "train" for p in packets), "no heldout consumption")
    totals = dict(contexts=0, quality_graphs=0, objective_graphs=0, heads=0,
                  policy=0, advance=0, captured_linear=0, initial_adapter_linear=0, captures=0,
                  quality_vjp=0, objective_vjp=0, channel_vjp=0, alias_vjp=0,
                  independent_jvp=0, independent_matvec=0, scalar_math_tanh=0,
                  native_policy_tanh_f64_scalars=0,
                  scalar_direction_comparisons=0, full_channel_word_comparisons=0,
                  alias_zero_word_comparisons=0, core_evaluations=0,
                  original_value_comparisons=0, complete_forward_raw_bytes=0,
                  actor_vjp=0, actor_coordinate_comparisons=0, tensor_law_comparisons=0)
    progress.update(stage="fixed_joint_functional", counters=totals, completed_contexts=[])
    weights = tangent.weights(model)
    reports, all_pass = [], True
    for context, (packet, anchor) in enumerate(zip(packets, anchors)):
        progress.update(context=context, stage="quality_forward")
        check()
        qbundle, refs = api.build_quality_and_capture(model, packet, anchor, check, write_blob)
        totals["quality_graphs"] += 1; totals["captures"] += 1
        write_json(f"context_{context:02d}/CAPTURED_REFERENCES.json",
                   {**refs.body(), "content_sha256": refs.content_sha256})
        qwords = {name: api.words(getattr(qbundle,name)) for name in
                  ("net_terminals","resource_terminals","raw_edge_weights","full_leaf_qualities",
                   "continuous_mass","legacy_proxy_mass")}
        qquality_words = api.words(torch.stack(qbundle.quality_outputs))
        qreport = qbundle.report
        policy_tanh, count = tangent.prepare_policy_tanh(qbundle, check)
        totals["scalar_math_tanh"] += count
        qdirections = [tangent.directional(qbundle, packet, anchor, weights, d, policy_tanh, check)
                       for d in tangent.DIRECTIONS]
        totals["independent_jvp"] += 3
        totals["independent_matvec"] += sum(x["counters"]["matrix_vector"] for x in qdirections)
        scalar_checks, native_receipts = [], []
        for index in range(6):
            progress.update(stage="quality_vjp", local=index)
            gradients, receipt = api.quality_vjp(qbundle, index, index != 5, check)
            projections = tangent.project_native(gradients)
            receipt.update(role="quality_"+str(index), direction_projections=[x.hex() for x in projections])
            native_receipts.append(receipt)
            for d, observed in enumerate(projections):
                row = tangent.compare(observed, qdirections[d]["quality"][index],
                                      ["quality",index,tangent.DIRECTIONS[d]])
                scalar_checks.append(row)
            totals["quality_vjp"] += 1
            del gradients
        api.need(qbundle.vjp_calls == 6, "six quality VJPs only")
        del qbundle, qdirections, policy_tanh
        progress.update(stage="objective_forward")
        obundle = api.build_objective(model, packet, anchor, refs, check, write_blob)
        totals["objective_graphs"] += 1
        api.need(all(api.words(getattr(obundle,n)) == raw for n,raw in qwords.items())
                 and api.words(torch.stack(obundle.quality_outputs)) == qquality_words,
                 "separate graphs reproduce the same fixed anchored outputs")
        policy_tanh, count = tangent.prepare_policy_tanh(obundle, check)
        totals["scalar_math_tanh"] += count
        odirections = [tangent.directional(obundle, packet, anchor, weights, d, policy_tanh, check)
                       for d in tangent.DIRECTIONS]
        totals["independent_jvp"] += 3
        totals["independent_matvec"] += sum(x["counters"]["matrix_vector"] for x in odirections)
        objectives, value_checks, actor_checks, ndu_gradient = [], [], [], None
        for arm in api.ARMS:
            progress.update(stage="objective_vjp", arm=arm)
            adjoint = api.objective_adjoint(obundle, arm)
            totals["core_evaluations"] += 1
            observed_actor = api.actor_vjp(obundle,adjoint,check)
            actor_checks.extend(tangent.compare_actors(obundle,anchor,adjoint,observed_actor))
            totals["actor_vjp"] += 1
            del observed_actor
            gradients, receipt = api.objective_vjp(obundle, adjoint, True, check)
            projections = tangent.project_native(gradients)
            receipt.update(role=arm, direction_projections=[x.hex() for x in projections])
            native_receipts.append(receipt)
            for d, observed in enumerate(projections):
                expected = tangent.objective_tangent(adjoint, odirections[d])
                scalar_checks.append(tangent.compare(observed, expected, [arm,tangent.DIRECTIONS[d]]))
            value_checks.append(compare_original_value(adjoint, anchor, assessment))
            objectives.append({**{k: v for k,v in adjoint.items() if k not in ("terminal","raw_weights")},
                               "terminal_cotangent_f64_hex": api.words(adjoint["terminal"]).hex(),
                               "raw_weight_cotangent_f64_hex": api.words(adjoint["raw_weights"]).hex()})
            if arm == "ndu":
                ndu_gradient, ndu_adjoint = gradients, adjoint
            else:
                del gradients
            totals["objective_vjp"] += 1
        progress.update(stage="two_channel_vjp")
        head_gradient, head_receipt = api.objective_vjp(obundle, ndu_adjoint, True, check, "terminal")
        weight_gradient, weight_receipt = api.objective_vjp(obundle, ndu_adjoint, True, check, "weights")
        totals["channel_vjp"] += 2
        head_receipt["role"], weight_receipt["role"] = "ndu_terminal_only", "ndu_raw_weight_only"
        native_receipts.extend((head_receipt,weight_receipt))
        channel = tangent.channel_check(ndu_gradient, head_gradient, weight_gradient)
        totals["full_channel_word_comparisons"] += channel["parameter_words"]
        del ndu_gradient, head_gradient, weight_gradient
        progress.update(stage="canonical_alias_cancellation")
        alias_gradient, alias_receipt = api.alias_cancellation_vjp(obundle, check)
        alias_zero = all(bool((g == 0).all()) for g in alias_gradient)
        alias_receipt.update(role="same_text_alias_cancellation", all_words_numeric_zero=alias_zero)
        native_receipts.append(alias_receipt)
        totals["alias_vjp"] += 1
        totals["alias_zero_word_comparisons"] += sum(g.numel() for g in alias_gradient)
        api.need(obundle.vjp_calls == 6 and obundle.actor_vjp_calls == 3 and len(native_receipts) == 12, "complete same finite backward budgets")
        oreport = obundle.report
        api.need(refs.content_sha256 == obundle.references_sha256 and model.checkpoint() == (before,layout),
                 "fixed references and the exact unchanged checkpoint")
        passed = all(r["passed"] for r in scalar_checks+value_checks+actor_checks) and channel["passed"] and alias_zero
        all_pass = all_pass and passed
        context_report = dict(context=context, video_id=packet["video_id"], checkpoint_sha256=api.HALF,
                              public_root_sha256=api.public_digest(anchor["root"]),
                              quality_forward=qreport, objective_forward=oreport,
                              reference_sha256=refs.content_sha256,
                              native_gradient_receipts=native_receipts,
                              independent_direction_checks=scalar_checks,
                              independent_raw_actor_checks=actor_checks,
                              complete_ndu_channel_check=channel, value_checks=value_checks,
                              objectives=objectives, functional_passed=passed,
                              common_feasible_seed=False, candidate_or_parameter_edit=False)
        write_json(f"context_{context:02d}/FUNCTIONAL.json", context_report)
        reports.append(context_report)
        totals["scalar_direction_comparisons"] += len(scalar_checks)
        totals["original_value_comparisons"] += len(value_checks)
        totals["actor_coordinate_comparisons"] += len(actor_checks)
        for forward in (qreport,oreport):
            totals["tensor_law_comparisons"] += forward["independent_law_value_comparisons"]
            totals["native_policy_tanh_f64_scalars"] += forward["adjoint_precision"]["native_policy_tanh_f64_scalars"]
            for field in ("head","policy","advance","captured_linear","initial_adapter_linear"):
                totals["heads" if field == "head" else field] += forward["counters"][field]
            totals["complete_forward_raw_bytes"] += sum(x["bytes"] for x in forward["forward_blobs"])
        totals["contexts"] += 1
        progress["completed_contexts"].append(context)
        del alias_gradient, obundle, odirections, policy_tanh
        check()
    expected = dict(contexts=8, quality_graphs=8, objective_graphs=8, heads=1216,
                    policy=144, advance=128, captured_linear=1616, initial_adapter_linear=64, captures=8,
                    quality_vjp=48, objective_vjp=24, channel_vjp=16, alias_vjp=8,
                    independent_jvp=48, independent_matvec=3792, scalar_math_tanh=640,
                    native_policy_tanh_f64_scalars=640,
                    scalar_direction_comparisons=216, full_channel_word_comparisons=6616984,
                    alias_zero_word_comparisons=6616984, core_evaluations=24,
                    original_value_comparisons=24, complete_forward_raw_bytes=58365696,
                    actor_vjp=24, actor_coordinate_comparisons=960, tensor_law_comparisons=5056)
    api.need(totals == expected and model.checkpoint() == (before,layout), "whole fixed finite menu and no new theta")
    forward_identity = verify_forward_containers()
    all_pass = all_pass and forward_identity["passed"]
    result = dict(schema="actual-joint-ndu-bundle-f32-primal-f64-adjoint-functional.v2",
                  menu_completed=True, functional_passed=all_pass, counters=totals,
                  checkpoint_sha256=api.HALF, actual_kappa_state="accepted_partial_79_of_96_unchanged",
                  thetaF=None, training_arms_executed=0, optimizer_calls=0, new_checkpoint_count=0,
                  fixed_profile=True, zero_running_reward=True, terminal_fee_charged_once=True,
                  fixed_reference_recapture_after_movement=False,
                  global_objective_averaging="per-context cotangents; outside average once only",
                  native_gradient_bytes_preserved=False,
                  native_full_VJP_dtype="F64 on all 16 shared parameter blocks",
                  native_primary_comparison_is_independent_JVP_substitution=False,
                  primary_comparison_is_F32_export=False,
                  original_16_forward_container_identity=forward_identity,
                  original_F32_mismatch_reclassified=False,
                  native_gradient_complete_block_hashes_and_fixed_projections_preserved=True,
                  all_forward_words_preserved=True,
                  numerical_tangent_tolerance_is_not_an_exact_roundoff_certificate=True,
                  exact_hard_codec_or_Q32_or_Hamilton_or_F32_derivative=False,
                  positive_actual_endpoints_inferred=False)
    write_json("RESULT.json", result)
    return result
