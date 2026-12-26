"""Strict sensitivity on five explicitly normalized saved-real complete laws."""
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
from checked_io import write_bytes, write_json
from dyadic_intervals import Engine, Interval as I, SCALE, fraction_record

EPSILONS = [F(0),F(1,100000),F(1,10000),F(1,1000),F(1,100)]
SCORE_ERRORS = [F(0),F(1,10000),F(1,1000),F(1,100)]
BASELINE = F.from_float(0.5069809708285984)
ETA = 4

def finite_f64(value):
    if type(value) is not float or not math.isfinite(value):
        raise ValueError("a finite original JSON F64 is required")
    return F.from_float(value)

def maximum(a,b):
    return -((-a).minimum(-b))

def diagnose(rec, protocol, output):
    engine = Engine(rec.event)
    output = Path(output)
    input_dir = output / "original_inputs"
    input_dir.mkdir(mode=0o700)
    laws, atom_count, sensitivity = [],0,[]
    def ex(x):
        return rec.invoke("exp",fraction_record(x),lambda:engine.exp(x),engine.counts)
    def log(x):
        return rec.invoke("log",x.record(),lambda:engine.log(x),engine.counts)
    threshold = {d:ex(-ETA*(BASELINE+d)) for d in SCORE_ERRORS}
    for spec in protocol["inputs"]:
        name = spec["name"]
        rec.event("law_input_intent",{"name":name,"identity":spec})
        path = Path(spec["path"])
        if path.is_symlink() or path.resolve(strict=True) != path or path.stat().st_size > 65536:
            raise ValueError("fixed ordinary bounded input path")
        raw = path.read_bytes()
        identity = {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
        if identity != {key:spec[key] for key in ("bytes","sha256")}:
            raise ValueError("fixed retained input identity")
        write_bytes(input_dir/(name+"_COMPLETE_ATOMS.json"),raw)
        rec.event("law_input_return",{"name":name,"identity":identity})
        document = json.loads(raw)
        rows = document["rows"]
        if type(rows) is not list or len(rows) != spec["rows"]:
            raise ValueError("fixed complete row count")
        masses, values, keys = [F(0),F(0)],[],set()
        work = spec["work"]
        # This deliberately recovers the original F64 multiplication result.
        # Saved net rewards already include this cost; it is not charged again.
        cost_f64 = work*0.0005
        cost = F.from_float(cost_f64)
        for index,row in enumerate(rows):
            if type(row) is not list or len(row) != 7:
                raise ValueError("seven-field original atom")
            context,event,target,token,mass,row_work,reward = row
            if (any(type(x) is not int for x in (context,event,target,token,row_work))
                    or context not in (0,1) or event not in range(spec["events"])
                    or target not in (0,1,2) or token not in range(10) or row_work != work):
                raise ValueError("fixed complete atom coordinates")
            key = (context,event,target,token)
            if key in keys:
                raise ValueError("duplicate complete atom")
            keys.add(key)
            p,g = finite_f64(mass),finite_f64(reward)
            if p < 0 or not -cost <= g <= 1-cost:
                raise ValueError("nonnegative mass and declared saved reward support")
            masses[context] += p
            values.append((row,p,g))
        expected_keys = {(c,e,y,k) for c in (0,1) for e in range(spec["events"])
                         for y in range(3) for k in range(10)}
        if keys != expected_keys or any(m <= 0 for m in masses):
            raise ValueError("complete two-context joint law")
        factors = [1/(2*m) for m in masses]
        a,b = ex(ETA*cost),ex(-ETA*(1-cost))
        span = a-b
        if span.lo <= 0:
            raise ValueError("strict positive declared support span")
        moment = raw_moment = I(0,0)
        normalized_sum,absolute_change = F(0),F(0)
        atom_records = []
        for index,(row,p,g) in enumerate(values):
            context = row[0]
            q,raw_q = p*factors[context],p/2
            rec.event("atom_moment_intent",{"law":name,"row":index,"mass":fraction_record(q),
                                          "net_reward":fraction_record(g)})
            integrand = ex(-ETA*g)
            weighted = I.rational(q)*integrand
            moment = moment+weighted
            raw_moment = raw_moment+I.rational(raw_q)*integrand
            normalized_sum += q
            absolute_change += abs(q-raw_q)
            record = {"row":row,"saved_mass_hex":row[4].hex(),"saved_reward_hex":row[6].hex(),
                "normalized_mass":fraction_record(q),"net_reward":fraction_record(g),
                "exponential_moment_integrand":integrand.record(),"weighted_term":weighted.record()}
            atom_records.append(record)
            atom_count += 1
            rec.event("atom_moment_return",{"law":name,"row":index,**record})
        if normalized_sum != 1:
            raise AssertionError("exact normalized complete probability mass")
        ce,raw_ce = -log(moment).divided_integer(ETA),-log(raw_moment).divided_integer(ETA)
        nominal_status = ("strict_nominal_pass" if moment.hi <= threshold[F(0)].lo else
                          "strict_nominal_fail" if moment.lo > threshold[F(0)].hi else "interval_unresolved")
        normalization_bound = I.rational(absolute_change)*a
        law = {"name":name,"source":spec,"rows":len(rows),"work":work,
            "original_cost_f64_hex":cost_f64.hex(),"cost_already_in_net_reward":fraction_record(cost),
            "declared_saved_support":{"lower":fraction_record(-cost),"upper":fraction_record(1-cost)},
            "original_conditional_mass":[fraction_record(m) for m in masses],
            "context_normalization_factors":[fraction_record(x) for x in factors],
            "original_unconditional_mass":fraction_record(sum(masses,F(0))/2),
            "normalized_unconditional_mass":fraction_record(normalized_sum),
            "total_absolute_coefficient_change":fraction_record(absolute_change),
            "normalization_moment_difference_upper_bound":normalization_bound.record(),
            "raw_unnormalized_moment":raw_moment.record(),
            "raw_log_transform_not_probability_CE":raw_ce.record(),
            "nominal_moment":moment.record(),"nominal_CE":ce.record(),"nominal_gate":nominal_status,
            "support_exp_max":a.record(),"support_exp_min":b.record(),"support_exp_span":span.record(),
            "atoms":atom_records,"sufficient_radius_by_score_error":[]}
        for d in SCORE_ERRORS:
            t = threshold[d]
            if a.hi <= t.lo:
                radius,reason = F(1),"support_upper_alone_suffices"
            elif moment.hi <= t.lo:
                radius,reason = min(F(1),F(t.lo-moment.hi,span.hi)),"directed_sufficient_margin"
            else:
                radius,reason = None,"no_nonnegative_margin_proved"
            law["sufficient_radius_by_score_error"].append({
                "score_error":fraction_record(d),"epsilon_sufficient":None if radius is None else fraction_record(radius),
                "certified":radius is not None,
                "reason":reason,"not_claimed_exact_maximum_radius":True,
                "threshold":t.record()})
        for epsilon in EPSILONS:
            displacement = I.rational(epsilon)*span
            high = a.minimum(moment+displacement)
            low = maximum(b,moment-displacement)
            if low.lo <= 0:
                raise ValueError("positive clipped moment lower bound")
            low_ce,high_ce = -log(high).divided_integer(ETA),-log(low).divided_integer(ETA)
            for d in SCORE_ERRORS:
                lower,upper = low_ce-I.rational(d),high_ce+I.rational(d)
                t = threshold[d]
                verdict = ("sufficient_for_fixed_B" if high.hi <= t.lo else
                    "conservative_margin_not_satisfied" if high.lo > t.hi else "interval_unresolved")
                result = {"name":name,"epsilon":fraction_record(epsilon),"score_error":fraction_record(d),
                    "lower_CE_bound_enclosure":lower.record(),"upper_CE_bound_enclosure":upper.record(),
                    "clipped_upper_nominal_score_moment":high.record(),
                    "score_shifted_threshold":t.record(),"gate":verdict,
                    "bound_failure_is_not_actual_robust_infeasibility":True}
                sensitivity.append(result)
                rec.event("sensitivity_return",result)
        write_json(output/(name+"_STRICT_LAW.json"),law)
        laws.append(law)
    if atom_count != 420 or len(laws) != 5 or len(sensitivity) != 100:
        raise AssertionError("fixed diagnostic dimensions")
    bare = {(json.dumps(x["epsilon"],sort_keys=True),json.dumps(x["score_error"],sort_keys=True)):x
            for x in sensitivity if x["name"]=="bare"}
    for result in sensitivity:
        key = (json.dumps(result["epsilon"],sort_keys=True),json.dumps(result["score_error"],sort_keys=True))
        comparator = bare[key]
        result["sufficient_over_uncertain_bare"] = (
            int(result["lower_CE_bound_enclosure"]["lo_numerator"]) >=
            int(comparator["upper_CE_bound_enclosure"]["hi_numerator"]))
    return {"schema":"hepta.robust-margin.saved-real-diagnostic.v1","passed":True,
        "baseline_fixed_f64":fraction_record(BASELINE),"eta":ETA,
        "laws":[{k:v for k,v in law.items() if k!="atoms"} for law in laws],
        "sensitivity":sensitivity,"counts":{"laws":5,"complete_atoms":420,"sensitivity_rows":100},
        "engine_counts":dict(engine.counts),"journal_calls":dict(rec.calls),
        "new_model_calls":0,"new_decoder_calls":0,"new_reverse_calls":0,"new_optimizer_steps":0,
        "old_517_reads":0,"empirical_TV_or_score_error_calibrated":False,
        "strict_semantics":"exact per-context-normalized saved F64 masses and net rewards as real dyadics",
        "does_not_prove_original_full_NumPy_IEEE_pipeline":True,
        "original_engineering_B_and_prior_failure_history_unchanged":True}
