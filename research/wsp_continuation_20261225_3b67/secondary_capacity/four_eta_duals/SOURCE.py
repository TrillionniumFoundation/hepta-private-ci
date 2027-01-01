"""Four fixed-eta dual-only LP proposals for the remaining secondary branches.

All other eta bounds are inherited from the completed source-bound Q64 audit.
No policy extraction, PMF propagation, model call, or original run is repeated.
"""
import argparse, gzip, hashlib, io, json, math, os, resource, signal, stat, struct, warnings
import sys, time, traceback, types
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

ZERO, ONE = F(0), F(1)
SCALE = 1 << 64
CALL_PRICE = F(1, 100)
MAX_BITS = 65536
MAX_FILE = 8 * 1024**2
MAX_TOTAL = 64 * 1024**2
FIXED_ORDINALS = (188, 189, 190, 191)
ORIGINAL_ROLES = ("legacy_source", "support_archive", "potential_archive",
                  "joint_result", "joint_fractions", "ndu_result", "common_history_proof")
COUNT = Counter()
FILES, JOURNALS = {}, {}
OUT = None
TOTAL_BYTES = 0
T0 = C0 = None
POINT_RESULTS = []

def need(ok, label):
    if not ok:
        raise ValueError(label)

def checked(value):
    need(type(value) is F and
         max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= MAX_BITS,
         "bounded exact rational")
    return value

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def read_regular(path, identity=None, maximum=MAX_FILE):
    fd = os.open(Path(path), os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
             before.st_size <= maximum, "regular bounded non-hardlinked input")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(maximum + 1)
        after = os.fstat(fd)
        keys = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        need(tuple(getattr(before, k) for k in keys) == tuple(getattr(after, k) for k in keys),
             "stable descriptor read")
        need(len(raw) == before.st_size, "complete bounded read")
    finally:
        os.close(fd)
    if identity is not None:
        need(pin(raw) == {k: identity[k] for k in ("bytes", "sha256")},
             "pinned input: " + str(path))
    return raw

def rational_bytes(value):
    checked(value)
    numerator, denominator = abs(value.numerator), value.denominator
    a = numerator.to_bytes(max(1, (numerator.bit_length() + 7)//8), "big")
    b = denominator.to_bytes(max(1, (denominator.bit_length() + 7)//8), "big")
    return struct.pack(">BII", int(value < 0), len(a), len(b)) + a + b

def rec(value):
    checked(value)
    numerator = value.numerator << 64
    denominator = value.denominator
    return {"negative": value < 0,
            "numerator_hex": format(abs(value.numerator), "x"),
            "denominator_hex": format(denominator, "x"),
            "sha256": hashlib.sha256(rational_bytes(value)).hexdigest(),
            "Q64": [str(numerator//denominator), str(-((-numerator)//denominator))]}

def decode_old_record(record):
    need(type(record["negative"]) is bool, "old rational sign")
    numerator, denominator = int(record["numerator_hex"], 16), int(record["denominator_hex"], 16)
    need(numerator >= 0 and denominator > 0 and math.gcd(numerator, denominator) == 1 and
         not (numerator == 0 and record["negative"]), "old canonical rational")
    value = checked(F(-numerator if record["negative"] else numerator, denominator))
    current = rec(value)
    need(current["sha256"] == record["sha256"] and
         current["Q64"] == [str(x) for x in record["Q64"]], "old rational hash/Q64")
    COUNT["fixed_eta_saved_rational_decodes"] += 1
    return value

def serial(value):
    if type(value) is F:
        return rec(value)
    if isinstance(value, dict):
        return {str(key): serial(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [serial(item) for item in value]
    return value

def encoded(value):
    return (json.dumps(serial(value), sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()

def reserve_output(length, prior_length=0):
    need(length <= MAX_FILE and TOTAL_BYTES + length - prior_length <= MAX_TOTAL,
         "artifact byte limit")

def sync_directory():
    fd = os.open(str(OUT), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def save(name, value, compress=False):
    global TOTAL_BYTES
    need(OUT is not None and "/" not in name and name not in FILES, "exclusive artifact name")
    raw = encoded(value)
    need(len(raw) <= MAX_FILE, "uncompressed artifact limit")
    body = gzip.compress(raw, compresslevel=6, mtime=0) if compress else raw
    reserve_output(len(body))
    fd = os.open(OUT / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as stream:
            stream.write(body)
            stream.flush()
            os.fsync(fd)
    finally:
        os.close(fd)
    sync_directory()
    identity = {"file": name, **pin(body)}
    if compress:
        identity["uncompressed"] = pin(raw)
    FILES[name] = identity
    TOTAL_BYTES += len(body)
    return dict(identity)

def append_record(name, value):
    global TOTAL_BYTES
    need(OUT is not None and "/" not in name, "journal name")
    body = encoded(value)
    need(len(body) <= 128*1024, "one journal record limit")
    if name not in JOURNALS:
        need(name not in FILES, "exclusive journal")
        fd = os.open(OUT / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        info = os.fstat(fd)
        JOURNALS[name] = {"fd": fd, "hash": hashlib.sha256(), "bytes": 0,
                          "device": info.st_dev, "inode": info.st_ino}
        FILES[name] = {"file": name, "bytes": 0, "sha256": hashlib.sha256(b"").hexdigest()}
        sync_directory()
    journal = JOURNALS[name]
    info = os.fstat(journal["fd"])
    need((info.st_dev, info.st_ino, info.st_size) ==
         (journal["device"], journal["inode"], journal["bytes"]), "journal ownership and length")
    reserve_output(journal["bytes"] + len(body), journal["bytes"])
    remaining = memoryview(body)
    while remaining:
        count = os.write(journal["fd"], remaining)
        need(count > 0, "journal write progress")
        remaining = remaining[count:]
    os.fsync(journal["fd"])
    journal["hash"].update(body)
    journal["bytes"] += len(body)
    TOTAL_BYTES += len(body)
    FILES[name] = {"file": name, "bytes": journal["bytes"],
                   "sha256": journal["hash"].hexdigest()}

def close_journals():
    for journal in JOURNALS.values():
        if journal["fd"] is not None:
            os.close(journal["fd"])
            journal["fd"] = None

def phase(label, details=None):
    append_record("PHASES.jsonl", {"phase": label,
        "wall_seconds": time.perf_counter() - T0, "CPU_seconds": time.process_time() - C0,
        "counts": dict(COUNT), "details": details})

def import_frozen(name, raw, path):
    module = types.ModuleType(name)
    module.__file__ = path
    exec(compile(raw, path, "exec"), module.__dict__)
    return module

def bind_original_graph(protocol, raw_inputs):
    q1_protocol = json.loads(raw_inputs["fixed_eta_protocol"])
    need(q1_protocol["schema"] == "hepta-secondary-capacity-eta1-v1" and
         q1_protocol["fixed_eta"] == "1", "original fixed-eta protocol")
    need(q1_protocol["inputs"] == {key: protocol["inputs"][key] for key in ORIGINAL_ROLES},
         "same seven original inputs")
    need({k: q1_protocol["source"][k] for k in ("bytes", "sha256")} ==
         pin(raw_inputs["fixed_eta_source"]), "fixed-eta source/protocol binding")
    q1 = import_frozen("hepta_fixed_eta_binding_source", raw_inputs["fixed_eta_source"],
                       protocol["inputs"]["fixed_eta_source"]["path"])
    legacy = import_frozen("hepta_original_probability_source", raw_inputs["legacy_source"],
                           protocol["inputs"]["legacy_source"]["path"])
    need(legacy.ALPHA == F(19, 20) and legacy.GAMMA == F(1, 4) and
         legacy.CALL_PRICE == CALL_PRICE, "original objective coefficients")
    need(legacy.CONTRACT["primary_input"]["manifest"] == q1_protocol["support_manifest"],
         "original archive manifest identity")
    files, archive_identity = legacy.archive_read(
        protocol["inputs"]["support_archive"]["path"],
        expected_archive={key: protocol["inputs"]["support_archive"][key]
                          for key in ("bytes", "sha256")})
    saved = q1.unpack_potential(raw_inputs["potential_archive"], q1_protocol)
    nodes, normalization = q1.bind_graph(legacy, files, saved, q1_protocol)
    joint = json.loads(raw_inputs["joint_result"])
    dictionary = json.loads(raw_inputs["joint_fractions"])["fractions"]
    old_ndu = json.loads(raw_inputs["ndu_result"])
    need(joint["experiment_completed"] and old_ndu["completed"], "old completed results")
    need(old_ndu["input_identity"] == archive_identity and
         joint["input_identities"]["potential"] ==
         {key: protocol["inputs"]["potential_archive"][key] for key in ("bytes", "sha256")},
         "source-world result linkage")
    budgets, root, root_pmf = q1.bind_baselines(legacy, files, nodes, joint, dictionary, old_ndu)
    old_result = json.loads(raw_inputs["fixed_eta_result"])
    need(old_result["status"] == "completed_exact_qualification" and
         old_result["all_input_and_control_after_pins_passed"] is True and
         old_result["all_eta_scan_performed"] is False and
         old_result["full_CVaR_all_eta_capacity_zero_claim"] is False,
         "completed fixed-eta result with unchanged scope")
    need(old_result["source"] == pin(raw_inputs["fixed_eta_source"]) and
         old_result["protocol"] == pin(raw_inputs["fixed_eta_protocol"]),
         "fixed-eta result source/protocol pins")
    selected = old_result["selected"]
    need(selected["kind"] == "own_root_SUBMIT0" and selected["strict_positive_verified"] is False,
         "old root selection identity")
    for name in ("mean", "CVaR", "calls", "J"):
        need(decode_old_record(selected["final_metrics"][name]) == root[name],
             "old selected own-root metric identity")
    need(decode_old_record(selected["final_actual_gain"]) == ZERO and
         decode_old_record(selected["final_hinge_gain"]) == ZERO, "old root gain identity")
    need(len(root_pmf) == 2 and budgets["CVaR"] >= ONE and root["CVaR"] == ONE and
         root["mean"] >= budgets["mean"] and root["calls"] <= budgets["calls"] == 7,
         "two-atom original root baseline is feasible")
    need(legacy.COUNTS["inherited_pmf_decodes"] == 1 and
         q1.COUNT["direct_root_terminal_metric_evaluations"] == 1,
         "only saved E6 PMF decode and direct root metric")
    binding = {"law": "archived_independent",
        "original_E6_budgets": budgets, "own_root_SUBMIT0": root,
        "own_root_terminal_atoms": [{"reward": reward, "calls": calls, "probability": probability}
            for (reward, calls), probability in sorted(root_pmf.items())],
        "archive_identity": archive_identity, "secondary_row_normalization_correction": normalization,
        "fixed_eta_result": pin(raw_inputs["fixed_eta_result"]),
        "inherited_q1_binding_counts": dict(q1.COUNT), "legacy_counts": dict(legacy.COUNTS),
        "old_eta1_bound_is_not_used_as_all_eta_upper": True}
    return legacy, q1, nodes, budgets, root, binding

def save_binary(name, body):
    global TOTAL_BYTES
    need(OUT is not None and "/" not in name and name not in FILES and type(body) is bytes,
         "exclusive binary artifact")
    reserve_output(len(body))
    fd = os.open(OUT/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,"wb",closefd=False) as stream:
            stream.write(body);stream.flush();os.fsync(fd)
    finally:
        os.close(fd)
    sync_directory()
    identity = {"file":name,**pin(body)}
    FILES[name] = identity
    TOTAL_BYTES += len(body)
    return dict(identity)

def interrupt(signum, frame):
    raise TimeoutError("fixed resource signal " + str(signum))

def add(row, column, value):
    row[column] = checked(row.get(column, ZERO) + value)
    if row[column] == ZERO:
        del row[column]

def bind_inherited_bounds(protocol, raw_inputs, budgets):
    previous_protocol = json.loads(raw_inputs["all_eta_protocol"])
    previous_result = json.loads(raw_inputs["all_eta_result"])
    coverage = json.loads(raw_inputs["all_eta_coverage"])
    summary = json.loads(raw_inputs["all_eta_summary"])
    global_bound = json.loads(raw_inputs["all_eta_global"])
    need(previous_protocol["schema"] == "hepta-secondary-capacity-all-eta-Q64-v1" and
         {key: previous_protocol["source"][key] for key in ("bytes", "sha256")} ==
         pin(raw_inputs["all_eta_source"]) and
         {key: previous_protocol["proof"][key] for key in ("bytes", "sha256")} ==
         pin(raw_inputs["all_eta_proof"]), "old all-eta protocol/source/proof")
    need(previous_protocol["inputs"] ==
         {key: protocol["inputs"][key] for key in previous_protocol["inputs"]},
         "same ten all-eta inputs")
    need(previous_result["status"] == "completed_exact_qualification" and
         previous_result["all_input_and_control_after_pins_passed"] is True and
         previous_result["source"] == pin(raw_inputs["all_eta_source"]) and
         previous_result["protocol"] == pin(raw_inputs["all_eta_protocol"]),
         "old complete all-eta qualification")
    for role, name in (("all_eta_coverage", "ETA_COVERAGE.json"),
                       ("all_eta_summary", "ETA_SUMMARY.json"),
                       ("all_eta_global", "GLOBAL_BOUND.json")):
        need(previous_result["artifacts_before_result"][name]["sha256"] == pin(raw_inputs[role])["sha256"] and
             previous_result["artifacts_before_result"][name]["bytes"] == len(raw_inputs[role]),
             "old result artifact linkage")
    need(previous_result["eta_count"] == coverage["eta_count"] == len(summary["points"]) == 192 and
         coverage["all_loss_atom_count"] == 276 and coverage["excluded_above_cap_count"] == 84 and
         previous_result["counts"]["independent_action_inequalities_checked"] == 192*1453 and
         previous_result["counts"]["independent_node_maximum_equalities_checked"] == 192*396,
         "inherited complete support and certificates")
    need(decode_old_record(coverage["risk_cap"]) == budgets["CVaR"], "unchanged CVaR cap")
    eta_values, old_upper, records = [], [], []
    for ordinal, row in enumerate(summary["points"]):
        need(row["ordinal"] == ordinal and row["verification"]["verified"] is True and
             row["verification"]["action_inequalities"] == 1453 and
             row["verification"]["node_maximum_equalities"] == 396, "all saved point qualifications")
        eta = decode_old_record(row["eta"])
        upper = decode_old_record(row["root_upper"])
        word = int(row["root_upper_Q64_word"])
        need(upper == F(word, SCALE) and
             eta == decode_old_record(coverage["included_etas"][ordinal]), "saved eta/root identities")
        eta_values.append(eta)
        old_upper.append(upper)
        records.append({"ordinal": ordinal, "eta": eta, "old_upper": upper,
                        "old_root_Q64_word": str(word)})
    need(eta_values == sorted(set(eta_values)) and all(eta <= budgets["CVaR"] for eta in eta_values),
         "complete sorted included support")
    need([i for i, value in enumerate(old_upper) if value > ZERO] == list(FIXED_ORDINALS) and
         [i for i, value in enumerate(old_upper) if value == ZERO] == [184] and
         eta_values[184] == ONE and sum(value < ZERO for value in old_upper) == 187,
         "exactly four positive branches; zero eta1 and 187 negatives")
    need(max(old_upper) == decode_old_record(global_bound["upper"]) ==
         decode_old_record(previous_result["global_capacity_gain_interval"]["upper"]) and
         global_bound["full_source_after_gate_passed"] is True, "old global upper identity")
    menu = protocol["menu"]
    need([item["ordinal"] for item in menu] == list(FIXED_ORDINALS), "fixed four-eta order")
    for item in menu:
        index = item["ordinal"]
        source = summary["points"][index]
        need(source["eta"]["sha256"] == item["eta_sha256"] and
             source["eta"]["numerator_hex"] == item["eta_numerator_hex"] and
             source["eta"]["denominator_hex"] == item["eta_denominator_hex"] and
             source["root_upper_Q64_word"] == item["old_root_upper_Q64_word"] and
             source["eta"]["negative"] is False, "frozen exact menu values")
        need(ONE <= eta_values[index] <= budgets["CVaR"], "four root-feasible eta values")
    inherited = {"schema": "hepta-four-eta-inherited-coverage-v1",
        "all_eta_result": pin(raw_inputs["all_eta_result"]),
        "coverage": pin(raw_inputs["all_eta_coverage"]),
        "summary": pin(raw_inputs["all_eta_summary"]),
        "old_global": pin(raw_inputs["all_eta_global"]),
        "source_full_action_verification_is_inherited_not_repeated": True,
        "old_negative_count": 187, "old_zero_ordinals": [184],
        "fixed_positive_ordinals": list(FIXED_ORDINALS), "all_points": records,
        "old_global_upper": max(old_upper), "old_source_capacity_zero_claim": False}
    return eta_values, old_upper, inherited

def build_matrix(legacy, nodes, budgets, root, eta):
    cols = legacy.columns(nodes)
    need(len(cols) == 1453 and ONE <= eta <= budgets["CVaR"], "generic source-bound fixed eta")
    rewards, hinges = legacy.coefficients(nodes, cols, eta)
    need(len(rewards) == len(hinges) == 1453 and all(value >= ZERO for value in hinges),
         "original conditional reward and hinge columns")
    objective = [checked(reward - 5*hinge - CALL_PRICE)
                 for reward, hinge in zip(rewards, hinges)]
    flows = [dict() for _ in nodes]
    for column, (node, action) in enumerate(cols):
        add(flows[node], column, ONE)
        for probability, child in nodes[node]["edges"].get(action, ()):
            add(flows[child], column, -probability)
    eq = [("secondary_flow_" + str(index), row, ONE if index == 0 else ZERO)
          for index, row in enumerate(flows)]
    ub = [
        ("secondary_mean", {j: -value for j, value in enumerate(rewards) if value}, -budgets["mean"]),
        ("secondary_hinge_eta", {j: 20*value for j, value in enumerate(hinges) if value}, budgets["CVaR"]-eta),
        ("secondary_calls", {j: ONE for j in range(1453)}, budgets["calls"])]
    offset = checked(-eta/4 - root["J"])
    structural_upper = checked(ONE - eta/4 - CALL_PRICE - root["J"])
    matrix = {"eta": eta, "cols": cols, "eq": eq, "ub": ub, "objective": objective,
              "offset": offset, "rewards": rewards, "hinges": hinges,
              "structural_upper": structural_upper}
    root_column = cols.index((0, 4))
    residuals = [checked(row.get(root_column, ZERO) - rhs) for _, row, rhs in eq]
    need(residuals == [ZERO]*396, "root occupancy satisfies every flow row")
    root_values = [row.get(root_column, ZERO) for _, row, _ in ub]
    slacks = [checked(rhs-value) for value, (_, _, rhs) in zip(root_values, ub)]
    root_gain = checked(objective[root_column]+offset)
    need(all(value >= ZERO for value in slacks) and root_gain == (ONE-eta)/4 and
         rewards[root_column] == root["mean"] and hinges[root_column] == ZERO and
         eta + 20*hinges[root_column] == eta and structural_upper >= root_gain,
         "root fixed-eta feasibility and negative-or-zero hinge gain")
    need(ub[2][2] == 7 and all(ub[2][1].get(j) == ONE for j in range(1453)),
         "uniform calls repair row")
    matrix["root_hinge_gain"] = root_gain
    matrix["root_check"] = {"flow_residuals": residuals, "budget_values": root_values,
                            "budget_slacks": slacks, "H_eta": eta,
                            "fixed_hinge_gain": root_gain, "actual_root_gain": ZERO,
                            "actual_CVaR": root["CVaR"], "source_R_max_upper": ONE}
    COUNT["new_root_flow_rows_checked"] += 396
    COUNT["fixed_eta_matrices_constructed"] += 1
    return matrix

def packed_matrix(matrix):
    return {"schema": "hepta-secondary-four-eta-matrix-v1",
            "eta": matrix["eta"], "nonnegative_variables":1453, "free_variables":0,
            "equalities":396, "inequalities":3, "columns":matrix["cols"],
            "objective":matrix["objective"], "offset":matrix["offset"],
            "eq":[{"label":label,"rhs":rhs,"entries":sorted(row.items())} for label,row,rhs in matrix["eq"]],
            "ub":[{"label":label,"rhs":rhs,"entries":sorted(row.items())} for label,row,rhs in matrix["ub"]]}

def dual_columns(matrix, y, z):
    need(len(y) == 396 and len(z) == 3, "dual dimensions")
    values = [-value for value in matrix["objective"]]
    for multiplier, (_, row, _) in zip(y, matrix["eq"]):
        for column, coefficient in row.items():
            values[column] = checked(values[column]+multiplier*coefficient)
    for multiplier, (_, row, _) in zip(z, matrix["ub"]):
        for column, coefficient in row.items():
            values[column] = checked(values[column]+multiplier*coefficient)
    rhs = checked(sum((value*row[2] for value, row in zip(y, matrix["eq"])), ZERO) +
                  sum((value*row[2] for value, row in zip(z, matrix["ub"])), ZERO) + matrix["offset"])
    COUNT["exact_dual_columns_checked"] += 1453
    return values, rhs

def certify_dual(matrix, y_float, z_float, prefix, matrix_identity):
    need(len(y_float) == 396 and len(z_float) == 3 and
         all(math.isfinite(float(value)) for value in list(y_float)+list(z_float)),
         "finite proposed dual")
    y = [checked(F(float(value))) for value in y_float]
    raw_z = [checked(F(float(value))) for value in z_float]
    z = [max(value, ZERO) for value in raw_z]
    before, before_rhs = dual_columns(matrix, y, z)
    repair = max(ZERO, -min(before))
    repaired = z.copy()
    repaired[2] += repair
    after, upper = dual_columns(matrix, y, repaired)
    need(all(value >= ZERO for value in repaired) and min(after) >= ZERO and
         all(a == b+repair for b, a in zip(before, after)), "all dual columns repaired exactly")
    need(upper == before_rhs + 7*repair and upper >= matrix["root_hinge_gain"],
         "exact 7e repair and feasible-root fixed-hinge lower")
    weights = save(prefix+"_DUAL_WEIGHTS.private.json.gz",
        {"eta":matrix["eta"],"y":y,"raw_z":raw_z,"nonnegative_z":z,
         "repaired_z":repaired,"repair":repair}, compress=True)
    before_file = save(prefix+"_DUAL_COLUMNS_BEFORE.private.json.gz",
                       {"columns":before,"rhs":before_rhs}, compress=True)
    after_file = save(prefix+"_DUAL_COLUMNS_AFTER.private.json.gz",
                      {"columns":after,"rhs":upper}, compress=True)
    certificate = {"verified":True,"eta":matrix["eta"],"matrix":matrix_identity,
        "dual_weights":weights,"before_columns":before_file,"after_columns":after_file,
        "columns_before":1453,"columns_after":1453,"minimum_before":min(before),
        "minimum_after":min(after),"repair":repair,"repair_row":"secondary_calls",
        "repair_rhs":F(7),"clipped_inequality_multipliers":sum(value < ZERO for value in raw_z),
        "bound_before_repair":before_rhs,"fixed_eta_gain_upper":upper,
        "known_feasible_root_hinge_gain":matrix["root_hinge_gain"],
        "upper_may_be_negative":True,"no_numerical_status_used_as_certificate":True,
        "no_policy_or_PMF_propagation":True}
    save(prefix+"_DUAL_CERTIFICATE.json", certificate)
    COUNT["certified_dual_proposals"] += 1
    return upper, certificate

def float_lp(matrix, np, sparse):
    def csr(rows):
        rr, cc, vv = [], [], []
        for index, (_, row, _) in enumerate(rows):
            for column, value in sorted(row.items()):
                rr.append(index); cc.append(column); vv.append(float(value))
        return sparse.csr_matrix((np.array(vv,dtype=np.float64),
                                 (np.array(rr,dtype=np.int32),np.array(cc,dtype=np.int32))),
                                 shape=(len(rows),1453))
    return {"c":-np.array([float(value) for value in matrix["objective"]],dtype=np.float64),
            "A_eq":csr(matrix["eq"]),"b_eq":np.array([float(row[2]) for row in matrix["eq"]]),
            "A_ub":csr(matrix["ub"]),"b_ub":np.array([float(row[2]) for row in matrix["ub"]])}

def vector_proposal(value, length, np):
    try:
        vector = np.asarray(value,dtype=np.float64)
    except (ValueError,TypeError,OverflowError) as error:
        return None, {"usable":False,"reason":"conversion","error_type":type(error).__name__}
    if vector.shape != (length,) or not bool(np.isfinite(vector).all()):
        return None, {"usable":False,"reason":"shape_or_nonfinite","shape":list(vector.shape)}
    return vector.copy(), {"usable":True,"length":length}

def one_point(ordinal, eta, old_upper, legacy, nodes, budgets, root, np, sparse, linprog):
    prefix = "ETA_" + format(ordinal,"04d")
    start, cpu = time.perf_counter(), time.process_time()
    matrix = build_matrix(legacy, nodes, budgets, root, eta)
    matrix_identity = save(prefix+"_MATRIX.private.json.gz", packed_matrix(matrix), compress=True)
    save(prefix+"_ROOT_BASELINE_CHECK.json",matrix["root_check"])
    retained, retained_source = old_upper, "original_all_eta_Q64"
    if matrix["structural_upper"] < retained:
        retained, retained_source = matrix["structural_upper"], "structural_R_max"
    need(retained >= matrix["root_hinge_gain"], "initial certified upper versus root lower")
    lp = float_lp(matrix,np,sparse)
    matrix_cost = {"wall_seconds":time.perf_counter()-start,"CPU_seconds":time.process_time()-cpu}
    save(prefix+"_LP_DISPATCH_INTENT.json",{"ordinal":ordinal,"eta":eta,
        "dispatch_number":COUNT["LP_dispatches"]+1,"matrix":matrix_identity,
        "method":"highs-ds","time_limit_seconds":4,"primal_feasibility_tolerance":"1e-9",
        "dual_feasibility_tolerance":"1e-9","bound_only_no_policy":True})
    COUNT["LP_dispatch_intents"] += 1
    need(COUNT["LP_dispatches"] < 4, "at most four solver dispatches")
    phase("fixed_eta_LP_start",{"ordinal":ordinal,"eta":eta})
    solver_start, solver_cpu = time.perf_counter(), time.process_time()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        COUNT["LP_dispatches"] += 1
        answer = linprog(**lp,bounds=(0,None),method="highs-ds",
            options={"time_limit":4.0,"primal_feasibility_tolerance":1e-9,
                     "dual_feasibility_tolerance":1e-9})
    COUNT["LP_returns"] += 1
    solver = {"success":bool(answer.success),"status":int(answer.status),
        "message":str(answer.message)[:4000],
        "iterations":None if answer.nit is None else int(answer.nit),
        "wall_seconds":time.perf_counter()-solver_start,"CPU_seconds":time.process_time()-solver_cpu,
        "warnings":[str(item.message)[:1000] for item in caught],
        "primal_x_unused":True,"numerical_status_is_not_a_certificate":True}
    raw_values = {"eq_marginals":getattr(getattr(answer,"eqlin",None),"marginals",None),
                  "ub_marginals":getattr(getattr(answer,"ineqlin",None),"marginals",None)}
    arrays, vectors = {}, {}
    for name, length in (("eq_marginals",396),("ub_marginals",3)):
        value = raw_values[name]
        if value is None:
            vectors[name] = None
            solver[name] = {"usable":False,"reason":"absent"}
        else:
            vectors[name], solver[name] = vector_proposal(value,length,np)
            try:
                arrays[name] = np.asarray(value,dtype=np.float64)
            except (ValueError,TypeError,OverflowError):
                pass
    buffer = io.BytesIO()
    np.savez(buffer,**arrays)
    raw_npz = buffer.getvalue()
    # The file writer accepts JSON values; retain NPZ bytes through an exclusive bounded path.
    raw_file = save_binary(prefix+"_SOLVER_MARGINALS.private.npz",raw_npz)
    save(prefix+"_SOLVER_RETURN.json",solver)
    phase("fixed_eta_LP_return",{"ordinal":ordinal,"status":solver["status"]})
    certificate = None
    exact_start, exact_cpu = time.perf_counter(), time.process_time()
    if vectors["eq_marginals"] is not None and vectors["ub_marginals"] is not None:
        upper, certificate = certify_dual(matrix,-vectors["eq_marginals"],
                                          -vectors["ub_marginals"],prefix,matrix_identity)
        if upper < retained:
            retained, retained_source = upper, "exact_repaired_dual"
    else:
        save(prefix+"_DUAL_UNAVAILABLE.json",{"eta":eta,"verified":False,
             "retained_prior_upper":retained,"retained_source":retained_source,
             "no_infeasibility_claim":True})
    exact_cost = {"wall_seconds":time.perf_counter()-exact_start,"CPU_seconds":time.process_time()-exact_cpu}
    need(retained >= matrix["root_hinge_gain"], "final upper versus exact root feasible value")
    result = {"ordinal":ordinal,"eta":eta,"original_all_eta_upper":old_upper,
        "structural_upper":matrix["structural_upper"],"root_hinge_gain":matrix["root_hinge_gain"],
        "retained_upper":retained,"retained_source":retained_source,
        "dual_available":certificate is not None,"dual":certificate,
        "matrix":matrix_identity,"solver_marginals":raw_file,"solver":solver,
        "fixed_eta_positive_capacity_not_inferred":True,"policy_extraction":False,
        "new_PMF_propagation":False,"matrix_and_numeric_conversion_cost":matrix_cost,
        "exact_certificate_cost":exact_cost,
        "wall_seconds_through_point_records":time.perf_counter()-start,
        "CPU_seconds_through_point_records":time.process_time()-cpu}
    save(prefix+"_RESULT.json",result)
    POINT_RESULTS.append(result)
    COUNT["completed_fixed_eta_points"] += 1
    phase("fixed_eta_point_complete",{"ordinal":ordinal,"retained_upper":retained,
                                      "retained_source":retained_source})
    return retained

def run(protocol_path, output_path):
    global OUT, T0, C0
    T0, C0 = time.perf_counter(), time.process_time()
    os.umask(0o077)
    directory = Path(output_path)
    need(directory.is_absolute() and not directory.exists(), "exclusive absolute output directory")
    directory.mkdir(mode=0o700)
    OUT = directory
    legacy = q1 = None
    try:
        protocol_raw = read_regular(protocol_path)
        protocol = json.loads(protocol_raw)
        need(protocol["schema"] == "hepta-secondary-four-eta-dual-only-v1" and
             protocol["status"] == "frozen_pre_execution_review" and
             protocol["execution_authorized"] is False and
             protocol["output_directory"] == str(directory), "frozen preparation protocol")
        need(protocol["fixed_ordinals"] == list(FIXED_ORDINALS) and
             protocol["maximum_LP_dispatches"] == 4 and
             protocol["maximum_policy_PMF_propagations"] == 0 and
             protocol["maximum_policy_proposals"] == 0, "fixed dual-only menu")
        need(protocol["solver"] == {"method":"highs-ds","per_point_time_limit_seconds":4,
              "primal_feasibility_tolerance":"1e-9","dual_feasibility_tolerance":"1e-9",
              "synthetic_backend_LPs":0,"retry":False}, "fixed solver proposal settings")
        required_inputs = set(ORIGINAL_ROLES) | {
            "fixed_eta_source","fixed_eta_protocol","fixed_eta_result",
            "all_eta_source","all_eta_proof","all_eta_protocol","all_eta_result",
            "all_eta_coverage","all_eta_summary","all_eta_global"}
        need(set(protocol["inputs"]) == required_inputs, "seventeen exact inputs")
        limits = protocol["resources"]
        need(limits == {"CPU_soft":25,"CPU_hard":30,"AS_bytes":1073741824,"alarm_seconds":40,
                        "H_timeout_seconds":50,"H_memory_bytes":536870912,"H_CPU_percent":100,"nice":19},
             "fixed four-point resource profile")
        need(sys.flags.isolated == 1, "isolated interpreter")
        original_limits = {"CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),
                           "AS":list(resource.getrlimit(resource.RLIMIT_AS))}
        resource.setrlimit(resource.RLIMIT_CPU,(limits["CPU_soft"],limits["CPU_hard"]))
        resource.setrlimit(resource.RLIMIT_AS,(limits["AS_bytes"],limits["AS_bytes"]))
        signal.signal(signal.SIGALRM,interrupt)
        signal.signal(signal.SIGXCPU,interrupt)
        signal.alarm(limits["alarm_seconds"])
        if hasattr(os,"sched_getaffinity"):
            allowed = os.sched_getaffinity(0)
            os.sched_setaffinity(0,{min(allowed)})
        current_source = read_regular(__file__,protocol["source"])
        proof_raw = read_regular(protocol["proof"]["path"],protocol["proof"])
        diff_raw = read_regular(protocol["core_diff"]["path"],protocol["core_diff"])
        before = {"protocol":pin(protocol_raw),"source":pin(current_source),"proof":pin(proof_raw),
                  "core_diff":pin(diff_raw),"inputs":{}}
        raw_inputs = {}
        for role,identity in protocol["inputs"].items():
            raw_inputs[role] = read_regular(identity["path"],identity)
            before["inputs"][role] = pin(raw_inputs[role])
        save("INPUTS_BEFORE.json",before)
        phase("inputs_bound")
        source_start,source_cpu = time.perf_counter(),time.process_time()
        legacy,q1,nodes,budgets,root,binding = bind_original_graph(protocol,raw_inputs)
        eta_values,old_upper,inherited = bind_inherited_bounds(protocol,raw_inputs,budgets)
        save("BASELINES_AND_SOURCE_BINDING.json",binding)
        inherited_identity = save("INHERITED_COVERAGE.private.json",inherited)
        source_cost = {"wall_seconds":time.perf_counter()-source_start,
                       "CPU_seconds":time.process_time()-source_cpu}
        phase("source_and_complete_prior_coverage_bound",{"cost":source_cost})
        cold_start,cold_cpu = time.perf_counter(),time.process_time()
        import numpy as np
        import scipy
        from scipy import sparse
        from scipy.optimize import linprog
        try:
            from scipy.optimize._highspy import _core
            highs = ".".join(str(getattr(_core,"HIGHS_VERSION_"+name)) for name in ("MAJOR","MINOR","PATCH"))
        except (ImportError,AttributeError):
            highs = None
        environment = {"python":sys.version,"executable":sys.executable,"numpy":np.__version__,
            "scipy":scipy.__version__,"highs":highs,"installation_performed":False,
            "isolated":sys.flags.isolated,"no_site":sys.flags.no_site,
            "original_rlimits":original_limits,
            "actual_rlimit_CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),
            "actual_rlimit_AS":list(resource.getrlimit(resource.RLIMIT_AS)),
            "affinity":sorted(os.sched_getaffinity(0)) if hasattr(os,"sched_getaffinity") else None,
            "actual_nice":os.getpriority(os.PRIO_PROCESS,0) if hasattr(os,"getpriority") else None,
            "thread_environment":{name:os.environ.get(name) for name in
                ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")},
            "cold_numeric_import_wall_seconds":time.perf_counter()-cold_start,
            "cold_numeric_import_CPU_seconds":time.process_time()-cold_cpu,
            "H_request_not_independent_live_cgroup_enforcement":True}
        need(all(value == "1" for value in environment["thread_environment"].values()),
             "one-thread numeric proposal environment")
        save("ENVIRONMENT.json",environment)
        retained = old_upper.copy()
        for ordinal in FIXED_ORDINALS:
            retained[ordinal] = one_point(ordinal,eta_values[ordinal],old_upper[ordinal],
                                          legacy,nodes,budgets,root,np,sparse,linprog)
        need(COUNT["LP_dispatches"] == COUNT["LP_returns"] == COUNT["completed_fixed_eta_points"] == 4 and
             COUNT["fixed_eta_matrices_constructed"] == 4 and
             COUNT["new_root_flow_rows_checked"] == 4*396 and
             COUNT["exact_dual_columns_checked"] == COUNT["certified_dual_proposals"]*2*1453 and
             COUNT["certified_dual_proposals"] <= 4,
             "exact fixed menu and certificate counts")
        need(all(retained[index] == old_upper[index] for index in range(192)
                 if index not in FIXED_ORDINALS) and retained[184] == ZERO,
             "other 188 saved bounds unchanged")
        phase("four_fixed_eta_points_complete")
        after_start,after_cpu = time.perf_counter(),time.process_time()
        after = {"protocol":pin(read_regular(protocol_path)),
                 "source":pin(read_regular(__file__,protocol["source"])),
                 "proof":pin(read_regular(protocol["proof"]["path"],protocol["proof"])),
                 "core_diff":pin(read_regular(protocol["core_diff"]["path"],protocol["core_diff"])),
                 "inputs":{}}
        for role,identity in protocol["inputs"].items():
            after["inputs"][role] = pin(read_regular(identity["path"],identity))
        need(after == before,"all seventeen inputs and four controls unchanged after")
        save("INPUTS_AFTER.json",after)
        after_cost = {"wall_seconds":time.perf_counter()-after_start,
                      "CPU_seconds":time.process_time()-after_cpu}
        global_upper = max(retained)
        need(global_upper >= ZERO and global_upper <= max(old_upper),
             "eta1 zero baseline and monotonically tightened outer upper")
        all_four_nonpositive = all(retained[index] <= ZERO for index in FIXED_ORDINALS)
        need((global_upper == ZERO) == all_four_nonpositive,"complete all-eta zero gate")
        rows = [{"ordinal":index,"eta":eta_values[index],"retained_upper":retained[index],
                 "source":"new_four_eta_bound" if index in FIXED_ORDINALS else "unchanged_saved_Bellman"}
                for index in range(192)]
        global_record = {"schema":"hepta-secondary-four-eta-global-bound-v1",
            "lower":ZERO,"upper":global_upper,"old_upper":max(old_upper),
            "source_capacity_zero_verified":global_upper == ZERO,
            "strict_positive_capacity_witness_found":False,
            "positive_upper_is_not_a_feasible_gain":True,
            "all_four_retained_bounds_nonpositive":all_four_nonpositive,
            "inherited_187_negative_and_eta1_zero":True,
            "coverage":inherited_identity,"complete_eta_count":192,
            "new_fixed_eta_count":4,"unchanged_old_eta_count":188,
            "all_input_and_control_after_pins_passed":True,
            "maximum_attaining_eta_ordinals":[i for i,value in enumerate(retained) if value==global_upper],
            "full_common_history_scope_requires_frozen_T_K_sufficiency":True,
            "all_eta_bounds":rows}
        save("GLOBAL_BOUND.json",global_record)
        phase("completed_exact_global_gate",{"global_upper":global_upper,
                                             "source_capacity_zero_verified":global_upper==ZERO})
        summary = {"schema":"hepta-secondary-four-eta-dual-only-result-v1",
            "status":"completed_exact_qualification","source":pin(current_source),"protocol":pin(protocol_raw),
            "law":"archived_independent","gain_reference":"own_root_SUBMIT0",
            "original_E6_budgets":budgets,"own_root_SUBMIT0":root,
            "inherited_all_eta_result":pin(raw_inputs["all_eta_result"]),
            "global_capacity_gain_interval":{"lower":ZERO,"upper":global_upper},
            "old_global_upper":max(old_upper),"source_capacity_zero_verified":global_upper==ZERO,
            "strict_positive_capacity_witness_found":False,"positive_upper_only_if_nonzero":global_upper>ZERO,
            "fixed_ordinals":list(FIXED_ORDINALS),"point_results":POINT_RESULTS,
            "counts":dict(COUNT),"inherited_q1_binding_counts":dict(q1.COUNT),
            "legacy_counts":dict(legacy.COUNTS),"new_policy_proposals":0,"new_policy_PMF_propagations":0,
            "new_Bellman_passes":0,"old_other_eta_points_recomputed":0,
            "new_worlds":0,"model_forwards":0,"gradient_backward_calls":0,"new_weight_edits":0,
            "native_invocations":0,"source_E6_saved_PMF_decodes":1,"source_root_terminal_atoms":2,
            "secondary_is_fresh_holdout":False,"population_quality_claim":False,"production_adoption":False,
            "full_T_K_history_conditional_sufficiency_is_inherited":True,
            "all_input_and_control_after_pins_passed":True,"environment":environment,
            "costs":{"binding":source_cost,"after_gate":after_cost},
            "wall_seconds_before_result_serialization":time.perf_counter()-T0,
            "CPU_seconds_before_result_serialization":time.process_time()-C0,
            "process_CPU_seconds_before_result_serialization":time.process_time(),
            "max_RSS_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "artifacts_before_result":dict(FILES)}
        save("ARTIFACTS_BEFORE_RESULT.json",dict(FILES))
        result_identity = save("RESULT.json",summary)
        signal.alarm(0)
        close_journals()
        print(json.dumps({"status":summary["status"],"result":result_identity,
            "source_capacity_zero_verified":global_upper==ZERO,"global_upper":rec(global_upper),
            "counts":dict(COUNT),"wall_seconds_through_serialization":time.perf_counter()-T0,
            "CPU_seconds_through_serialization":time.process_time()-C0},sort_keys=True),flush=True)
        return 0
    except BaseException as error:
        signal.alarm(0)
        signal.signal(signal.SIGXCPU,signal.SIG_IGN)
        failure = {"schema":"hepta-secondary-four-eta-dual-only-result-v1","status":"failed",
            "global_capacity_gain_interval":None,"source_capacity_zero_verified":None,
            "strict_positive_capacity_witness_found":None,
            "old_global_upper_not_recomputed":"available only through unchanged prior certificate",
            "error_type":type(error).__name__,"error":str(error)[:2000],
            "traceback":traceback.format_exc()[-12000:],"counts":dict(COUNT),
            "completed_point_results":POINT_RESULTS,"completed_prefix_artifacts":dict(FILES),
            "inherited_q1_binding_counts":dict(q1.COUNT) if q1 is not None else None,
            "legacy_counts":dict(legacy.COUNTS) if legacy is not None else None,
            "wall_seconds":time.perf_counter()-T0,"CPU_seconds":time.process_time()-C0,
            "automatic_retry":False,"hard_kill_may_prevent_failure_json":True}
        try:
            identity = save("FAILED.json",failure)
            print(json.dumps({"status":"failed","failure":identity}),flush=True)
        except BaseException:
            traceback.print_exc()
        close_journals()
        return 1

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol",required=True)
    parser.add_argument("--output",required=True)
    args = parser.parse_args()
    sys.exit(run(args.protocol,args.output))
