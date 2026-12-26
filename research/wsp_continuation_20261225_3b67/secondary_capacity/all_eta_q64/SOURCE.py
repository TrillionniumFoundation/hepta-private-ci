"""All-eta Q64 Bellman upper bounds for one frozen secondary law.

This is a new finite-horizon bound computation, not an LP or policy rollout.
Every action inequality is checked using a separately written payoff formula.
Only a completed source-bound certificate can establish an all-eta upper.
"""
import argparse, gzip, hashlib, json, math, os, resource, signal, stat, struct
import sys, time, traceback, types
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

ZERO, ONE = F(0), F(1)
SCALE = 1 << 64
CALL_PRICE = F(1, 100)
MAX_BITS = 65536
MAX_WORD_BITS = 256
MAX_FILE = 8 * 1024**2
MAX_TOTAL = 64 * 1024**2
MAX_ETAS = 512
BLOCK_SIZE = 8
ORIGINAL_ROLES = ("legacy_source", "support_archive", "potential_archive",
                  "joint_result", "joint_fractions", "ndu_result", "common_history_proof")
COUNT = Counter()
FILES, JOURNALS = {}, {}
OUT = None
TOTAL_BYTES = 0
T0 = C0 = None
STATE = {"stage": "not_started"}
PENDING = []
SUMMARIES = []
BLOCKS = []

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

def source_domain(legacy, nodes, cap):
    need(len(nodes) == 396 and nodes[0]["state"] == 0 and nodes[0]["fee"] == ZERO and
         nodes[0]["tick"] == 0, "complete original root domain")
    columns, atoms, losses, witnesses = [], [], set(), {}
    edge_count = 0
    for index, node in enumerate(nodes):
        need(type(node["tick"]) is int and 0 <= node["tick"] <= 6 and
             ZERO <= node["positive"] <= ONE and node["fee"] >= ZERO,
             "source node range")
        legal = tuple(sorted(node["legal"]))
        need(len(legal) == len(set(legal)) and set(legal) == {0, 4, 5} | set(node["edges"]),
             "original legal action set")
        columns.extend((index, action) for action in legal)
        current = {}
        for action in (0, 4, 5):
            rows = tuple(legacy.terminal_atoms(node, action))
            need(rows and sum((probability for _, probability in rows), ZERO) == ONE and
                 all(type(reward) is F and type(probability) is F and probability > ZERO
                     for reward, probability in rows), "positive unit terminal kernel")
            COUNT["source_terminal_kernel_queries"] += 1
            COUNT["source_terminal_atom_records"] += len(rows)
            current[action] = rows
            for atom, (reward, probability) in enumerate(rows):
                loss = checked(-reward)
                losses.add(loss)
                witnesses.setdefault(loss, {"node": index, "action": action, "atom": atom,
                                            "probability": probability})
        atoms.append(current)
        for action, rows in node["edges"].items():
            need(action in (1, 2, 3) and rows and node["tick"] < 6 and
                 sum((probability for probability, _ in rows), ZERO) == ONE,
                 "controlled row unit mass")
            for probability, child in rows:
                need(type(probability) is F and ZERO <= probability <= ONE and
                     type(child) is int and index < child < len(nodes) and
                     nodes[child]["tick"] == node["tick"] + 1, "finite forward DAG")
                edge_count += 1
    need(len(columns) == 1453 and edge_count == 437, "full action and edge cardinality")
    ordered = sorted(losses)
    etas = [value for value in ordered if value <= cap]
    excluded = [value for value in ordered if value > cap]
    need(1 <= len(etas) <= MAX_ETAS and ONE in etas and
         etas + excluded == ordered and len(etas) + len(excluded) == len(losses),
         "complete bounded eta coverage including eta1")
    coverage = {"source": "positive-probability terminal loss atoms over every legal terminal action",
        "CVaR_alpha": F(19, 20), "risk_cap": cap, "eta_count": len(etas),
        "all_loss_atom_count": len(ordered), "excluded_above_cap_count": len(excluded),
        "ordered_all_atoms": [{"loss": value, "first_positive_source": witnesses[value],
                               "included": value <= cap} for value in ordered],
        "included_etas": etas, "excluded_etas_above_cap": excluded,
        "reason": "A finite-support CVaR minimizer occurs at a support atom; H_eta >= eta.",
        "old_primary_eta_screen_reused": False,
        "maximum_quantization_overestimate_at_root_strict_upper": F(7, SCALE),
        "quantization_comparison_is_to_unconstrained_fixed_eta_Bellman_optimum": True}
    return columns, atoms, etas, coverage

def generated_terminal_value(rows, eta, root_J):
    terminal = sum((probability * (reward - 5*max(-reward - eta, ZERO))
                    for reward, probability in rows), ZERO)
    return checked(terminal - CALL_PRICE - eta/4 - root_J)

def ceil_word(value):
    checked(value)
    scaled_numerator = value.numerator * SCALE
    answer = -((-scaled_numerator)//value.denominator)
    need(type(answer) is int and abs(answer).bit_length() <= MAX_WORD_BITS,
         "Q64 signed word bound")
    need(F(answer - 1, SCALE) < value <= F(answer, SCALE), "directed Q64 rounding")
    COUNT["generated_action_Q64_ceilings"] += 1
    return answer

def backward_upper(nodes, atoms, eta, root_J):
    upper = [None] * len(nodes)
    STATE["stage"] = "backward"
    STATE["upper"] = upper
    root_eta1_value = None
    for index in range(len(nodes) - 1, -1, -1):
        node = nodes[index]
        STATE["node"] = index
        options = []
        for action in sorted(node["legal"]):
            STATE["action"] = action
            if action in atoms[index]:
                value = generated_terminal_value(atoms[index][action], eta, root_J)
                if index == 0 and action == 4 and eta == ONE:
                    need(value == ZERO, "root eta1 terminal gain cancels exactly")
                    root_eta1_value = value
                    COUNT["root_eta1_exact_zero_generator_checks"] += 1
            else:
                need(all(type(upper[child]) is int for _, child in node["edges"][action]),
                     "backward children already computed")
                value = checked(-CALL_PRICE + sum(
                    (probability * F(upper[child], SCALE)
                     for probability, child in node["edges"][action]), ZERO))
            options.append(ceil_word(value))
        upper[index] = max(options)
        COUNT["generated_node_Q64_words"] += 1
    need(all(type(value) is int for value in upper), "all node potentials complete")
    if eta == ONE:
        need(root_eta1_value == ZERO and upper[0] >= 0, "eta1 contains feasible root")
    COUNT["backward_bound_passes"] += 1
    return upper

def verify_all_actions(nodes, columns, upper, eta, root_J):
    """Independent coefficient form; does not call terminal_atoms or generator."""
    STATE["stage"] = "action_verification"
    maxima = [None] * len(nodes)
    minimum = None
    minimum_pair = None
    terminal_count = continuation_count = 0
    for index, action in columns:
        STATE["node"], STATE["action"] = index, action
        node = nodes[index]
        fee, posterior = node["fee"], node["positive"]
        if action == 0:
            reward_mean = -fee
            excess_mean = max(fee - eta, ZERO)
            rhs = checked(SCALE * (reward_mean - 5*excess_mean - CALL_PRICE - eta/4 - root_J))
            terminal_count += 1
        elif action in (4, 5):
            win = ONE - posterior if action == 4 else posterior
            reward_mean = 2*win - ONE - fee
            excess_mean = checked(win*max(fee - ONE - eta, ZERO) +
                                  (ONE - win)*max(fee + ONE - eta, ZERO))
            rhs = checked(SCALE * (reward_mean - 5*excess_mean - CALL_PRICE - eta/4 - root_J))
            terminal_count += 1
            if index == 0 and action == 4 and eta == ONE:
                need(rhs == ZERO, "independent root eta1 cancellation")
                COUNT["root_eta1_exact_zero_verifier_checks"] += 1
        else:
            need(action in node["edges"], "legal continuation in verifier")
            rhs = checked(sum((probability * upper[child]
                               for probability, child in node["edges"][action]), ZERO)
                          - F(SCALE, 100))
            continuation_count += 1
        slack = checked(F(upper[index]) - rhs)
        need(slack >= ZERO, "every original action is upper-bounded")
        if minimum is None or slack < minimum:
            minimum, minimum_pair = slack, [index, action]
        quotient, remainder = divmod(rhs.numerator, rhs.denominator)
        action_ceiling = quotient + int(remainder != 0)
        need(F(action_ceiling - 1) < rhs <= F(action_ceiling), "independent ceiling interval")
        maxima[index] = action_ceiling if maxima[index] is None else max(maxima[index], action_ceiling)
        COUNT["independent_action_inequalities_checked"] += 1
    need(maxima == upper and terminal_count == 1188 and continuation_count == 265,
         "independent action formulas reproduce all 396 node maxima")
    COUNT["independent_node_maximum_equalities_checked"] += len(nodes)
    return {"verified": True, "action_inequalities": len(columns),
            "terminal_actions": terminal_count, "continuation_actions": continuation_count,
            "node_maximum_equalities": len(nodes), "minimum_scaled_slack": minimum,
            "minimum_unscaled_slack": checked(minimum/SCALE), "minimum_pair": minimum_pair,
            "root_eta1_terminal_exact_zero": eta == ONE}

def flush_block():
    if not PENDING:
        return
    first = PENDING[0]["ordinal"]
    block = first // BLOCK_SIZE
    need(first % BLOCK_SIZE == 0 and len(PENDING) <= BLOCK_SIZE and
         [item["ordinal"] for item in PENDING] == list(range(first, first + len(PENDING))),
         "consecutive fixed-eight block")
    identity = save("UPPER_BLOCK_" + format(block, "04d") + ".private.json.gz",
                    {"schema": "hepta-secondary-all-eta-Q64-upper-block-v1",
                     "scale": str(SCALE), "first_ordinal": first, "points": list(PENDING)}, compress=True)
    BLOCKS.append({"first_ordinal": first, "point_count": len(PENDING), "artifact": identity})
    PENDING.clear()

def retain_completed_point(ordinal, eta, upper, verification):
    point = {"ordinal": ordinal, "eta": eta, "root_upper_Q64_word": str(upper[0]),
             "root_upper": checked(F(upper[0], SCALE)),
             "node_upper_Q64_words": [str(value) for value in upper],
             "verification": verification}
    journal_name = "UPPER_BLOCK_" + format(ordinal // BLOCK_SIZE, "04d") + ".private.jsonl"
    append_record(journal_name, point)
    PENDING.append(point)
    summary = {key: value for key, value in point.items() if key != "node_upper_Q64_words"}
    SUMMARIES.append(summary)
    COUNT["durable_completed_eta_certificates"] += 1
    STATE["stage"] = "point_durable"
    if len(PENDING) == BLOCK_SIZE:
        flush_block()
    phase("eta_certificate_complete", {"ordinal": ordinal, "eta": eta,
                                      "root_upper_Q64_word": str(upper[0])})

def interrupt(signum, frame):
    raise TimeoutError("fixed resource signal " + str(signum))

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
        need(protocol["schema"] == "hepta-secondary-capacity-all-eta-Q64-v1" and
             protocol["status"] == "frozen_pre_execution_review" and
             protocol["execution_authorized"] is False and
             protocol["output_directory"] == str(directory), "frozen preparation contract")
        need(protocol["algorithm"] == {
            "probability_arithmetic": "original exact secondary F64-rational normalization",
            "eta_rule": "all positive-probability terminal loss atoms <= original secondary CVaR cap",
            "maximum_eta_points": MAX_ETAS, "Q_bits": 64, "rounding": "ceil per exact action value",
            "node_rule": "maximum of every legal action ceiling",
            "terminal_global_offset": "-eta/4-J_own_root_SUBMIT0 exactly once",
            "independent_verifier": "explicit posterior/fee reward and hinge coefficients",
            "block_size": BLOCK_SIZE, "policy_export": False,
            "positive_upper_followup": "no automatic LP or parameter change"},
             "fixed all-eta algorithm")
        need(protocol["counts"]["maximum_LP_dispatches"] == 0 and
             protocol["counts"]["policy_PMF_propagations"] == 0 and
             set(protocol["inputs"]) == set(ORIGINAL_ROLES) |
             {"fixed_eta_source", "fixed_eta_protocol", "fixed_eta_result"},
             "zero-LP menu and ten pinned inputs")
        limits = protocol["resources"]
        need(limits == {"CPU_soft":45,"CPU_hard":50,"AS_bytes":1073741824,"alarm_seconds":60,
                        "H_timeout_seconds":75,"H_memory_bytes":536870912,"H_CPU_percent":100,"nice":19},
             "fixed resource profile")
        need(sys.flags.isolated == 1 and sys.flags.no_site == 1, "stdlib isolated no-site interpreter")
        original_limits = {"CPU": list(resource.getrlimit(resource.RLIMIT_CPU)),
                           "AS": list(resource.getrlimit(resource.RLIMIT_AS))}
        resource.setrlimit(resource.RLIMIT_CPU, (limits["CPU_soft"], limits["CPU_hard"]))
        resource.setrlimit(resource.RLIMIT_AS, (limits["AS_bytes"], limits["AS_bytes"]))
        signal.signal(signal.SIGALRM, interrupt)
        signal.signal(signal.SIGXCPU, interrupt)
        signal.alarm(limits["alarm_seconds"])
        if hasattr(os, "sched_getaffinity"):
            allowed = os.sched_getaffinity(0)
            os.sched_setaffinity(0, {min(allowed)})
        environment = {"python": sys.version, "executable": sys.executable,
            "isolated": sys.flags.isolated, "no_site": sys.flags.no_site,
            "original_rlimits": original_limits,
            "actual_rlimit_CPU": list(resource.getrlimit(resource.RLIMIT_CPU)),
            "actual_rlimit_AS": list(resource.getrlimit(resource.RLIMIT_AS)),
            "affinity": sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None,
            "actual_nice": os.getpriority(os.PRIO_PROCESS, 0) if hasattr(os, "getpriority") else None,
            "numeric_packages_loaded": [],
            "H_request_is_not_independent_live_cgroup_enforcement_evidence": True}
        save("ENVIRONMENT.json", environment)
        current_source = read_regular(__file__, protocol["source"])
        proof_raw = read_regular(protocol["proof"]["path"], protocol["proof"])
        before = {"protocol": pin(protocol_raw), "source": pin(current_source),
                  "proof": pin(proof_raw), "inputs": {}}
        raw_inputs = {}
        for role, identity in protocol["inputs"].items():
            raw_inputs[role] = read_regular(identity["path"], identity)
            before["inputs"][role] = pin(raw_inputs[role])
        save("INPUTS_BEFORE.json", before)
        phase("inputs_bound")
        binding_start, binding_cpu = time.perf_counter(), time.process_time()
        legacy, q1, nodes, budgets, root, binding = bind_original_graph(protocol, raw_inputs)
        columns, atoms, etas, coverage = source_domain(legacy, nodes, budgets["CVaR"])
        coverage_identity = save("ETA_COVERAGE.json", coverage)
        save("ACTION_DOMAIN.private.json", {"columns": columns,
                                            "source": pin(raw_inputs["support_archive"])})
        save("BOUND_GRAPH.private.json.gz", {"schema": "hepta-secondary-Bellman-source-graph-v1",
             "source_archive": pin(raw_inputs["support_archive"]),
             "nodes": [{"node": index, "state": node["state"], "tick": node["tick"],
                        "fee": node["fee"], "positive": node["positive"],
                        "legal": sorted(node["legal"]),
                        "edges": [[action, [[probability, child] for probability, child in rows]]
                                  for action, rows in sorted(node["edges"].items())]}
                       for index, node in enumerate(nodes)]}, compress=True)
        save("BASELINES_AND_SOURCE_BINDING.json", binding)
        binding_cost = {"wall_seconds": time.perf_counter() - binding_start,
                        "CPU_seconds": time.process_time() - binding_cpu}
        phase("complete_source_and_eta_domain_bound",
              {"eta_count": len(etas), "coverage": coverage_identity, "cost": binding_cost})
        sweep_start, sweep_cpu = time.perf_counter(), time.process_time()
        for ordinal, eta in enumerate(etas):
            STATE.clear()
            STATE.update({"ordinal": ordinal, "eta": eta, "stage": "eta_start"})
            point_start, point_cpu = time.perf_counter(), time.process_time()
            upper = backward_upper(nodes, atoms, eta, root["J"])
            verification = verify_all_actions(nodes, columns, upper, eta, root["J"])
            verification["wall_seconds_before_durable_record"] = time.perf_counter() - point_start
            verification["CPU_seconds_before_durable_record"] = time.process_time() - point_cpu
            retain_completed_point(ordinal, eta, upper, verification)
        flush_block()
        sweep_cost = {"wall_seconds": time.perf_counter() - sweep_start,
                      "CPU_seconds": time.process_time() - sweep_cpu}
        need(COUNT["durable_completed_eta_certificates"] == len(etas) and
             COUNT["backward_bound_passes"] == len(etas) and
             COUNT["generated_action_Q64_ceilings"] == len(etas)*1453 and
             COUNT["independent_action_inequalities_checked"] == len(etas)*1453 and
             COUNT["generated_node_Q64_words"] == len(etas)*396 and
             COUNT["independent_node_maximum_equalities_checked"] == len(etas)*396 and
             COUNT["root_eta1_exact_zero_generator_checks"] ==
             COUNT["root_eta1_exact_zero_verifier_checks"] == 1,
             "complete declared computation and independent verification")
        need(len(SUMMARIES) == len(etas) and sum(block["point_count"] for block in BLOCKS) == len(etas),
             "complete durable point and block coverage")
        prohibited_modules = [name for name in ("numpy", "scipy", "torch", "transformers") if name in sys.modules]
        need(prohibited_modules == [], "no numerical solver/model package imports")
        phase("all_eta_certificates_verified",
              {"eta_count": len(etas), "sweep_cost": sweep_cost})
        after_start, after_cpu = time.perf_counter(), time.process_time()
        after = {"protocol": pin(read_regular(protocol_path)),
                 "source": pin(read_regular(__file__, protocol["source"])),
                 "proof": pin(read_regular(protocol["proof"]["path"], protocol["proof"])),
                 "inputs": {}}
        for role, identity in protocol["inputs"].items():
            after["inputs"][role] = pin(read_regular(identity["path"], identity))
        need(after == before, "all ten inputs and three controls unchanged after computation")
        save("INPUTS_AFTER.json", after)
        after_cost = {"wall_seconds": time.perf_counter() - after_start,
                      "CPU_seconds": time.process_time() - after_cpu}
        root_words = [int(item["root_upper_Q64_word"]) for item in SUMMARIES]
        maximum_word = max(root_words)
        need(maximum_word >= 0, "source feasible root gives global lower zero")
        global_upper = checked(F(maximum_word, SCALE))
        global_bound = {"lower": ZERO, "upper": global_upper,
            "maximum_root_Q64_word": str(maximum_word),
            "maximum_attaining_eta_ordinals": [i for i, word in enumerate(root_words) if word == maximum_word],
            "source_capacity_zero_verified": maximum_word == 0,
            "strict_positive_capacity_witness_found": False,
            "positive_upper_is_not_a_feasible_gain": True,
            "coverage": coverage_identity, "eta_count": len(etas),
            "mean_and_calls_budget_constraints_relaxed": True,
            "risk_budget_used_only_to_bound_optimal_eta": True,
            "call_cost_still_charged_on_every_action": True,
            "eta_global_offset_charged_once_on_terminal_action": True,
            "source_policy_class": "all randomized canonical-history policies satisfying frozen T/K conditional sufficiency",
            "no_new_policy_or_PMF_or_weight_edit": True,
            "full_source_after_gate_passed": True}
        save("GLOBAL_BOUND.json", global_bound)
        save("ETA_SUMMARY.json", {"points": SUMMARIES, "blocks": BLOCKS})
        phase("completed_certificate_gate", {"global_upper": global_upper,
                                             "source_capacity_zero_verified": maximum_word == 0})
        summary = {"schema": "hepta-secondary-capacity-all-eta-Q64-result-v1",
            "status": "completed_exact_qualification",
            "source": pin(current_source), "protocol": pin(protocol_raw),
            "law": "archived_independent", "gain_reference": "own_root_SUBMIT0",
            "fixed_eta_q1_result": pin(raw_inputs["fixed_eta_result"]),
            "global_capacity_gain_interval": {"lower": ZERO, "upper": global_upper},
            "source_capacity_zero_verified": maximum_word == 0,
            "strict_positive_capacity_witness_found": False,
            "positive_upper_only_if_nonzero": maximum_word > 0,
            "eta_count": len(etas), "source_loss_atom_count": coverage["all_loss_atom_count"],
            "excluded_loss_atoms_above_cap": coverage["excluded_above_cap_count"],
            "original_E6_budgets": budgets, "own_root_SUBMIT0": root,
            "counts": dict(COUNT), "inherited_q1_binding_counts": dict(q1.COUNT),
            "legacy_counts": dict(legacy.COUNTS), "blocks": BLOCKS,
            "new_LPs": 0, "new_policy_PMF_propagations": 0,
            "new_worlds": 0, "model_forwards": 0, "gradient_backward_calls": 0,
            "new_weight_edits": 0, "native_invocations": 0,
            "new_backward_Bellman_bound_passes": len(etas),
            "old_LP_or_DP_sweeps_reexecuted": 0,
            "source_root_terminal_distribution_atoms": 2,
            "source_E6_saved_PMF_decodes": 1,
            "secondary_is_fresh_holdout": False, "population_quality_claim": False,
            "physical_compute_cost_in_NDU": False,
            "production_adoption": False, "all_input_and_control_after_pins_passed": True,
            "conditional_scope": [
                "original finite DAG and exact secondary normalization",
                "controlled T is conditional on complete canonical history",
                "terminal K is conditional on node/action and remains sufficient for that history",
                "independent policy randomization; no new reward-informative observation channel",
                "original mean/CVaR/calls budgets and root-relative J",
                "all-eta upper concerns full-state history class, not a constructed 159-weight actor"],
            "costs": {"binding_and_domain": binding_cost, "Bellman_and_verification": sweep_cost,
                      "input_after": after_cost},
            "environment": environment,
            "wall_seconds_before_result_serialization": time.perf_counter() - T0,
            "CPU_seconds_before_result_serialization": time.process_time() - C0,
            "process_CPU_seconds_before_result_serialization": time.process_time(),
            "max_RSS_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "artifacts_before_result": dict(FILES)}
        save("ARTIFACTS_BEFORE_RESULT.json", dict(FILES))
        identity = save("RESULT.json", summary)
        signal.alarm(0)
        close_journals()
        print(json.dumps({"status": summary["status"], "result": identity,
            "source_capacity_zero_verified": maximum_word == 0,
            "maximum_root_Q64_word": str(maximum_word), "counts": dict(COUNT),
            "wall_seconds_through_serialization": time.perf_counter() - T0,
            "CPU_seconds_through_serialization": time.process_time() - C0}, sort_keys=True), flush=True)
        return 0
    except BaseException as error:
        signal.alarm(0)
        signal.signal(signal.SIGXCPU, signal.SIG_IGN)
        error_text = traceback.format_exc()[-12000:]
        try:
            flush_block()
        except BaseException:
            pass
        try:
            partial = {key: value for key, value in STATE.items() if key != "upper"}
            if "upper" in STATE:
                partial["node_upper_Q64_words_partial"] = [
                    None if value is None else str(value) for value in STATE["upper"]]
            save("PARTIAL_POINT.private.json.gz", partial, compress=True)
        except BaseException:
            pass
        failure = {"schema": "hepta-secondary-capacity-all-eta-Q64-result-v1",
            "status": "failed", "global_capacity_gain_interval": None,
            "source_capacity_zero_verified": None,
            "strict_positive_capacity_witness_found": None,
            "error_type": type(error).__name__, "error": str(error)[:2000],
            "traceback": error_text, "counts": dict(COUNT),
            "inherited_q1_binding_counts": dict(q1.COUNT) if q1 is not None else None,
            "legacy_counts": dict(legacy.COUNTS) if legacy is not None else None,
            "completed_eta_ordinals": [item["ordinal"] for item in SUMMARIES],
            "completed_prefix_blocks": BLOCKS, "completed_prefix_artifacts": dict(FILES),
            "wall_seconds": time.perf_counter() - T0, "CPU_seconds": time.process_time() - C0,
            "no_automatic_retry": True,
            "hard_kill_may_have_no_failure_json_trusted_durable_terminal_required": True}
        try:
            identity = save("FAILED.json", failure)
            print(json.dumps({"status": "failed", "failure": identity}), flush=True)
        except BaseException:
            traceback.print_exc()
        close_journals()
        return 1

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--output", required=True)
    arguments = parser.parse_args()
    sys.exit(run(arguments.protocol, arguments.output))
