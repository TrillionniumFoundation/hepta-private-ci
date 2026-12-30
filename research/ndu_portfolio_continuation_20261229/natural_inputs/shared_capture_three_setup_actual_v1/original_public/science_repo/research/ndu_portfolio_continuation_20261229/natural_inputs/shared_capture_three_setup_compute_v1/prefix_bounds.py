"""Exact support-wise comparison bounds; no square root, inverse, or numerical solver."""
from fractions import Fraction
from shared_capture_conditional_selector_v1.conditional_law import CellLaw
from .three_contract import all_plans
from shared_capture_copy_catalog_v1.copy_graph import terminal_ticks
from shared_capture_conditional_selector_v1.return_contract import canonical, digest, sha
from .three_contract import SCALE, Unsupported, exact_profile
from shared_capture_compute_choice_v1.choice_contract import fraction_record
from shared_capture_compute_choice_v1.interval_proof import difference_bounds

def _law(law):
    if type(law) is not CellLaw:
        raise Unsupported("the original nominal paired empirical CellLaw")
    sha(law.generation,"law generation")
    if type(law.capture_ids) is not tuple or any(type(x) is not str or not 0 < len(x) <= 64
                                               for x in law.capture_ids):
        raise Unsupported("fixed string capture identities")
    n = len(law.capture_ids)
    if (not 1 <= n <= 21 or len(set(law.capture_ids)) != n or law.query_capture_id in law.capture_ids
            or type(law.video_losses) is not tuple or len(law.video_losses) != n
            or type(law.sample_image_losses) is not tuple or len(law.sample_image_losses) != n
            or type(law.image_point) is not Fraction or not 0 <= law.image_point <= 1
            or max(abs(law.image_point.numerator).bit_length(),law.image_point.denominator.bit_length())>1080):
        raise Unsupported("fixed self-excluded paired support and image point")
    for row in law.video_losses:
        if type(row) is not tuple or len(row) != 4 or any(
                type(x) is not Fraction or not 0 <= x <= 1
                or max(abs(x.numerator).bit_length(),x.denominator.bit_length())>1075 for x in row):
            raise Unsupported("four exact nonnegative paired losses at most one")
    if any(type(x) is not Fraction or not 0 <= x <= 1
           or max(abs(x.numerator).bit_length(),x.denominator.bit_length())>1075
           for x in law.sample_image_losses):
        raise Unsupported("bounded image metadata")
    if sum(law.sample_image_losses,Fraction(0))/n != law.image_point:
        raise Unsupported("unchanged empirical image point construction")
    return n

def _plans(plans):
    expected = all_plans()
    if canonical(plans) != canonical(expected):
        raise Unsupported("the full immutable fifteen plans, fees and timing")
    profile = exact_profile()
    for plan in plans:
        if any(not 0 <= Fraction(step["fee_rate_ticks"],SCALE) <= profile["R"]
               for step in plan["steps"]):
            raise Unsupported("all intermediate fee choices preserve the common box")
    return {p["key"]:p for p in plans}, profile

def copy_replacements(plans):
    indexed, profile = _plans(plans)
    d,c = profile["d"],profile["C"]
    rows = []
    for k in range(5):
        copied = indexed["copy_video"+str(k)]
        learned = indexed["learned_video"+str(k)]
        absent = indexed["absent_video"+str(k)]
        costs = lambda p: [s["fee_rate_ticks"] for s in p["steps"]]
        lc = [a-b for a,b in zip(costs(learned),costs(copied))]
        ca = [a-b for a,b in zip(costs(copied),costs(absent))]
        if lc != [3924640,1583680,0,0,0,0,0,0] or ca != [0,131360,0,0,0,0,0,-100000]:
            raise Unsupported("original same-owner slot fee differences")
        learned_lower = d*Fraction(lc[0],SCALE)+d*d*Fraction(lc[1],SCALE)
        absent_lower = d**8*(Fraction(1,2)+Fraction(100000,SCALE))-c*c*Fraction(131360,SCALE)
        if learned_lower <= 0 or absent_lower <= 0:
            raise Unsupported("strict fixed-profile copy dominance")
        for mode,bound in (("learned",learned_lower),("absent",absent_lower)):
            rows.append({"dominated":mode+"_video"+str(k),"dominator":copied["key"],
                "generation_advantage_lower":fraction_record(bound),
                "basis":"bounded terminal loss and exact slot fees; feasibility separately observed"})
    return rows

def prefix_bounds(law, plans):
    n = _law(law)
    indexed, profile = _plans(plans)
    d,c = profile["d"],profile["C"]
    terminal = {k:terminal_ticks(law,"copy",k) for k in range(5)}
    rows, successors = [], {k:[] for k in range(5)}
    for k in range(5):
        for longer in range(k+1,5):
            diffs = [Fraction(b-a,SCALE) for a,b in zip(terminal[k],terminal[longer])]
            if len(diffs)!=n or min(diffs)<0:
                raise Unsupported("same paired floor law and nonnegative prefix improvement")
            fee = [Fraction(b["fee_rate_ticks"]-a["fee_rate_ticks"],SCALE)
                for a,b in zip(indexed["copy_video"+str(k)]["steps"],
                               indexed["copy_video"+str(longer)]["steps"])]
            lower,upper = difference_bounds(min(diffs),max(diffs),tuple(fee))
            edge = None
            if lower > 0:
                edge = (k,longer)
            elif upper < 0:
                edge = (longer,k)
            if edge is not None:
                successors[edge[0]].append(edge[1])
            rows.append({"short":k,"long":longer,
                "terminal_delta_min":fraction_record(min(diffs)),
                "terminal_delta_max":fraction_record(max(diffs)),
                "fee_delta_ticks":[int(a*SCALE) for a in fee],
                "generation_difference_lower":fraction_record(lower),
                "generation_difference_upper":fraction_record(upper),
                "strict_edge":None if edge is None else list(edge)})
    survivor_numbers = [k for k in range(5) if not successors[k]]
    if not survivor_numbers:
        raise Unsupported("strict dominance cannot eliminate every plan")
    coverage = {}
    for k in range(5):
        chain, current = [], k
        while successors[current]:
            if current in chain or len(chain)>=5:
                raise Unsupported("strict dominance cycle; reject the proof")
            chain.append(current)
            current = min(successors[current])
        coverage["copy_video"+str(k)] = {"retained":"copy_video"+str(current),"chain":chain+[current]}
    replacements = copy_replacements(plans)
    for row in replacements:
        coverage[row["dominated"]] = {"retained":coverage[row["dominator"]]["retained"],
            "copy_replacement":row["dominator"],"chain":coverage[row["dominator"]]["chain"]}
    return {"schema":"hepta.copy-three-prefix-dominance-record.v1","authority":"DENY_ALL",
        "law_generation":law.generation,"support_captures":list(law.capture_ids),
        "paired_terminal_ticks_sha256":digest({str(k):list(v) for k,v in terminal.items()}),
        "catalog_sha256":digest(plans),"copy_replacements":replacements,
        "pairwise_bounds":rows,"retained_keys":["copy_video"+str(k) for k in survivor_numbers],
        "coverage":coverage,"quantized_full_catalog_coverage":True,
        "true_conditional_coverage":None,"statistical_confidence":None,
        "host_units":{"terminal_atoms":5*n,"pair_support_differences":10*n,
                      "fee_terms":80,"unit_scope":"selected loop items, not all CPU instructions"},
        "numeric_roots":0,"native_calls":0,"current_future_reads":0}
