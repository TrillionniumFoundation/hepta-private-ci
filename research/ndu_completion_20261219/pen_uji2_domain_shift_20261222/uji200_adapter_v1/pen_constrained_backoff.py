"""Fixed 16 observed-score backoffs and the unchanged same-mu quality gate.
Pure saved-value arithmetic. No fit, exp, model, RNG, filesystem or Owner API.
"""
from fractions import Fraction
import hashlib
import json

MENU = ((8, 4), (6, 6), (4, 8))
EPS = Fraction(1, 512)
THRESHOLDS = (Fraction(0), Fraction(1, 32), Fraction(1, 8), None)
RULES = tuple((a, b) for a in range(4) for b in range(4))
BASELINE = 2
MAX_VERTICES = 2304
MAX_COEFFICIENT_TERMS = 6912
MAX_ERROR_TERMS = 4608

def need(ok, why):
    if not ok:
        raise ValueError(why)

def exact(value):
    if type(value) is Fraction:
        return dict(numerator=str(value.numerator), denominator=str(value.denominator))
    if type(value) is dict:
        return {k:exact(v) for k,v in value.items()}
    if type(value) in (list,tuple):
        return [exact(v) for v in value]
    return value

def canonical(value):
    return (json.dumps(exact(value), sort_keys=True, separators=(",",":"),
                       allow_nan=False)+"\n").encode()

def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def score_word(word):
    need(type(word) is str and len(word)==16 and
         all(c in "0123456789abcdef" for c in word), "one_saved_F64_word")
    bits=int.from_bytes(bytes.fromhex(word),"little")
    exponent=(bits>>52)&2047
    need(exponent!=2047, "finite_original_score")
    mantissa=bits&((1<<52)-1)
    shift=-1074
    if exponent:
        mantissa+=1<<52
        shift=exponent-1023-52
    sign=-1 if bits>>63 else 1
    return (Fraction(sign*mantissa*(1<<shift)) if shift>=0 else
            Fraction(sign*mantissa,1<<(-shift)))

def decode_scores(words):
    need(type(words) is list and len(words)==3, "three_original_score_words")
    return tuple(score_word(s) for s in words)

def choose(scores, rule_id):
    need(type(scores) is tuple and len(scores)==3 and
         all(type(s) is Fraction for s in scores) and
         type(rule_id) is int and 0<=rule_id<16, "fixed_exact_backoff_input")
    old=min(range(3),key=lambda a:(scores[a],a))
    if old==BASELINE:
        return BASELINE
    cutoff=THRESHOLDS[RULES[rule_id][old]]
    return old if cutoff is not None and scores[BASELINE]-scores[old]>=cutoff else BASELINE

def family(critic_pin, data_sha):
    need(type(critic_pin) is dict and set(critic_pin)=={"bytes","sha256"} and
         critic_pin["bytes"]==7776 and
         all(type(s) is str and len(s)==64 and
             all(c in "0123456789abcdef" for c in s)
             for s in (critic_pin["sha256"],data_sha)), "frozen_parent_pins")
    return dict(schema="hepta.pen-pair.fixed-score-backoff-family.v1",
        parent_critic=critic_pin, data_receipt_sha256=data_sha, menu=MENU,
        baseline=BASELINE, thresholds=THRESHOLDS, rules=RULES,
        gate="original_argmin; exact saved-F64 baseline-minus-best margin >= per-action threshold",
        tie="lowest original action index", infinity="always baseline for that selected action",
        prefix="same paid-model common-four state; no ID/label/future-output input",
        new_fit_calls=0, new_generator_updates=0, root_coin_calls=0,
        inherited_fit_pairs=512, historical_cal_and_test_already_exposed=True)

def _charge(work, key, amount, cap):
    need(type(work.get(key)) is int and 0<=work[key] and work[key]+amount<=cap, "fixed_work_cap:"+key)
    work[key]+=amount

def gate(base_errors, new_errors, lower, upper, checkpoint, work):
    n=len(base_errors)
    need(n==len(new_errors) and 1<=n<=256 and callable(checkpoint),
         "bounded_quality_rows")
    need(all(type(row) in (list,tuple) and len(row)==2 and
             all(type(v) is int and v in (0,1) for v in row)
             for row in list(base_errors)+list(new_errors)), "two_binary_output_errors")
    need(type(lower) is list and type(upper) is list and len(lower)==len(upper)==3 and
         all(type(v) is Fraction for v in lower+upper) and lower[0]==upper[0]==1 and
         0<lower[2]<=upper[2]<lower[1]<=upper[1]<1, "ordered_original_interval_atoms")
    old=[2-sum(row) for row in base_errors]
    new=[2-sum(row) for row in new_errors]
    delta=[sum(int(c==k)-int(b==k) for b,c in zip(old,new)) for k in range(3)]
    vertices=[]
    for i,(b,c) in enumerate(zip(old,new)):
        checkpoint()
        _charge(work,"vertex_rows",1,MAX_VERTICES)
        lo,hi=Fraction(0),Fraction(0)
        for k in range(3):
            _charge(work,"coefficient_terms",1,MAX_COEFFICIENT_TERMS)
            coefficient=Fraction(511*delta[k]+n*(int(c==k)-int(b==k)),512*n)
            lo+=coefficient*(lower[k] if coefficient>=0 else upper[k])
            hi+=coefficient*(upper[k] if coefficient>=0 else lower[k])
        vertices.append((lo,hi))
    errors=[]
    for j in range(2):
        d=[]
        for b,c in zip(base_errors,new_errors):
            _charge(work,"error_terms",1,MAX_ERROR_TERMS)
            d.append(c[j]-b[j])
        errors.append(Fraction(511*sum(d)+n*max(d),512*n))
    def moment(values, side):
        return sum((Fraction(values.count(k),n)*side[k] for k in range(3)),Fraction(0))
    before=(moment(old,lower),moment(old,upper))
    after=(moment(new,lower),moment(new,upper))
    ratio=(after[0]/before[1],after[1]/before[0])
    high=max(v[1] for v in vertices)
    low=max(v[0] for v in vertices)
    strict=high<0
    safe=all(x<=0 for x in errors)
    return dict(contexts=n,epsilon=EPS,moment_vertices=vertices,
        worst_moment_delta_upper=high,worst_moment_delta_lower=low,
        per_output_error_support=errors,
        strict_moment_improvement=strict,errors_nonincrease=safe,
        quality_passed=strict and safe,
        moment_status="certified_strict" if strict else
            ("strict_improvement_ruled_out" if low>=0 else "interval_unresolved"),
        baseline_moment=before,candidate_moment=after,uniform_ratio=ratio,
        uniform_CE_bounds=((1-ratio[1])/5,(1/ratio[0]-1)/5),
        same_mu_CE_gain_lower=(-high/5 if strict else None),
        full_physical_cost_passed=None,independent_generalization_passed=None)

def select_calibration(records):
    need(type(records) is list and len(records)==16 and
         [r["rule_id"] for r in records]==list(range(16)), "entire_fixed_calibration_family")
    feasible=[r for r in records if r["gate"]["quality_passed"]]
    if not feasible:
        return dict(rule_id=15,certified_improvement=False,
                    reason="no_calibration_rule_passes_original_quality_gate",
                    feasible_rules=[])
    best=min(feasible,key=lambda r:(r["gate"]["worst_moment_delta_upper"],
                                   r["gate"]["candidate_moment"][1],r["rule_id"]))
    return dict(rule_id=best["rule_id"],certified_improvement=True,
        reason="minimum_certified_worst_moment_upper_then_uniform_upper_then_rule_id",
        feasible_rules=[r["rule_id"] for r in feasible])

def admit_test_phase(selection, *, family_freeze_returns, selection_freeze_returns,
                     test_rows, test_read_attempts):
    need(type(selection) is dict and selection.get("certified_improvement") is True and
         type(selection.get("rule_id")) is int and 0<=selection["rule_id"]<16 and
         family_freeze_returns==selection_freeze_returns==1 and
         test_rows==test_read_attempts==0, "only_frozen_calibration_selection_may_read_test")
    return True
