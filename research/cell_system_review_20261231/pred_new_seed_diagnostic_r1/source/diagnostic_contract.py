"""Fixed new-seed diagnostic contract. No promotion or owner authority."""
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import random

SCHEMA = "hepta.pred-new-seed.gaussian-direct.r1"
FAMILIES = (("markov_iid", 8), ("markov_high_hazard", 4))
METHODS = ("gaussian", "direct", "rho_1_128", "rho_0", "known_law_oracle")
PAIRS, LENGTH, SEED_BASE, FAMILY_OFFSET = 16, 64, 202701010900000, 10000
BOOTSTRAPS, BOOTSTRAP_BASE = 2000, 202701019990000
SHAPES = (1, 1, 1, 1)
RUNTIME_ID = "f1b54ab0345706c54a24475c4f2d20455d913887754a55edbe886bb1fe174768"
ARTIFACTS = (
    ("regime_rho_1_128.npz", "e4ec15b17cbf6d7bcb3faf75b98c696e8ce8c916ed06bd8762e12d278f21c4fd",
     "ee218ed3b6e446a3fbe01cb81e78d32b629785e012e0adfe596476fa07055630"),
    ("zero_reset_control.npz", "31d4d2fd20fe24928562aeed4f61c537e48df5657b5e09442c5ded56e336c877",
     "019133f85985f0b9b4095eba0c79855ea2edbe33d83fe8691e33df87a33b3b61"),
)
SUMMARY_FIELDS = ("posterior_plus", "posterior_p_mean", "posterior_h_mean",
                  "covariance_p_sign", "covariance_h_sign", "covariance_p_h")
METRICS = ("latent_nll", "latent_brier", "classification_utility",
           "observation_nll", "observation_brier", "conditional_latent_kl",
           "conditional_latent_brier", "conditional_classification_regret",
           "conditional_observation_kl", "conditional_observation_brier")
COMPARISONS = (
    ("gaussian", "rho_1_128"), ("gaussian", "rho_0"),
    ("direct", "rho_1_128"), ("direct", "rho_0"),
    ("gaussian", "direct"), ("rho_1_128", "rho_0"),
)
PRIMARY = ("gaussian", "rho_1_128", "latent_nll")
JOINT_TOLERANCE, SUMMARY_TOLERANCE = 2e-12, 2e-12
METRIC_TOLERANCE = 1e-10
SCORE_FIELDS = (*METRICS, "normalization_shift", "raw_latent_nll", "action")
FAMILY_TRACE_CAP = 96 * 1024**2
FAMILY_SIDECAR_CAP = 16 * 1024**2
FAMILY_ARCHIVE_CAP = 120 * 1024**2
TOTAL_ARTIFACT_CAP = 256 * 1024**2
WORK_CAP = 512 * 1024**2


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique_object(pairs):
    output = {}
    for key, value in pairs:
        require(key not in output, "duplicate JSON key")
        output[key] = value
    return output


def loads(raw):
    def bad_constant(value):
        raise ValueError("nonfinite JSON constant: "+value)
    return json.loads(raw, object_pairs_hook=unique_object, parse_constant=bad_constant)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode()


def write_json(path, value, cap=8*1024**2):
    import os
    raw = canonical(value)+b"\n"
    require(len(raw) <= cap, "JSON output cap")
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return dict(bytes=len(raw), sha256=sha(raw))


def fresh_inputs():
    """Exactly 32 RNG instances, 4096 categorical draws; mirrors are dependent."""
    result = []
    draws = instances = 0
    for group, (name, denominator) in enumerate(FAMILIES):
        for pair in range(PAIRS):
            seed = SEED_BASE+group*FAMILY_OFFSET+pair
            rng = random.Random(seed)
            instances += 1
            def categorical(bound):
                nonlocal draws
                draws += 1
                return rng.randrange(bound)
            latent = 1 if categorical(2) else -1
            truth, observed = [], []
            for cursor in range(LENGTH):
                if cursor and categorical(denominator) == 0:
                    latent = -latent
                observed.append(latent if categorical(5) else -latent)
                truth.append(latent)
            for mirror in (1, -1):
                result.append(dict(family=name, family_index=group, pair=pair,
                                   seed=seed, mirror=mirror, hazard_denominator=denominator,
                                   latent_truth=[mirror*x for x in truth],
                                   observations=[mirror*x for x in observed]))
    require((instances,draws,len(result)) == (32,4096,64), "complete generator call counts")
    return result, dict(rng_instances=instances,categorical_draws=draws,
                        base_observations=2048,delivered_mirrored_observations=4096)


def oracle_step(q, observation, cursor, hazard):
    prior = q if cursor == 0 else hazard+(1-2*hazard)*q
    forecast = Fraction(1, 5)+Fraction(3, 5)*prior
    q = (Fraction(4, 5)*prior/forecast if observation == 1
         else Fraction(1, 5)*prior/(1-forecast))
    require(Fraction(1, 29) <= q <= Fraction(28, 29), "known-law posterior bound")
    require(q.denominator.bit_length() <= 342, "known-law Fraction budget")
    return forecast, q


def metric_row(plus, minus, forecast, truth, observation, oracle_q, oracle_forecast):
    """Normalize a copy for scoring only; retain raw output and strict action.

    The scoring distribution is proportional to the two positive F64 outputs.
    Separate log probabilities avoid cancellation when one mass is tiny. No
    clipping, actor renormalization, weight edit or threshold edit occurs.
    """
    require(all(math.isfinite(x) for x in (plus, minus, forecast)), "finite score inputs")
    require(plus > 0 and minus > 0 and 0 < forecast < 1, "interior score inputs")
    norm = math.fsum((plus, minus))
    require(abs(norm-1) <= 1e-12, "raw readout normalization tolerance")
    lp, lm = math.log(plus)-math.log(norm), math.log(minus)-math.log(norm)
    qp = plus/norm
    action = 1 if plus > minus else -1
    target = int(truth == 1)
    oracle_plus, oracle_minus = float(oracle_q), float(1-oracle_q)
    ofp, ofm = float(oracle_forecast), float(1-oracle_forecast)
    lfp, lfm = math.log(forecast), math.log1p(-forecast)
    oracle_action = 1 if oracle_q > Fraction(1, 2) else -1
    return {
        "latent_nll": -(lp if target else lm),
        "latent_brier": (qp-target)**2,
        "classification_utility": int(action == truth),
        "observation_nll": -(lfp if observation == 1 else lfm),
        "observation_brier": (forecast-int(observation == 1))**2,
        "conditional_latent_kl": math.fsum((
            oracle_plus*(math.log(oracle_plus)-lp),
            oracle_minus*(math.log(oracle_minus)-lm))),
        "conditional_latent_brier": (qp-oracle_plus)**2,
        "conditional_classification_regret": float(abs(2*oracle_q-1))*int(action != oracle_action),
        "conditional_observation_kl": math.fsum((
            ofp*(math.log(ofp)-lfp), ofm*(math.log(ofm)-lfm))),
        "conditional_observation_brier": (forecast-ofp)**2,
        "normalization_shift": abs(qp-plus),
        "raw_latent_nll": -math.log(plus if target else minus),
        "action": action,
    }


def summarize(records):
    require(len(records) == 64, "both complete families required")
    result = {}
    resampling_draws = 0
    for group, (family, _) in enumerate(FAMILIES):
        rows = [r for r in records if r["family"] == family]
        require(len(rows) == 32, "complete family required")
        pairs = []
        for pair in range(PAIRS):
            twins = [r for r in rows if r["pair"] == pair]
            require([r["mirror"] for r in twins] == [1, -1], "complete ordered mirror pair")
            values = {m: {k: math.fsum(r["metrics"][m][k] for r in twins)/2
                          for k in twins[0]["metrics"][m]} for m in METHODS}
            pairs.append(dict(pair=pair, values=values))
        means = {m: {k: math.fsum(p["values"][m][k] for p in pairs)/PAIRS
                     for k in pairs[0]["values"][m]} for m in METHODS}
        rng = random.Random(BOOTSTRAP_BASE+group)
        # All comparisons use the same fixed resampling matrix within a family.
        resamples = [tuple(rng.randrange(PAIRS) for _ in range(PAIRS))
                     for _ in range(BOOTSTRAPS)]
        resampling_draws += BOOTSTRAPS*PAIRS
        comparisons = {}
        for candidate, baseline in COMPARISONS:
            fields = {}
            for metric in pairs[0]["values"][candidate]:
                diffs = [p["values"][candidate][metric]-p["values"][baseline][metric]
                         for p in pairs]
                estimates = sorted(math.fsum(diffs[i] for i in sample)/PAIRS
                                   for sample in resamples)
                mean = math.fsum(diffs)/PAIRS
                variance = math.fsum((x-mean)**2 for x in diffs)/(PAIRS-1)
                fields[metric] = dict(delta=mean, pair_differences=diffs,
                                      sample_sd=math.sqrt(variance),
                                      descriptive_bootstrap_interval=[estimates[49], estimates[1949]])
            comparisons[candidate+"_minus_"+baseline] = fields
        result[family] = dict(independent_pairs=PAIRS, dependent_flows=32, pairs=pairs,
                              means=means, comparisons=comparisons)
    require(resampling_draws == 64000, "complete descriptive resampling count")
    return result, dict(rng_instances=2,categorical_draws=resampling_draws,
                        bootstrap_replicates=4000,intervals_are_descriptive=True)


def general_capacity():
    slots = [2 if t == 0 else 2*t*(t+1) for t in range(65)]
    frames_per_family = 32*65*2
    masks = 32*sum((n+7)//8 for n in slots)
    gaussian = 32*65*2178
    direct = 32*sum(slots)
    bound = 8*(gaussian+direct)+masks+frames_per_family*(56+2016)+76
    require(bound <= FAMILY_TRACE_CAP, "general whole-slot capacity")
    return dict(frames_per_family=frames_per_family,
                gaussian_slots_per_family=gaussian, direct_slots_per_family=direct,
                full_slots_per_family=gaussian+direct,
                trace_bound_per_family=bound, trace_bound_total=2*bound,
                random_stream_support_assumption=False, compression_assumption=False)


def expected_calls():
    return dict(generate_inputs=1, gaussian_construct=1, direct_construct=1,
                baseline_load=2, gaussian_initial=64, direct_initial=64,
                baseline_initial=128, gaussian_step=4096, direct_step=4096,
                gaussian_summary=4160, direct_summary=4160,
                baseline_forecast=8192, baseline_step=8192, baseline_outputs=8192,
                fraction_oracle=4096, independent_integer_oracle=4096,
                independent_gaussian_transition=4096, independent_direct_transition=4096,
                independent_baseline_transition=8192, decoded_frames=8320,
                independent_table_construct=1, independent_gaussian_initial=64,
                independent_baseline_load=2, independent_baseline_initial=128,
                independent_summary=8320, baseline_saved_projection=8320,
                independent_record_scores=64, score_stream=64, statistics=1)


def score_stream(record):
    require(len(record["oracle"]) == LENGTH, "complete oracle timeline")
    metrics = {}
    per_step = {}
    for method in METHODS:
        values = {name: [] for name in METRICS}
        per_step[method] = []
        shifts, raw_nlls = [], []
        for t, (truth, observation, oracle) in enumerate(zip(
                record["latent_truth"], record["observations"], record["oracle"])):
            q = Fraction(int(oracle[0]), int(oracle[1]))
            f = Fraction(int(oracle[2]), int(oracle[3]))
            if method == "known_law_oracle":
                forecast, plus, minus = float(f), float(q), float(1-q)
            else:
                forecast, plus, minus = record["steps"][method][t][:3]
            score = metric_row(plus, minus, forecast, truth, observation, q, f)
            per_step[method].append([score[name] for name in SCORE_FIELDS])
            for name in METRICS:
                values[name].append(score[name])
            shifts.append(score["normalization_shift"])
            raw_nlls.append(score["raw_latent_nll"])
        metrics[method] = {name: math.fsum(items)/LENGTH for name, items in values.items()}
        metrics[method].update(terminal_latent_nll=values["latent_nll"][-1],
                               terminal_classification_utility=values["classification_utility"][-1],
                               raw_latent_nll=math.fsum(raw_nlls)/LENGTH,
                               maximum_normalization_shift=max(shifts))
    record["per_step_scores"] = per_step
    return metrics
