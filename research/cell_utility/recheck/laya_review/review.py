"""Independent fixed-aggregate audit. No upstream imports, models or arrays."""
from fractions import Fraction as Q
import hashlib
import json
from math import isqrt
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REF = "48370c50f61ca13cba5eb4d33c0f5df3a7fd13bf"
F = "laya_last_layer_feasibility/"
R = "laya_readonly/"
M = "laya_lora_protocol/LAYA_LORA_EDITING_PROTOCOL_ZH.md"
PARENT = "recorded_parent_four_scorer"
CURRENT = "current_candidate"
MENU = ["0", "1", "-1", "1/2", "2", "4095/4096", "4097/4096"]
TOL = Q(1, 10**12)  # Assumed absolute display error. Not an inferred property.
UNIT = Q(1, 2**24)
ROW_CAP = Q(5, 1000)
TOTAL_CAP = Q(25, 10000)


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def inputs(directory):
    spec = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))
    require(spec["commit"] == REF and len(spec["git_blobs"]) == 7, "input commit")
    raw = {}
    for name, expected in spec["git_blobs"].items():
        data = (Path(directory) / name).read_bytes()
        oid = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        require(oid == expected, "pinned input mismatch: " + name)
        raw[name] = data
    for prefix in [F, R]:
        manifest = json.loads(raw[prefix + "PUBLIC_MANIFEST.json"])
        entries = manifest["files"]
        if prefix == R:
            entries = {v["path"]: v for v in entries}
        else:
            require(manifest["complete_adapter_and_base_payloads_excluded"], "public inputs")
        for name, data in raw.items():
            if not name.startswith(prefix) or name.endswith("PUBLIC_MANIFEST.json"):
                continue
            meta = entries[name[len(prefix):]]
            require(meta["bytes"] == len(data) and
                    meta["sha256"] == hashlib.sha256(data).hexdigest(), "manifest mismatch")
    fixed = json.loads(raw[F + "FEASIBILITY_RESULT.public.json"], parse_float=Q)
    old = json.loads(raw[R + "read_only_replay_v1/RESULT.public.json"], parse_float=Q)
    protocol = json.loads(raw[F + "ANALYSIS_PROTOCOL.public.json"])
    require(protocol["frozen_affine_scale_menu"] == MENU and
            protocol["models"] == [PARENT, CURRENT], "scale menu")
    require(fixed["base_layer"]["bias_value_exact"] == "647/32768" and
            fixed["base_layer"]["weight"]["shape"] == [1, 768], "frozen base")
    audit = raw[R + "LAYA_REAL_CHECKPOINT_AUDIT_ZH.md"].decode()
    for model, line in [(PARENT, "父候选 F32"), (CURRENT, "候选 F32")]:
        item = fixed["adapters"][model]
        identity = item["identity"]
        require(item["factor_shapes"] == {"A": [1, 768], "B": [1, 1]} and
                ("| %s 适配器 | %d | " % (line, identity["bytes"]) +
                 chr(96) + identity["sha256"] + chr(96) + " |") in audit, "adapter link")
    require("每层0.005/全局0.0025" in raw[M].decode() and
            fixed["source_and_bounded_input_identities"]["model.py"]["sha256"]
            in raw[M].decode(), "profile link")
    return fixed, old


def decimal(x, up, places=21):
    n = x * 10**places
    i = -((-n) // 1) if up else n // 1
    a, b = divmod(abs(i), 10**places)
    return ("-" if i < 0 else "") + str(a) + "." + str(b).zfill(places)


def show(pair):
    return [decimal(pair[0], False), decimal(pair[1], True)]


def root(x, up=False):
    require(x >= 0, "negative radicand")
    n = 10**34
    i = isqrt((x * n**2) // 1)
    return Q(i + int(up and i*i < x*n*n), n)


def squared(rec):
    item = rec["squared_norm_exact"]
    return Q(int(item["numerator"]), int(item["denominator"]))


def geometry(d1, dm, delta2, tol=TOL):
    # u=p/||p||, v=c/||p||, e=v-u. E=e.e, g=u.e.
    require(d1 > tol and dm > tol and delta2 > 0, "positive inputs")
    E0, E1 = (d1-tol)**2, (d1+tol)**2
    g0, g1 = ((dm-tol)**2-4-E1)/4, ((dm+tol)**2-4-E0)/4
    a0, a1 = 1 + 2*g0 + E0, 1 + 2*g1 + E1
    require(0 < g0 <= g1 and g1*g1 < E0, "fixed positive Gram witness")
    dmin2 = ((E0-g1*g1)/a1, (E1-g0*g0)/a0)
    center = ((1+g0)/a1, (1+g1)/a0)
    pnorm = (root(delta2/E1), root(delta2/E0, True))

    def distance(s):
        # Independent from the four other reported scales.
        k = 2*s*(s-1)
        c0, c1 = sorted((k*g0, k*g1))
        return (root((s-1)**2 + c0 + s*s*E0),
                root((s-1)**2 + c1 + s*s*E1, True))

    def span(budget):
        if budget**2 < dmin2[0]:
            return None
        require(budget**2 >= dmin2[1], "ambiguous at display precision")
        lo = root((budget**2-dmin2[1])/a1)
        hi = root((budget**2-dmin2[0])/a0, True)
        return [show((center[0]-hi, center[1]-lo)), show((center[0]+lo, center[1]+hi))]

    audit = {"parent_norm": show(pnorm), "s_star": show(center),
             "D_star": show((root(dmin2[0]), root(dmin2[1], True))),
             "relative_c_norm": show((root(a0), root(a1, True))),
             "s_intervals_at_combined_budgets":
                 {str(x): span(Q(x)) for x in ["0.004685", "0.004687", "0.005"]}}
    return audit, distance, pnorm, root(a1, True)


def rounding(parent_lower):
    # All radii divided by ||p||. 28 exceeds sqrt(768).
    tiny = Q(28, 2**150) / parent_lower

    def rn(m):
        return UNIT*m + tiny

    def staged(ba, row):
        return rn(ba) + rn(row + rn(ba))

    return rn, staged


def project_budget(amax, rowmax, parent_upper, pba, d, pmin):
    """Real ball intersection plus a sandwich for the conditional FP32 gate."""
    rn, staged = rounding(pmin)
    ep = staged(pba, 1)
    direct = rn(amax)
    post = direct + rn(rowmax + direct)
    ratio = (max(0, d[0]-ep-post)/(1+ep), (d[1]+ep+post)/(1-ep))
    # Any epsilon-accurate storage, including any shared scalar.
    needed = max(0, d[0] - staged(amax, rowmax) - ep - ROW_CAP*(1+ep))/(1+UNIT)**2
    # Clip the ideal effective row to a slightly smaller parent-centred ball.
    radius = ROW_CAP*(1-ep) - ep - staged(pba+ROW_CAP, 1+ROW_CAP)
    require(radius > 0, "empty certified ball")
    sufficient = max(0, d[1]-radius) + rn(pba+ROW_CAP)
    if ratio[1] <= ROW_CAP:
        sufficient = min(sufficient, direct)
    require(0 <= needed <= sufficient and max(amax, rowmax, pba+2)*parent_upper < 16,
            "finite, ordered bounds")
    return {"gate_ratio_direct": show(ratio),
            "direct_rn_error_upper": decimal(direct, True),
            "ideal_min_error": show((max(0, d[0]-ROW_CAP), max(0, d[1]-ROW_CAP))),
            "storage_min_error_with_row_gate": show((needed, sufficient)),
            "certified_real_clip_radius": decimal(radius, False),
            "direct_row_inside": ratio[1] <= ROW_CAP}


def global_cost(receipt, cost):
    layers = receipt["layers"]
    base = sum(x["base_squared"] - TOL for x in layers.values())
    rest = [x for name, x in layers.items() if name != "scorer.3"]
    require(len(rest) == 2 and all(x["delta_squared"]+TOL <=
            (x["base_squared"]-TOL)*ROW_CAP**2 for x in rest), "fixed layers")
    d2 = sum(x["delta_squared"]+TOL for x in rest)
    d2 += cost**2 * (layers["scorer.3"]["base_squared"]+TOL)
    return root(d2/base, True)


def compare(fixed, old):
    scope = old["weight_scope"]
    exact = scope["per_layer_exact_ideal_factor_products"]["model.scorer.3"]
    delta2 = squared(exact["this_job_ideal_BA_delta"])
    rows = {(c["model"], c["scale"]): c for c in fixed["cases"]}
    require(len(rows) == len(fixed["cases"]) == 14, "duplicate row")
    def number(s):
        return rows[CURRENT, s]["ideal_relative_distance_to_recorded_parent"]
    gram, distance, pnorm, vhi = geometry(number("1"), number("-1"), delta2)
    pba = root(squared(exact["parent_cumulative_ideal_BA"]), True)/pnorm[0]
    cba = root(squared(exact["candidate_cumulative_ideal_BA"]), True)/pnorm[0]
    receipt = scope["last_ACT_effective_norm_receipt"]
    base2 = receipt["layers"]["scorer.3"]["base_squared"]
    ep = rounding(pnorm[0])[1](pba, 1)
    require((pnorm[0]*(1-ep))**2 <= base2+TOL and base2-TOL <=
            (pnorm[1]*(1+ep))**2, "two notions of parent norm incompatible")
    total = global_cost(receipt, ROW_CAP)
    require(total < TOTAL_CAP, "other layers leave insufficient room")
    gram["aggregate_gate_upper_if_row_passes"] = decimal(total, True)
    gram["receipt_row_at_identity"] = str(receipt["layers"]["scorer.3"]["relative_l2"])
    tests = []
    for model in [PARENT, CURRENT]:
        for label in MENU:
            item = rows[model, label]
            s = Q(label)
            cur = model == CURRENT
            d = distance(s) if cur else (abs(1-s),)*2
            reported = item["ideal_relative_distance_to_recorded_parent"]
            require(d[0]-TOL <= reported <= d[1]+TOL and
                    Q(item["forced_output_offset_exact"]) == (1-s)*Q(647, 32768),
                    "distance or frozen offset mismatch")
            width = item["max_odd_numerator_bits"]
            impossible = width > 48
            require(item["finite_F32_exact_product_proved_impossible"] == impossible ==
                    (s not in [0, 1]), "odd-width witness")
            mag = vhi if cur else 1
            amax = (cba if cur else pba) + abs(1-s)*mag
            bounds = project_budget(amax, abs(s)*mag, pnorm[1], pba, d, pnorm[0])
            if s in [0, 1]:
                bounds["exact_storage_witness"] = "B=1,A=-w" if s == 0 else "original"
                if s == 1:
                    require(bounds["direct_row_inside"], "identity controls")
                    bounds["storage_min_error_with_row_gate"] = show((Q(0), Q(0)))
            tests.append({"model": model, "scale": label, "D": show(d),
                          "one_target_coordinate_relative_floor":
                              str(Q(1, 2**width-1)) if impossible else "0", **bounds})
    return gram, tests


def scale_tv(s, k=7, iterations=41):
    """Enclose the SHARP all-valid ideal TV bound via integer signs."""
    require(s > 0 and k >= 2, "positive power with at least two classes")
    if s == 1:
        return Q(0), Q(0)
    a, b = max(s, 1/s).as_integer_ratio()
    h = k-1
    def terms(i, j):
        y, x, ja, jb = i**a, i**b, j**a, j**b
        return y, y+h*ja, x, x+h*jb, ja, jb

    def rising(i, j):
        y, Y, x, X, ja, jb = terms(i, j)
        # Sign of d/d(log t) of t^a/(t^a+h)-t^b/(t^b+h).
        return a*y*ja*X*X > b*x*jb*Y*Y

    n = 1 << iterations
    l, r = n, 2*n
    while rising(r, n):
        r *= 2
    while r-l > 1:
        mid = (l+r)//2
        if rising(mid, n):
            l = mid
        else:
            r = mid
    scale = 10**25
    y, Y, x, X, *_ = terms(l, n)
    z, Z, *_ = terms(r, n)
    # Left endpoint value below max. Concavity in log t is not assumed.
    low = ((y*scale)//Y - (x*scale+X-1)//X)
    # Bound curvature in log t by (a^2+b^2)/4 and use log(r/l)<=1/l.
    high = min(Q((z*scale+Z-1)//Z - x*scale//X, scale),
               Q(low+2, scale) + Q(a*a + b*b, 8*l*l))
    return Q(low, scale), high


def coupling(old):
    pair = old["metrics_on_same_32_seen_TRAIN_rows"]
    bp = pair["calibrated_parent"]["mean_brier"]
    bc = pair["calibrated_child"]["mean_brier"]
    w = old["closed_form_identities"]["child"]["weight"]
    require(bp-bc > 2*TOL and w > TOL and old["held_out"] is False and
            old["actual_row_binding"]["selected_PRICE_rows"] == 32,
            "conditional scale or calibration mismatch")
    threshold = (root(bp-TOL) - root(bc+TOL, True))/root(Q(2), True)
    raw = threshold/(w+TOL)
    return {
        "TV_sup_seven_valid_ideal": {s: show(scale_tv(Q(s))) for s in MENU if Q(s) > 0},
        "frozen_child_calibration_TV_strict_safe": decimal(threshold, False),
        "ideal_raw_TV_strict_safe_with_fixed_intercept": decimal(raw, False),
        "ACT_final_per_row_held": old["ACT_accounting"]["final_per_row_action_logits_persisted"],
        "observed_match_wins_losses": [old["paired_comparisons"][
            "calibrated_child_minus_calibrated_parent"]["brier_"+word+"_rows"]
                                      for word in ("improved", "worsened")],
        "new_quality_rows": 0
    }



def temperature_speed():
    # f(x)=exp(x)/(exp(x)+6). x* maximizes x f'(x).
    def exp_bounds(x):
        term = total = Q(1)
        for i in range(1, 41):
            term *= x / i
            total += term
        return total, total + term*x/41/(1-x/42)

    a, b = Q("2.60199693"), Q("2.60199694")
    require(exp_bounds(a)[1]*(a-1) < 6*(a+1) and
            exp_bounds(b)[0]*(b-1) > 6*(b+1), "stationary root bracket")
    return (a-1/a)/4, (b-1/b)/4, b


def safe_window(raw, fixed, old):
    """Tight count for a sufficient criterion only. No ACT or hidden data."""
    c0, c1, xhi = temperature_speed()
    target = Q("0.0000020167967")
    require(raw > target, "sufficient threshold")
    records = {}
    for sign, n, steps in [(-1, 2**24, 61), (1, 2**23, 30)]:
        edge = 1 + Q(sign*steps, n)
        next_s = edge + Q(sign, n)
        def bounds(s):
            t = max(s, 1/s)-1
            return c0*t-xhi*xhi*t*t/8, c1*t
        require(bounds(edge)[1] < target < bounds(next_s)[0], "boundary")
        records[str(edge)] = {"steps": steps, "TV": show(bounds(edge)),
                              "next": str(next_s), "next_TV": show(bounds(next_s))}
    # At most one exception for exact binary32 storage across both sides.
    js = list(range(-61, 0)) + list(range(2, 61, 2))
    width = next(r["max_odd_numerator_bits"] for r in fixed["cases"]
                 if r["model"] == CURRENT and r["scale"] == "2")
    spacing = min(2**(width-2)-2**10, 2**(width-1)-2**48)
    rmax = max((2**48-1)*(abs(j) & -abs(j)) for j in js)
    require(width > 50 and spacing > 2*rmax and len(js) == 91, "odd lattice")
    exact = old["weight_scope"]["per_layer_exact_ideal_factor_products"]["model.scorer.3"]
    dist = {r["scale"]: r["ideal_relative_distance_to_recorded_parent"]
            for r in fixed["cases"] if r["model"] == CURRENT}
    _, _, pn, v = geometry(dist["1"], dist["-1"], squared(exact["this_job_ideal_BA_delta"]))
    pba = root(squared(exact["parent_cumulative_ideal_BA"]), True)/pn[0]
    cba = root(squared(exact["candidate_cumulative_ideal_BA"]), True)/pn[0]
    ds = Q(61, 2**24)
    dmax = dist["1"] + TOL + ds*v
    check = project_budget(cba+ds*v, (1+ds)*v, pn[1], pba, (Q(0), dmax), pn[0])
    require(check["direct_row_inside"], "window fits")
    direct_abs = Q(check["direct_rn_error_upper"])*pn[1]
    slack = target - max(Q(v["TV"][1]) for v in records.values())
    return {"illustrative_raw_TV_cutoff": str(target), "speed": show((c0, c1)),
            "boundary": records, "nonidentity_near_one": len(js),
            "exact_storages_impossible_at_least": len(js)-1,
            "lattice_spacing_lower": str(spacing), "possible_radius_upper": str(rmax),
            "direct_gate_upper_for_window": check["gate_ratio_direct"][1],
            "absolute_row_error_upper": decimal(direct_abs, True),
            "strict_per_logit_residual_budget": decimal(2*slack, False),
            "strict_hidden_radius_only_if_no_other_error": decimal(2*slack/direct_abs, False)}


def review(directory):
    fixed, old = inputs(directory)
    gram, tests = compare(fixed, old)
    coupled = coupling(old)
    window = safe_window(Q(coupled["ideal_raw_TV_strict_safe_with_fixed_intercept"]), fixed, old)
    return {"aggregate_geometry": gram, "menu": tests, "conditional_window": window,
            "conditional_coupling": coupled, "assumed_display_radius": str(TOL),
            "original_forward_reevaluated": False, "original_gate_replayed": False,
            "compiled_real_adapter": False, "commit": REF}


if __name__ == "__main__":
    print(json.dumps(review(sys.argv[1]), indent=2, sort_keys=True))
