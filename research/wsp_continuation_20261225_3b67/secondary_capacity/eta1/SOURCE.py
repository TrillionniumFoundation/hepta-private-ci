"""One fixed-eta secondary-law capacity LP; the solver proposes, exact policies decide.

Original E6 supplies only three budgets.  The gain reference is this law's
own root SUBMIT_0.  No primary constraint, new world, model, or parameter edit.
A zero result at eta=1 does not establish zero capacity over all eta.
"""
import os
for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_name] = "1"
import argparse, gzip, hashlib, io, json, math, resource, signal, stat, struct
import sys, time, traceback, types, warnings, zipfile
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

ZERO, ONE, ETA = F(0), F(1), F(1)
COUNT = Counter()
MAX_BITS = 65536
MAX_FILE = 8 * 1024**2
MAX_TOTAL = 64 * 1024**2
FILES = {}
OUT = None
T0 = C0 = None

def need(ok, label):
    if not ok:
        raise ValueError(label)

def checked(q):
    need(type(q) is F and max(abs(q.numerator).bit_length(), q.denominator.bit_length()) <= MAX_BITS,
         "rational type/bit bound")
    return q

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def read_regular(path, identity=None, maximum=MAX_FILE):
    path = Path(path)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= maximum,
             "regular bounded non-hardlinked input")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(maximum + 1)
        after = os.fstat(fd)
        need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
             (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
             "stable descriptor read")
        need(len(raw) == before.st_size, "complete bounded read")
    finally:
        os.close(fd)
    if identity is not None:
        need(pin(raw) == {k: identity[k] for k in ("bytes", "sha256")}, "pinned input: " + str(path))
    return raw

def qbytes(q):
    checked(q)
    n, d = abs(q.numerator), q.denominator
    a = n.to_bytes(max(1, (n.bit_length()+7)//8), "big")
    b = d.to_bytes(max(1, (d.bit_length()+7)//8), "big")
    return struct.pack(">BII", int(q < 0), len(a), len(b)) + a + b

def rec(q):
    checked(q)
    n, d = q.numerator << 64, q.denominator
    try:
        display = float(q)
        if not math.isfinite(display):
            display = None
    except OverflowError:
        display = None
    return {"negative": q < 0, "numerator_hex": format(abs(q.numerator), "x"),
            "denominator_hex": format(q.denominator, "x"),
            "sha256": hashlib.sha256(qbytes(q)).hexdigest(),
            "Q64": [n//d, -((-n)//d)], "display": display}

def decode(ref, dictionary):
    obj = dictionary[ref["sha256"]]
    need(type(obj["negative"]) is bool, "rational sign")
    n, d = int(obj["numerator_hex"], 16), int(obj["denominator_hex"], 16)
    need(n >= 0 and d > 0 and math.gcd(n, d) == 1 and not (n == 0 and obj["negative"]),
         "canonical rational")
    q = checked(F(-n if obj["negative"] else n, d))
    need(hashlib.sha256(qbytes(q)).hexdigest() == ref["sha256"], "saved rational hash")
    need(rec(q)["Q64"] == ref["Q64"], "saved Q64 identity")
    COUNT["saved_rational_decodes"] += 1
    return q

def serial(value):
    if type(value) is F:
        return rec(value)
    if isinstance(value, dict):
        return {str(k): serial(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [serial(v) for v in value]
    return value

def encoded(value):
    return (json.dumps(serial(value), sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()

def save(name, value, compress=False, binary=False):
    need(OUT is not None and "/" not in name and name not in FILES, "exclusive artifact name")
    raw = value if binary else encoded(value)
    need(len(raw) <= MAX_FILE, "uncompressed artifact bound")
    body = gzip.compress(raw, compresslevel=6, mtime=0) if compress else raw
    need(len(body) <= MAX_FILE and sum(item["bytes"] for item in FILES.values())+len(body) <= MAX_TOTAL,
         "artifact total bound")
    path = OUT / name
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as stream:
            stream.write(body); stream.flush(); os.fsync(fd)
    finally:
        os.close(fd)
    directory = os.open(str(OUT), os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    info = {"file": name, **pin(body)}
    if compress:
        info["uncompressed"] = pin(raw)
    FILES[name] = info
    return info

def phase(label, details=None):
    row = {"phase": label, "wall_seconds": time.perf_counter()-T0,
           "CPU_seconds": time.process_time()-C0, "counts": dict(COUNT), "details": serial(details)}
    data = encoded(row)
    need(len(data) <= 65536, "phase record bound")
    with (OUT / "PHASES.jsonl").open("ab") as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())

def dot(a, b):
    need(len(a) == len(b), "dot dimensions")
    return checked(sum((x*y for x, y in zip(a, b)), ZERO))

def add(row, column, value):
    row[column] = checked(row.get(column, ZERO) + value)
    if row[column] == 0:
        del row[column]

def unpack_potential(raw, protocol):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        expected = protocol["potential_members"]
        need(len(archive.namelist()) == len(set(archive.namelist())) and
             set(archive.namelist()) == set(expected) | {"ORIGINAL_FILE_MANIFEST.json"},
             "potential member domain")
        need(json.loads(archive.read("ORIGINAL_FILE_MANIFEST.json")) == expected, "potential member manifest")
        saved = {}
        for name, identity in expected.items():
            need(archive.getinfo(name).file_size == identity["bytes"] <= MAX_FILE, "potential member size")
            body = archive.read(name)
            need(pin(body) == identity, "potential member bytes")
            saved[name] = json.loads(body)
    return saved

def bind_graph(legacy, files, saved, protocol):
    primary = legacy.primary_nodes(files)
    nodes, normalization = legacy.secondary_nodes(files, primary)
    result, pre = saved["RESULT.json"], saved["PRECHECK.json"]
    dictionary = saved["FRACTIONS.private.json"]["fractions"]
    need(result["status"] == "completed_exact_diagnostic" and result["outcome"] == "counterexample_found",
         "saved potential completed")
    need(result["input_archive"] == {k: protocol["inputs"]["support_archive"][k] for k in ("bytes", "sha256")},
         "source archive linkage")
    need(pre["primary_reachable"] == pre["secondary_reachable"] == 396 and
         pre["observable_state_fee_aliases"] == [], "complete source domain")
    need(len(nodes) == len(result["nodes"]) == len(result["terminal_coefficients"]) == 396,
         "node/terminal cardinality")
    rho = []
    for i, (node, old, terminal) in enumerate(zip(nodes, result["nodes"], result["terminal_coefficients"])):
        need(old["node"] == terminal["node"] == i and old["state"] == node["state"] and
             old["tick"] == node["tick"] and F(old["fee"]) == node["fee"], "node state/fee binding")
        need(decode(terminal["fee"], dictionary) == node["fee"] and
             terminal["calls_if_terminal"] == node["tick"] + 1, "terminal fee/calls")
        need(decode(terminal["positive_primary"], dictionary) == primary[i]["positive"] and
             decode(terminal["positive_secondary"], dictionary) == node["positive"],
             "unchanged separate law posteriors")
        rho.append(decode(old["rho"], dictionary))
    tables = []
    for law_nodes in (primary, nodes):
        table = {}
        for u, node in enumerate(law_nodes):
            for action, entries in node["edges"].items():
                for probability, child in entries:
                    key = (u, action, child)
                    table[key] = checked(table.get(key, ZERO) + probability)
        tables.append(table)
    need(set(tables[0]) == set(tables[1]) and len(tables[1]) == 437, "original aggregate edge domain")
    seen = set()
    for old in result["aggregate_edge_checks"]:
        key = (old["parent"], old["action"], old["child"])
        need(key in tables[1] and key not in seen, "unique saved edge")
        seen.add(key)
        p0 = decode(old["primary_probability"], dictionary)
        p1 = decode(old["secondary_probability"], dictionary)
        need(p0 == tables[0][key] and p1 == tables[1][key], "same original probabilities")
        u, action, child = key
        residual = decode(old["residual"], dictionary)
        need(residual == rho[child]*p0-rho[u]*p1 and old["equal_exactly"] == (residual == 0),
             "weighted-residual record identity")
    need(seen == set(tables[1]), "complete edge checks")
    COUNT["bound_control_edges"] += 437
    COUNT["bound_terminal_posteriors"] += 792
    COUNT["bound_control_nodes"] += 396
    return nodes, normalization

def bind_baselines(legacy, files, nodes, joint, dictionary, old_ndu):
    e6 = legacy.metrics(legacy.read_old_pmf(files["PMF_archived_independent_e6.private.bin"]))
    root_pmf = {(reward, 1): probability for reward, probability in legacy.terminal_atoms(nodes[0], 4)}
    root = legacy.metrics(root_pmf)
    root_hinge = checked(ONE + 20*sum((max(-r-ONE, ZERO)*p for (r, _), p in root_pmf.items()), ZERO))
    need(len(joint["baselines"]) == 2 and joint["baselines"][1]["law"] == 1, "secondary baseline index")
    previous = joint["baselines"][1]
    for name in ("mean", "CVaR", "calls", "J"):
        need(e6[name] == decode(previous["E6_budgets"][name], dictionary), "own E6 budget identity")
        need(root[name] == decode(previous["root_SUBMIT0"][name], dictionary), "own root gain reference")
        need(rec(e6[name])["Q64"] == old_ndu["secondary_baselines"]["e6"][name]["Q64"] and
             rec(e6[name])["sha256"] == old_ndu["secondary_baselines"]["e6"][name]["sha256"],
             "old secondary E6 metrics")
    need(root_hinge == root["CVaR"] == ONE and root["calls"] == ONE, "root fixed-eta1 identity")
    need(root["mean"] >= e6["mean"] and root_hinge <= e6["CVaR"] and root["calls"] <= e6["calls"] == 7,
         "root feasible for original budgets")
    COUNT["direct_root_terminal_metric_evaluations"] += 1
    return e6, root, root_pmf

def build_matrix(legacy, nodes, budgets, root):
    cols = legacy.columns(nodes)
    need(len(cols) == 1453, "secondary variable count")
    rewards, hinges = legacy.coefficients(nodes, cols, ETA)
    objective = [checked(r-5*h-F(1,100)) for r, h in zip(rewards, hinges)]
    flows = [dict() for _ in nodes]
    for j, (node, action) in enumerate(cols):
        add(flows[node], j, ONE)
        for probability, child in nodes[node]["edges"].get(action, ()):
            add(flows[child], j, -probability)
    eq = [("secondary_flow_" + str(i), row, ONE if i == 0 else ZERO) for i, row in enumerate(flows)]
    ub = [
        ("secondary_mean", {j:-r for j,r in enumerate(rewards) if r}, -budgets["mean"]),
        ("secondary_hinge1", {j:20*h for j,h in enumerate(hinges) if h}, budgets["CVaR"]-ETA),
        ("secondary_calls", {j:ONE for j in range(len(cols))}, budgets["calls"])]
    offset = checked(-ETA/4-root["J"])
    maximum_reward = max(r for node in nodes for a in (0,4,5) for r,p in legacy.terminal_atoms(node,a) if p)
    structural_upper = checked(maximum_reward-ETA/4-F(1,100)-root["J"])
    need(structural_upper >= 0, "structural fixed-eta upper")
    return {"cols":cols,"eq":eq,"ub":ub,"objective":objective,"offset":offset,
            "rewards":rewards,"hinges":hinges,"structural_upper":structural_upper}

def packed_matrix(matrix):
    return {"schema":"hepta-secondary-capacity-eta1-matrix-v1", "nonnegative_variables":1453,
            "free_variables":0, "equalities":396, "inequalities":3, "eta":ETA,
            "columns":matrix["cols"], "objective":matrix["objective"], "offset":matrix["offset"],
            "eq":[{"label":label,"rhs":rhs,"entries":sorted(row.items())} for label,row,rhs in matrix["eq"]],
            "ub":[{"label":label,"rhs":rhs,"entries":sorted(row.items())} for label,row,rhs in matrix["ub"]]}

def evaluate_vector(matrix, x):
    need(len(x) == 1453 and all(v >= 0 for v in x), "nonnegative actual occupancies")
    eq_residual = [checked(sum((coefficient*x[j] for j,coefficient in row.items()),ZERO)-rhs)
                   for _,row,rhs in matrix["eq"]]
    need(all(v == 0 for v in eq_residual), "all original flow equalities")
    ub_values = [checked(sum((coefficient*x[j] for j,coefficient in row.items()),ZERO))
                 for _,row,_ in matrix["ub"]]
    COUNT["exact_flow_rows_checked"] += 396
    return {"flow_residuals":eq_residual, "budget_values":ub_values,
            "budget_slacks":[rhs-value for value,(_,_,rhs) in zip(ub_values,matrix["ub"])],
            "fixed_hinge_gain":checked(dot(matrix["objective"],x)+matrix["offset"])}

def dual_columns(matrix, y, z):
    need(len(y) == 396 and len(z) == 3, "dual dimensions")
    values = [-v for v in matrix["objective"]]
    for multiplier,(_,row,_) in zip(y,matrix["eq"]):
        for j,coefficient in row.items():
            values[j] = checked(values[j]+multiplier*coefficient)
    for multiplier,(_,row,_) in zip(z,matrix["ub"]):
        for j,coefficient in row.items():
            values[j] = checked(values[j]+multiplier*coefficient)
    rhs = checked(sum((v*row[2] for v,row in zip(y,matrix["eq"])),ZERO) +
                  sum((v*row[2] for v,row in zip(z,matrix["ub"])),ZERO) + matrix["offset"])
    COUNT["exact_dual_columns_checked"] += 1453
    return values,rhs

def certify_dual(matrix, y_float, z_float):
    need(len(y_float) == 396 and len(z_float) == 3 and
         all(math.isfinite(float(v)) for v in list(y_float)+list(z_float)), "finite proposed dual")
    y = [F(float(v)) for v in y_float]
    raw_z = [F(float(v)) for v in z_float]
    z = [max(v,ZERO) for v in raw_z]
    before, before_rhs = dual_columns(matrix,y,z)
    repair = max(ZERO,-min(before))
    repaired = z.copy(); repaired[2] += repair
    after, upper = dual_columns(matrix,y,repaired)
    need(all(v >= 0 for v in repaired) and min(after) >= 0 and
         all(b+repair == a for b,a in zip(before,after)), "full column repair")
    need(upper == before_rhs+matrix["ub"][2][2]*repair and upper >= 0,
         "calls repair RHS and feasible-root lower")
    save("DUAL_WEIGHTS.private.json.gz",{"y":y,"raw_z":raw_z,"nonnegative_z":z,
         "repaired_z":repaired,"repair":repair},compress=True)
    save("DUAL_COLUMNS_BEFORE.private.json.gz",{"columns":before,"rhs":before_rhs},compress=True)
    save("DUAL_COLUMNS_AFTER.private.json.gz",{"columns":after,"rhs":upper},compress=True)
    certificate = {"verified":True,"fixed_eta":ETA,"no_all_eta_upper":True,
        "minimum_before":min(before),"minimum_after":min(after),"repair":repair,
        "repair_row":"secondary_calls","repair_rhs":matrix["ub"][2][2],
        "clipped_inequality_multipliers":sum(v < 0 for v in raw_z),
        "bound_before_repair":before_rhs,"fixed_eta_gain_upper":upper}
    save("DUAL_CERTIFICATE.json",certificate)
    return upper,certificate


def float_lp(matrix, np, sparse):
    def csr(rows):
        rr,cc,vv=[],[],[]
        for i,(_,row,_) in enumerate(rows):
            for j,value in sorted(row.items()):
                rr.append(i);cc.append(j);vv.append(float(value))
        return sparse.csr_matrix((np.array(vv,dtype=np.float64),
                                  (np.array(rr,dtype=np.int32),np.array(cc,dtype=np.int32))),
                                 shape=(len(rows),1453))
    return {"c":-np.array([float(q) for q in matrix["objective"]],dtype=np.float64),
            "A_eq":csr(matrix["eq"]), "b_eq":np.array([float(row[2]) for row in matrix["eq"]]),
            "A_ub":csr(matrix["ub"]), "b_ub":np.array([float(row[2]) for row in matrix["ub"]])}

def vector_proposal(value, length, np):
    try:
        vector = np.asarray(value,dtype=np.float64)
    except (ValueError,TypeError,OverflowError) as error:
        return None, {"usable":False,"reason":"conversion","error_type":type(error).__name__}
    if vector.shape != (length,) or not bool(np.isfinite(vector).all()):
        return None, {"usable":False,"reason":"shape_or_nonfinite","shape":list(vector.shape)}
    return vector.copy(), {"usable":True,"length":length}

def pmf_record(pmf):
    return [{"reward":reward,"calls":calls,"probability":probability}
            for (reward,calls),probability in sorted(pmf.items())]

def hinge1(pmf):
    return checked(ONE+20*sum((max(-reward-ONE,ZERO)*probability
                              for (reward,_),probability in pmf.items()),ZERO))

def mixture(pmf, baseline, coefficient):
    need(ZERO <= coefficient <= ONE, "mixture coefficient")
    answer = {}
    for key in set(pmf) | set(baseline):
        value = checked(coefficient*pmf.get(key,ZERO)+(ONE-coefficient)*baseline.get(key,ZERO))
        if value:
            answer[key] = value
    need(sum(answer.values(),ZERO) == ONE, "mixture mass")
    return answer

def policy_rows(policy):
    return [[[action,probability] for action,probability in row] for row in policy]

def assess_candidate(ordinal, proposal, legacy, nodes, matrix, budgets, root, root_pmf, root_x):
    prefix = "CANDIDATE_" + str(ordinal)
    policy = proposal["policy"]
    identity = legacy.policy_identity(policy)
    save(prefix+"_PROPOSAL.private.json.gz",
         {"ordinal":ordinal,"kind":proposal["kind"],"policy_identity":identity,
          "rows":policy_rows(policy),"degrees":proposal.get("degrees"),
          "active_budget_rows":proposal.get("active_budget_rows"),
          "claimed_occupancy":proposal.get("exact_occupancy")},compress=True)
    phase("candidate_pmf_intent",{"ordinal":ordinal,"policy_identity":identity})
    COUNT["new_policy_PMF_dispatch_intents"] += 1
    pmf,x = legacy.actual_pmf(nodes,policy,matrix["cols"])
    COUNT["new_policy_PMF_returns"] += 1
    if proposal.get("exact_occupancy") is not None:
        need(x == proposal["exact_occupancy"], "exact basis versus executed-policy flow")
        COUNT["exact_basis_actual_flow_equalities"] += 1453
    raw_metrics = legacy.metrics(pmf)
    raw_hinge = hinge1(pmf)
    flow = evaluate_vector(matrix,x)
    need(raw_metrics["mean"] == dot(matrix["rewards"],x) and
         raw_metrics["calls"] == sum(x,ZERO) and
         raw_hinge == ONE+20*dot(matrix["hinges"],x),
         "actual PMF versus matrix moments")
    raw_hinge_gain = checked(raw_metrics["mean"]-raw_hinge/4-raw_metrics["calls"]/100-root["J"])
    need(raw_hinge_gain == flow["fixed_hinge_gain"], "raw fixed-eta objective")
    raw_pmf_file = save(prefix+"_RAW_PMF.private.json.gz",pmf_record(pmf),compress=True)
    raw_values = [-raw_metrics["mean"],raw_hinge,raw_metrics["calls"]]
    root_values = [-root["mean"],ONE,root["calls"]]
    bounds = [-budgets["mean"],budgets["CVaR"],budgets["calls"]]
    coefficient, constraint_bounds = ONE,[]
    for index,(value,base,bound) in enumerate(zip(raw_values,root_values,bounds)):
        need(base <= bound, "baseline slack")
        if value > base:
            bound_on_lambda = checked((bound-base)/(value-base))
            constraint_bounds.append({"row":index,"upper":bound_on_lambda})
            coefficient = min(coefficient,bound_on_lambda)
    need(ZERO <= coefficient <= ONE, "largest safe root-mixture range")
    final_pmf = mixture(pmf,root_pmf,coefficient)
    final_x = [checked(coefficient*a+(ONE-coefficient)*b) for a,b in zip(x,root_x)]
    final_policy = list(policy)
    root_row = {action:coefficient*probability for action,probability in policy[0]}
    root_row[4] = root_row.get(4,ZERO)+ONE-coefficient
    final_policy[0] = tuple((action,probability) for action,probability in sorted(root_row.items()) if probability)
    final_policy = tuple(final_policy)
    final_identity = legacy.policy_identity(final_policy)
    index = {pair:j for j,pair in enumerate(matrix["cols"])}
    for i,(node,row) in enumerate(zip(nodes,final_policy)):
        need(all(action in node["legal"] and probability > 0 for action,probability in row) and
             sum(probability for action,probability in row) == ONE, "final policy canonical legality")
        incoming = sum((final_x[index[i,action]] for action in node["legal"]),ZERO)
        probabilities = dict(row)
        for action in node["legal"]:
            need(final_x[index[i,action]] == incoming*probabilities.get(action,ZERO),
                 "mixture occupancy versus exported Markov policy")
            COUNT["exact_final_policy_flow_factorizations"] += 1
    final_flow = evaluate_vector(matrix,final_x)
    need(min(final_flow["budget_slacks"]) >= 0, "all original fixed-eta budgets")
    final_metrics = legacy.metrics(final_pmf)
    final_hinge = hinge1(final_pmf)
    need(final_hinge == coefficient*raw_hinge+(ONE-coefficient) and
         final_metrics["mean"] == dot(matrix["rewards"],final_x) and
         final_metrics["calls"] == sum(final_x,ZERO),
         "mixture PMF and occupancy moments")
    final_hinge_gain = checked(final_metrics["mean"]-final_hinge/4-final_metrics["calls"]/100-root["J"])
    actual_gain = checked(final_metrics["J"]-root["J"])
    need(final_hinge_gain == final_flow["fixed_hinge_gain"] and
         final_metrics["CVaR"] <= final_hinge and actual_gain >= final_hinge_gain,
         "true CVaR versus fixed-eta hinge")
    gates = {"mean":final_metrics["mean"] >= budgets["mean"],
             "CVaR":final_metrics["CVaR"] <= budgets["CVaR"],
             "calls":final_metrics["calls"] <= budgets["calls"],
             "fixed_hinge":final_hinge <= budgets["CVaR"]}
    need(all(gates.values()), "all exact final budgets")
    if coefficient == ONE:
        final_pmf_file = {"reused_raw_PMF":True,"identity":raw_pmf_file}
    else:
        final_pmf_file = save(prefix+"_FINAL_PMF.private.json.gz",pmf_record(final_pmf),compress=True)
    policy_file = save(prefix+"_FINAL_POLICY.private.json.gz",
                       {"schema":"hepta-secondary-capacity-policy-v1","rows":policy_rows(final_policy),
                        "identity":final_identity,"only_secondary_used_for_selection":True,
                        "native_implementability_claim":False,"parameter159_realizability_claim":False},
                       compress=True)
    save(prefix+"_FLOWS.private.json.gz",{"raw":x,"final":final_x,"raw_check":flow,
                                        "final_check":final_flow},compress=True)
    result = {"ordinal":ordinal,"kind":proposal["kind"],
              "raw_metrics":raw_metrics,"raw_hinge1":raw_hinge,"raw_hinge_gain":raw_hinge_gain,
              "raw_actual_gain":checked(raw_metrics["J"]-root["J"]),
              "root_mixture":{"coefficient":coefficient,"budget_upper_bounds":constraint_bounds,
                              "gain_used_to_choose_mixture":False,
                              "exact_rational_not_automatically_u32":True},
              "final_metrics":final_metrics,"final_hinge1":final_hinge,
              "final_hinge_gain":final_hinge_gain,"final_actual_gain":actual_gain,
              "gates":gates,"final_policy":policy_file,"raw_PMF":raw_pmf_file,"final_PMF":final_pmf_file,
              "strict_positive_verified":actual_gain > 0}
    save(prefix+"_RESULT.json",result)
    COUNT["exact_candidate_assessments"] += 1
    COUNT["closed_form_root_budget_repairs"] += 1
    phase("candidate_completed",{"ordinal":ordinal,"strict_positive":actual_gain > 0})
    return result

def interrupt(signum, frame):
    raise TimeoutError("predeclared signal budget " + str(signum))

def run(protocol_path, output_path):
    global OUT,T0,C0
    T0=time.perf_counter();C0=time.process_time()
    os.umask(0o077)
    output_path=Path(output_path)
    need(output_path.is_absolute() and not output_path.exists(), "new absolute output directory")
    output_path.mkdir(mode=0o700)
    OUT=output_path
    try:
        protocol_raw=read_regular(protocol_path)
        protocol=json.loads(protocol_raw)
        need(str(output_path) == protocol["output_directory"], "frozen output directory")
        need(protocol["schema"] == "hepta-secondary-capacity-eta1-v1" and
             protocol["status"] == "frozen_pre_execution_review" and
             protocol["fixed_eta"] == "1" and protocol["maximum_LP_dispatches"] == 1,
             "frozen fixed-eta protocol")
        need(protocol["algorithm"] == {"exact_support_cutoff":"1e-10","maximum_random_degrees":3,
              "quantized_probability_bits":40,"maximum_candidates":4,
              "mixture_rule":"largest safe coefficient from fixed-hinge budgets; never use gain",
              "selection":"baseline first; strict larger actual J; then retained proposal order"},
             "frozen proposal menu")
        limits=protocol["resources"]
        need(limits == {"CPU_soft":45,"CPU_hard":50,"AS_bytes":1073741824,"alarm_seconds":60,
                        "H_timeout_seconds":75,"H_memory_bytes":536870912,"H_CPU_percent":100,"nice":19},
             "fixed resource profile")
        resource.setrlimit(resource.RLIMIT_CPU,(limits["CPU_soft"],limits["CPU_hard"]))
        resource.setrlimit(resource.RLIMIT_AS,(limits["AS_bytes"],limits["AS_bytes"]))
        signal.signal(signal.SIGALRM,interrupt);signal.signal(signal.SIGXCPU,interrupt)
        signal.alarm(limits["alarm_seconds"])
        if hasattr(os,"sched_getaffinity"):
            affinity=os.sched_getaffinity(0)
            os.sched_setaffinity(0,{min(affinity)})
        current_source=read_regular(__file__,protocol["source"])
        proof_raw=read_regular(protocol["proof"]["path"],protocol["proof"])
        before={"protocol":pin(protocol_raw),"source":pin(current_source),"proof":pin(proof_raw),"inputs":{}}
        raw_inputs={}
        for role,identity in protocol["inputs"].items():
            raw=read_regular(identity["path"],identity)
            raw_inputs[role]=raw;before["inputs"][role]=pin(raw)
        save("INPUTS_BEFORE.json",before)
        phase("inputs_bound")
        legacy=types.ModuleType("hepta_original_probability_source")
        legacy.__file__=protocol["inputs"]["legacy_source"]["path"]
        exec(compile(raw_inputs["legacy_source"],legacy.__file__,"exec"),legacy.__dict__)
        need(legacy.CONTRACT["fallback_probability_bits"] == 40 and
             legacy.CONTRACT["maximum_random_degrees"] == 3 and
             legacy.CONTRACT["support_cutoff"] == "1e-10", "original proposal arithmetic")
        files,archive_identity=legacy.archive_read(protocol["inputs"]["support_archive"]["path"],
                     expected_archive={k:protocol["inputs"]["support_archive"][k] for k in ("bytes","sha256")})
        saved=unpack_potential(raw_inputs["potential_archive"],protocol)
        nodes,normalization=bind_graph(legacy,files,saved,protocol)
        joint=json.loads(raw_inputs["joint_result"])
        dictionary=json.loads(raw_inputs["joint_fractions"])["fractions"]
        old_ndu=json.loads(raw_inputs["ndu_result"])
        need(joint["experiment_completed"] and old_ndu["completed"], "original completed input results")
        need(old_ndu["input_identity"] == archive_identity and
             joint["input_identities"]["potential"] == {k:protocol["inputs"]["potential_archive"][k] for k in ("bytes","sha256")},
             "source-world result linkage")
        budgets,root,root_pmf=bind_baselines(legacy,files,nodes,joint,dictionary,old_ndu)
        matrix=build_matrix(legacy,nodes,budgets,root)
        root_x=[ONE if pair==(0,4) else ZERO for pair in matrix["cols"]]
        baseline_check=evaluate_vector(matrix,root_x)
        need(all(v>=0 for v in baseline_check["budget_slacks"]) and
             baseline_check["fixed_hinge_gain"] == ZERO, "exact root baseline in matrix")
        matrix_identity=save("MATRIX.private.json.gz",packed_matrix(matrix),compress=True)
        save("BASELINES_AND_SOURCE_BINDING.json",
             {"law":"archived_independent","source_archive":archive_identity,
              "original_E6_budgets":budgets,"own_root_SUBMIT0":root,"own_root_hinge1":ONE,
              "own_root_PMF":pmf_record(root_pmf),"secondary_row_normalization_correction":normalization,
              "fixed_eta":ETA,"structural_fixed_eta_gain_upper":matrix["structural_upper"],
              "graph_nodes":396,"graph_edges":437,"nonnegative_columns":1453,"equations":396,"inequalities":3,
              "no_primary_constraints":True,"source_existing_records_not_fresh_holdout":True,
              "baseline_flow_check":baseline_check})
        phase("source_and_exact_matrix_bound",{"matrix":matrix_identity})
        cold=time.perf_counter();cold_cpu=time.process_time()
        import numpy as np
        import scipy
        from scipy import sparse
        from scipy.optimize import linprog
        try:
            from scipy.optimize._highspy import _core
            highs=".".join(str(getattr(_core,"HIGHS_VERSION_"+name)) for name in ("MAJOR","MINOR","PATCH"))
        except (ImportError,AttributeError):
            highs=None
        environment={"python":sys.version,"executable":sys.executable,"numpy":np.__version__,
             "scipy":scipy.__version__,"highs":highs,"installation_performed":False,
             "thread_environment":{k:os.environ[k] for k in
                 ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")},
             "actual_rlimit_CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),
             "actual_rlimit_AS":list(resource.getrlimit(resource.RLIMIT_AS)),
             "affinity":sorted(os.sched_getaffinity(0)) if hasattr(os,"sched_getaffinity") else None,
             "cold_numeric_import_wall":time.perf_counter()-cold,
             "cold_numeric_import_CPU":time.process_time()-cold_cpu}
        save("ENVIRONMENT.json",environment)
        lp=float_lp(matrix,np,sparse)
        save("LP_DISPATCH_INTENT.json",{"dispatch":1,"method":"highs-ds","time_limit_seconds":10,
            "matrix":matrix_identity,"source":pin(current_source),"protocol":pin(protocol_raw)})
        COUNT["LP_dispatch_intents"] += 1
        phase("single_LP_start")
        start=time.perf_counter();start_cpu=time.process_time()
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            COUNT["LP_dispatches"] += 1
            result=linprog(**lp,bounds=(0,None),method="highs-ds",
                          options={"time_limit":10.0,"primal_feasibility_tolerance":1e-9,
                                   "dual_feasibility_tolerance":1e-9})
        COUNT["LP_returns"] += 1
        solver={"success":bool(result.success),"status":int(result.status),"message":str(result.message)[:4000],
                "iterations":None if result.nit is None else int(result.nit),"wall_seconds":time.perf_counter()-start,
                "CPU_seconds":time.process_time()-start_cpu,"warnings":[str(w.message)[:1000] for w in caught],
                "numerical_status_is_not_a_mathematical_certificate":True}
        values={"x":getattr(result,"x",None),
                "eq_marginals":getattr(getattr(result,"eqlin",None),"marginals",None),
                "ub_marginals":getattr(getattr(result,"ineqlin",None),"marginals",None)}
        raw_arrays={}
        proposals={}
        for name,length in (("x",1453),("eq_marginals",396),("ub_marginals",3)):
            value=values[name]
            if value is None:
                proposals[name]=None;solver[name]={"usable":False,"reason":"absent"}
            else:
                vector,description=vector_proposal(value,length,np)
                proposals[name]=vector;solver[name]=description
                try:
                    raw_arrays[name]=np.asarray(value,dtype=np.float64)
                except (ValueError,TypeError,OverflowError):
                    pass
        buffer=io.BytesIO();np.savez(buffer,**raw_arrays)
        save("SOLVER_RAW.private.npz",buffer.getvalue(),binary=True)
        save("SOLVER_RETURN.json",solver)
        phase("single_LP_return",{"status":solver["status"]})
        upper=matrix["structural_upper"];dual=None
        if proposals["eq_marginals"] is not None and proposals["ub_marginals"] is not None:
            upper_proposal,dual=certify_dual(matrix,-proposals["eq_marginals"],-proposals["ub_marginals"])
            upper=min(upper,upper_proposal)
        else:
            save("DUAL_UNAVAILABLE.json",{"verified":False,"fallback":"structural fixed-eta upper",
                                         "all_eta_claim":False})
        lower=ZERO
        selected={"kind":"own_root_SUBMIT0","final_actual_gain":ZERO,"final_hinge_gain":ZERO,
                  "final_metrics":root,"strict_positive_verified":False}
        candidates=[]
        if proposals["x"] is not None:
            exact,basis_description=legacy.exact_basis_candidates(nodes,matrix["cols"],proposals["x"],
                                       matrix["rewards"],matrix["hinges"],ETA,budgets)
            need(len(exact)<=3,"bounded exact support menu")
            fallback=legacy.quantized_candidate(nodes,matrix["cols"],proposals["x"])
            menu=exact+[fallback]
            need(len(menu)<=4,"maximum predeclared candidate menu")
            save("PROPOSAL_MENU.json",{"basis":basis_description,"size":len(menu),
                  "kinds":[p["kind"] for p in menu],"Q40_fallback_not_limited_to_three_degrees":True})
            for ordinal,proposal in enumerate(menu):
                item=assess_candidate(ordinal,proposal,legacy,nodes,matrix,budgets,root,root_pmf,root_x)
                candidates.append(item)
                lower=max(lower,item["final_hinge_gain"])
                if item["final_actual_gain"] > selected["final_actual_gain"]:
                    selected=item
        else:
            save("PROPOSAL_UNAVAILABLE.json",{"reason":solver["x"],"baseline_retained":True})
        need(ZERO<=lower<=upper,"certified fixed-eta interval")
        phase("exact_qualification_finished")
        after={"protocol":pin(read_regular(protocol_path,pin(protocol_raw))),
               "source":pin(read_regular(__file__,protocol["source"])),
               "proof":pin(read_regular(protocol["proof"]["path"],protocol["proof"])),"inputs":{}}
        for role,identity in protocol["inputs"].items():
            after["inputs"][role]=pin(read_regular(identity["path"],identity))
        need(before==after,"all before/after source/input identities")
        save("INPUTS_AFTER.json",after)
        phase("all_after_gates_passed")
        summary={"schema":"hepta-secondary-capacity-eta1-result-v1","status":"completed_exact_qualification",
             "source":pin(current_source),"protocol":pin(protocol_raw),"matrix":matrix_identity,
             "law":"archived_independent","gain_reference":"own law root SUBMIT_0, action 4",
             "original_E6_supplies_only_three_budgets":True,"fixed_eta":ETA,
             "fixed_eta_hinge_gain_interval":{"lower":lower,"upper":upper,"gap":upper-lower,
                  "upper_from_exact_dual":dual is not None,"structural_upper_retained":matrix["structural_upper"],
                  "not_an_all_eta_upper":True},
             "verified_secondary_capacity_positive":selected["final_actual_gain"]>0,
             "selected":selected,"all_candidate_results":candidates,
             "selected_by_actual_J_as_predeclared":True,
             "full_CVaR_all_eta_capacity_zero_claim":False,
             "all_eta_scan_performed":False,"new_worlds":0,"model_forwards":0,"backward_calls":0,
             "checkpoint_updates":0,"primary_optimization":False,"probability_law_fits":0,
             "native_calls":0,"production_adoption":False,"population_quality_claim":False,
             "secondary_is_new_holdout":False,"parameter159_realizability_claim":False,
             "native_probability_qualification_claim":False,
             "counts":dict(COUNT),"legacy_counts":dict(legacy.COUNTS),"solver":solver,
             "environment":environment,"all_input_and_control_after_pins_passed":True,
             "wall_seconds_before_result_serialization":time.perf_counter()-T0,
             "CPU_seconds_before_result_serialization":time.process_time()-C0,
             "process_CPU_seconds_before_result_serialization":time.process_time(),
             "max_RSS_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
             "artifacts_before_result":dict(FILES)}
        identity=save("RESULT.json",summary)
        save("ARTIFACTS.json",dict(FILES))
        signal.alarm(0)
        print(json.dumps({"status":summary["status"],"result":identity,
                          "verified_secondary_capacity_positive":summary["verified_secondary_capacity_positive"],
                          "counts":dict(COUNT),"wall_seconds_through_serialization":time.perf_counter()-T0,
                          "CPU_seconds_through_serialization":time.process_time()-C0},
                         sort_keys=True),flush=True)
        return 0
    except BaseException as error:
        signal.alarm(0)
        failure={"schema":"hepta-secondary-capacity-eta1-result-v1","status":"failed",
                 "verified_secondary_capacity_positive":None,"fixed_eta_hinge_gain_interval":None,
                 "all_eta_capacity":None,"error_type":type(error).__name__,"error":str(error)[:2000],
                 "traceback":traceback.format_exc()[-12000:],"counts":dict(COUNT),
                 "completed_prefix_artifacts":dict(FILES),
                 "wall_seconds":time.perf_counter()-T0,"CPU_seconds":time.process_time()-C0,
                 "no_automatic_retry":True}
        try:
            identity=save("FAILED.json",failure)
            print(json.dumps({"status":"failed","failure":identity}),flush=True)
        except BaseException:
            traceback.print_exc()
        return 1

if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--protocol",required=True)
    parser.add_argument("--output",required=True)
    options=parser.parse_args()
    sys.exit(run(options.protocol,options.output))
