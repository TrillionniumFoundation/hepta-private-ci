"""One frozen exact transformation of a retained dual; no optimizer or policy execution."""
import argparse
from collections import Counter
from fractions import Fraction as F
import gzip
from hashlib import sha256
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import traceback
import zipfile

ZERO, ONE = F(0), F(1)
MAX_BITS = 65536
COUNTS = Counter()


def need(condition, message):
    if not condition:
        raise ValueError(message)


def checked(q):
    need(type(q) is F and max(abs(q.numerator).bit_length(), q.denominator.bit_length()) <= MAX_BITS,
         "rational bit limit")
    return q


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def read_pinned(path, expected):
    path = Path(path)
    need(path.is_file() and not path.is_symlink(), "regular pinned input")
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        need(before.st_size == expected["bytes"] <= 32 * 1024**2, "bounded input extent")
        raw = stream.read()
        after = os.fstat(stream.fileno())
    fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(fields(before) == fields(after) and pin(raw) == expected, "pinned stable input: " + path.name)
    return raw


def rat_bytes(q):
    checked(q)
    n, d = abs(q.numerator), q.denominator
    a = n.to_bytes(max(1, (n.bit_length() + 7) // 8), "big")
    b = d.to_bytes(max(1, (d.bit_length() + 7) // 8), "big")
    return struct.pack(">BII", int(q < 0), len(a), len(b)) + a + b


def record(q):
    raw = rat_bytes(q)
    scaled = q * (1 << 64)
    return {"negative": q < 0, "numerator_hex": format(abs(q.numerator), "x"),
            "denominator_hex": format(q.denominator, "x"), "sha256": sha256(raw).hexdigest(),
            "Q64": [scaled.numerator // scaled.denominator, -((-scaled.numerator) // scaled.denominator)],
            "display": float(q)}


def decode(ref, dictionary=None):
    row = ref if dictionary is None else dictionary[ref["sha256"]]
    need(type(row["negative"]) is bool, "rational sign")
    n, d = int(row["numerator_hex"], 16), int(row["denominator_hex"], 16)
    need(d > 0 and n >= 0 and math.gcd(n, d) == 1 and not (n == 0 and row["negative"]),
         "canonical rational")
    q = checked(F(-n if row["negative"] else n, d))
    actual = record(q)
    need(all(actual[key] == row[key] for key in ("negative", "numerator_hex", "denominator_hex")),
         "canonical rational digits")
    need(actual["sha256"] == ref["sha256"] and actual["Q64"] == ref["Q64"], "rational identity")
    return q


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


class Writer:
    def __init__(self, output, limits):
        self.output, self.limits, self.total = Path(output), limits, 0
        self.output.mkdir(mode=0o700, parents=True, exist_ok=False)

    def write(self, name, value, binary=False):
        need(Path(name).name == name, "output basename")
        raw = value if binary else encoded(value)
        need(len(raw) <= self.limits["per_file_bytes"] and
             self.total + len(raw) <= self.limits["total_output_bytes"], "output bound")
        path = self.output / name
        with path.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        fd = os.open(self.output, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        self.total += len(raw)
        return {"file": name, **pin(raw)}


class Reader:
    def __init__(self, raw):
        self.raw, self.position = raw, 0

    def take(self, length):
        need(0 <= length and self.position + length <= len(self.raw), "binary extent")
        value = self.raw[self.position:self.position + length]
        self.position += length
        return value

    def unpack(self, fmt):
        return struct.unpack(fmt, self.take(struct.calcsize(fmt)))

    def rational(self):
        sign, nl, dl = self.unpack(">BII")
        need(sign in (0, 1) and 1 <= nl <= 8192 and 1 <= dl <= 8192, "rational widths")
        a, b = self.take(nl), self.take(dl)
        need((nl == 1 or a[0] != 0) and b[0] != 0, "minimal binary integer")
        n, d = int.from_bytes(a, "big"), int.from_bytes(b, "big")
        need(d > 0 and math.gcd(n, d) == 1 and not (sign and n == 0), "canonical binary rational")
        return checked(F(-n if sign else n, d))

    def end(self):
        need(self.position == len(self.raw), "no binary trailer")


def read_matrix(raw):
    reader = Reader(raw)
    magic = b"HEPTA-JOINT-ETA1-LP-V1\0"
    need(reader.take(len(magic)) == magic, "retained matrix schema")
    n, tau, neq, nub = reader.unpack(">4I")
    need((n, tau, neq, nub) == (1469, 1468, 401, 39), "retained matrix size")
    groups = []
    for count in (neq, nub):
        rows = []
        for _ in range(count):
            length, = reader.unpack(">I")
            need(1 <= length <= 100, "row label length")
            label, rhs = reader.take(length).decode("ascii"), reader.rational()
            size, = reader.unpack(">I")
            need(size <= n, "sparse row length")
            row, previous = {}, -1
            for _ in range(size):
                column, = reader.unpack(">I")
                need(previous < column < n, "sorted unique column")
                coefficient = reader.rational()
                need(coefficient != 0, "no explicit zero coefficient")
                row[column], previous = coefficient, column
            rows.append((label, row, rhs))
        need(len({row[0] for row in rows}) == count, "unique row labels")
        groups.append(rows)
    reader.end()
    COUNTS["retained_matrix_binary_decodes"] += 1
    return n, tau, groups[0], groups[1]


def support_data(raw, protocol):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        need(len(archive.namelist()) == len(set(archive.namelist())), "support archive unique names")
        body = archive.read("MANIFEST.json")
        need(pin(body) == protocol["support_manifest"], "support member manifest")
        manifest = json.loads(body)["files"]
        answer = {}
        for name in ("CLOSURE_LAYOUT.private.json", "world.json.gz"):
            need(archive.getinfo(name).file_size <= 4 * 1024**2, "bounded support member")
            body = archive.read(name)
            need(pin(body) == {k: manifest[name][k] for k in ("bytes", "sha256")}, "support member identity")
            answer[name] = json.loads(gzip.decompress(body) if name.endswith(".gz") else body)
    return answer["CLOSURE_LAYOUT.private.json"], answer["world.json.gz"]


def potential_data(raw, protocol):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        expected = protocol["potential_members"]
        need(len(names) == len(set(names)) and set(names) == set(expected) | {"ORIGINAL_FILE_MANIFEST.json"},
             "potential archive member domain")
        need(json.loads(archive.read("ORIGINAL_FILE_MANIFEST.json")) == expected, "potential manifest identity")
        values = {}
        for name, expected_pin in expected.items():
            need(archive.getinfo(name).file_size == expected_pin["bytes"], "potential member extent")
            body = archive.read(name)
            need(pin(body) == expected_pin, "potential member identity")
            values[name] = json.loads(body)
    return values


def prepare(raw, protocol):
    q1 = json.loads(raw["Q1_RESULT.json"])
    qdict = json.loads(raw["Q1_FRACTIONS.private.json"])["fractions"]
    dual = json.loads(raw["U11_EXACT_DUAL.json"])
    q = lambda ref: decode(ref, qdict)
    need(q1["experiment_completed"] and q1["eta_pair"] == [1, 1] and dual == q1["U11_dual"] and dual["verified"],
         "complete original fixed-eta dual")
    need({k: q1["matrices"]["U11"]["identity"][k] for k in ("bytes", "sha256")} == protocol["inputs"]["U11_MATRIX.private.bin"],
         "original matrix pin binding")
    root_audit = json.loads(raw["Q1_ROOT_AUDIT.private.json"])
    screen_audit = json.loads(raw["ALL_ETA_ROOT_AUDIT.json"])
    need(root_audit["passed"] and root_audit["original_result"] == protocol["inputs"]["Q1_RESULT.json"],
         "original independent matrix audit binding")
    need(screen_audit["passed"] and screen_audit["screen"] == protocol["inputs"]["ALL_ETA_SCREEN.json"],
         "original independent primary screen binding")
    layout, world = support_data(raw["SUPPORT_INPUT.private.zip"], protocol)
    saved = potential_data(raw["POTENTIAL_Q1.private.zip"], protocol)
    potential, pdict = saved["RESULT.json"], saved["FRACTIONS.private.json"]["fractions"]
    pq = lambda ref: decode(ref, pdict)
    need(potential["status"] == "completed_exact_diagnostic" and potential["outcome"] == "counterexample_found",
         "saved potential diagnostic status")
    need(potential["input_archive"] == protocol["inputs"]["SUPPORT_INPUT.private.zip"], "potential original support binding")
    need(q1["input_identities"]["potential"] == protocol["inputs"]["POTENTIAL_Q1.private.zip"], "original potential input binding")
    nodes, rho = layout["nodes"], []
    need(len(nodes) == len(potential["nodes"]) == len(potential["terminal_coefficients"]) == 396, "complete node domain")
    probabilities, fees = [], []
    independent = world["raw_laws"]["independent"]["posterior"]
    for i, (node, saved_node, terminal) in enumerate(zip(nodes, potential["nodes"], potential["terminal_coefficients"])):
        fee, state = F(node["fee"]), node["state"]
        need(saved_node["node"] == terminal["node"] == i and saved_node["state"] == state and
             F(saved_node["fee"]) == fee == pq(terminal["fee"]) and saved_node["tick"] == node["tick"],
             "original node/fee identity")
        need(node["legal"] == sorted(set(node["legal"])) and set(node["legal"]) <= set(range(6)), "legal action order")
        probability = F(float(independent[state]))
        need(0 <= probability <= 1 and probability == pq(terminal["positive_secondary"]), "original law posterior binding")
        need(terminal["calls_if_terminal"] == node["tick"] + 1 and 0 <= node["tick"] <= 6 and fee >= 0, "terminal fee/tick")
        value = pq(saved_node["rho"])
        need(value > 0, "strictly positive saved potential")
        rho.append(value)
        probabilities.append(probability)
        fees.append(fee)
    need(rho[0] == 1, "root potential")
    defects = [row for row in potential["aggregate_edge_checks"] if not row["equal_exactly"]]
    expected = [(72, 1, 167), (84, 1, 202), (96, 1, 238), (109, 1, 272), (123, 1, 312)]
    need([(r["parent"], r["action"], r["child"]) for r in defects] == expected, "fixed five defects")
    g = {}
    for row in defects:
        u, action, v = row["parent"], row["action"], row["child"]
        value = pq(row["residual"])
        need(value > 0 and nodes[u]["tick"] == 5 and nodes[v]["tick"] == 6 and nodes[v]["legal"] == [0, 4, 5],
             "positive terminal defect extent")
        need(nodes[v]["edges"] == {} and action in nodes[u]["legal"] and
             value == rho[v] * pq(row["primary_probability"]) - rho[u] * pq(row["secondary_probability"]),
             "saved residual identity")
        g[v] = value
    cols = [(i, action) for i, node in enumerate(nodes) for action in sorted(node["legal"])]
    zkeys = [(v, action) for v in g for action in (0, 4, 5)]
    need(len(cols) == 1453 and len(zkeys) == 15, "original variable domain")
    n, tau, eq, ub = read_matrix(raw["U11_MATRIX.private.bin"])
    labels = {label: i for i, (label, _, _) in enumerate(ub)}
    mass = labels["proved_nonnegative_mass_at_most8"]
    need(ub[mass][1] == {i: ONE for i in range(tau)} and ub[mass][2] == 8, "all-nonnegative-variable mass certificate")
    y, weights = list(map(q, dual["equality_duals"])), list(map(q, dual["inequality_duals"]))
    need(len(y) == len(eq) and len(weights) == len(ub) and min(weights) >= 0, "retained dual domain")
    slacks, objective = [ZERO] * n, ZERO
    for weight, (_, row, rhs) in list(zip(y, eq)) + list(zip(weights, ub)):
        objective = checked(objective + weight * rhs)
        for j, coefficient in row.items():
            slacks[j] = checked(slacks[j] + weight * coefficient)
    need(slacks[tau] == 1 and min(slacks[:tau]) >= 0 and objective == q(dual["bound"]), "retained exact dual revalidation")
    need(min(slacks[:tau]) == q(dual["minimum_nonnegative_column_after"]), "original minimum column")
    COUNTS["retained_base_dual_column_checks"] += n
    w_r, w_g = weights[labels["risk_budget_1"]], weights[labels["fixed_hinge_gain_1"]]
    need(weights[labels["fixed_hinge_gain_0"]] + w_g == 1, "free tau exact normalization")
    c, k = checked(20 * w_r + 5 * w_g), checked(w_r + w_g / 4)
    # h and reward are local terminal coefficients, never a policy PMF or rollout.
    def coefficients(eta):
        hinge, rewards = [], []
        for u, action in cols:
            fee, p = fees[u], probabilities[u]
            if action in (1, 2, 3):
                h, reward = ZERO, ZERO
            elif action == 0:
                h, reward = max(fee - eta, ZERO), -fee
            else:
                need(action in (4, 5), "terminal action")
                win = 1 - p if action == 4 else p
                h = checked(win * max(fee - 1 - eta, ZERO) + (1 - win) * max(fee + 1 - eta, ZERO))
                reward = checked(win * (1 - fee) + (1 - win) * (-1 - fee))
            hinge.append(h)
            rewards.append(reward)
        COUNTS["local_terminal_coefficient_columns"] += len(cols)
        return hinge, rewards
    h1, rewards = coefficients(ONE)
    index = {col: i for i, col in enumerate(cols)}
    multipliers = [rho[u] for u, _ in cols] + [-g[u] for u, _ in zkeys]
    local_column = list(range(len(cols))) + [index[key] for key in zkeys]
    for j, (scale, local) in enumerate(zip(multipliers, local_column)):
        h, reward = h1[local], rewards[local]
        expected_rows = {"mean_budget_1": -scale * reward,
                         "risk_budget_1": 20 * scale * h,
                         "call_budget_1": scale,
                         "fixed_hinge_gain_1": -scale * reward + 5 * scale * h + scale / 100}
        for label, coefficient in expected_rows.items():
            need(ub[labels[label]][1].get(j, ZERO) == coefficient, "original terminal matrix coefficient: " + label)
    need(ub[labels["risk_budget_1"]][2] == q(q1["baselines"][1]["E6_budgets"]["CVaR"]) - 1 and
         ub[labels["fixed_hinge_gain_1"]][2] == -q(q1["baselines"][1]["root_SUBMIT0"]["J"]) - F(1, 4),
         "secondary eta RHS contract")
    COUNTS["original_secondary_coefficient_bindings"] += 4 * tau
    screen, old = json.loads(raw["ALL_ETA_SCREEN.json"]), json.loads(raw["ETA_RESULTS.json"])
    need(screen["completed"] and screen["retained_primary_ordinals"] == [184] and len(screen["rows"]) == 276,
         "completed primary eta reduction")
    need(screen["input_pins"]["eta_results"] == protocol["inputs"]["ETA_RESULTS.json"] and
         screen["input_pins"]["q1_result"] == protocol["inputs"]["Q1_RESULT.json"] and
         screen["input_pins"]["support_archive"] == protocol["inputs"]["SUPPORT_INPUT.private.zip"], "screen source bindings")
    baseline = q(q1["baselines"][0]["root_SUBMIT0"]["J"])
    risk = q(q1["baselines"][1]["E6_budgets"]["CVaR"])
    need(baseline == decode(screen["primary_baseline_J"]) and risk == decode(screen["secondary_risk_cap"]), "screen baselines")
    etas = sorted({fee + delta for fee in fees for delta in (-1, 0, 1)})
    need(len(etas) == len(old["rows"]) == 276, "finite full loss support")
    for ordinal, (eta, row, old_row) in enumerate(zip(etas, screen["rows"], old["rows"])):
        need(ordinal == row["ordinal"] == old_row["ordinal"] and eta == F(row["eta"]) == F(old_row["eta"]), "eta source identity")
        need(row["original_upper"] == old_row["rigorous_upper"], "all original upper references")
        need((row["classification"] == "retained_primary_eta") == (ordinal == 184), "primary necessary screen")
    selected = [(i, t) for i, t in enumerate(etas) if t <= risk]
    need(len(selected) == 192 and etas[184] == 1 and
         [{"ordinal": i, "eta": str(t)} for i, t in selected] == screen["secondary_eta_grid_after_exact_risk_bound"],
         "complete secondary support after risk cap")
    primary_upper = checked(F(old["rows"][184]["rigorous_upper"]["Q64"][1], 1 << 64) - baseline)
    need(primary_upper == q(q1["inherited_primary_gain_upper"]) and primary_upper >= 0, "inherited primary upper")
    COUNTS["original_eta_source_bindings"] += 276
    return {"slacks": slacks, "tau": tau, "c": c, "k": k, "objective": objective,
            "h1": h1, "coefficients": coefficients, "multipliers": multipliers,
            "local_column": local_column, "selected": selected, "primary_upper": primary_upper,
            "existing_U11_upper": q(q1["fixed_eta_joint_upper"]), "mass_weight": weights[mass],
            "secondary_risk_dual": w_r, "secondary_gain_dual": w_g}


def verify_columns(values, tau):
    need(len(values) == tau + 1 and values[tau] == 1, "free tau column remains exact")
    digest = sha256(b"HEPTA-PARAMETRIC-DUAL-COLUMNS-V1\0")
    for j, value in enumerate(values):
        checked(value)
        need(value >= 0 if j < tau else value == 1, "all transformed dual columns")
        digest.update(struct.pack(">I", j))
        digest.update(rat_bytes(value))
    COUNTS["transformed_nonnegative_column_checks"] += tau
    COUNTS["transformed_free_tau_checks"] += 1
    return digest.hexdigest()


def execute(args, protocol, protocol_raw):
    writer = Writer(args.output, protocol["resources"])
    start_cpu, start_wall = time.process_time(), time.monotonic()
    result = {"schema": "hepta-secondary-eta-retained-dual-screen-v1", "completed": False,
              "protocol": pin(protocol_raw), "source": protocol["source"],
              "inputs": protocol["inputs"], "point_certificates": [], "interval_certificates": [],
              "new_LPs": 0, "new_DPs": 0, "new_policy_PMFS": 0, "new_candidates": 0,
              "new_model_calls": 0, "new_worlds": 0, "new_rng_calls": 0, "native_calls": 0,
              "VaR_tail_constraints_applied": False, "input_mutation_not_performed": True,
              "input_identity_recheck_completed": False, "input_files_unchanged_verified": False,
              "production_adoption": False,
              "scope": "Exact upper certificates on the one exposed source graph. Primary eta=1 follows the separately audited inherited screen; all secondary eta at or below its risk cap are covered. No positive lower-bound candidate is constructed."}

    def timeout(signum, frame):
        raise TimeoutError("frozen exact dual screening resource limit")

    try:
        need(not sys.flags.optimize, "normal Python mode")
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        limits = protocol["resources"]
        resource.setrlimit(resource.RLIMIT_AS, (limits["address_space_bytes"], limits["address_space_bytes"]))
        resource.setrlimit(resource.RLIMIT_CPU, (limits["CPU_soft_seconds"], limits["CPU_hard_seconds"]))
        resource.setrlimit(resource.RLIMIT_FSIZE, (limits["per_file_bytes"], limits["per_file_bytes"]))
        signal.signal(signal.SIGALRM, timeout)
        signal.signal(signal.SIGXCPU, timeout)
        signal.alarm(limits["wall_seconds"])
        writer.write("PROTOCOL.json", protocol_raw, binary=True)
        raw = {name: read_pinned(Path(args.input_dir) / name, expected) for name, expected in protocol["inputs"].items()}
        COUNTS["input_identities_before"] += len(raw)
        context = prepare(raw, protocol)
        del raw
        tau = context["tau"]
        multipliers = [checked(context["c"] * v) for v in context["multipliers"]]
        original = context["slacks"]
        selected = context["selected"]
        need([(i, str(t)) for i, t in selected] == [(row["ordinal"], row["eta"]) for row in protocol["secondary_grid"]],
             "exact predeclared eta order")
        interval_definitions = protocol["intervals"]
        endpoint_ordinals = {v for pair in interval_definitions for v in (pair["lo_ordinal"], pair["hi_ordinal"])}
        need(endpoint_ordinals == {0, 183, 184, 185, 191}, "fixed interval endpoints")
        base_metadata = {name: record(context[name]) for name in
                         ("objective", "c", "k", "primary_upper", "existing_U11_upper", "mass_weight",
                          "secondary_risk_dual", "secondary_gain_dual")}
        base_metadata["raw_dual_rhs_not_substituted_by_a_clipped_bound"] = True
        base_metadata["counts"] = dict(COUNTS)
        writer.write("BOUND_INPUTS.json", base_metadata)
        result["bound_inputs"] = base_metadata
        endpoints, point_values, categories = {}, {}, Counter()
        for ordinal, eta in selected:
            hinge, _ = context["coefficients"](eta)
            delta = [checked(a - b) for a, b in zip(hinge, context["h1"])]
            before = [checked(original[j] + multipliers[j] * delta[context["local_column"][j]]) for j in range(tau)]
            worst = min(range(tau), key=lambda j: before[j])
            repair = max(ZERO, -before[worst])
            after = [checked(value + repair) for value in before] + [original[tau]]
            digest = verify_columns(after, tau)
            need(context["mass_weight"] + repair >= 0, "nonnegative amended mass dual")
            rhs_before = checked(context["objective"] - context["k"] * (eta - 1))
            certified = checked(rhs_before + 8 * repair)
            final_upper = min(certified, context["primary_upper"])
            if final_upper <= 0:
                category = "excluded_no_strict_common_gain"
            elif final_upper <= context["existing_U11_upper"]:
                category = "covered_by_existing_U11_upper"
            else:
                category = "retained_above_existing_U11_upper"
            if eta == 1:
                need(repair == 0 and certified == context["objective"] and
                     final_upper == context["existing_U11_upper"], "eta1 exact identity control")
            if ordinal in endpoint_ordinals:
                endpoints[ordinal] = before
            point_values[ordinal] = (eta, final_upper, repair)
            categories[category] += 1
            row = {"ordinal": ordinal, "eta": str(eta), "eta_exact": record(eta),
                   "original_eta_pointer": "/rows/" + str(ordinal),
                   "worst_column_before_additional_mass_repair": worst,
                   "minimum_column_before_additional_mass_repair": record(before[worst]),
                   "minimum_column_after_additional_mass_repair": record(min(after[:tau])),
                   "additional_mass_dual": record(repair), "additional_upper_cost": record(8 * repair),
                   "retained_dual_rhs_with_eta_change_before_repair": record(rhs_before),
                   "certified_parametric_dual_upper": record(certified),
                   "primary_upper_sha256": base_metadata["primary_upper"]["sha256"],
                   "joint_fixed_eta_upper": record(final_upper),
                   "nonnegative_columns_checked": tau, "free_tau_column": 1,
                   "verified_full_column_digest": digest, "classification": category,
                   "improves_inherited_primary_upper": final_upper < context["primary_upper"],
                   "negative_upper_not_clipped_per_eta": True}
            receipt = writer.write("ETA_%04d.json" % ordinal, row)
            result["point_certificates"].append({"ordinal": ordinal, "eta": str(eta), "classification": category, **receipt})
            COUNTS["completed_point_certificates"] += 1
        need(len(point_values) == 192 and set(endpoints) == endpoint_ordinals, "complete frozen point grid")
        for definition in interval_definitions:
            lo_index, hi_index = definition["lo_ordinal"], definition["hi_ordinal"]
            lo, hi = point_values[lo_index][0], point_values[hi_index][0]
            need(lo <= hi, "interval ordering")
            # x multipliers are nonnegative, z multipliers nonpositive. Hinge is nonincreasing.
            worst_slack = [endpoints[hi_index][j] if j < 1453 else endpoints[lo_index][j] for j in range(tau)]
            need(all(v >= 0 for v in multipliers[:1453]) and all(v <= 0 for v in multipliers[1453:]),
                 "interval monotonic coefficient signs")
            worst = min(range(tau), key=lambda j: worst_slack[j])
            repair = max(ZERO, -worst_slack[worst])
            checked_columns = [checked(value + repair) for value in worst_slack] + [original[tau]]
            digest = verify_columns(checked_columns, tau)
            upper = checked(context["objective"] - context["k"] * (lo - 1) + 8 * repair)
            final_upper = min(upper, context["primary_upper"])
            covered = [i for i, (t, _, _) in point_values.items() if lo <= t <= hi]
            need(covered == list(range(lo_index, hi_index + 1)), "interval covers exact frozen ordinal range")
            need(all(point_values[i][1] <= final_upper and point_values[i][2] <= repair for i in covered),
                 "coarser interval upper covers every saved point certificate")
            row = {"label": definition["label"], "lo": str(lo), "hi": str(hi),
                   "covered_point_ordinals": covered, "valid_for_entire_continuous_interval": True,
                   "worst_lower_envelope_column": worst, "minimum_lower_envelope_column": record(worst_slack[worst]),
                   "additional_mass_dual": record(repair), "certified_interval_dual_upper": record(upper),
                   "joint_interval_upper": record(final_upper), "nonnegative_columns_checked": tau,
                   "free_tau_column": 1, "verified_lower_envelope_digest": digest,
                   "point_certificate_domination_checked": True}
            receipt = writer.write("INTERVAL_" + definition["label"] + ".json", row)
            result["interval_certificates"].append({"label": definition["label"], **receipt})
            COUNTS["completed_interval_certificates"] += 1
        # Re-read original files, not cached bytes, before publishing any complete all-eta bound.
        result["input_identities_after"] = {}
        for name, expected in protocol["inputs"].items():
            after_pin = pin(read_pinned(Path(args.input_dir) / name, expected))
            result["input_identities_after"][name] = after_pin
            COUNTS["input_identities_after"] += 1
        need(result["input_identities_after"] == protocol["inputs"], "all original input identities unchanged")
        result["input_identity_recheck_completed"] = True
        result["input_files_unchanged_verified"] = True
        maximum = max(value[1] for value in point_values.values())
        upper = max(ZERO, maximum)
        result["classifications"] = dict(categories)
        result["maximizing_upper_ordinals"] = [i for i, value in point_values.items() if value[1] == maximum]
        result["full_true_CVaR_common_gain_lower"] = record(ZERO)
        result["full_true_CVaR_common_gain_upper"] = record(upper)
        result["full_true_CVaR_common_gain_gap"] = record(upper)
        result["all_positive_gain_candidates_covered"] = True
        result["exact_zero_optimum_proved"] = upper == 0
        result["all_eta_gap_no_larger_than_existing_U11"] = upper <= context["existing_U11_upper"]
        result["open_pairs_above_existing_U11"] = [i for i, value in point_values.items() if value[1] > context["existing_U11_upper"]]
        result["certification_dependencies"] = ["separately audited inherited primary all-eta necessary screen",
            "same original public-state/fee Markov information contract",
            "five exact terminal defects retained in U11 outer relaxation",
            "proved nonnegative x/z total mass at most eight", "original own-law SUBMIT0 feasible zero-gain reference"]
        need(COUNTS["completed_point_certificates"] == 192 and COUNTS["completed_interval_certificates"] == 3 and
             COUNTS["transformed_nonnegative_column_checks"] == 195 * 1468 and COUNTS["transformed_free_tau_checks"] == 195,
             "frozen complete certificate counts")
        result["completed"] = True
    except BaseException as error:
        result["failure"] = {"type": type(error).__name__, "message": str(error)}
        traceback.print_exc()
    finally:
        signal.alarm(0)
        result["counts"] = dict(COUNTS)
        result["CPU_seconds"] = time.process_time() - start_cpu
        result["wall_seconds_before_final_writes"] = time.monotonic() - start_wall
        result["max_RSS_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result["python_version"] = sys.version
        result["affinity"] = sorted(os.sched_getaffinity(0))
        result["optimizer_or_model_packages_imported"] = any(name in sys.modules for name in ("numpy", "scipy", "torch", "highspy"))
        receipt = writer.write("RESULT.json", result)
        artifacts = {p.name: pin(p.read_bytes()) for p in sorted(writer.output.iterdir()) if p.is_file()}
        writer.write("ARTIFACTS.json", {"files": artifacts, "original_execution_bytes": True})
        print(json.dumps({"completed": result["completed"], "result": receipt, "counts": result["counts"],
                          "classifications": result.get("classifications"), "failure": result.get("failure")}, sort_keys=True), flush=True)
    return 0 if result["completed"] else 1


def main():
    parser = argparse.ArgumentParser()
    for name in ("protocol", "protocol-sha256", "input-dir", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    protocol_raw = Path(args.protocol).read_bytes()
    need(sha256(protocol_raw).hexdigest() == args.protocol_sha256, "explicit frozen protocol hash")
    protocol = json.loads(protocol_raw)
    need(protocol["schema"] == "hepta-secondary-eta-retained-dual-protocol-v1", "protocol schema")
    read_pinned(Path(__file__), protocol["source"])
    return execute(args, protocol, protocol_raw)


if __name__ == "__main__":
    raise SystemExit(main())
