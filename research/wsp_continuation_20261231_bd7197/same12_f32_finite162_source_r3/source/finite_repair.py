"""Unexecuted finite same12 F32 repair kernel. No IO, optimizer, model or RNG.
The caller must bind the exact saved input bytes and a separately reviewed owner.
"""
from fractions import Fraction
from hashlib import sha256
from itertools import product
from math import gcd
import re
import struct

N = 12
ROWS = 379
MAX_WORD = 0x7F7FFFFF
INPUT_BITS = 32768
STATE_BITS = 65536
LCM_BITS = 8192
ROW_BITS = 8704
OBJECTIVE_BITS = 9216
ZERO_COORDINATES = (1, 2, 3, 4, 11)
HEX = re.compile(r"(?:0|[1-9a-f][0-9a-f]*|-[1-9a-f][0-9a-f]*)\Z")
POSHEX = re.compile(r"[1-9a-f][0-9a-f]*\Z")


class Refused(ValueError):
    pass


def need(condition, message):
    if not condition:
        raise Refused(message)


class Meter:
    """A caller-owned wall/CPU stop callback is checked throughout the kernel."""
    def __init__(self, checkpoint):
        need(callable(checkpoint), "CHECKPOINT_REQUIRED")
        self.checkpoint = checkpoint
        self.counts = {}

    def tick(self, key, amount=1):
        self.checkpoint()
        need(type(amount) is int and amount >= 0, "COUNT_INCREMENT")
        self.counts[key] = self.counts.get(key, 0) + amount

    def integer(self, value, bits):
        self.checkpoint()
        need(type(value) is int and abs(value).bit_length() <= bits, "INTEGER_WIDTH")
        return value

    def fraction(self, value, bits=STATE_BITS):
        self.checkpoint()
        need(type(value) is Fraction, "EXACT_RATIONAL")
        need(max(abs(value.numerator).bit_length(), value.denominator.bit_length())
             <= bits, "RATIONAL_WIDTH")
        return value


def read_q(wire, meter):
    need(type(wire) is dict and set(wire) == {"numerator_hex", "denominator_hex"},
         "RATIONAL_WIRE")
    n, d = wire["numerator_hex"], wire["denominator_hex"]
    need(type(n) is str and type(d) is str and len(n) <= 8193 and len(d) <= 8192,
         "BOUNDED_HEX_TEXT")
    need(HEX.fullmatch(n) is not None and POSHEX.fullmatch(d) is not None,
         "CANONICAL_HEX")
    ni, di = int(n, 16), int(d, 16)
    meter.integer(ni, INPUT_BITS)
    meter.integer(di, INPUT_BITS)
    need(gcd(abs(ni), di) == 1, "REDUCED_RATIONAL")
    meter.tick("saved_rational_values_parsed")
    return Fraction(ni, di)


def qwire(value):
    need(type(value) is Fraction, "OUTPUT_RATIONAL")
    return {"numerator_hex": format(value.numerator, "x"),
            "denominator_hex": format(value.denominator, "x")}


def u32_word_integer(word, meter):
    """Signed exact F32 value = returned integer * 2**-149. No float conversion."""
    need(type(word) is int and 0 <= word < (1 << 32), "U32_WORD_NOT_BOOL")
    exponent, fraction = (word >> 23) & 255, word & 0x7FFFFF
    need(exponent != 255, "FINITE_F32_ONLY")
    magnitude = fraction if exponent == 0 else (fraction + (1 << 23)) << (exponent - 1)
    value = -magnitude if word >> 31 else magnitude
    meter.tick("F32_word_integer_decodes")
    return meter.integer(value, 277)


def positive_word_integer(word, meter):
    need(type(word) is int and 0 <= word <= MAX_WORD, "NONNEGATIVE_FINITE_HALF_WORD")
    return u32_word_integer(word, meter)


def brackets(half_value, meter):
    meter.fraction(half_value)
    need(half_value >= 0, "NONNEGATIVE_HALF_VALUE")
    n, d = half_value.numerator, half_value.denominator
    scaled = meter.integer(n << 149, STATE_BITS + 150)
    maximum = positive_word_integer(MAX_WORD, meter)
    need(scaled <= maximum * d, "NO_FINITE_F32_OVERFLOW")
    lo, hi, comparisons = 0, MAX_WORD + 1, 0
    while lo < hi:
        meter.tick("bracket_search_comparisons")
        comparisons += 1
        mid = (lo + hi) // 2
        if positive_word_integer(mid, meter) * d <= scaled:
            lo = mid + 1
        else:
            hi = mid
    need(comparisons <= 31 and lo > 0, "BRACKET_SEARCH_BOUND")
    lower = lo - 1
    lv = positive_word_integer(lower, meter)
    meter.tick("bracket_equality_comparisons")
    if lv * d == scaled:
        return lower, lower
    need(lower < MAX_WORD, "STRICT_UPPER_FINITE_WORD")
    return lower, lower + 1


def rne_half(half_value, meter):
    meter.tick("RNE_calls_attempted")
    lo, hi = brackets(half_value, meter)
    if lo == hi:
        chosen = lo
    else:
        lv = positive_word_integer(lo, meter)
        hv = positive_word_integer(hi, meter)
        left = 2 * (half_value.numerator << 149)
        right = (lv + hv) * half_value.denominator
        meter.tick("RNE_midpoint_comparisons")
        chosen = lo if left < right else hi if left > right else (lo if lo % 2 == 0 else hi)
    meter.tick("RNE_calls_returned")
    return chosen


def field_shape(raw, meter):
    need(type(raw) is bytes and len(raw) == 384, "EXACT_96_WORD_FIELD")
    words = struct.unpack("<96I", raw)
    values = tuple(u32_word_integer(w, meter) for w in words)
    need(all(values[j] == -values[48+j] for j in range(48)), "TWO_CENTERED_ROWS")
    half_words = []
    for h in range(N):
        p = 24 + 2*h
        x = values[48+p]
        need(x >= 0 and (values[p], values[p+1], values[48+p+1]) == (-x, x, -x),
             "NONNEGATIVE_CANONICAL_NUMERIC_PATTERN")
        half_words.append(words[48+p] & 0x7FFFFFFF)
    return {"words": words, "values": values, "half_words": tuple(half_words),
            "old48": tuple(words[48*r+j] for r in range(2) for j in range(24))}


def materialize(current_raw, current_half_words, chosen):
    """Same changed-coordinate policy as the frozen original materializer.
    Unchanged words retain their original signs, including signed zeros.
    Changed x=+0 writes [-0,+0;+0,-0] explicitly.
    """
    need(type(chosen) is tuple and len(chosen) == N and
         all(type(w) is int and 0 <= w <= MAX_WORD for w in chosen), "HALF_WORD_TUPLE")
    words = list(struct.unpack("<96I", current_raw))
    for h, w in enumerate(chosen):
        if w != current_half_words[h]:
            words[24+2*h] = w | 0x80000000
            words[25+2*h] = w
            words[72+2*h] = w
            words[73+2*h] = w | 0x80000000
    return struct.pack("<96I", *words)


def common_integer_scale(values, value_bits, meter):
    denominator = 1
    for value in values:
        meter.fraction(value, INPUT_BITS)
        need(abs(value.numerator) <= (value.denominator << value_bits),
             "FINITE_MAGNITUDE_CONTRACT")
        denominator = denominator // gcd(denominator, value.denominator) * value.denominator
        meter.integer(denominator, LCM_BITS)
        meter.tick("LCM_updates")
    coefficients = tuple(value.numerator * (denominator // value.denominator) for value in values)
    for coefficient in coefficients:
        meter.integer(coefficient, LCM_BITS + value_bits + 1)
    return denominator, coefficients


def prepare(domain_wire, kkt_wire, objective_wire, current_raw, parent_raw, incumbent_raw, meter):
    """Only fields needed for this fixed repair are interpreted.
    The JSON carrier also contains old TRAIN labels/features; those keys are not used here.
    Provenance, byte hashes and successful original KKT audit are external admission gates.
    """
    need(not getattr(meter, "prepare_started", False), "NO_PREPARATION_REENTRY")
    meter.prepare_started = True
    need(domain_wire["schema"] == "hepta.primary12.domain.v1", "DOMAIN_SCHEMA")
    need(type(domain_wire["rows"]) is list and len(domain_wire["rows"]) == ROWS, "EXACT_379_ROWS")
    need(kkt_wire["schema"] == "hepta.same12.independent-dense-kkt.v5", "SAVED_KKT_SCHEMA")
    need(kkt_wire["all379_primal_feasible"] is True and
         kkt_wire["all12_stationarity"] is True and
         kkt_wire["all379_complementarity"] is True and
         kkt_wire["unique_minimum_of_supplied_QP"] is True, "SAVED_KKT_STATUS")
    need(objective_wire["schema"] == "hepta.same12.supervised-objective.v5",
         "SAME_OBJECTIVE_SCHEMA")
    need(type(kkt_wire["point"]) is list and len(kkt_wire["point"]) == N
         and type(domain_wire["a0"]) is list and len(domain_wire["a0"]) == N
         and type(objective_wire["a0"]) is list and len(objective_wire["a0"]) == N,
         "BOUNDED_POINT_WIRES")
    target = tuple(read_q(v, meter) for v in kkt_wire["point"])
    anchor = tuple(read_q(v, meter) for v in domain_wire["a0"])
    need(len(target) == len(anchor) == N, "POINT_DIMENSION")
    need(tuple(i for i, v in enumerate(target) if v == 0) == ZERO_COORDINATES,
         "FROZEN_FIVE_ZERO_COORDINATES")
    need(all(v >= 0 for v in target), "NONNEGATIVE_CONTINUOUS_TARGET")
    need(anchor == tuple(read_q(v, meter) for v in objective_wire["a0"]), "ANCHOR_BINDING")
    current = field_shape(current_raw, meter)
    parent = field_shape(parent_raw, meter)
    incumbent = field_shape(incumbent_raw, meter)
    need(all(parent["values"][48*r+j] == 0 for r in range(2) for j in range(24,48)),
         "ORIGINAL_ZERO_POSTERIOR_PARENT")
    need(type(domain_wire["original_old24_words"]) is list
         and len(domain_wire["original_old24_words"]) == 48
         and all(type(w) is int and 0 <= w < (1 << 32)
                 for w in domain_wire["original_old24_words"]), "OLD48_U32_WIRE")
    # The zero-posterior parent is the budget anchor. Its old block may differ.
    # The frozen original old_cost retains that difference in the budget row.
    need(current["old48"] == incumbent["old48"]
         == tuple(domain_wire["original_old24_words"]),
         "ORIGINAL_OLD48_WORDS")
    current_a = tuple(Fraction(positive_word_integer(w, meter), 1 << 148)
                      for w in current["half_words"])
    need(current_a == anchor, "PHYSICAL_CURRENT_EQUALS_A0")
    meter.tick("payload_materializations_attempted")
    need(materialize(current_raw, current["half_words"], incumbent["half_words"]) == incumbent_raw,
         "SAVED_INCUMBENT_ORIGINAL_MATERIALIZER_PARITY")
    rows, lifted = [], []
    names = set()
    for index, item in enumerate(domain_wire["rows"]):
        need(type(item) is dict and set(item) == {"name", "constant", "coefficients", "origin"},
             "UNCHANGED_ROW_SCHEMA")
        name = item["name"]
        need(type(name) is str and 0 < len(name) <= 128 and name not in names, "UNIQUE_ROW_NAME")
        names.add(name)
        need(type(item["coefficients"]) is list and len(item["coefficients"]) == N,
             "BOUNDED_ROW_COEFFICIENTS")
        coefficients = tuple(read_q(v, meter) for v in item["coefficients"])
        constant = read_q(item["constant"], meter)
        need(len(coefficients) == N, "ROW_DIMENSION")
        denominator, ints = common_integer_scale((constant,) + coefficients, 192, meter)
        rows.append((name, constant, coefficients))
        lifted.append((name, denominator, ints))
        meter.tick("constraint_rows_lifted")
    need([r[0] for r in rows[:N]] == ["a_nonnegative_"+str(h) for h in range(N)],
         "ORIGINAL_NONNEGATIVE_PREFIX")
    need(rows[12][0] == "original_parent_budget" and
         all(name.startswith("protected_") for name,_,_ in rows[13:367])
         and [r[0] for r in rows[367:]] == ["finite_halfword_max_"+str(h) for h in range(N)],
         "EXACT_12_1_354_12_COMPOSITION")
    for h in range(N):
        unit = tuple(Fraction(int(j == h)) for j in range(N))
        need(rows[h][1] == 0 and rows[h][2] == unit, "ORIGINAL_NONNEGATIVE_ROW")
        need(rows[367+h][1] == Fraction((2**24-1)*2**105)
             and rows[367+h][2] == tuple(-v for v in unit), "ORIGINAL_FINITE_HULL_ROW")
    need(type(objective_wire["Q"]) is list and len(objective_wire["Q"]) == N
         and all(type(row) is list and len(row) == N for row in objective_wire["Q"])
         and type(objective_wire["f"]) is list and len(objective_wire["f"]) == N,
         "BOUNDED_OBJECTIVE_WIRES")
    Q = tuple(tuple(read_q(v, meter) for v in row) for row in objective_wire["Q"])
    f = tuple(read_q(v, meter) for v in objective_wire["f"])
    c = read_q(objective_wire["constant"], meter)
    need(len(Q) == len(f) == N and all(len(row) == N for row in Q), "OBJECTIVE_DIMENSION")
    need(all(Q[i][j] == Q[j][i] for i in range(N) for j in range(N)), "SAVED_Q_SYMMETRY")
    need(read_q(objective_wire["lambda"], meter) == Fraction(1,256), "LAMBDA_UNCHANGED")
    all_values = tuple(Q[i][j] for i in range(N) for j in range(N)) + f + (c,)
    obj_d, obj_ints = common_integer_scale(all_values, 320, meter)
    old_cost = read_q(domain_wire["old_cost"], meter)
    need(type(domain_wire["cost"]) is list and len(domain_wire["cost"]) == N,
         "BOUNDED_COST_WIRE")
    cost = tuple(read_q(v, meter) for v in domain_wire["cost"])
    need(len(cost) == N and all(v > 0 for v in cost), "POSTERIOR_COST")
    need(old_cost >= 0 and rows[12][1] == 4-old_cost
         and rows[12][2] == tuple(-v for v in cost), "ORIGINAL_BUDGET_ROW_BINDING")
    return {"meter":meter, "target":target, "anchor":anchor, "current":current, "parent":parent,
            "incumbent":incumbent, "current_raw":current_raw, "incumbent_raw":incumbent_raw,
            "rows":tuple(rows), "lifted":tuple(lifted), "Q":Q, "f":f, "constant":c,
            "objective_scale":obj_d, "objective_ints":obj_ints,
            "old_cost":old_cost, "cost":cost}


def fixed_candidate_set(context, meter):
    candidates, indices = [], {}
    def add(words, origin):
        need(type(words) is tuple and len(words) == N, "FIXED_CANDIDATE_DIMENSION")
        meter.tick("candidate_proposals")
        if words in indices:
            candidates[indices[words]]["origins"].append(origin)
            meter.tick("duplicate_proposals")
        else:
            indices[words] = len(candidates)
            candidates.append({"id":len(candidates), "half_words":words, "origins":[origin]})
    add(context["incumbent"]["half_words"], {"kind":"SAVED_TAU_HALF_INCUMBENT"})
    add(context["current"]["half_words"], {"kind":"ORIGINAL_CURRENT"})
    choices = []
    for i, value in enumerate(context["target"]):
        lo, hi = brackets(meter.fraction(value/2), meter)
        need((lo == hi == 0) if i in ZERO_COORDINATES else (lo < hi),
             "FROZEN_SEVEN_NONREPRESENTABLE_POSITIVE_COORDINATES")
        choices.append((lo,) if lo == hi else (lo,hi))
    corner_count = 0
    for words in product(*choices):
        add(tuple(words), {"kind":"ENDPOINT_CELL_CORNER", "ordinal":corner_count})
        corner_count += 1
    need(corner_count == 128, "EXACT_128_CELL_CORNERS")
    for k in range(2,34):
        tau = Fraction((1 << k)-1, 1 << k)
        point = tuple(meter.fraction(a + tau*(b-a))
                      for a,b in zip(context["anchor"], context["target"]))
        words = tuple(rne_half(meter.fraction(v/2), meter) for v in point)
        add(words, {"kind":"FIXED_NEAR_ENDPOINT_RAY", "k":k, "tau":qwire(tau)})
    need(meter.counts["candidate_proposals"] == 162 and len(candidates) <= 162,
         "FIXED_FINITE_PROPOSAL_BUDGET")
    return candidates


def integer_slacks(context, integers, meter):
    failed, digest, numerators = [], sha256(), []
    for index, (name, denominator, coeff) in enumerate(context["lifted"]):
        value = meter.integer(coeff[0] << 148, ROW_BITS)
        meter.tick("row_integer_shifts")
        for a,b in zip(coeff[1:], integers):
            term = meter.integer(a*b, ROW_BITS)
            value = meter.integer(value + term, ROW_BITS)
            meter.tick("row_integer_products")
            meter.tick("row_integer_additions")
        meter.tick("candidate_row_checks")
        if value < 0:
            failed.append(index)
        digest.update((str(index)+":"+name+":"+format(value,"x")+"\n").encode("utf-8"))
        numerators.append(value)
    return failed, digest.hexdigest(), numerators


def integer_objective(context, integers, meter):
    """All candidates share the positive denominator 2*D*2**296."""
    coeff = context["objective_ints"]
    value = meter.integer(coeff[-1] << 297, OBJECTIVE_BITS)
    meter.tick("objective_integer_shifts")
    for i in range(N):
        for j in range(i,N):
            product_i_j = integers[i]*integers[j]
            term = coeff[12*i+j] * product_i_j
            if i != j:
                term <<= 1
                meter.tick("objective_integer_shifts")
            value = meter.integer(value+term, OBJECTIVE_BITS)
            meter.tick("objective_integer_products",2)
            meter.tick("objective_integer_additions")
        term = (coeff[144+i]*integers[i]) << 149
        meter.tick("objective_integer_shifts")
        value = meter.integer(value+term, OBJECTIVE_BITS)
        meter.tick("objective_integer_products")
        meter.tick("objective_integer_additions")
    meter.tick("candidate_objective_evaluations")
    return value


def independent_final_check(context, words, raw, expected_numerator, meter):
    """Different decoding formula and Fraction summation for the selected field only."""
    actual_words = struct.unpack("<96I",raw)
    def value(w):
        sign = -1 if w >> 31 else 1
        exponent, fraction = (w >> 23)&255, w&0x7FFFFF
        need(exponent != 255, "FINAL_FINITE_WORD")
        mantissa = fraction if exponent == 0 else fraction+(1<<23)
        power = -149 if exponent == 0 else exponent-150
        meter.tick("independent_physical_word_decodes")
        return Fraction(sign*mantissa*(1<<power)) if power >= 0 else Fraction(sign*mantissa,1<<(-power))
    physical = tuple(value(w) for w in actual_words)
    need(tuple(actual_words[48*r+j] for r in range(2) for j in range(24)) ==
         context["current"]["old48"], "FINAL_OLD48_EXACT")
    need(all(physical[i] == -physical[48+i] for i in range(48)), "FINAL_CENTERING")
    point=[]
    for h in range(N):
        p=24+2*h
        a=physical[48+p]-physical[p]
        need(a >= 0 and physical[p+1]-physical[48+p+1] == a, "FINAL_PAIR_PATTERN")
        need(physical[48+p] == a/2 and physical[48+p+1] == -a/2, "FINAL_FOUR_WORDS")
        point.append(a)
    slacks=[]
    for name,constant,coeff in context["rows"]:
        slack=meter.fraction(constant+sum((a*b for a,b in zip(coeff,point)),Fraction()),OBJECTIVE_BITS)
        need(slack >= 0,"INDEPENDENT_FINAL_379_ROW_FAILURE")
        slacks.append({"name":name,"slack":qwire(slack)})
        meter.tick("independent_final_row_checks")
    meter.tick("independent_final_budget_checks")
    budget=context["old_cost"]+sum((a*b for a,b in zip(context["cost"],point)),Fraction())
    need(budget <= 4,"INDEPENDENT_ORIGINAL_PARENT_BUDGET")
    meter.tick("independent_final_objective_checks")
    score=context["constant"]+sum((a*b for a,b in zip(context["f"],point)),Fraction())
    score += sum((context["Q"][i][j]*point[i]*point[j] for i in range(N) for j in range(N)),Fraction())/2
    score=meter.fraction(score,OBJECTIVE_BITS)
    expected=Fraction(expected_numerator,2*context["objective_scale"]*(1<<296))
    need(score==expected,"INDEPENDENT_OBJECTIVE_PARITY")
    meter.tick("payload_materializations_attempted")
    need(materialize(context["current_raw"],context["current"]["half_words"],words)==raw,
         "FINAL_ORIGINAL_MATERIALIZER_PARITY")
    return {"point":[qwire(x) for x in point],"all379_slacks":slacks,
            "original_parent_weighted_L1":qwire(budget),"exact_objective":qwire(score),
            "old48_bit_equal":True,"full379_pass":True,"actual_consumer_called":False}


def repair(context, saved_incumbent_objective_wire, emit, checkpoint):
    """The owner must write each emitted record durably and stop on any exception.
    No best-so-far field is returned on incomplete enumeration.
    """
    need(callable(emit),"DURABLE_EMITTER_REQUIRED")
    meter=context["meter"]
    need(meter.checkpoint is checkpoint,"SAME_BUDGET_CHECKPOINT")
    need(not getattr(meter, "repair_started", False), "NO_PARTIAL_REENTRY")
    meter.repair_started = True
    candidates=fixed_candidate_set(context,meter)
    # This complete finite list is emitted before any new J evaluation.
    emit("CANDIDATE_SET",{"candidates":candidates,"proposals":162,
                         "unique_count":len(candidates),"selection":"MIN_EXACT_J_THEN_EARLIEST_ID"})
    best=None
    saved_baseline=read_q(saved_incumbent_objective_wire,meter)
    common_denominator=2*context["objective_scale"]*(1<<296)
    for candidate in candidates:
        meter.tick("candidates_attempted")
        emit("CANDIDATE_INTENT", {"id":candidate["id"], "half_words":candidate["half_words"],
                                  "origins":candidate["origins"]})
        integers=tuple(positive_word_integer(w,meter) for w in candidate["half_words"])
        failed,slack_digest,_=integer_slacks(context,integers,meter)
        objective=None
        if not failed:
            objective=integer_objective(context,integers,meter)
            if candidate["id"]==0:
                need(Fraction(objective,common_denominator)==saved_baseline,
                     "SAVED_INCUMBENT_OBJECTIVE_EXACT_PARITY")
            if best is None or objective < best[0]:
                best=(objective,candidate)
        else:
            need(not any(origin["kind"] in {"SAVED_TAU_HALF_INCUMBENT", "ORIGINAL_CURRENT"}
                         for origin in candidate["origins"]), "SAVED_FEASIBLE_BASELINE_FAILED")
        emit("CANDIDATE_RETURN",{"id":candidate["id"],"origins":candidate["origins"],
              "half_words":candidate["half_words"],"all379_pass":not failed,
              "failed_row_indices":failed,"lifted_slack_numerators_sha256":slack_digest,
              "objective_numerator_hex":None if objective is None else format(objective,"x"),
              "objective_common_denominator_hex":format(common_denominator,"x")})
        meter.tick("candidates_completed")
    need(best is not None and meter.counts["candidates_completed"]==len(candidates),
         "COMPLETE_ENUMERATION_REQUIRED")
    objective,chosen=best
    meter.tick("payload_materializations_attempted")
    raw=materialize(context["current_raw"],context["current"]["half_words"],chosen["half_words"])
    physical=independent_final_check(context,chosen["half_words"],raw,objective,meter)
    need(Fraction(objective,common_denominator) <= saved_baseline,"NO_WORSE_THAN_FIXED_INCUMBENT_J")
    result={"status":"COMPLETED_FINITE_SET_ONLY","selected_id":chosen["id"],
            "selected_origins":chosen["origins"],"selected_half_words":chosen["half_words"],
            "selected_payload_sha256":sha256(raw).hexdigest(),"selected_payload_bytes":len(raw),
            "exact_objective":qwire(Fraction(objective,common_denominator)),
            "independent_physical_check":physical,"counts":dict(meter.counts),
            "global_F32_grid_optimality_claimed":False,
            "training_objective_based_selection":True,
            "original_TRAIN_labels_embedded_in_saved_Q_f_constant":True,
            "new_consumer_or_holdout_quality_evaluation_performed":False,
            "same_original379_domain":True,"original_old48_fixed":True,
            "original_parent_budget_4":True,"model_or_consumer_calls":0,"solver_calls":0}
    emit("FINAL_SELECTED",result)
    return raw,result
