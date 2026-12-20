"""Fixed independent byte/rational check: the proposed 320 sibling cuts are redundant.
ROOT alone launches. No solver, model, tanh/exp, R, inverse, AST or project import.
The prior certified bounds are carried from actual, independently accepted receipts.
"""
import hashlib, io, json, os, resource, signal, stat, sys, time, zipfile
from fractions import Fraction as F
from pathlib import Path

SCHEMA = "hepta.sibling320-redundancy.v1"
FIXED = {"bundle":[670503,"74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d"],"matrix":[378114,"1c751665ae30551104d09c1c29c5354f5a1de77b310c45a56adff5a3b7d4f8b7"],"audit_report":[99403,"3a3fc5742c7f560c79825e328ec91fb744429e488b70753c1abf72b24e1960ab"],"audit_final":[467,"3bed2f2ec4d0006ea7c5e8043e007d5441cab0f651aa88ec0d1f0ffd79479695"],"transport_system":[520628,"73166d9b485a0954e73d538d1ca389316e21da1642d20edee484b499023ad8c6"],"upper_normal":[11707,"d96a969ae5b3dd7b0ea414d736585eea81fc463eebd106b64129dce96a7a78fb"],"upper_result":[66602,"c253c1f6f0567befa0845d8fafd3ccd7c3b111408fc31737178945b7a8e093d5"],"strict_normal":[10497,"5012bdfcc9ec413773de718760466143449d08c0599c6caaa0d7b85e92b1bd38"],"strict_result":[26878,"6ad69ebb490b26580f4371c2dfe88fd3a0c146b4a6a387e5e5070485fb237464"]}
CHECKPOINT = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
FLOOR = "95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
PROFILES = ("mean", "recursive_mean_variance", "implicit_cubic_q8over9")
OUTPUTS = ("ADMISSION.json", "FEATURES.json", "REDUNDANCY.json", "SYSTEM_CHECK.json",
           "BOUND_CARRY.json", "RESULT.json", "RECEIPT.json", "MANIFEST.json")
CAPS = {"archive_members": 16, "physical_nodes": 72, "sibling_pairs": 32,
        "base_rows": 2344, "LP_rows": 3856, "retained_E": 232, "retained_F": 2112,
        "existing_root_lipschitz": 280, "reach_rows": 64, "alias_equalities": 160,
        "signed_directions": 320, "profile_links": 3, "new_LP_calls": 0,
        "new_model_calls": 0, "new_R_calls": 0, "new_exp_calls": 0,
        "F32_numeric_decodes": 0, "project_imports": 0}
COUNTS = {k: 0 for k in CAPS}
COUNTS["checks"] = 0
READS = {}
OBSERVED = {}
START = time.monotonic()
CPU0 = time.process_time()
OUT = None

class Limited(Exception):
    pass

def need(ok, label):
    COUNTS["checks"] += 1
    if COUNTS["checks"] > 600000:
        raise Limited("check cap")
    if not ok:
        raise ValueError(label)

def count(key):
    COUNTS[key] += 1
    need(COUNTS[key] <= CAPS[key], "fixed menu cap " + key)

def work():
    if time.process_time() - CPU0 > 25 or time.monotonic() - START > 40:
        raise Limited("time")

def seal_time():
    if time.process_time() - CPU0 > 28 or time.monotonic() - START > 43:
        raise Limited("sealing time")

def alarm_handler(signum, frame):
    raise Limited("hard timer")

def setup():
    need(sys.version_info[:3] == (3, 12, 16), "fixed Python runtime")
    resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
    resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1048576, 1048576))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, alarm_handler)
    signal.signal(signal.SIGXCPU, alarm_handler)
    signal.alarm(45)
    allowed = os.sched_getaffinity(0)
    need(bool(allowed), "available CPU")
    os.sched_setaffinity(0, {min(allowed)})
    nice = os.getpriority(os.PRIO_PROCESS, 0)
    if nice < 15:
        os.setpriority(os.PRIO_PROCESS, 0, 15)
    need(len(os.sched_getaffinity(0)) == 1 and os.getpriority(os.PRIO_PROCESS, 0) >= 15,
         "single CPU nice15")

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def parse(raw):
    def pairs(items):
        out = {}
        for k, v in items:
            need(k not in out, "duplicate JSON key")
            out[k] = v
        return out
    def bad(value):
        raise ValueError("nonfinite JSON constant " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)

def rat(x):
    need(type(x) is list and len(x) == 2 and all(type(s) is str for s in x), "rational pair")
    need(all(len(s) <= 650 for s in x), "bounded rational text")
    n, d = int(x[0]), int(x[1])
    need(str(n) == x[0] and str(d) == x[1] and d > 0, "canonical rational integers")
    q = F(n, d)
    need(q.numerator.bit_length() <= 2048 and q.denominator.bit_length() <= 2048 and
         [str(q.numerator), str(q.denominator)] == x, "canonical bounded rational")
    return q

def pair(q):
    return [str(q.numerator), str(q.denominator)]

def row(raw, columns):
    terms = raw["terms"]
    need(type(terms) is list, "sparse terms list")
    out = {}
    for item in terms:
        need(type(item) is list and len(item) == 3, "sparse triple")
        j, n, d = item
        need(type(j) is int and 0 <= j < columns and j not in out, "unique in-range column")
        value = rat([n, d])
        need(value != 0, "no stored zero coefficient")
        out[j] = value
    return tuple(sorted(out.items())), rat(raw["rhs"])

def save_row(r):
    terms, rhs = r
    return {"terms": [[j, *pair(v)] for j, v in terms], "rhs": pair(rhs)}

def scaled(r, multiplier):
    terms, rhs = r
    return tuple((j, multiplier * v) for j, v in terms), multiplier * rhs

def read_pin(role, pin):
    need(set(pin) == {"path", "bytes", "sha256"}, "exact pin fields " + role)
    need((pin["bytes"], pin["sha256"]) == tuple(FIXED[role]), "fixed source input " + role)
    path = Path(pin["path"])
    need(path.is_absolute() and path.is_file() and not path.is_symlink(), "regular absolute input")
    raw = path.read_bytes()
    need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "whole input bytes " + role)
    READS[role] = (pin, raw)
    return raw

def finite_state(hex_value):
    need(type(hex_value) is str, "state hex string")
    raw = bytes.fromhex(hex_value)
    need(len(raw) == 64 and raw.hex() == hex_value, "canonical 16-word state")
    for i in range(16):
        bits = int.from_bytes(raw[4*i:4*i+4], "little")
        need(((bits >> 23) & 255) != 255, "finite F32 word bits only")
    return raw

def archive_features(raw):
    expected = {"INPUT_CONTRACT.json", "audit.json", "controller.json", "mapping.json",
                "policy_original.f32le", "checkpoint.layout.json", "neural_media_model.original.py",
                "neural_media_tree.original.py"} | {"tree_%02d.json" % c for c in range(8)}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        need(len(entries) == 16 and {e.filename for e in entries} == expected and
             sum(e.file_size for e in entries) == 2903455, "original archive namespace and size")
        members = {}
        for e in entries:
            count("archive_members")
            need(not e.is_dir() and not e.flag_bits & 1 and e.file_size <= 2097152 and
                 stat.S_IFMT(e.external_attr >> 16) == stat.S_IFREG, "bounded regular archive member")
            members[e.filename] = archive.read(e)
    contract = parse(members["INPUT_CONTRACT.json"])
    need(contract["current_checkpoint"] == CHECKPOINT and contract["floor_checkpoint"] == FLOOR and
         contract["training_only"] is True and contract["development_used"] is False and
         set(contract["original_files"]) == expected - {"INPUT_CONTRACT.json"}, "original catalog contract")
    for name, pin in contract["original_files"].items():
        need(len(members[name]) == pin["bytes"] and sha(members[name]) == pin["sha256"],
             "archive member pin " + name)
    need(b"torch.softmax(1.5 * torch.tanh" in members["neural_media_model.original.py"],
         "original shared logit rule source bytes")
    mapping = parse(members["mapping.json"])
    controller = parse(members["controller.json"])
    need(controller["generator_checkpoint_sha256"] == CHECKPOINT and
         controller["original_floor_checkpoint_sha256"] == FLOOR, "fixed controller checkpoints")
    need(mapping["Q"] == 1 << 32 and rat(mapping["global_context_probability"]) == F(1, 8),
         "unchanged context prior and Q32")
    need(mapping["all_variables_nonnegative"] is True and len(mapping["variables"]) == 360 and
         len(mapping["leaves"]) == 584, "physical mapping dimensions")
    records = []
    one, zero, half = bytes.fromhex("0000803f"), bytes(4), bytes.fromhex("0000003f")
    for c in range(8):
        work()
        tree = parse(members["tree_%02d.json" % c])
        nodes, branches = tree["policy_nodes"], tree["first_branches"]
        need(len(nodes) == 9 and len(branches) == 8 and len(tree["leaves"]) == 73 and
             tree["all_canonical_paths_constructed"] is True, "complete physical tree")
        root = finite_state(nodes[0]["state_f32_hex"])
        key = (len(root).to_bytes(8, "big") + root + (16).to_bytes(8, "big") + one * 4).hex()
        feature = controller["domains"]["actor_feature"][key]["observations"]
        public = controller["domains"]["public_history"][key]["observations"]
        need(len(feature) == len(public) == 9 and public[0] == key, "same nine observations")
        states = []
        for n, node in enumerate(nodes):
            count("physical_nodes")
            state = finite_state(node["state_f32_hex"])
            states.append(state)
            budget = one + zero if n == 0 else half + half
            need(feature[n] == (state + budget + one * 4).hex() and
                 node["remaining_refines"] == (2 if n == 0 else 1) and
                 node["legal_actions"] == list(range(5)) and node["completed_modalities"] == [True] * 4,
                 "exact original feature, budget and masks")
            need(sha(bytes.fromhex(public[n])) == node["public_history_sha256"], "public key hash")
        for j in range(4):
            count("sibling_pairs")
            n, m = 2*j + 1, 2*j + 2
            need(states[n] == states[m] and feature[n] == feature[m], "zero exact sibling feature distance")
            need((public[n] == public[m]) == (j == 0), "public alias versus feature alias distinction")
            for node_index in (n, m):
                branch = branches[node_index - 1]
                need(branch["first_action"] == j and
                     branch["public_key"] == nodes[node_index]["public_history_sha256"] and
                     branch["stop_leaf"] == 1 + 9*(node_index - 1) and
                     branch["refine_leaves"] == [[2+9*(node_index-1)+2*a, 3+9*(node_index-1)+2*a]
                                                 for a in range(4)], "same root action and branch ordering")
            records.append({"context": c, "parent_action": j, "nodes": [n, m],
                            "feature_hex": feature[n], "feature_bytes": 88,
                            "state_hex": states[n].hex(), "budget_mask_hex": (half+half+one*4).hex(),
                            "public_key_byte_pins": [{"bytes": len(bytes.fromhex(key)), "sha256": sha(bytes.fromhex(key))} for key in (public[n], public[m])], "same_public_key": j == 0,
                            "D_exact": ["0", "1"], "L_q_exact": ["0", "1"],
                            "reason": "all88 feature bytes equal; finite F32 words represent equal real values"})
    OBSERVED["features"] = {"all32": records, "physical_nodes": 72,
                            "F32_numeric_evaluation_used": False, "float_norm_used": False}
    return mapping

def systems(data, mapping):
    matrix, system = data["matrix"], data["transport_system"]["result"]
    need(data["audit_report"]["coupled_matrix_sha256"] == FIXED["matrix"][1] and
         data["audit_report"]["original_matrix_fully_retained"] is True and
         data["audit_final"]["passed"] is True and data["audit_final"]["exit_code"] == 0,
         "prior independent matrix audit")
    need(matrix["variables"] == mapping["variables"] and len(matrix["variables"]) == 360 and
         len(matrix["E"]) == 232 and len(matrix["F"]) == 2112, "same complete base system")
    for j, item in enumerate(matrix["variables"]):
        need(item == {"index": j, "context": j//45, "node": (j%45)//5, "action": j%5},
             "physical occupancy column identity")
    need(matrix["E"][:112] == mapping["equalities"] and
         matrix["F"][:392] == mapping["greater_equal_inequalities"], "all original physical constraints retained")
    E, G = [], []
    for target, items in ((E, matrix["E"]), (G, matrix["F"])):
        for item in items:
            count("base_rows")
            target.append(row(item, 360))
    need({k: sum(r["kind"] == k for r in matrix["E"]) for k in ("flow", "alias", "feature_alias")} ==
         {"flow": 72, "alias": 40, "feature_alias": 120}, "all E kinds and counts")
    need({k: sum(r["kind"] == k for r in matrix["F"]) for k in
          ("minmass", "quality", "ratio21", "shared_root_lipschitz")} ==
         {"minmass": 360, "quality": 32, "ratio21": 1440, "shared_root_lipschitz": 280},
         "all original F kinds and counts")
    root_rows = []
    for k, (c, d, a, sign) in enumerate((c,d,a,s) for c in range(8) for d in range(c+1,8)
                                       for a in range(5) for s in (1,-1)):
        count("existing_root_lipschitz")
        index = 1832 + k
        raw, parsed = matrix["F"][index], G[index]
        need(raw["kind"] == "shared_root_lipschitz" and raw["contexts"] == [c,d] and
             raw["action"] == a and raw["sign"] == sign and
             parsed[0] == ((45*c+a, F(sign)), (45*d+a, F(-sign))) and parsed[1] <= 0,
             "existing cross-context root coupling already present")
        root_rows.append(index)
    need(system["variables"] == 424 and system["E_rows"] == 232 and system["F_rows"] == 3624 and
         system["original_occupancies"] == 360 and system["group_z"] == 56 and system["root_U"] == 8 and
         system["nonnegative_variables"] is True and system["same_whole_original_P"] is True and
         system["no_delta_gamma_P15_added"] is True, "unchanged accepted upper outer class")
    LP_E, LP_F = [], []
    for target, items in ((LP_E, system["all_exact_E"]), (LP_F, system["all_exact_new_F"])):
        for item in items:
            count("LP_rows")
            target.append(row(item, 424))
    need(len(LP_E) == 232 and len(LP_F) == 3624, "whole accepted LP row lists")
    for i in range(232):
        count("retained_E")
        need(LP_E[i] == E[i], "all original equalities present in current upper LP")
    for i in range(2112):
        count("retained_F")
        need(LP_F[i] == G[i], "all original inequalities present in current upper LP")
    need(system["objective_terms"] == [[j,"1","8"] for j in range(416,424)],
         "same implicit context-mean upper objective")
    quality = [i for i, r in enumerate(matrix["F"]) if r["kind"] == "quality"]
    OBSERVED["system"] = {"original_variables": 360, "original_E": 232, "original_F": 2112,
                          "current_upper_variables": 424, "current_upper_E": 232, "current_upper_F": 3624,
                          "all_base_E_and_F_retained": True, "original32_quality_indices": quality,
                          "existing280_root_lipschitz_indices": root_rows,
                          "new_constraints": 0, "modified_constraints": 0, "new_LP_calls": 0,
                          "original_matrix_pin": READS["matrix"][0],
                          "accepted_upper_LP_pin": READS["transport_system"][0],
                          "delta_gamma_P15_added_to_upper": False}
    return matrix, E

def redundancy(matrix, E):
    by_flow = {}
    for i, raw in enumerate(matrix["E"]):
        if raw["kind"] == "flow":
            need(E[i] not in by_flow, "unique physical flow row")
            by_flow[E[i]] = i
    records, directions, used = [], [], set()
    for c in range(8):
        work()
        for j in range(4):
            n, m, parent = 2*j+1, 2*j+2, 45*c+j
            reaches = []
            for node in (n,m):
                count("reach_rows")
                terms = {parent: F(-1,2)}
                terms.update({45*c+5*node+a: F(1) for a in range(5)})
                expected = tuple(sorted(terms.items())), F()
                need(expected in by_flow, "original exact common half-parent reach")
                reaches.append({"node": node, "E_index": by_flow[expected], "row": save_row(expected)})
            for a in range(5):
                count("alias_equalities")
                index = 14*c+2+a if j == 0 else 112+15*c+5*(j-1)+a
                i1, i2 = 45*c+5*n+a, 45*c+5*m+a
                expected = ((i1,F(-1)), (i2,F(1))), F()
                kind = "alias" if j == 0 else "feature_alias"
                need(matrix["E"][index]["kind"] == kind and E[index] == expected and index not in used,
                     "exact preexisting equality in all160 positions")
                used.add(index)
                witnesses = []
                for sign in (1,-1):
                    count("signed_directions")
                    proposed = scaled(expected, F(sign))
                    need(proposed[1] == 0 and proposed == scaled(E[index], F(sign)),
                         "proposed inequality is a signed original equality")
                    directions.append({"context": c, "parent_action": j, "action": a, "sign": sign,
                                       "greater_equal_inequality": save_row(proposed),
                                       "existing_E_index": index, "equality_multiplier": pair(F(sign))})
                    witnesses.append(len(directions)-1)
                records.append({"context": c, "parent_action": j, "action": a, "columns": [i1,i2],
                                "kind": kind, "E_index": index, "existing_equality": save_row(expected),
                                "reach_rows": reaches, "direction_witness_indices": witnesses})
    need(used == {i for i,r in enumerate(matrix["E"]) if r["kind"] in ("alias","feature_alias")},
         "all existing160 alias equalities accounted for")
    OBSERVED["redundancy"] = {"all160_equalities": records, "all320_direction_witnesses": directions,
                              "P_with_320_equals_P": True, "LP_objective_change": False,
                              "reoptimization_can_only_change_numerical_certificate_not_this_feasible_set": True,
                              "new_global_bound_claimed": False}

def bound_carry(data):
    upper, strict = data["upper_result"], data["strict_result"]
    un, sn = data["upper_normal"], data["strict_normal"]
    need(un["state"] == "NORMAL_TERMINAL_EXIT0_AND_FULL_ARTIFACT_BYTES_VERIFIED" and
         un["terminal"]["exit_code"] == 0 and un["all_manifest_bytes_verified"] is True and
         un["complete_output_namespace"] is True, "actual accepted old upper")
    need(sn["complete"] is True and sn["normal_exit_code"] == 0 and
         sn["all_source_and_input_postimages_equal"] is True and
         sn["all_three_roles_pass_original32_kappa_and24_guard"] is True and
         sn["all_three_C_minus_A_strict_positive"] is True, "actual accepted new strict lower")
    for records, role in ((un["artifacts"],"upper_result"), (sn["files"],"strict_result")):
        found = [r for r in records if r["name"] == "RESULT.json"]
        need(len(found) == 1 and (found[0]["bytes"], found[0]["sha256"]) == tuple(FIXED[role]),
             "normal receipt binds exact result " + role)
    need(upper["complete"] is True and upper["exit_code"] == 0 and strict["exit_code"] == 0 and
         strict["status"] == "COMPLETE_THREE_ROLE_EXACT_REAL_INTERVAL_ASSESSMENT" and
         strict["all_roles_original_quality_pass"] is True and strict["eligible_roles"] == ["A","B","C"] and
         strict["optimizer_convergence_or_global_optimality_proved"] is False, "accepted finite result scope")
    need([r["profile"] for r in upper["profile_gaps"]] == list(PROFILES) and
         [r["profile"] for r in strict["profile_bounds"]] == list(PROFILES), "all three original profiles")
    carried = []
    for old, new in zip(upper["profile_gaps"], strict["profile_bounds"]):
        count("profile_links")
        high, low = rat(old["selected_global_upper"]), rat(new["new_strongest_rigorous_lower"])
        need(rat(new["previous_global_upper_unchanged"]) == high and 0 <= low <= high and
             new["strongest_lower_label"] == "C" and new["C_minus_A_ordering"] == "strictly_positive" and
             rat(new["C_minus_A_control_interval"]["lo"]) > 0 and
             rat(new["certified_optimality_gap_interval"]["lo"]) == 0 and
             rat(new["certified_optimality_gap_interval"]["hi"]) == high-low, "unchanged exact bound link")
        carried.append({"profile": new["profile"], "accepted_upper_unchanged": pair(high),
                        "accepted_lower_unchanged": pair(low),
                        "accepted_optimality_gap_unchanged": {"lo": ["0","1"], "hi": pair(high-low)},
                        "role": "C", "new_solver_or_R_value": False})
    OBSERVED["bounds"] = {"profiles": carried, "upper_receipt": READS["upper_normal"][0],
                          "strict_lower_receipt": READS["strict_normal"][0],
                          "new_bound_improvement": False, "global_optimality_proved": False,
                          "F32_Torch_or_Hamilton16_law_certified_here": False}

def postimages(source_pin, input_path, raw_input):
    for role, (pin, old) in READS.items():
        work()
        current = Path(pin["path"]).read_bytes()
        need(current == old and len(current) == pin["bytes"] and sha(current) == pin["sha256"],
             "exact input postimage " + role)
    need(Path(source_pin["path"]).read_bytes() == Path(__file__).read_bytes() and
         sha(Path(__file__).read_bytes()) == source_pin["sha256"], "source postimage")
    need(Path(input_path).read_bytes() == raw_input, "input contract postimage")

def main(raw_input):
    global OUT
    cfg = parse(raw_input)
    need(cfg["schema"] == SCHEMA+".input" and cfg["fixed_menu"] == CAPS and cfg["no_retry"] is True,
         "frozen finite input")
    need(set(cfg["files"]) == set(FIXED), "exact nine input roles")
    source_pin = cfg["source"]
    source = Path(__file__).read_bytes()
    need(Path(source_pin["path"]).resolve() == Path(__file__).resolve() and
         len(source) == source_pin["bytes"] and sha(source) == source_pin["sha256"], "self source pin")
    need(Path(cfg["input_path"]).read_bytes() == raw_input, "actual stdin equals frozen INPUT")
    destination = Path(cfg["output"])
    need(destination.is_absolute() and not destination.exists() and destination.parent.is_dir(),
         "fresh fixed output namespace")
    destination.mkdir()
    OUT = destination
    raws = {role: read_pin(role, pin) for role,pin in cfg["files"].items()}
    data = {role: parse(raw) for role,raw in raws.items() if role != "bundle"}
    OBSERVED["admission"] = {"source": source_pin, "stdin_sha256": sha(raw_input),
                             "input_files": {r:p for r,(p,b) in READS.items()},
                             "ROOT_is_sole_launcher": True, "source_or_project_imports": 0}
    mapping = archive_features(raws["bundle"])
    matrix, E = systems(data, mapping)
    redundancy(matrix, E)
    bound_carry(data)
    need(all(COUNTS[k] == v for k,v in CAPS.items()), "complete fixed finite menu")
    postimages(source_pin, cfg["input_path"], raw_input)
    work()

def publish(status, reason, exit_code):
    seal_time()
    primary = {"schema": SCHEMA+".result", "status": status, "exit_code": exit_code,
               "reason": reason, "complete": exit_code == 0,
               "all320_proposed_rows_redundant": exit_code == 0,
               "new_LP_executed": False, "new_global_bound_claimed": False,
               "original32_quality_and_all_old_upper_rows_changed": False,
               "prior_actual_bound_receipts_are_the_only_bound_authority": True,
               "global_optimality_proved": False, "F32_deployment_closed": False,
               "counts": dict(COUNTS)}
    outputs = {"ADMISSION.json": OBSERVED.get("admission"), "FEATURES.json": OBSERVED.get("features"),
               "REDUNDANCY.json": OBSERVED.get("redundancy"), "SYSTEM_CHECK.json": OBSERVED.get("system"),
               "BOUND_CARRY.json": OBSERVED.get("bounds"), "RESULT.json": primary}
    outputs["RECEIPT.json"] = {"schema": SCHEMA+".receipt", "status": status, "exit_code": exit_code,
                              "CPU_seconds": time.process_time()-CPU0, "wall_seconds": time.monotonic()-START,
                              "maxrss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                              "counts": dict(COUNTS), "new_scientific_search_or_solver": False,
                              "whole_output_bytes_and_ROOT_normal_receipt_still_required": True}
    manifest = []
    for name in OUTPUTS[:-1]:
        seal_time()
        value = outputs[name] if name in ("RESULT.json","RECEIPT.json") else {
            "schema": SCHEMA+"."+name[:-5].lower(), "result": outputs[name]}
        raw = (json.dumps(value, sort_keys=True, separators=(",",":"), ensure_ascii=False)+"\n").encode()
        if len(raw) > 1048576:
            raise Limited("single output cap")
        with (OUT/name).open("xb") as stream:
            stream.write(raw)
        manifest.append({"name": name, "bytes": len(raw), "sha256": sha(raw)})
    raw = (json.dumps({"schema": SCHEMA+".manifest", "files": manifest},sort_keys=True,
                      separators=(",",":"))+"\n").encode()
    with (OUT/"MANIFEST.json").open("xb") as stream:
        stream.write(raw)
    total = len(raw)+sum(r["bytes"] for r in manifest)
    seal_time()
    print(json.dumps({"status": status, "exit_code": exit_code, "files": 8, "bytes": total,
                      "publication_complete": True, "counts": COUNTS},sort_keys=True), flush=True)
    return exit_code

if __name__ == "__main__":
    status, reason, code = "UNKNOWN", None, 1
    try:
        setup()
        incoming = sys.stdin.buffer.read(1048577)
        need(len(incoming) <= 1048576, "bounded stdin")
        main(incoming)
        status, code = "COMPLETE_SIBLING320_REDUNDANCY_AND_UNCHANGED_BOUND_LINK", 0
    except Exception as exc:
        reason = type(exc).__name__ + ": " + str(exc)
        status = "UNKNOWN_RESOURCE_LIMIT" if isinstance(exc, Limited) else "UNKNOWN_VALIDATION"
    try:
        if OUT is None or not OUT.is_dir():
            raise ValueError("no output namespace admitted")
        code = publish(status, reason, code)
    except Exception as exc:
        print(json.dumps({"status":"UNKNOWN_PUBLICATION_PREFIX","exit_code":1,
                          "primary_status":status,"primary_reason":reason,
                          "publication_complete":False,
                          "publication_reason":type(exc).__name__+": "+str(exc)},sort_keys=True),flush=True)
        code = 1
    sys.exit(code)
