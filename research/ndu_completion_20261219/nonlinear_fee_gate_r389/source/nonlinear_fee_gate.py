"""Conditional nonlinear-history gain to the existing exact u64 adapter.

This consumes previously justified declared-model output. It evaluates no risk,
H, inverse, model, or native code. Joins and digests do not establish the truth
of a physical model, tariff, or execution.
"""
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import json

from exact_fee_gate_adapter import GateInputs, pack

DIRECT = "OUTPUT_UTILITY_SURPLUS"
PRE_H = "BEFORE_COMMON_LOGCOSH_SETUP_H"
FALSE_FLAGS = (
    "actual_generator_admitted", "actual_R381_full_operator_admitted",
    "global_optimum_claimed", "original_80step_float_H_admitted",
    "machine_FP_or_score_bridge_established", "unmodeled_selector_cost_supported",
)


def require(value, message):
    if not value:
        raise ValueError(message)


def qwire(value):
    return {"numerator_hex": hex(value.numerator),
            "denominator_hex": hex(value.denominator)}


def fraction(value, label):
    """Only the two exact, reduced wire formats retained upstream."""
    if type(value) is list and len(value) == 2:
        n, d = value
        require(type(n) is str and type(d) is str and
                0 < len(n) <= 2500 and 0 < len(d) <= 2500,
                label + ": bounded exact rational wire")
        require(n == "0" or (n.lstrip("-").isdigit() and not n.startswith("+")),
                label + ": decimal numerator")
        require(d.isdigit(), label + ": decimal denominator")
        numerator, denominator = int(n), int(d)
        require(str(numerator) == n and str(denominator) == d,
                label + ": canonical decimal integers")
    elif type(value) is dict and set(value) == {"numerator_hex", "denominator_hex"}:
        n, d = value["numerator_hex"], value["denominator_hex"]
        require(type(n) is str and type(d) is str and
                0 < len(n) <= 2052 and 0 < len(d) <= 2052,
                label + ": bounded exact rational wire")
        numerator, denominator = int(n, 16), int(d, 16)
        require(hex(numerator) == n and hex(denominator) == d,
                label + ": canonical hexadecimal integers")
    else:
        raise ValueError(label + ": exact rational wire required")
    require(denominator > 0 and max(abs(numerator).bit_length(),
            denominator.bit_length()) <= 8192, label + ": rational domain or bit cap")
    result = F(numerator, denominator)
    require((result.numerator, result.denominator) == (numerator, denominator),
            label + ": reduced rational required")
    return result


def interval(value, label):
    if type(value) is dict and set(value) == {"lo", "hi"}:
        endpoints = value["lo"], value["hi"]
    else:
        require(type(value) is list and len(value) == 2, label + ": interval required")
        endpoints = value
    lo, hi = (fraction(x, label) for x in endpoints)
    require(lo <= hi, label + ": ordered interval required")
    return lo, hi


def fields(value, name):
    require(type(value) is dict and set(value) == {"type", "fields"} and
            value["type"] == name and type(value["fields"]) is dict,
            "snapshot " + name + " required")
    return value["fields"]


def band_snapshot(value):
    v = fields(value, "Band")
    require(set(v) == {"lo", "hi"}, "snapshot Band fields")
    lo, hi = fraction(v["lo"], "Band.lo"), fraction(v["hi"], "Band.hi")
    require(lo <= hi, "snapshot ordered Band")
    return lo, hi


def canonical_pin(value):
    """Semantic JSON pin; the saved reader separately binds original raw bytes."""
    stack, count = [(value, 0)], 0
    while stack:
        item, depth = stack.pop()
        count += 1
        require(count <= 100000 and depth <= 48, "binding tree cap")
        if type(item) is dict:
            require(all(type(k) is str and len(k) <= 256 for k in item), "binding keys")
            stack.extend((v, depth + 1) for v in item.values())
        elif type(item) is list:
            stack.extend((v, depth + 1) for v in item)
        elif type(item) is str:
            require(len(item) <= 4096, "binding string cap")
        elif type(item) is int:
            require(abs(item).bit_length() <= 8192, "binding integer cap")
        else:
            require(item is None or type(item) is bool, "binding excludes floating values")
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"),
                     ensure_ascii=True, allow_nan=False).encode("ascii")
    require(len(raw) <= 1 << 20, "binding serialization cap")
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class Context:
    problem_sha256: str
    policy_sha256: str
    objective_id: str
    epoch_id: str
    clock_id: str
    tariff_id: str
    root: str
    unit_id: str
    scalarization_id: str
    payment_phase: str
    common_setup_relation: str
    cost_scope: str
    model_scope: str


def slope_bounds(a, b, domain):
    require(a > abs(b), "strictly increasing common H")
    lo, hi = domain
    require(lo < hi, "nonempty common root domain")
    if hi <= 0:
        return (a-b, a) if b >= 0 else (a, a-b)
    if lo >= 0:
        return (a, a+b) if b >= 0 else (a+b, a)
    return a-abs(b), a+abs(b)


def map_kernel_witness(problem_snapshot, kernel, context, scale, journal,
                       origin="CALLER_SUPPLIED_ACCEPTED_KERNEL_OUTPUT"):
    """Map G, never a post-H value. Prior numerical/provenance acceptance is external."""
    require(type(journal) is dict and not journal, "fresh gate-mapping journal required")
    journal.update(schema="hepta.nonlinear-fee-gate.v1", status="STARTED",
                   stage="CONTEXT", origin=origin, first_error=None, projection=None,
                   adapter_entered=0, adapter_returned=0, result=None)
    try:
        require(type(context) is Context, "exact Context required")
        for key in Context.__dataclass_fields__:
            item = getattr(context, key)
            require(type(item) is str and 0 < len(item) <= 160, "bounded context " + key)
        journal["context"] = {k: getattr(context, k) for k in Context.__dataclass_fields__}
        require(origin in ("CALLER_SUPPLIED_ACCEPTED_KERNEL_OUTPUT", "HAND_DERIVED_FIXTURE"),
                "explicit witness origin")
        require(context.model_scope == "ONE_FROZEN_FULL_HISTORY_MODEL_FOR_BOTH_POLICIES",
                "one frozen declared model required")
        require(context.cost_scope == "COMPLETE_WITHIN_THE_DECLARED_MODEL",
                "complete declared cost scope required")
        p = fields(problem_snapshot, "NonlinearProblem")
        require(canonical_pin(problem_snapshot) == context.problem_sha256,
                "problem binding mismatch")
        require(type(kernel) is dict and kernel.get("schema") == "hepta.variance-history.logcosh-H.v1"
                and kernel.get("status") == "COMPLETE" and kernel.get("first_error") is None
                and type(kernel.get("calls_entered")) is int and kernel["calls_entered"] == 1
                and type(kernel.get("calls_returned")) is int and kernel["calls_returned"] == 1
                and kernel.get("whole_domain_admitted") is True,
                "complete admitted nonlinear kernel required")
        result = kernel["result"]
        require(type(result) is dict and
                result.get("operator_family") == "VARIANCE_F_LOGCOSH_H_REAL" and
                result.get("scope") == "DECLARED_FROZEN_FULL_OBSERVABLE_HISTORY_ONLY" and
                result.get("uncertainty_scope") == "PER_TRUE_MODEL_ENVELOPE_NOT_RECTANGULAR_EQUALITY",
                "declared nonlinear result scope required")
        require(all(result.get(k) is False for k in FALSE_FLAGS), "unestablished bridges must remain false")
        for key in ("objective_id", "epoch_id", "clock_id", "tariff_id"):
            require(p[key] == result[key] == getattr(context, key), key + " mismatch")
        require(p["root"] == context.root and p["information"] == result["information"] ==
                "FULL_OBSERVABLE_HISTORY", "root and full-history information binding")
        require(type(p["histories"]) is dict and 1 <= len(p["histories"]) <= 32,
                "bounded complete history set")
        for key in ("baseline", "candidate", "selected_policy", "local_margin", "gain_lower"):
            require(type(result[key]) is dict and result[key] == kernel[key] and
                    set(result[key]) == set(p["histories"]), key + " full-history join")
        require(canonical_pin(result["selected_policy"]) == context.policy_sha256,
                "selected policy binding mismatch")
        root = context.root
        gain = fraction(result["initial_gain_lower"], "initial G")
        require(gain >= 0 and gain == fraction(result["gain_lower"][root], "root G"),
                "nonnegative root difference G required")
        old, new = interval(result["baseline"][root], "baseline root"), interval(
            result["candidate"][root], "candidate root")
        require(gain <= new[1]-old[0], "root gain/value consistency")
        root_domain = band_snapshot(fields(p["histories"][root], "History")["domain"])
        require(all(root_domain[0] <= lo <= hi <= root_domain[1] for lo, hi in (old, new)),
                "root value enclosures inside declared history domain")
        profile = fields(p["profile"], "NonlinearProfile")
        h = fields(profile["h"], "HSpec")
        beta, delta = fraction(profile["beta"], "beta"), fraction(profile["delta"], "delta")
        payoff = band_snapshot(profile["payoff"])
        require(beta >= 0 and delta > 0 and beta*(payoff[1]-payoff[0]) <= 1,
                "same monotone variance-F profile required")
        kp = kernel["profile"]
        require(beta == fraction(kp["beta"], "journal beta") and
                delta == fraction(kp["delta"], "journal delta") and
                payoff == interval(kp["payoff"], "journal payoff"), "F profile join")
        a, b = fraction(h["a"], "H.a"), fraction(h["b"], "H.b")
        require(h["target"] in ("DECLARED_RATIONAL_A_B", "SOURCE_COEFFICIENT_REAL_LIFT",
                                "PROFILE_PARAMETER_REAL_LIFT"), "explicit common H target")
        require(h["target"] == result["h_target"] == kp["h_target"] and
                a == fraction(kp["h_a"], "journal H.a") and
                b == fraction(kp["h_b"], "journal H.b"), "common H profile join")
        require(a > abs(b), "strictly increasing common H")
        global_domain = (fraction(h["domain_low"], "global H low"),
                         fraction(h["domain_high"], "global H high"))
        require(global_domain == interval(kp["global_H_domain"], "journal H domain"),
                "global H domain join")
        journal["stage"] = "SETUP_JOIN"
        assessment = result["setup_assessment"]
        fee, slopes, domain, shared_cost, shared_rate = F(0), None, None, None, None
        if p["setup"] is None:
            require(context.payment_phase == DIRECT and context.common_setup_relation == "NO_SETUP",
                    "direct-output phase requires no extra setup")
            require(assessment.get("applied") is False and
                    fraction(assessment["net_gain_lower"], "direct gain") == gain and
                    fraction(assessment["net_gain_upper"], "direct upper") == new[1]-old[0],
                    "direct root assessment join")
            transported = gain
        else:
            require(context.payment_phase == PRE_H and
                    context.common_setup_relation == "SAME_C_AND_RATE_REALIZATION_IN_BOTH_RHS",
                    "pre-H common-realization setup required")
            setup = fields(p["setup"], "NonlinearSetup")
            require(setup["stage"] == PRE_H and assessment == kernel["setup_evaluation"] and
                    assessment["status"] == "COMPLETE" and assessment["stage"] == PRE_H,
                    "complete same setup evaluation required")
            observed = {}
            for key in ("common_cost", "incremental_candidate_cost", "common_rate", "domain"):
                observed[key] = band_snapshot(setup[key])
                require(observed[key] == interval(assessment[key], "setup " + key),
                        "setup " + key + " binding mismatch")
            shared_cost, shared_rate, domain = observed["common_cost"], observed["common_rate"], observed["domain"]
            extra = observed["incremental_candidate_cost"]
            require(shared_cost[0] >= 0 and extra[0] >= 0, "nonnegative setup invoices")
            fee = extra[1]
            require(global_domain[0] <= domain[0] < domain[1] <= global_domain[1],
                    "setup roots in common global H domain")
            slopes = slope_bounds(a, b, domain)
            admission = kernel["setup_admission"]
            require(domain == interval(admission["domain"], "setup admission domain") and
                    slopes == interval(admission["slopes"], "setup admission slopes") and
                    slopes == interval(assessment["slopes"], "setup evaluation slopes"),
                    "same setup slope and domain join")
            coarse = interval(admission["coarse_compressed_rhs"], "setup coarse RHS")
            exact_coarse = (root_domain[0]-shared_cost[1]-extra[1]+delta*shared_rate[0],
                            root_domain[1]-shared_cost[0]+delta*shared_rate[1])
            require(exact_coarse == interval(admission["coarse_exact_rhs"], "exact setup coarse RHS") and
                    coarse[0] <= exact_coarse[0] <= exact_coarse[1] <= coarse[1],
                    "setup coarse envelope join")
            left, right = interval(admission["lower_h"], "setup left H"), interval(
                admission["upper_h"], "setup right H")
            require(left[1] <= coarse[0] <= coarse[1] <= right[0],
                    "strict inner image inclusion required")
            old_rhs = (old[0]-shared_cost[1]+delta*shared_rate[0],
                       old[1]-shared_cost[0]+delta*shared_rate[1])
            new_rhs = (new[0]-shared_cost[1]-extra[1]+delta*shared_rate[0],
                       new[1]-shared_cost[0]-extra[0]+delta*shared_rate[1])
            require(old_rhs == interval(assessment["baseline_exact_rhs"], "baseline exact RHS") and
                    new_rhs == interval(assessment["candidate_exact_rhs"], "candidate exact RHS") and
                    all(coarse[0] <= lo <= hi <= coarse[1] for lo, hi in (old_rhs, new_rhs)),
                    "same invoice rate and root-value RHS join")
            for key in ("baseline_value", "candidate_value"):
                lo, hi = interval(assessment[key], key)
                require(domain[0] <= lo <= hi <= domain[1], "setup returned roots inside domain")
            difference = (gain-fee, new[1]-old[0]-extra[0])
            require(difference == interval(assessment["cancelled_rhs_difference"], "cancelled RHS"),
                    "pre-H root difference and fee join")
            low, high = slopes
            transported = difference[0]/(high if difference[0] >= 0 else low)
            upper = difference[1]/(low if difference[1] >= 0 else high)
            require(transported == fraction(assessment["net_gain_lower"], "signed net lower") and
                    upper == fraction(assessment["net_gain_upper"], "signed net upper"),
                    "signed inverse-difference unit join")
        interval_wire = lambda v: None if v is None else [qwire(x) for x in v]
        projection = dict(root=root, gross_difference_lower=qwire(gain), extra_fee_upper=qwire(fee),
                          pre_fee_unit=context.unit_id, scalarization_id=context.scalarization_id,
                          h_target=h["target"], h_a=qwire(a), h_b=qwire(b), delta=qwire(delta),
                          payment_phase=context.payment_phase, common_cost=interval_wire(shared_cost),
                          common_rate=interval_wire(shared_rate), setup_domain=interval_wire(domain),
                          setup_slopes=interval_wire(slopes), transported_gain_lower=qwire(transported),
                          origin=origin)
        require(assessment["conditional_positive"] is (transported > 0),
                "conditional positivity label join")
        journal.update(stage="EXACT_ADAPTER", projection=projection)
        journal["adapter_entered"] = 1
        packet = pack(GateInputs(gain, F(0), fee, scale, F(0),
                                 context.unit_id, context.payment_phase))
        journal["adapter_returned"] = 1
        journal["returned_packet"] = dict(
            arguments=[str(x) for x in packet.arguments],
            outward_errors=[qwire(x) for x in packet.outward_errors],
            scaled_margin=qwire(packet.scaled_margin), rounding_loss=qwire(packet.rounding_loss))
        require(packet.arguments[1] == 0 and packet.outward_errors[1] == 0 and
                0 <= packet.rounding_loss < 2, "relative gain has only two rounding errors")
        require(packet.scaled_margin < 2 or packet.expected(), "two-unit sufficient margin")
        output = dict(schema="hepta.nonlinear-fee-gate-result.v1", adapter=packet.record(),
                      binding=journal["context"],
                      projection=projection, integer_gate_expected=packet.expected(),
                      conditional_positive_gain=packet.expected(),
                      gate_false_does_not_prove_nonimprovement=True,
                      relative_zero_is_not_the_absolute_baseline_utility=True,
                      physical_generator_admitted=False, physical_cost_model_admitted=False,
                      native_execution_performed=False, native_identity_admitted=False,
                      deployment_authorized=False, global_optimum_claimed=False,
                      kernel_numerical_acceptance_recomputed=False)
        journal.update(status="COMPLETE", stage="RETURN", result=output)
        return packet, output
    except BaseException as error:
        try:
            journal.update(status="FAILED", first_error=dict(type=type(error).__name__, message=str(error)))
        except BaseException as retention_error:
            try:
                error.add_note("gate mapping prefix also failed: " + type(retention_error).__name__)
            except BaseException:
                pass
        raise
