"""Finite two-column recursive utility monotonicity, from fixed saved laws."""
from fractions import Fraction as F
from pathlib import Path
import hashlib, json, os, resource, signal, sys, time

CHECKS = 0
START = None
CAP = 4 << 20

def need(ok, message):
    global CHECKS
    CHECKS += 1
    if START is not None and time.monotonic() - START > 100:
        raise TimeoutError("work_deadline")
    if not ok:
        raise ValueError(message)

def encode(x):
    return (json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()

def identity(b):
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}

def unique(items):
    result = {}
    for k, v in items:
        need(k not in result, "duplicate_json_key")
        result[k] = v
    return result

def parse(b):
    return json.loads(b, object_pairs_hook=unique,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))

def rat(x):
    need(type(x) is list and len(x) == 2 and all(type(z) is str and len(z) <= 2500 for z in x), "rational_shape")
    n, d = map(int, x)
    need(d > 0 and max(abs(n).bit_length(), d.bit_length()) <= 8192, "rational_size")
    q = F(n, d)
    need([str(q.numerator), str(q.denominator)] == x, "canonical_rational")
    return q

def pair(q):
    need(max(abs(q.numerator).bit_length(), q.denominator.bit_length()) <= 8192, "output_integer_bound")
    return [str(q.numerator), str(q.denominator)]

def read_pin(pin):
    p = Path(pin["path"])
    st = p.lstat()
    need(p.is_file() and not p.is_symlink() and st.st_size == pin["bytes"] <= 2 << 20, "input_file")
    b = p.read_bytes()
    end = p.lstat()
    need((st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns) ==
         (end.st_dev, end.st_ino, end.st_size, end.st_mtime_ns, end.st_ctime_ns), "stable_input")
    need(identity(b) == {k: pin[k] for k in ("bytes", "sha256", "git_blob")}, "input_identity")
    return b

def law(counts, leaves, context):
    need(len(counts) == 9, "nine_decisions")
    mass = []
    for n, row in enumerate(counts):
        need(len(row) == 5 and all(type(k) is int and k > 0 for k in row) and sum(row) == 16, "positive_D16")
        reach = F(1) if n == 0 else F(counts[0][(n-1)//2], 32)
        mass.extend(reach * F(k, 16) for k in row)
    probs = []
    for i, leaf in enumerate(leaves):
        need(leaf["context"] == context and leaf["leaf"] == i, "leaf_order")
        v = leaf["variable"] - 45 * context
        need(0 <= v < 45, "occupancy_index")
        probs.append(mass[v] * rat(leaf["chance"]))
    need(len(probs) == 73 and all(x > 0 for x in probs) and sum(probs, F()) == 1, "complete_law")
    return probs

def column_moments(probs, leaves, public):
    groups = {}
    quality = [F() for _ in range(4)]
    for i, (w, leaf) in enumerate(zip(probs, leaves)):
        y = F(leaf["reward_q32_raw"], 1 << 32)
        need(0 <= y <= 1, "invariant_payoff")
        q = list(map(rat, leaf["quality"]))
        need(len(q) == 4 and all(0 <= x <= 1 for x in q), "quality_range")
        quality = [a + w*b for a, b in zip(quality, q)]
        if i == 0:
            need(leaf["path"] == ["STOP"], "root_stop")
            continue
        n = 1 + (i-1)//9
        need(leaf["path"][0] == (n-1)//2 and leaf["path"][1] == (-1 if (n-1)%2 == 0 else 1), "first_public_event")
        key = public[n]
        old = groups.setdefault(key, [F(), F(), F()])
        old[0] += w
        old[1] += w*y
        old[2] += w*y*y
    return groups, quality

def feasible_interval(qa, qb, floors):
    lo, hi = F(), F(1)
    rows = []
    for a, b, k in zip(qa, qb, floors):
        d = a-b
        if d > 0:
            lo = max(lo, (k-b)/d)
        elif d < 0:
            hi = min(hi, (k-b)/d)
        else:
            need(b >= k, "constant_quality_feasible")
        rows.append({"A": pair(a), "B": pair(b), "kappa": pair(k), "slope": pair(d)})
    need(0 <= lo <= hi <= 1, "nonempty_quality_interval")
    return lo, hi, rows

def main():
    global START
    START = time.monotonic()
    cpu = time.process_time()
    for kind, soft, hard in ((resource.RLIMIT_AS, 256 << 20, 256 << 20),
                            (resource.RLIMIT_CPU, 60, 61), (resource.RLIMIT_FSIZE, CAP, CAP),
                            (resource.RLIMIT_CORE, 0, 0)):
        old_s, old_h = resource.getrlimit(kind)
        hh = hard if old_h == resource.RLIM_INFINITY else min(hard, old_h)
        ss = min(soft, hh) if old_s == resource.RLIM_INFINITY else min(soft, hh, old_s)
        resource.setrlimit(kind, (ss, hh))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.setpriority(os.PRIO_PROCESS, 0, max(15, os.getpriority(os.PRIO_PROCESS, 0)))
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("alarm")))
    signal.alarm(110)
    need(sys.version_info[:3] == (3, 12, 16), "frozen_interpreter")
    source = Path(__file__).read_bytes()
    inp = Path(__file__).with_name("INPUT.json").read_bytes()
    need(len(sys.argv) == 4 and hashlib.sha256(source).hexdigest() == sys.argv[1]
         and hashlib.sha256(inp).hexdigest() == sys.argv[2], "frozen_source_input")
    spec = parse(inp)
    out = Path(sys.argv[3])
    need(spec["schema"] == "hepta.recursive-mixture-monotonic.input.v1" and str(out) == spec["output_path"], "input_contract")
    need(not out.exists() and out.parent.resolve() == Path(__file__).resolve().parent, "fresh_output")
    raw = {k: read_pin(v) for k, v in spec["files"].items()}
    need(set(raw) == {"controller", "audit", "mapping", "recursive_input", "recursive_result"}, "input_namespace")
    data = {k: parse(v) for k, v in raw.items()}
    controller, audit, mapping = (data[k] for k in ("controller", "audit", "mapping"))
    previous, values = data["recursive_input"], data["recursive_result"]
    cid = controller["controller_id"]
    plain = dict(controller)
    plain.pop("controller_id")
    need(hashlib.sha256(encode(plain)).hexdigest() == cid, "controller_identity")
    need(controller["generator_checkpoint_sha256"] == spec["fixed_checkpoint"] == values["fixed_checkpoint"], "fixed_generator")
    need(controller["original_floor_checkpoint_sha256"] == spec["floor_checkpoint"], "original_floors")
    need(audit["status"] == "VERIFIED_DYADIC64_SAVED_LAWS" and audit["deployment"] is False, "actual_dyadic_status")
    need(values["complete"] is True and values["record_count"] == 288 and values["controller_id"] == cid, "actual_recursive_status")
    need(previous["profiles"] == values["profiles"] == spec["profiles"], "unchanged_profiles")
    for k in ("controller", "audit", "mapping"):
        need({x: previous["files"][k][x] for x in ("bytes", "sha256", "git_blob")} == identity(raw[k]), "same_recursive_physical_inputs")
    roots = {(r["domain"], r["context_for_audit_only"]): r for r in audit["roots"]}
    need(len(roots) == 16 and len(mapping["leaves"]) == 584, "sixteen_roots")
    profile_data = {k: {n: rat(v) for n, v in p.items()} for k, p in spec["profiles"].items()}
    result_roots = []
    totals = {(d, p): F() for d in ("public_history", "actor_feature") for p in profile_data}
    conditions = []
    double_count = 0
    for (domain, c), a in sorted(roots.items()):
        key = a["root_public_key"]
        row = controller["domains"][domain][key]
        public = controller["domains"]["public_history"][key]["observations"]
        need(len(public) == 9, "public_state_count")
        leaves = mapping["leaves"][73*c:73*(c+1)]
        cols = [col["counts"] for col in row["columns"]]
        need(1 <= len(cols) <= 2, "two_column_family")
        probs = [law(counts, leaves, c) for counts in cols]
        moments = [column_moments(p, leaves, public) for p in probs]
        if len(cols) == 1:
            need(all(q >= rat(k) for q, k in zip(moments[0][1], a["original_kappa"])), "singleton_quality")
            result_roots.append({"domain": domain, "context_for_audit_only": c, "columns": 1,
                "mixture_parameter_irrelevant": True, "new_policy_search": False})
            continue
        double_count += 1
        ga, qa = moments[0]
        gb, qb = moments[1]
        equal_roots = cols[0][0] == cols[1][0] and probs[0][0] == probs[1][0]
        equal_groups = set(ga) == set(gb) and all(ga[k][0] == gb[k][0] > 0 for k in ga)
        conditions.extend([equal_roots, equal_groups])
        if not equal_roots or not equal_groups:
            result_roots.append({"domain": domain, "context_for_audit_only": c, "columns": 2,
                "status": "INAPPLICABLE_CHANGED_FIRST_EVENT_LAW"})
            continue
        lower, upper, qrows = feasible_interval(qa, qb, list(map(rat, a["original_kappa"])))
        threshold = (lower.numerator * (1 << 64) + lower.denominator - 1)//lower.denominator
        dyadic = F(threshold, 1 << 64)
        old_p = rat(row["success_probability_A"])
        quality_valid = lower <= dyadic <= upper and upper == 1
        selected_matches = old_p == dyadic and rat(a["original_exact_probability_A"]) == lower
        conditions.extend([quality_valid, selected_matches])
        profiles = {}
        for name, p in profile_data.items():
            alpha = p["alpha"]
            need(0 <= alpha < F(1, 2) and p["dt"] >= 0 and p["beta"] >= 0 and p["cubic"] >= 0, "monotone_strict_profile")
            q = 1/(1+p["dt"]*p["beta"])
            group_rows, cs = [], F()
            nonincreasing, strict = True, False
            for g in sorted(ga):
                reach = ga[g][0]
                ma, mb, sa, sb = ga[g][1]/reach, gb[g][1]/reach, ga[g][2]/reach, gb[g][2]/reach
                dm, ds = ma-mb, sa-sb
                d0 = dm-alpha*ds+2*alpha*dm*mb
                d1 = dm-alpha*ds+2*alpha*dm*ma
                need(d1-d0 == 2*alpha*dm*dm and d1 >= d0, "derivative_affine_slope")
                nonincreasing = nonincreasing and d1 <= 0
                strict = strict or d1 < 0
                bound = max(abs(d0), abs(d1))
                cs += reach*bound
                group_rows.append({"public_key_sha256": hashlib.sha256(bytes.fromhex(g)).hexdigest(),
                    "reach": pair(reach), "mean_A": pair(ma), "mean_B": pair(mb),
                    "second_A": pair(sa), "second_B": pair(sb),
                    "rhs_derivative_at_zero": pair(d0), "rhs_derivative_at_one": pair(d1),
                    "rhs_derivative_abs_bound": pair(bound)})
            established = nonincreasing and strict
            conditions.append(established)
            gap_established = established and quality_valid and selected_matches
            lipschitz = q*q*(1+2*alpha)*cs
            gap = lipschitz*(dyadic-lower)
            need(0 <= dyadic-lower < F(1, 1 << 64), "minimal_dyadic_rounding")
            totals[domain, name] += gap/8
            profiles[name] = {"groups": group_rows, "all_child_rhs_nonincreasing": nonincreasing,
                "some_positive_reach_group_uniformly_strict": strict,
                "strict_decrease_both_declared_filtrations_established": established,
                "inverse_lipschitz": pair(q), "root_probability_lipschitz_bound": pair(lipschitz),
                "frozen_controller_dyadic_optimum_established": gap_established,
                "candidate_rounding_expression": pair(gap),
                "continuous_optimum_minus_dyadic_value_upper_bound": pair(gap) if gap_established else None}
        result_roots.append({"domain": domain, "context_for_audit_only": c, "columns": 2,
            "same_first_action_and_public_reach": True, "quality_constraints": qrows,
            "feasible_probability_A_interval": [pair(lower), pair(upper)],
            "minimal_feasible_u64_threshold": threshold, "minimal_feasible_dyadic_probability": pair(dyadic),
            "existing_controller_matches_continuous_and_dyadic_boundary": selected_matches,
            "all_error_rate_family_quality_feasible": quality_valid, "profiles": profiles})
    need(double_count == 6 and len(result_roots) == 16, "declared_family_size")
    established = all(conditions)
    bounds = []
    for domain in ("public_history", "actor_feature"):
        for name in profile_data:
            for visibility in ("hidden_J", "J_visible_at_first_continuation"):
                matches = {r["scenario"]: r for r in values["cohort"] if r["domain"] == domain
                           and r["profile"] == name and r["evaluator_information"] == visibility}
                need(set(matches) == {"incumbent", "successful_uniform_word", "all_preaction_errors_A"}, "cohort_binding")
                low = matches["all_preaction_errors_A"]["mean_of_eight_input_conditional_values"][0]
                high = matches["successful_uniform_word"]["mean_of_eight_input_conditional_values"][1]
                gain = rat(low)-rat(matches["incumbent"]["mean_of_eight_input_conditional_values"][1])
                bounds.append({"domain": domain, "profile": name, "evaluator_information": visibility,
                    "all_error_rates_bound_established": established,
                    "value_enclosure_for_any_input_conditional_error_rates": [low, high],
                    "gain_lower_bound_same_profile_incumbent": pair(gain),
                    "optimality_gap_established": established,
                    "candidate_rounding_expression": pair(totals[domain, name]),
                    "cohort_continuous_to_dyadic_optimality_gap_upper_bound": pair(totals[domain, name]) if established else None})
    for k, pin in spec["files"].items():
        need(read_pin(pin) == raw[k], "input_unchanged")
    need(Path(__file__).read_bytes() == source and Path(__file__).with_name("INPUT.json").read_bytes() == inp, "frozen_program_unchanged")
    result = {"schema": "hepta.recursive-mixture-monotonic.result.v1", "complete": True,
        "all_declared_monotonicity_conditions_established": established, "roots": result_roots,
        "cohort_bounds": bounds, "fixed_checkpoint": spec["fixed_checkpoint"], "controller_id": cid,
        "scope": "Only the 16 frozen one/two-column conditional families with original complete physical kernels",
        "error_family": "p_effective(c)=epsilon(c)+(1-epsilon(c))*p64(c), 0<=epsilon(c)<=1",
        "preaction_outcome_preserves_future_action_and_physical_kernels_required": True,
        "same_declared_evaluator_filtration_required": True,
        "additional_error_status_or_word_disclosure_allowed": False,
        "extra_source_cost_or_utility_time_included": False,
        "new_model_codec_optimizer_exp_log_random_or_recursive_inverse_calls": 0,
        "general_global_policy_optimum_or_shared_NN_claimed": False, "new_controller_or_checkpoint_installed": False}
    outputs = {"SOURCE.original.py": source, "INPUT.original.json": inp, "RESULT.json": encode(result)}
    receipt = {"schema": "hepta.recursive-mixture-monotonic.receipt.v1", "complete": True,
        "checks": CHECKS, "cpu_seconds_before_publication": time.process_time()-cpu,
        "wall_seconds_before_publication": time.monotonic()-START,
        "source": identity(source), "input": identity(inp), "files": {k: identity(v) for k, v in outputs.items()}}
    outputs["RECEIPT.json"] = encode(receipt)
    outputs["ARTIFACT_MANIFEST.json"] = encode({"schema": "hepta.recursive-mixture-monotonic.manifest.v1", "complete": True,
        "files": [{"name": k, **identity(v)} for k, v in sorted(outputs.items())]})
    need(sum(map(len, outputs.values())) <= CAP, "output_cap")
    out.mkdir(mode=0o700)
    for name, b in outputs.items():
        with (out/name).open("xb") as f:
            need(f.write(b) == len(b), "publication_write")
        need((out/name).read_bytes() == b, "publication_readback")
    need({x.name for x in out.iterdir()} == set(outputs), "complete_output_namespace")
    print(json.dumps({"complete": True, "established": established, "roots": 16, "two_column_roots": 6,
                      "files": 5, "checks": CHECKS}))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
