"""SOURCE_ONLY saved-Q2 center residual to local-RMS tube propagation.

Original T0/T1/T2 only. No Tensor/target/model forward/H/provider/replay.
New mathematical source enclosures and integer-root witnesses are separate work.
"""
from fractions import Fraction as Q
import hashlib
import math
from hcsn_trunk_tube import (
    Upper, KAPPA, K_DRIVE, TIME_LIPSCHITZ, ZETA, DT_MIN, DT_SPAN,
    _validated_norms)
from hcsn_influence_bounds import EPSILON, near_branch_pair_bound
from raw32_residual_intervals import Grid, need, largest_point_residual

SPECS = {
 "T0": ("image", "image_grid", 784, 25),
 "T1": ("speech", "speech_full", 4096, 128),
 "T2": ("speech", "speech_33", 33, 2)
}
HALF_WORDS = bytes.fromhex("000000000000e03f") * 32


def _saved_case(retained, case_id, row):
    need(case_id in SPECS and type(retained) is dict and retained.get("status") == "PASSED",
         "accepted original Q2 retained tree and fixed terminal case")
    kind, fixture_id, length, reads = SPECS[case_id]
    case, fixture = retained["cases"][case_id], retained["fixtures"][fixture_id]
    need(case["case_id"] == case_id and case["status"] == "PASSED_TERMINAL_FLOW" and case["kind"] == kind and
         case["fixture"] == fixture_id and case["budget"] == reads and
         fixture["kind"] == kind and fixture["valid_length"] == length and
         fixture["reads"] == reads, "complete original case identity")
    evidence = case["retained"]
    need(evidence["report"]["state_of_execution"] == "TERMINAL" and
         evidence["report"]["completed_reads"] == reads, "original successful terminal")
    need(type(fixture["words"]) is bytes and len(fixture["words"]) == 8*(784 if kind == "image" else 4096),
         "original complete fixture words")
    payload = fixture["words"] + (bytes(128) if kind == "image" else b"")
    need(type(payload) is bytes and hashlib.sha256(fixture["words"]).hexdigest() ==
         fixture["sha256"] and evidence["bank"] == payload, "actual complete immutable bank")
    blocks = tuple(tuple(h for h in case["hooks"] if h["kind"] == "block" and h["layer"] == layer)
                   for layer in (0, 1))
    need(all(len(x) == reads for x in blocks) and len(case["hooks"]) == 2*reads+1,
         "two complete original block prefixes and one decoder")
    need(all(case["hooks"][2*i] is blocks[0][i] and case["hooks"][2*i+1] is blocks[1][i]
             for i in range(reads)), "original block callback order")
    history = evidence["state_history_entries"]
    need(len(history) == reads+1 and history[0][0] == 0 and
         tuple(history[0][1]) == (HALF_WORDS,)*4, "original half-state initialization")
    consumed = evidence["consumed_input_history_entries"]
    need(len(consumed) == reads, "full successful consumed-input history")
    row["prefix_identity_rows"] = []
    for ordinal in range(reads):
        join = dict(ordinal=ordinal, status="STARTED")
        row["prefix_identity_rows"].append(join)
        for layer in (0, 1):
            block = blocks[layer][ordinal]
            need(block["outcome"] == "RETURNED_RETAINED" and
                 block["input_shape"] == [1, 1, 32] and
                 type(block["input_words"]) is bytes and len(block["input_words"]) == 256 and
                 len(block["returned_state_words"]) == 2 and
                 all(type(x) is bytes and len(x) == 256 for x in block["returned_state_words"]),
                 "complete original input/returned-state hook words")
        first = blocks[0][ordinal]["input_words"]
        need(first == payload[ordinal*256:(ordinal+1)*256] and
             consumed[ordinal][0] == ordinal and consumed[ordinal][1] == first,
             "actual raw32 ordinal and immutable bank join")
        successor = (tuple(blocks[0][ordinal]["returned_state_words"]) +
                     tuple(blocks[1][ordinal]["returned_state_words"]))
        need(history[ordinal+1][0] == ordinal+1 and
             tuple(history[ordinal+1][1]) == successor,
             "every saved successor matches both actual block returns")
        join.update(status="COMPLETE", input_sha256=hashlib.sha256(first).hexdigest(),
                    state_sha256=tuple(hashlib.sha256(x).hexdigest() for x in successor))
    need(tuple(evidence["retained_fast_state_words_field"]) == tuple(history[-1][1]),
         "last state identity")
    decoder = tuple(h for h in case["hooks"] if h["kind"] == "decoder")
    need(len(decoder) == 1 and decoder[0]["outcome"] == "RETURNED_RETAINED" and
         decoder[0]["input_shape"] == [1, 128] and
         decoder[0]["output_words"] == evidence["terminal_decoder_words"] ==
         case["returned_decoder_words"], "actual decoder terminal word join")
    row.update(kind=kind, valid_length=length, reads=reads,
               bank_sha256=hashlib.sha256(payload).hexdigest())
    return kind, length, reads, blocks, history, decoder[0]


def _state_range_radius(model, raw_pair):
    b, a = (model.raw(raw, 32) for raw in raw_pair)
    return max([max(abs(-ZETA-x), abs(1+ZETA-x)) for x in b] +
               [max(abs(x), abs(1-x)) for x in a])


def _state_residual(model, intervals, raw_pair):
    return max(largest_point_residual(intervals[i], model.raw(raw_pair[i], 32))
               for i in (0, 1))


def _rms_lower(g, energy):
    need(type(energy) is Q and energy >= 0, "exact saved input energy")
    n = (energy.numerator << (2*g.bits)) // energy.denominator
    row = dict(kind="SAVED_RMS_FLOOR", status="STARTED", energy=energy, integer_n=n)
    g.retain_primitive(row)
    g.isqrt_attempts += 1
    k = math.isqrt(n)
    g.isqrts += 1
    target = energy.numerator << (2*g.bits)
    need(k*k*energy.denominator <= target <
         (k+1)*(k+1)*energy.denominator, "saved RMS floor square witness")
    lower = Q(k, g.scale)
    row.update(status="COMPLETE", root=k, result=lower)
    return lower


def center_bridge_case(binding_raw, norm0, retained, case_id, model, journal,
                       *, interval_bits=160):
    need(type(journal) is dict and not journal, "fresh caller-owned bridge case")
    journal.update(status="STARTED", case_id=case_id, norms={}, steps=[],
                   interval_work={}, first_error=None,
                   new_Torch_model_forward_calls=0, new_H_or_risk_calls=0)
    g = u = None
    try:
        g, u = Grid(journal["interval_work"], interval_bits), Upper(interval_bits)
        _, radius = _validated_norms(binding_raw, norm0, journal["norms"], u)
        need(radius == 0, "original center-only norm object")
        kind, length, reads, blocks, history, decoder = _saved_case(retained, case_id, journal)
        m = lambda prefix: norm0["tensors"][prefix+".weight"]["center_norm"]
        out_norm = m(kind+".stem.blocks.0.out")
        drive_norm, time_norm = (m(kind+".stem.blocks.1."+name) for name in ("drive", "time"))
        e0 = e1 = Q(0)
        for ordinal in range(reads):
            row = dict(ordinal=ordinal, status="STARTED", state0_point={},
                       state1_point={}, layer0_output_point={}, branch_coordinates=[])
            journal["steps"].append(row)
            old = tuple(history[ordinal][1])
            after = tuple(history[ordinal+1][1])
            p0 = model.state_at_anchor(g, kind, 0, blocks[0][ordinal]["input_words"],
                                      old[:2], row["state0_point"])
            eta0 = _state_residual(model, p0["state_intervals"], after[:2])
            e0 = u.up(min(_state_range_radius(model, after[:2]), KAPPA*e0+eta0))
            output0 = model.layer0_output_at_saved_after(
                g, kind, p0, after[0], row["layer0_output_point"])
            input1_raw = blocks[1][ordinal]["input_words"]
            actual_input1 = model.raw(input1_raw, 32)
            eta_out = largest_point_residual(output0, actual_input1)
            input1_error = u.up(6*out_norm*e0+eta_out)
            row.update(layer0_point_residual=eta0, layer0_state_error=e0,
                       layer0_output_residual=eta_out, layer1_input_error=input1_error,
                       layer1_input_sha256=hashlib.sha256(input1_raw).hexdigest())
            p1 = model.state_at_anchor(g, kind, 1, input1_raw, old[2:],
                                      row["state1_point"])
            eta1 = _state_residual(model, p1["state_intervals"], after[2:])
            lower = _rms_lower(g, p1["input_squared_rms"])
            floor = max(Q(0), lower-input1_error)
            sigma2 = EPSILON+floor*floor
            inverse_upper = g.inverse_sqrt(g.point(sigma2))[1]
            need(inverse_upper*inverse_upper*sigma2 >= 1, "local-RMS inverse certificate")
            L = min(Q(4096), 4*inverse_upper)
            normalized_error = min(Q(12), L*input1_error)
            drive_delta, time_delta = drive_norm*normalized_error, time_norm*normalized_error
            nu = Q(0)
            for coordinate in range(32):
                h = p1["hit_intervals"][coordinate]
                t = p1["duration_intervals"][coordinate]
                dh, dt = min(Q(1), Q(3, 4)*drive_delta), min(Q(1), TIME_LIPSCHITZ*time_delta)
                hbox = (max(Q(0), h[0]-dh), min(Q(1), h[1]+dh))
                tbox = (max(DT_MIN, t[0]-dt), min(DT_MIN+DT_SPAN, t[1]+dt))
                branch = dict(coordinate=coordinate, hit_interval=hbox,
                              duration_interval=tbox, pair_journal={})
                row["branch_coordinates"].append(branch)
                bound = near_branch_pair_bound(hbox, tbox, Q(0), dh, dt, branch["pair_journal"])
                branch["result"] = bound
                nu = max(nu, bound["correction_difference_bound"])
            e1 = u.up(min(_state_range_radius(model, after[2:]),
                KAPPA*e1+K_DRIVE*drive_delta+TIME_LIPSCHITZ*time_delta+nu+eta1))
            row.update(status="COMPLETE", layer1_point_residual=eta1,
                       layer1_state_error=e1, saved_input_rms_lower=lower,
                       sigma_squared_lower=sigma2, inverse_sigma_upper=inverse_upper,
                       local_normalization_lipschitz=L, normalized_input_error=normalized_error,
                       drive_pre_difference=drive_delta, time_pre_difference=time_delta,
                       branch_input_forcing=nu, baseline_real_to_saved_input_error=input1_error)
        journal["decoder_point"] = {}
        pre_raw, out_raw = decoder["input_words"], decoder["output_words"]
        saved_pre = model.raw(pre_raw, 128)
        saved_latent = tuple(x for raw in history[-1][1] for x in model.raw(raw, 32))
        readout_error = max(abs((2*x-1)-y) for x, y in zip(saved_latent, saved_pre))
        output_bands = model.decoder_at_saved_pre_hook(g, kind, pre_raw, journal["decoder_point"])
        count = 784 if kind == "image" else 4096
        saved_output = model.raw(out_raw, count)
        decoder_residual = largest_point_residual(output_bands, saved_output)
        input_error = u.up(2*max(e0, e1)+readout_error)
        activation = Q(1, 4) if kind == "image" else Q(1)
        propagated = activation*m(kind+".decoder.2")*m(kind+".decoder.0")*input_error
        range_lo, range_hi = (Q(0), Q(1)) if kind == "image" else (Q(-1), Q(1))
        actual_range_radius = max(max(abs(range_lo-x), abs(range_hi-x)) for x in saved_output)
        final_error = u.up(min(actual_range_radius, propagated+decoder_residual))
        result = dict(schema="hepta.hcsn.saved-center-residual-bridge.v1",
            status=("FIXED_TRACE_REAL_LIFT_BRIDGE_WITH_COARSE_SOURCE_SCALE" if
                    model.scale_band == (Q(0), Q(1)) else
                    "CONDITIONAL_FIXED_TRACE_BRIDGE_ON_SOURCE_SCALE_PREMISE"),
            case_id=case_id, kind=kind, valid_length=length, reads=reads,
            generation=model.journal["generation"],
            binding_sha256=norm0["binding_sha256"],
            center_state_errors=(e0, e1), readout_transform_error=readout_error,
            source_decoder_point_residual=decoder_residual,
            final_real_center_to_saved_output_error=final_error,
            saved_output_in_nominal_range=all(range_lo <= x <= range_hi for x in saved_output),
            source_residual_scale_interval=model.scale_band,
            exact_original_residual_scale_word_observed=False,
            shared_input_and_source_generation_required=True,
            actual_FP_states_were_not_assumed_ideal=True,
            no_new_theta_FP_error_proof=True, no_new_distribution_error_proof=True,
            old_positive_radius_results_replaced=False,
            local_tube_field_source="complete per-step rows and original layer1input hook bytes",
            further_certificate_retention_and_source_admission_required=True)
        journal.update(status="COMPLETE", result=result)
        g.finish()
        return result
    except BaseException as error:
        journal.update(status="FAILED_OR_REFUSED", first_error=dict(
            type=type(error).__name__, message=str(error)[:4096]))
        raise
    finally:
        if g is not None:
            journal["interval_work"]["work"] = g.metadata()
        if u is not None:
            journal["bound_work"] = u.metadata()


def center_bridges_three(binding_raw, norm0, accepted_retained, journal,
                         *, interval_bits=160, residual_scale_band=(Q(0), Q(1))):
    """New interval arithmetic on exactly three saved successful Q2 traces.

    The caller establishes the complete private-evidence/source provenance.
    PASSED metadata alone is not an acceptance certificate. Every point journal
    is attached before invocation; failed calls must retain their prefix.
    """
    need(type(journal) is dict and not journal, "fresh caller-owned three-trace journal")
    journal.update(schema="hepta.hcsn.saved-center-residual-three.v1", status="STARTED",
        model_source={}, cases=[], cases_started=0, cases_returned=0, first_error=None,
        new_Torch_model_forward_calls=0, new_H_calls=0, new_risk_calls=0,
        original_science_replayed=False, private_word_provenance="EXTERNAL_CALLER_PRECONDITION",
        normal_Q2_collection_completed=False, narrower_scale_is_external_premise=True)
    model = None
    try:
        from raw32_residual_point_model import OriginalPointModel
        need(type(accepted_retained) is dict and accepted_retained.get("status") == "PASSED",
             "accepted original retained Q2 tree")
        model = OriginalPointModel(binding_raw, accepted_retained["restored_parameter_words"],
            journal["model_source"], residual_scale_band=residual_scale_band)
        need(model.journal["words_decoded"] == 346384,
             "exact active-center word decode count")
        for case_id in ("T0", "T1", "T2"):
            row = dict(case_id=case_id, status="STARTED", invocation_attempted=False,
                       returned=False, candidate_journal={})
            journal["cases"].append(row)
            row["invocation_attempted"] = True
            journal["cases_started"] += 1
            result = center_bridge_case(binding_raw, norm0, accepted_retained,
                case_id, model, row["candidate_journal"], interval_bits=interval_bits)
            row["returned"] = True
            journal["cases_returned"] += 1
            row.update(status="COMPLETE", result=result)
        work = tuple(row["candidate_journal"]["interval_work"]["work"] for row in journal["cases"])
        sums = {key: sum(item[key] for item in work) for key in (
            "integer_sqrt_attempts", "integer_sqrt_calls", "affine_rows_started",
            "affine_rows_completed", "affine_weight_coordinates_completed",
            "affine_endpoint_products_attempted", "affine_endpoint_products_completed")}
        need(journal["cases_started"] == journal["cases_returned"] == 3 and
             model.journal["mathematical_source_evaluations_started"] ==
             model.journal["mathematical_source_evaluations_returned"] == 468 and
             sums["integer_sqrt_attempts"] == sums["integer_sqrt_calls"] == 620 and
             sums["affine_rows_started"] == sums["affine_rows_completed"] == 38928 and
             sums["affine_weight_coordinates_completed"] == 1551360 and
             sums["affine_endpoint_products_attempted"] ==
             sums["affine_endpoint_products_completed"] == 3102720,
             "complete new mathematical workload counts")
        model.journal["status"] = "COMPLETE"
        result = dict(schema="hepta.hcsn.saved-center-residual-three-result.v1",
            status="COMPLETE_NEW_MATHEMATICAL_TRACE_BRIDGES",
            cases=("T0", "T1", "T2"), reads=(25, 128, 2),
            state_point_nodes=310, layer0_output_point_nodes=155, decoder_point_nodes=3,
            mathematical_source_point_nodes=468, counts=sums, per_case_work=work,
            full_parameter_word_identities=48, original_word_bytes_hashed=3583104,
            active_tensors_decoded=32, active_words_decoded=346384,
            exact_source_residual_scale_word_observed=False,
            residual_scale_interval=residual_scale_band,
            no_floating_point_operator_uniform_bound=True,
            no_new_checkpoint_or_policy_admission=True,
            no_old_radius_or_result_replacement=True,
            raw_private_words_and_source_acceptance_remain_external=True,
            normal_Q2_collection_completed=False,
            Torch_model_forward_calls=0, H_calls=0, risk_calls=0)
        journal.update(status="COMPLETE", result=result)
        return result
    except BaseException as error:
        journal.update(status="FAILED_OR_REFUSED", first_error=dict(
            type=type(error).__name__, message=str(error)[:4096]))
        raise
