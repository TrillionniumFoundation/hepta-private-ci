"""SOURCE_ONLY: influence-aware real-model bounds for the fixed raw32 HCSN.

No model, Torch, PT, target, risk, H, sqrt, exp, optimizer or provider is used.
The public center binding does not authenticate private checkpoint bytes or
admit perturbed parameters. Actual floating-point bridges remain separate.
"""
from fractions import Fraction as Q
import hashlib
import json
import math
import struct
import hcsn_parameter_modulus as original

EPSILON = Q(4722366482869645, 1 << 72)
NEAR_THRESHOLD = Q(7378697629483821, 1 << 66)
NEAR_OUTER = Q(1, 1 << 13)
R_MAX = NEAR_OUTER ** 4 / 60
R_LIP = NEAR_OUTER ** 3 / 12
J = NEAR_OUTER ** 4 / 320
KINDS = ("image", "speech")
OUTPUTS = {"image": 784, "speech": 4096}
SOURCE_MODULE_SHA256 = "f5bc884b9b2be10c32286c76e6e16eb903f47d252fa79e218afb3f220ae31e40"


class InfluenceRefusal(ValueError):
    pass


def _need(condition, message):
    if not condition:
        raise InfluenceRefusal(message)


def _q(value, positive=False):
    _need(type(value) is Q and value >= 0 and
          max(value.numerator.bit_length(), value.denominator.bit_length()) <= 256,
          "nonnegative exact rational, at most 256 bits")
    _need(not positive or value > 0, "strictly positive rational")
    return value


def _dyadic_radius(value):
    value = _q(value)
    d = value.denominator
    _need(d & (d-1) == 0 and d.bit_length() <= 129,
          "terminal row radii share the dyadic grid of exponent at most 128")
    return value


def _begin(journal, operation):
    _need(type(journal) is dict and not journal, "fresh caller-owned journal")
    journal.update(status="STARTED", operation=operation, first_error=None,
                   model_calls=0, risk_calls=0, H_calls=0, sqrt_calls=0,
                   private_parameter_words_read=0, runtime_family_admitted=False,
                   floating_point_bridge_established=False)


def _failed(journal, error):
    journal.update(status="FAILED_OR_REFUSED", first_error={
        "type": type(error).__name__, "message": str(error)[:4096]})


def _binding(raw):
    _need(type(raw) is bytes and len(raw) == original.BINDING_BYTES and
          hashlib.sha256(raw).hexdigest() == original.BINDING_SHA256,
          "the complete frozen public 48-tensor center binding")
    binding = json.loads(raw)
    registry, shapes = binding["tensor_identities"], original._shapes()
    _need(set(registry) == set(shapes), "all 48 original tensor names")
    for name, shape in shapes.items():
        item = registry[name]
        _need(set(item) == {"shape", "dtype", "device", "sha256"} and
              item["shape"] == shape and item["dtype"] == "torch.float64" and
              item["device"] == "cpu", "complete original tensor metadata")
    return binding


def terminal_affine_box(binding_raw, row_radii, valid_speech_length, journal):
    """Four terminal tensors may vary; all other 44 tensors stay exactly fixed.

    row_radii[kind] has complete tuples weight_l1 and bias_abs. These are row-L1
    budgets, not per-element radii. Speech coordinates outside the valid prefix
    retain output bounds but do not enter its original masked MSE.
    """
    _begin(journal, "TERMINAL_AFFINE_BOX")
    journal.update(rows_started=0, rows_completed=0, current_row=None, rows={})
    try:
        binding = _binding(binding_raw)
        _need(type(valid_speech_length) is int and 1 <= valid_speech_length <= 4096,
              "fixed original speech valid-coordinate prefix")
        _need(type(row_radii) is dict and set(row_radii) == set(KINDS),
              "both complete modality row-radius declarations")
        summaries = {}
        changed = tuple(kind + ".decoder.2." + suffix
                        for kind in KINDS for suffix in ("weight", "bias"))
        for kind in KINDS:
            radii = row_radii[kind]
            _need(type(radii) is dict and set(radii) == {"weight_l1", "bias_abs"} and
                  all(type(radii[k]) is tuple and len(radii[k]) == OUTPUTS[kind]
                      for k in ("weight_l1", "bias_abs")),
                  "one exact radius pair for every original decoder output row")
            rows = journal["rows"][kind] = []
            diameter, slope = (Q(1), Q(1, 4)) if kind == "image" else (Q(2), Q(1))
            valid = OUTPUTS[kind] if kind == "image" else valid_speech_length
            mse_sum, maximum = Q(0), Q(0)
            for index, (weight, bias) in enumerate(zip(radii["weight_l1"], radii["bias_abs"])):
                row = dict(index=index, status="STARTED")
                rows.append(row)
                journal["current_row"] = (kind, index)
                journal["rows_started"] += 1
                weight, bias = _dyadic_radius(weight), _dyadic_radius(bias)
                error = min(diameter, slope * (weight + bias))
                mse = error * (2 * diameter - error)
                row.update(weight_l1=weight, bias_abs=bias, output_error=error,
                           squared_error_difference=mse,
                           included_in_original_quality=index < valid,
                           status="COMPLETE")
                maximum = max(maximum, error)
                if index < valid:
                    mse_sum += mse
                journal["rows_completed"] += 1
            summaries[kind] = dict(output_linf=maximum, masked_mse_error=mse_sum / valid,
                                   valid_coordinates=valid, complete_output_rows=OUTPUTS[kind])
        result = dict(
            schema="hepta.hcsn.terminal-affine-box.v1",
            center_binding_sha256=original.BINDING_SHA256, center_generation=binding["generation"],
            complete_center_tensors=48, potentially_changed_tensors=changed,
            exactly_fixed_tensors=tuple(sorted(set(binding["tensor_identities"]) - set(changed))),
            original_preferred_terminal_error=Q(1, 2) * summaries["image"]["masked_mse_error"]
                + Q(1, 4) * summaries["speech"]["masked_mse_error"],
            modalities=summaries, branch_bridge_added=Q(0),
            required_shared_trunk_and_decoder0_exact_equality=True,
            coordinate_bounds_in_caller_journal=True,
            no_new_input_or_model_forward=True,
            full_checkpoint_identity_or_admission_of_new_parameters=False,
            quality_requires_original_target_ranges_and_valid_mask=True,
            common_law_cost_and_history_correspondence_not_proved_here=True,
            floating_point_error_bound=False)
        journal.update(status="COMPLETE", result=result)
        return result
    except BaseException as error:
        _failed(journal, error)
        raise


def rms32_word_box(anchor_words, radius, lower_rms, lipschitz, normalized_bound, journal):
    """Only geometry on a real infinity-norm box around exact retained words.

    Does not prove that an ideal network trajectory belongs to this box. An
    observed machine anchor needs a separate bridge included in radius. Exact
    raw inputs may be declared real inputs; later layer words are not silently
    declared ideal network states.
    """
    _begin(journal, "RMS32_WORD_BOX")
    journal["words_completed"] = 0
    try:
        radius, lower_rms = _q(radius), _q(lower_rms)
        lipschitz, normalized_bound = _q(lipschitz, True), _q(normalized_bound)
        _need(type(anchor_words) is bytes and len(anchor_words) == 256,
              "all 32 immutable little-endian binary64 anchor words")
        journal["anchor"] = {"bytes": 256, "sha256": hashlib.sha256(anchor_words).hexdigest()}
        square_sum, maximum = Q(0), Q(0)
        for value, in struct.iter_unpack("<d", anchor_words):
            _need(math.isfinite(value), "finite anchor word")
            exact = Q.from_float(value)
            square_sum += exact * exact
            maximum = max(maximum, abs(exact))
            journal["words_completed"] += 1
        anchor_energy = square_sum / 32
        _need(lower_rms * lower_rms <= anchor_energy, "claimed anchor RMS lower bound")
        minimum = max(Q(0), lower_rms - radius)
        radicand = EPSILON + minimum * minimum
        # ||I-zz^T||_infinity < 4 for ||z||_2 <= 1 in dimension 32.
        if lipschitz >= 4096:
            effective_lipschitz = Q(4096)
        else:
            _need(lipschitz * lipschitz * radicand >= 16,
                  "uniform local RMS Lipschitz inequality")
            effective_lipschitz = lipschitz
        if normalized_bound >= 6:
            effective_bound = Q(6)
        else:
            _need(normalized_bound * normalized_bound * radicand >=
                  (maximum + radius) ** 2, "uniform normalized-coordinate bound")
            effective_bound = normalized_bound
        result = dict(schema="hepta.hcsn.rms32-word-box.v1", anchor_squared_rms=anchor_energy,
                      anchor_linf=maximum, radius=radius, lower_rms=lower_rms,
                      minimum_rms=minimum, denominator_squared_lower=radicand,
                      normalized_lipschitz=effective_lipschitz,
                      normalized_linf=effective_bound,
                      network_tube_inclusion_established=False,
                      machine_anchor_equals_ideal_center_established=False,
                      input_word_domain_not_a_network_execution=True)
        journal.update(status="COMPLETE", result=result)
        return result
    except BaseException as error:
        _failed(journal, error)
        raise


def near_branch_pair_bound(hit_interval, duration_interval, delta_ready,
                           delta_hit, delta_duration, journal):
    """Only the literal-real boundary correction; not a full network modulus."""
    _begin(journal, "NEAR_BRANCH_PAIR_CORRECTION")
    try:
        for values in (hit_interval, duration_interval):
            _need(type(values) is tuple and len(values) == 2, "closed interval")
            low, high = map(_q, values)
            _need(0 <= low <= high <= 1, "hit/duration interval in [0,1]")
        da, dh, dt = map(_q, (delta_ready, delta_hit, delta_duration))
        _need(da <= 1 and dh <= 1 and dt <= 1, "ready/hit/duration differences at most one")
        h0, h1 = hit_interval
        t0, t1 = duration_interval
        dh, dt = min(dh, h1-h0), min(dt, t1-t0)
        endpoints = tuple((h-Q(1, 4))*t for h in hit_interval for t in duration_interval)
        low, high = min(endpoints), max(endpoints)
        if low > -NEAR_THRESHOLD and high < NEAR_THRESHOLD:
            classification = "BOTH_NEAR"
        elif low >= NEAR_THRESHOLD or high <= -NEAR_THRESHOLD:
            classification = "BOTH_FAR"
        else:
            classification = "UNRESOLVED_BRANCH"
        if classification == "BOTH_FAR":
            bound, reason = Q(0), "exact integral branch has no polynomial correction"
        elif dh == 0 and dt == 0:
            bound, reason = J * da, "identical rates/duration share their entire correction coefficient"
        elif classification == "BOTH_NEAR":
            bound = min(2*J, Q(3, 16) * (
                R_MAX * (da + 3*dh + Q(7, 4)*dt)
                + R_LIP * (dh + Q(3, 4)*dt)))
            reason = "same analytic polynomial-correction branch"
        else:
            bound, reason = 2*J, "unresolved threshold crossing retains the old additive bound"
        result = dict(schema="hepta.hcsn.near-correction-pair.v1",
                      hit_interval=hit_interval, duration_interval=duration_interval,
                      gap_interval=(low, high), classification=classification,
                      delta_ready=da, delta_hit=dh, delta_duration=dt,
                      correction_difference_bound=bound, reason=reason,
                      threshold=NEAR_THRESHOLD, coarse_single_defect=J,
                      full_literal_state_recurrence_proved_here=False,
                      actual_machine_branch_or_roundoff_covered=False)
        journal.update(status="COMPLETE", result=result)
        return result
    except BaseException as error:
        _failed(journal, error)
        raise
