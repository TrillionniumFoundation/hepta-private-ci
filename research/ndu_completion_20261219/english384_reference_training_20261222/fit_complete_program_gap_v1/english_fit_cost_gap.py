"""Fit-only cost/gap audit; no optimizer, encoder, filesystem I/O or clock.
Saved integer critic/head arithmetic and nominal program fees are recorded.
Parent functions retain the original legal menu, fee, clip and tie rules.
Invocation is not authorized by this source artifact.
"""
import hashlib
import json
import math
import struct
from english_pair_math import ACTIONS, HISTORIES, Q24, Q32, controls, legal, nominal_budget, quantize, invariant
from english_pair_fit import critic_projections, critic_scores

CAPS = dict(rows=320, legal_labels=896, pair_gaps=896, dot_terms=716800,
            gradient_terms=716800, rational_calls=8000000, integer_bits=4096,
            sqrt_calls=8, comparisons=1000000, information_cell_checks=20480,
            connection_rows=64, connection_visits=192, information_edge_memberships=16384,
            input_bytes=8 << 20, output_bytes=16 << 20)

def need(ok, message):
    if not ok:
        raise ValueError(message)

def unique(pairs):
    out = {}
    for k, v in pairs:
        need(k not in out, "duplicate JSON key")
        out[k] = v
    return out

def decode(raw):
    need(type(raw) is bytes, "immutable input bytes")
    return json.loads(raw, object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))

def byte_pin(raw):
    return (len(raw), hashlib.sha256(raw).hexdigest())

def arithmetic(out):
    work = out["work"]
    def bump(k, n=1):
        need(type(n) is int and n >= 0, "work increment")
        v = work.get(k, 0) + n
        need(k not in CAPS or v <= CAPS[k], "work cap:" + k)
        work[k] = v
    def bound(*xs):
        need(all(type(x) is int and abs(x).bit_length() <= CAPS["integer_bits"]
                 for x in xs), "integer intermediate cap")
    def R(n, d=1):
        bump("rational_calls")
        bound(n, d)
        need(d != 0, "zero denominator")
        if d < 0:
            n, d = -n, -d
        g = math.gcd(abs(n), d)
        return (n // g, d // g)
    def A(x, y):
        return R(x[0]*y[1] + y[0]*x[1], x[1]*y[1])
    def S(x, y):
        return A(x, (-y[0], y[1]))
    def M(x, y):
        return R(x[0]*y[0], x[1]*y[1])
    def D(x, y):
        return R(x[0]*y[1], x[1]*y[0])
    def C(x, y):
        bump("comparisons")
        a, b = x[0]*y[1], y[0]*x[1]
        bound(a, b)
        return (a > b) - (a < b)
    def J(x):
        return [str(x[0]), str(x[1])]
    def P(x):
        need(type(x) in (list, tuple) and len(x) == 2
             and all(type(v) is int or (type(v) is str and len(v) <= 1235
                 and (v.isdecimal() or (v.startswith("-") and v[1:].isdecimal())))
                 for v in x), "bounded rational pair")
        return R(int(x[0]), int(x[1]))
    def ab(x):
        return (abs(x[0]), x[1])
    def mx(values):
        values = list(values)
        need(values, "positive maximum support")
        z = values[0]
        for x in values[1:]:
            if C(x, z) > 0:
                z = x
        return z
    def sqrt_up(x):
        bump("sqrt_calls")
        need(x[0] >= 0, "nonnegative norm square")
        scale = 1 << 32
        n = x[0]*scale*scale
        bound(n, x[1])
        z = math.isqrt(n // x[1])
        if z*z*x[1] < n:
            z += 1
        return R(z, scale)
    return bump, R, A, S, M, D, C, J, P, ab, mx, sqrt_up

SPEC_PIN = (93381, "f3c1c613e1102e0a545a3b579391c5e173f713099ea75678a63aab93bdd24c5d")
EXTRA_PIN = (3027, "6234212b5686546b156b2f6cb6cbac49f4d9d4b40b3632427c44ed1fbd46b651")
LABEL_PIN = (10112, "212fc39fffc004c3b99c7a5ee80ea7baee4f7d4e275e285104c32390fd98898b")
STABLE_PINS = {
 "TRAIN_CRITIC.json": (938010, "2cd9c0c90efd6d7483f4a1db8e43891ccd2a8b561547c01fdc5c8f1b9c9e94cc"),
 "CRITIC_Q24.json": (17213, "6cddebb200fde4443025d084faa2adac9a6a72866f381564ad5c3ac8dcbfac91"),
 "CRITIC_QUANTIZATION_CERTIFICATE.json": (2128, "f4ea5b55a698c8ab6f79d76385cc95db7ca089c5ecf920c505eb45d481a13cb1"),
 "TEACHER_F64_ROUNDING.json": (142, "233d2a8c5a41a030217d9d3dff5a0bc95836571a96c5d09694f750e68f58b380"),
}

def prepare(spec_raw, original_raw, stable_raw, out):
    need(type(spec_raw) is bytes and byte_pin(spec_raw) == SPEC_PIN, "fixed saved input map")
    spec = decode(spec_raw)
    pins = spec["original_pins"]
    need(type(original_raw) is dict and len(pins) == 268
         and set(original_raw) == set(pins) | {"FIT_TASK_SCORES.json"}, "269 fit-only names")
    need(type(stable_raw) is dict and set(stable_raw) == set(STABLE_PINS), "four stable outputs")
    total = len(spec_raw)
    for name, p in pins.items():
        raw = original_raw[name]
        need(type(raw) is bytes and byte_pin(raw) == (p["bytes"], p["sha256"]), "original pin:" + name)
        total += len(raw)
    need(byte_pin(original_raw["FIT_TASK_SCORES.json"]) == EXTRA_PIN, "fixed fit task scores")
    total += EXTRA_PIN[0]
    for name, expected in STABLE_PINS.items():
        raw = stable_raw[name]
        need(type(raw) is bytes and byte_pin(raw) == expected, "stable pin:" + name)
        total += len(raw)
    need(total <= CAPS["input_bytes"], "bounded supplied bytes")
    out["input_bytes_before_outcomes"] = total
    rows = [decode(line) for line in original_raw["fit.owner_inputs.jsonl"].splitlines()]
    need(len(rows) == 64 and all(x["split"] == "fit" for x in rows), "only64 fit rows")
    ids = [x["episode_id"] for x in rows]
    need(len(set(ids)) == 64, "unique fit identity")
    acq = decode(original_raw["FIT_ACQUISITION.json"])
    teacher = decode(original_raw["FIT_TEACHER_LEARNED_P.json"])
    prior = decode(original_raw["FIT_TEACHER_P0.json"])
    prefs = decode(original_raw["FIT_P_STATES.json"])
    scores = decode(original_raw["FIT_TASK_SCORES.json"])
    need(set(teacher) == set(prior) == set(prefs) == set(scores) == set(ids), "full fit support")
    need(acq["complete"] is True and acq["rows"] == 64 and acq["forwards"] == 256
         and len(acq["packets"]) == 256, "original fit acquisition")
    cache = {e: [[None, None], [None, None]] for e in ids}
    for i in range(256):
        name = "ENCODE_" + str(i).zfill(4) + "_PACKET.json"
        e, side, level = ids[i//4], (i % 4)//2, i % 2
        receipt = dict(pins[name], name=name)
        need(acq["packets"][i] == {"episode_id": e, "side": side, "level": level,
             "packet_pin": receipt}, "packet order/full receipt")
        packet = decode(original_raw[name])
        x = packet["feature_q24"]
        need(packet["schema"] == "hepta.minilm-text.packet.v1"
             and type(x) is list and len(x) == 384
             and all(type(q) is int and abs(q) <= Q24 for q in x), "full384 Q24 domain")
        cache[e][side][level] = dict(feature_q24=x, packet_pin=receipt)
    trace, model = (decode(stable_raw[n]) for n in ("TRAIN_CRITIC.json", "CRITIC_Q24.json"))
    need(trace["complete"] is True and trace["rows"] == 320 and trace["features"] == 800
         and trace["outputs"] == 4 and trace["completed_updates"] == 200, "stable200 shape")
    need(model["utility_scale"] == 64 and model["normalized_value_clip_q24"] == [-Q24//16, Q24//16],
         "original scale/clip")
    need(model["training_result"] == dict(bytes=STABLE_PINS["TRAIN_CRITIC.json"][0],
         sha256=STABLE_PINS["TRAIN_CRITIC.json"][1], name="TRAIN_CRITIC.json"), "stable trace join")
    need(model["teacher"] == dict(pins["FIT_TEACHER_LEARNED_P.json"], name="FIT_TEACHER_LEARNED_P.json")
         and model["preference"] == dict(pins["PREFERENCE_Q32.json"], name="PREFERENCE_Q32.json"),
         "same teacher/true-P provenance")
    for e in ids:
        need(set(teacher[e]) == set(prior[e]) == set(prefs[e]) == {str(h) for h in HISTORIES},
             "five ordered histories")
        for h in HISTORIES:
            q = teacher[e][str(h)]["q"]
            need(teacher[e][str(h)]["history"] == list(h) and q == prior[e][str(h)]["q"]
                 and len(q) == 4 and [x is not None for x in q] == legal(h), "original f0 teacher")
    out["source_identity"] = dict(input_map=list(SPEC_PIN), fit_task_scores=list(EXTRA_PIN),
        stable={k: list(v) for k, v in STABLE_PINS.items()}, original_files=269)
    return rows, cache, teacher, prefs, scores, trace, model

def run_fit_audit(spec_raw, original_raw, stable_raw, read_fit_outcomes, commit_outputs):
    """Pure saved arithmetic. Callback boundary supplies/commits bytes; no H here.
    First unexpected failure returns the existing prefix. Never retries/fits.
    """
    out = dict(schema="hepta.english384.fit-gap-audit.v1", complete=False, first_error=None,
        phase="admission", pending=None, work={}, reference_work={}, states=[],
        objective_columns=[], alias_witnesses=[], calibration_reads=0, test_reads=0,
        fit_calls=0, teacher_rebuilds=0, encoder_calls=0, programs={}, adoption=False,
        program_attempts=0, program_returns=0, comparison=None,
        commit_attempts=0, commit_returns=0, outcome_attempts=0, outcome_returns=0,
        physical_cost=None, unseen_error_bound=None, parameter_changes=False)
    bump, R, A, S, M, D, C, J, P, ab, mx, sqrt_up = arithmetic(out)
    zero = (0, 1)
    try:
        rows, cache, teacher, prefs, task_scores, trace, model = prepare(
            spec_raw, original_raw, stable_raw, out)
        def word(s):
            need(type(s) is str and len(s) == 16 and all(c in "0123456789abcdef" for c in s),
                 "finite F64 LE coefficient word")
            x = struct.unpack("<d", bytes.fromhex(s))[0]
            need(math.isfinite(x) and abs(x) <= 1, "coefficient magnitude")
            return x
        need(len(trace["weights_f64_le_columns"]) == 4 and len(trace["bias_f64_le"]) == 4,
             "four coefficient columns")
        wf = [[word(x) for x in col] for col in trace["weights_f64_le_columns"]]
        bf = [word(x) for x in trace["bias_f64_le"]]
        need(all(len(col) == 800 for col in wf), "800 coefficients")
        W = [[R(*x.as_integer_ratio()) for x in col] for col in wf]
        B = [R(*x.as_integer_ratio()) for x in bf]
        for a in range(4):
            codes = model["heads_q24"][a][0] + model["heads_q24"][a][1] + model["control"][a]["weights_q24"]
            need(len(codes) == 800 and all(codes[j] == quantize(wf[a][j], 24) for j in range(800))
                 and model["control"][a]["bias_q24"] == quantize(bf[a], 24), "exact master/export join")
        grad, gb, sse, ns = [[zero]*800 for _ in range(4)], [zero]*4, [zero]*4, [0]*4
        aliases, projection_table = {}, {}
        clip = R(1, 16)
        def clipped(x):
            return (-clip[0], clip[1]) if C(x, (-clip[0], clip[1])) < 0 else clip if C(x, clip) > 0 else x
        out["phase"] = "state_action_gaps"
        for row in rows:
            e = row["episode_id"]
            projection_table[e] = {}
            for h in HISTORIES:
                bump("rows")
                out["pending"] = dict(episode_id=e, history=list(h))
                features = [cache[e][side][int(side in h)]["feature_q24"] for side in (0, 1)]
                control = controls(h, prefs[e][str(h)], nominal_budget(h), len(h))
                codes = features[0] + features[1] + control
                x = [R(v, Q24) for v in codes]
                projection = critic_projections(model, features, out["reference_work"])
                integer_scores = critic_scores(model, projection, control, out["reference_work"])
                feature_raw = json.dumps(features, sort_keys=True, ensure_ascii=True, separators=(",", ":"),
                                         allow_nan=False).encode("ascii")
                bp = byte_pin(feature_raw)
                projection_table[e][str(h)] = {"feature_pin": dict(bytes=bp[0], sha256=bp[1]),
                                               "scores": projection}
                q = [None if v is None else P(v) for v in teacher[e][str(h)]["q"]]
                allowed = legal(h)
                active = [a for a in range(4) if allowed[a]]
                maximum_code = max(integer_scores[a] for a in active)
                ties = [a for a in active if integer_scores[a] == maximum_code]
                selected = ties[0] if len(ties) == 1 else 3
                rec = dict(episode_id=e, history=list(h), complete=False,
                    feature_word_pin=dict(bytes=len(json.dumps(codes, separators=(",", ":")).encode("ascii")),
                        sha256=hashlib.sha256(json.dumps(codes, separators=(",", ":")).encode("ascii")).hexdigest()),
                    actions=[], pair_gaps=[], selected=selected, ties=ties,
                    integer_scores_q32=list(integer_scores), preference_q32=list(prefs[e][str(h)]))
                out["states"].append(rec)
                master, deployed = {}, {}
                for a in active:
                    bump("legal_labels")
                    out["pending"] = dict(episode_id=e, history=list(h), action=a)
                    prediction = B[a]
                    for j in range(800):
                        bump("dot_terms")
                        prediction = A(prediction, M(W[a][j], x[j]))
                    # The optimizer used the original two F64 divisions, not a
                    # rational target substituted after seeing the fit.
                    target_float = (q[a][0] / q[a][1]) / 64
                    target = R(*target_float.as_integer_ratio())
                    residual = S(prediction, target)
                    sse[a] = A(sse[a], M(residual, residual))
                    gb[a] = A(gb[a], residual)
                    for j in range(800):
                        bump("gradient_terms")
                        grad[a][j] = A(grad[a][j], M(residual, x[j]))
                    ns[a] += 1
                    master[a] = M(R(64), clipped(prediction))
                    deployed[a] = R(integer_scores[a], Q32)
                    rec["actions"].append(dict(action=a, teacher_utility=J(q[a]),
                        ideal_real_affine_utility=J(master[a]), deployed_integer_utility=J(deployed[a]),
                        ideal_teacher_error=J(ab(S(master[a], q[a]))),
                        integer_vs_ideal_error=J(ab(S(deployed[a], master[a]))),
                        target_F64_conversion_error=J(ab(S(M(R(64), target), q[a])))))
                    alias_key = (tuple(codes), a)
                    old = aliases.get(alias_key)
                    if old is None:
                        aliases[alias_key] = [q[a], q[a], [e, list(h)], [e, list(h)]]
                    else:
                        if C(q[a], old[0]) < 0:
                            old[0], old[2] = q[a], [e, list(h)]
                        if C(q[a], old[1]) > 0:
                            old[1], old[3] = q[a], [e, list(h)]
                rho = mx(ab(S(master[a], q[a])) for a in active)
                delta = mx(ab(S(deployed[a], master[a])) for a in active)
                alpha = R(maximum_code - integer_scores[selected], Q32)
                regret = S(mx(q[a] for a in active), q[selected])
                upper = A(M(R(2), A(rho, delta)), alpha)
                need(C(regret, upper) <= 0, "exact same-state regret inequality")
                rec.update(master_teacher_error=J(rho), integer_error=J(delta),
                    alpha_selected=J(alpha), teacher_regret=J(regret), regret_upper=J(upper))
                for i, a in enumerate(active):
                    for b in active[i+1:]:
                        bump("pair_gaps")
                        rec["pair_gaps"].append(dict(actions=[a, b],
                            teacher=J(S(q[a], q[b])), ideal_master=J(S(master[a], master[b])),
                            actual_integer=J(S(deployed[a], deployed[b]))))
                rec["complete"] = True
        need(ns == [320, 128, 128, 320], "fixed masked column counts")
        for a in range(4):
            relevant = [v for (k, j), v in aliases.items() if j == a]
            width = mx(S(v[1], v[0]) for v in relevant)
            witness = next(v for v in relevant if C(S(v[1], v[0]), width) == 0)
            out["alias_witnesses"].append(dict(action=a, lower_uniform_error=J(D(width, R(2))),
                states=[witness[2], witness[3]], claim="lower bound for every deterministic function of these exact800 words only"))
        state_table = {(r["episode_id"], tuple(r["history"])): r for r in out["states"]}
        for row in rows:
            for h in HISTORIES:
                cell = teacher[row["episode_id"]][str(h)]["support"]
                need(type(cell) is list and len(cell) == len(set(cell)) and 0 < len(cell) <= 64
                     and row["episode_id"] in cell
                     and all(e in cache for e in cell), "fixed positive teacher conditioning cell")
                chosen = state_table[(row["episode_id"], h)]["selected"]
                for e in cell:
                    bump("information_cell_checks")
                    need(teacher[e][str(h)]["support"] == cell
                         and state_table[(e, h)]["selected"] == chosen,
                         "same recorded cell and actor action on each information cell")
                for side in (0, 1):
                    if side not in h:
                        child_cell = teacher[row["episode_id"]][str(h+(side,))]["support"]
                        need(type(child_cell) is list and 0 < len(child_cell) <= 64,
                             "bounded refined information cell")
                        for member in child_cell:
                            bump("information_edge_memberships")
                            need(member in cell, "refinement preserves previously observed information")
        out["actor_measurable_on_teacher_cells"] = True
        out["phase"] = "four_final_objective_certificates"
        for a in range(4):
            out["pending"] = dict(objective_column=a)
            squares = [M(w, w) for w in W[a]]
            def total(values):
                z = zero
                for v in values:
                    z = A(z, v)
                return z
            need(C(total(squares[:384]), R(1, 64)) <= 0
                 and C(total(squares[384:768]), R(1, 64)) <= 0
                 and C(total(ab(w) for w in W[a][768:]), R(1, 2)) <= 0
                 and C(ab(B[a]), R(1, 8)) <= 0, "original outer convex set")
            mse = D(sse[a], R(ns[a]))
            penalty = D(total(squares), R(1024))
            objective = A(mse, penalty)
            need(C(objective, P(trace["final_objectives"][a])) == 0,
                 "final objective equal accepted stable original")
            g = [A(M(R(2, ns[a]), grad[a][j]), M(R(1, 512), W[a][j])) for j in range(800)]
            g_bias = M(R(2, ns[a]), gb[a])
            norms = [sqrt_up(total(M(v, v) for v in g[:384])),
                     sqrt_up(total(M(v, v) for v in g[384:768]))]
            linear = A(total(M(g[j], W[a][j]) for j in range(800)), M(g_bias, B[a]))
            support = A(M(R(1, 8), A(norms[0], norms[1])),
                        A(M(R(1, 2), mx(ab(v) for v in g[768:])), M(R(1, 8), ab(g_bias))))
            gap = A(linear, support)
            need(C(gap, zero) >= 0, "nonnegative convex support gap")
            lower = mx([zero, S(objective, gap)])
            out["objective_columns"].append(dict(action=a, complete=True, n=ns[a],
                masked_mse=J(mse), ridge_penalty=J(penalty), accepted_objective=J(objective),
                convex_optimum_lower=J(lower), convex_optimum_upper=J(objective),
                optimization_suboptimality_upper=J(gap),
                set="two L2 radii1/8; control L1 radius1/2; bias radius1/8",
                guarantee="same finite F64 target objective; not uniform Q error or policy optimality"))
        need(all(out["work"].get(k) == CAPS[k] for k in
             ("rows", "legal_labels", "pair_gaps", "dot_terms", "gradient_terms", "sqrt_calls")),
             "fixed structural work complete")
        out["phase"] = "two_fixed_complete_programs"
        # Imported parent contains the exact baseline branch and learned tie rule.
        from english_pair_reference import rollout
        pref_model = decode(original_raw["PREFERENCE_Q32.json"])
        task_head = decode(original_raw["TASK_HEAD_left.json"])
        task_model = (task_head["value_q24"], task_head["bias_q24"])
        program_state = dict(reference_work={}, episodes=[])
        out["program_state"] = program_state  # Retain a partially attempted episode too.
        def no_encode(*args, **kwargs):
            raise ValueError("new encoder call forbidden")
        def no_clock():
            return None
        audit_scores = {(r["episode_id"], tuple(r["history"])): r["integer_scores_q32"] for r in out["states"]}
        for policy in ("baseline", "learned"):
            out["programs"][policy] = []
            for i, row in enumerate(rows):
                out["pending"] = dict(program=policy, row=i)
                out["program_attempts"] += 1
                event = rollout(row, i, "fit", policy, task_model, pref_model, model,
                    no_encode, cache, task_scores, projection_table, program_state, no_clock)
                out["program_returns"] += 1
                need(event["complete"] is True, "complete fixed saved program")
                if policy == "learned":
                    need(event["P_q32"] == prefs[row["episode_id"]][str(tuple(event["history"]))],
                         "same true P as fit state")
                    for step in event["events"]:
                        if step["kind"] == "critic":
                            need(step["q32_scores"] == audit_scores[(row["episode_id"], tuple(step["history"]))],
                                 "original saved rollout equals audited state scores")
                event["audit_execution_mode"] = "saved-fit-only"
                out["programs"][policy].append(event)
        need(out["program_attempts"] == out["program_returns"] == len(program_state["episodes"]) == 128,
             "64 matched baseline and64 candidate")
        out["program_work"] = program_state["reference_work"]
        raw = (json.dumps(dict(schema="hepta.english384.fit-program-output.v1",
            programs=out["programs"], outcome_labels_opened=False),
            sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False)+"\n").encode("ascii")
        need(len(raw) <= CAPS["output_bytes"], "output commit byte cap")
        bp = byte_pin(raw)
        out["commit_attempts"] += 1
        receipt = commit_outputs("FIT_COMPLETE_PROGRAM_OUTPUTS.json", raw)
        out["commit_returns"] += 1
        need(receipt == dict(name="FIT_COMPLETE_PROGRAM_OUTPUTS.json", bytes=bp[0], sha256=bp[1]),
             "complete saved outputs committed before fit labels")
        out["program_output_commit"] = receipt
        out["phase"] = "fit_outcome_gate"
        out["outcome_attempts"] += 1
        outcomes_raw = read_fit_outcomes("fit.outcomes.jsonl")
        out["outcome_returns"] += 1
        need(type(outcomes_raw) is bytes and byte_pin(outcomes_raw) == LABEL_PIN, "only fixed fit labels")
        need(out["input_bytes_before_outcomes"] + len(outcomes_raw) <= CAPS["input_bytes"], "total input cap")
        labels = [decode(line) for line in outcomes_raw.splitlines()]
        need(len(labels) == 64 and [x["episode_id"] for x in labels] == [x["episode_id"] for x in rows]
             and all(x["schema"] == "hepta.english-pair.outcome.v1"
                     and len(x["terminal"]) == 2 and all(type(t) is int and t in (0, 1)
                     for t in x["terminal"]) for x in labels), "original matched fit outcomes")
        out["phase"], out["pending"] = "fit_same_law_comparison", None
        out["comparison"] = {}
        compare_complete_programs(out["programs"], labels, out["comparison"])
        out["phase"] = "charged_catalogue_to_complete_program"
        connection = dict(complete=False, rows=[], root_law="uniform original64 fit episodes")
        out["complete_program_connection"] = connection
        root_value, baseline_value, candidate_value, total_regret, total_upper = [zero]*5
        for i, row in enumerate(rows):
            e = row["episode_id"]
            bump("connection_rows")
            out["pending"] = dict(connection_row=i, episode_id=e)
            original_root = P(teacher[e][str(())]["value"])
            baseline_u = P(out["comparison"]["rows"][i]["baseline"]["utility"])
            candidate_u = P(out["comparison"]["rows"][i]["candidate"]["utility"])
            visited_regret, visited_upper = zero, zero
            for step in out["programs"]["learned"][i]["events"]:
                if step["kind"] == "critic":
                    bump("connection_visits")
                    record = state_table[(e, tuple(step["history"]))]
                    need(step["selected"] == ACTIONS[record["selected"]], "original actor identity")
                    visited_regret = A(visited_regret, P(record["teacher_regret"]))
                    visited_upper = A(visited_upper, P(record["regret_upper"]))
            root_value = A(root_value, D(original_root, R(64)))
            baseline_value = A(baseline_value, D(baseline_u, R(64)))
            candidate_value = A(candidate_value, D(candidate_u, R(64)))
            total_regret = A(total_regret, D(visited_regret, R(64)))
            total_upper = A(total_upper, D(visited_upper, R(64)))
            connection["rows"].append(dict(episode_id=e, root_charged_catalogue=J(original_root),
                candidate_terminal=J(candidate_u), baseline_terminal=J(baseline_u),
                visited_action_regret=J(visited_regret), visited_regret_upper=J(visited_upper)))
        need(C(S(root_value, candidate_value), total_regret) == 0,
             "same-law conditional-tower performance difference")
        class_gap, actual_gain = S(root_value, baseline_value), S(candidate_value, baseline_value)
        need(C(actual_gain, S(class_gap, total_regret)) == 0
             and C(total_regret, total_upper) <= 0, "complete program decomposition")
        connection.update(complete=True, root_charged_catalogue=J(root_value),
            cheap_baseline_value=J(baseline_value), current_program_value=J(candidate_value),
            charged_catalogue_vs_cheap_baseline=J(class_gap),
            current_action_regret=J(total_regret), propagated_action_regret_upper=J(total_upper),
            complete_program_gain=J(actual_gain), complete_program_gain_lower=J(S(class_gap, total_upper)),
            scope="exact empirical identity on fit64 and original information cells; no unseen-state bound")
        out["same_output_full_route_cost_loss"] = ["-5", "4096"]
        out["class_boundary"] = "original teacher menu has no zero-critic zero-P full-baseline program"
        out["ideal_master_scope"] = "exact real affine of actual F64 words, clipped; no BLAS-evaluation rounding claim"
        out["F64_runtime_evaluation_error"] = None
        out["phase"], out["pending"] = "complete", None
        check = dict(out, complete=True)
        need(len(json.dumps(check, sort_keys=True, ensure_ascii=True, separators=(",", ":"),
                            allow_nan=False).encode("ascii")) <= CAPS["output_bytes"], "complete result cap")
        out["complete"] = True
    except BaseException as exc:
        out["first_error"] = dict(type=type(exc).__name__, message=str(exc)[:2000],
                                  phase=out["phase"], pending=out["pending"])
    return out

def compare_complete_programs(programs, labels, out):
    """Uniform original64 fit worlds, unchanged terminal J and cheap baseline."""
    need(set(programs) == {"baseline", "learned"} and len(labels) == 64
         and all(len(programs[p]) == 64 for p in programs), "fixed complete-policy table")
    need(type(out) is dict and not out, "fresh caller-owned comparison prefix")
    out.update(schema="hepta.english384.complete-program-fit-comparison.v1",
        complete=False, work={}, rows=[], pending=None, root_law="uniform original64 fit episodes",
        production_adoption=False, independent_validation=False, generalization=False)
    bump, R, A, S, M, D, C, J, P, ab, mx, sqrt_up = arithmetic(out)
    zero, risk, gain, cost = (0, 1), [(0, 1), (0, 1)], (0, 1), (0, 1)
    for i, label in enumerate(labels):
        out["pending"] = dict(row=i, episode_id=label["episode_id"])
        ep, truth = label["episode_id"], label["terminal"]
        pair = []
        for name in ("baseline", "learned"):
            event = programs[name][i]
            need(event["episode_id"] == ep and event["complete"] is True
                 and event["policy"] == name and event["split"] == "fit"
                 and len(event["outputs"]) == 2, "matched completed original program")
            invariant(event["budget"])
            need(tuple(event["history"]) in HISTORIES, "physical ordered history")
            used, held = event["budget"]["used"], event["budget"]["held"]
            need(all(x == 0 for x in held.values()), "no unfinished reservation")
            c = dict(encoder=used["encoder"], task_reader=used["task_reader"],
                     decisions=event["decisions"], preference=used["preference"])
            need(all(type(v) is int and v >= 0 for v in c.values()), "nonnegative exact fee counts")
            if name == "baseline":
                need(c == dict(encoder=4, task_reader=2, decisions=0, preference=0)
                     and used["critic_reader"] == used["control"] == 0
                     and event["history"] == [0, 1] and event["paid_mask"] == [1, 1],
                     "original cheap complete baseline, not charged surrogate")
            else:
                depth = len(event["history"])
                need(depth <= 2 and c["encoder"] == 2+depth and c["preference"] == depth
                     and c["decisions"] == 1+depth
                     and used["critic_reader"] == 8*c["decisions"]
                     and used["control"] == 4*c["decisions"], "unchanged learned program ledger")
            need((event["abstained"] is True and event["outputs"] == [None, None]
                  and event["paid_mask"] == [0, 0] and c["task_reader"] == 0)
                 or (event["abstained"] is False and event["paid_mask"] == [1, 1]
                  and c["task_reader"] == 2 and all(type(v) is int and v in (0, 1)
                  for v in event["outputs"])), "terminal paid/abstain contract")
            need(all(v is None or (type(v) is int and v in (0, 1)) for v in event["outputs"]),
                 "two fixed outcomes or abstention")
            errors = [int(event["outputs"][j] != truth[j]) for j in (0, 1)]
            fee = (0, 1)
            for key, denominator in (("encoder", 32), ("task_reader", 1024),
                                     ("decisions", 4096), ("preference", 4096)):
                fee = A(fee, R(c[key], denominator))
            utility = S(R(-sum(errors)), fee)
            pair.append(dict(errors=errors, cost_counts=c, fee=fee, utility=utility,
                             outputs=event["outputs"]))
        d = [pair[1]["errors"][j]-pair[0]["errors"][j] for j in (0, 1)]
        dc, dg = S(pair[1]["fee"], pair[0]["fee"]), S(pair[1]["utility"], pair[0]["utility"])
        need(C(dg, S(R(-sum(d)), dc)) == 0, "exact joint-quality minus complete-cost identity")
        for j in (0, 1):
            risk[j] = A(risk[j], R(d[j], 64))
        gain, cost = A(gain, D(dg, R(64))), A(cost, D(dc, R(64)))
        out["rows"].append(dict(episode_id=ep,
            baseline=dict(errors=pair[0]["errors"], counts=pair[0]["cost_counts"], utility=J(pair[0]["utility"])),
            candidate=dict(errors=pair[1]["errors"], counts=pair[1]["cost_counts"], utility=J(pair[1]["utility"])),
            risk_difference=d, cost_difference=J(dc), utility_difference=J(dg)))
    out.update(complete=True, pending=None, mean_utility_gain=J(gain), mean_extra_cost=J(cost),
        per_output_risk_difference=[J(x) for x in risk],
        strict_utility_gain=C(gain, zero)>0, both_risks_nonincreasing=all(C(x, zero)<=0 for x in risk))
    out["finite_fit_gate_passes"] = out["strict_utility_gain"] and out["both_risks_nonincreasing"]
    return out

def certified_f0_choice(quality_gain_lower, complete_cost_upper, risk_upper,
                        additional_selector_cost, *, physical_feasible):
    """Small arithmetic gate, not a way to manufacture its required bounds.
    Bounds include failures, use one complete candidate and the same cheap baseline.
    They must cover the SAME declared root law; caller binds that provenance.
    """
    out = dict(complete=False, first_error=None, work={}, accepted=False,
               dispatched=False, physical_cost=None)
    bump, R, A, S, M, D, C, J, P, ab, mx, sqrt_up = arithmetic(out)
    try:
        need(type(physical_feasible) is bool and len(risk_upper) == 2, "explicit physical/risk inputs")
        q, c, s = P(quality_gain_lower), P(complete_cost_upper), P(additional_selector_cost)
        need(C(s, (0, 1)) >= 0, "additional selector is not free or a negative credit")
        risks = [P(x) for x in risk_upper]
        lower = S(S(q, c), s)
        out.update(gain_lower=J(lower), risk_upper=[J(x) for x in risks],
                   accepted=physical_feasible and C(lower, (0, 1))>0
                       and all(C(x, (0, 1))<=0 for x in risks), complete=True)
    except BaseException as exc:
        out["first_error"] = dict(type=type(exc).__name__, message=str(exc)[:2000])
    return out
