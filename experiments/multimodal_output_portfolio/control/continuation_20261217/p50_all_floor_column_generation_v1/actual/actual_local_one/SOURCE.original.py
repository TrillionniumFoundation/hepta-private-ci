"""Prepared P50 all-floor exact column generator. No model, exp/log or source imports."""
import errno
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
from fractions import Fraction as F

SCHEMA = "hepta.fixed677d.p50-all-floor-column-generation.v1"
CURRENT = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
FLOOR_CENTER = "95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
D, GRID = 3377596642099200000, 1 << 192
H, S = 1024 * D, 1 << 202
DOMAINS = ("public_history", "actor_feature")
LIMITS = {
    "pricing_total": 128, "pivot_total": 512, "new_columns_total": 128,
    "checked_fraction_results_total": 2000000, "root_fraction_bits": 1024,
    "global_fraction_bits": 4096, "temporary_integer_bits": 8192,
    "active_cpu_seconds": 140, "cpu_soft_seconds": 150, "cpu_hard_seconds": 151,
    "active_wall_seconds": 170, "alarm_seconds": 175, "outer_wall_seconds": 180,
    "address_space_bytes": 268435456, "file_bytes": 4194304,
    "total_output_bytes": 16777216, "nofile": 32, "affinity_cpus": 1, "nice_min": 15,
}
START, CPU_START = time.monotonic(), time.process_time()
OPS, CHECKS = 0, 0
COUNTERS = {"pricing_admission_attempts": 0, "pricing_verified_saved": 0,
            "pivot_admission_attempts": 0, "pivots_verified_saved": 0, "new_columns": 0}


class Unknown(Exception):
    pass


class Invalid(Exception):
    pass


def need(condition, label):
    global CHECKS
    CHECKS += 1
    if not condition:
        raise Invalid(label)


def clock():
    if time.monotonic() - START >= LIMITS["active_wall_seconds"]:
        raise Unknown("active_wall_limit")
    if time.process_time() - CPU_START >= LIMITS["active_cpu_seconds"]:
        raise Unknown("active_cpu_limit")


def tick():
    global OPS
    OPS += 1
    if OPS > LIMITS["checked_fraction_results_total"]:
        raise Unknown("checked_fraction_result_limit")
    if OPS % 128 == 0:
        clock()


def checked(value, bits=None):
    tick()
    bound = LIMITS["root_fraction_bits"] if bits is None else bits
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > bound:
        raise Unknown("normalized_fraction_bits")
    return value


def temporary(*sizes):
    if max(sizes, default=0) > LIMITS["temporary_integer_bits"]:
        raise Unknown("temporary_integer_bits")


def add(a, b, bits=None):
    temporary(abs(a.numerator).bit_length() + b.denominator.bit_length() + 1,
              abs(b.numerator).bit_length() + a.denominator.bit_length() + 1,
              a.denominator.bit_length() + b.denominator.bit_length())
    return checked(a + b, bits)


def sub(a, b, bits=None):
    return add(a, -b, bits)


def mul(a, b, bits=None):
    temporary(abs(a.numerator).bit_length() + abs(b.numerator).bit_length(),
              a.denominator.bit_length() + b.denominator.bit_length())
    return checked(a * b, bits)


def div(a, b, bits=None):
    need(b != 0, "nonzero divisor")
    temporary(abs(a.numerator).bit_length() + b.denominator.bit_length(),
              a.denominator.bit_length() + abs(b.numerator).bit_length())
    return checked(a / b, bits)


def total(values, bits=None):
    out = F(0)
    for value in values:
        out = add(out, value, bits)
    return out


def dot(a, b, bits=None):
    need(len(a) == len(b), "dot dimensions")
    return total((mul(x, y, bits) for x, y in zip(a, b)), bits)


def rational(value):
    need(type(value) is list and len(value) == 2, "rational pair")
    n, d = value
    need(type(n) is str and type(d) is str and 0 < len(n) <= 1300
         and 0 < len(d) <= 1300, "bounded rational strings")
    ni, di = int(n), int(d)
    need(str(ni) == n and str(di) == d and di > 0, "canonical integer spelling")
    q = checked(F(ni, di))
    need(q.numerator == ni and q.denominator == di, "reduced rational")
    return q


def wire(value):
    if isinstance(value, F):
        return [str(value.numerator), str(value.denominator)]
    if isinstance(value, dict):
        return {str(k): wire(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [wire(v) for v in value]
    return value


def encoded(value):
    return (json.dumps(wire(value), sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stat_key(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size,
            st.st_mtime_ns, st.st_ctime_ns)


def read_fixed(path, expected_sha, expected_size=None, cap=4194304):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
             "regular single-link input")
        need(0 <= before.st_size <= cap and
             (expected_size is None or before.st_size == expected_size), "input length")
        parts, remaining = [], before.st_size
        while remaining:
            chunk = os.read(fd, min(65536, remaining))
            need(bool(chunk), "complete input read")
            parts.append(chunk)
            remaining -= len(chunk)
        need(os.read(fd, 1) == b"", "no input suffix")
        raw = b"".join(parts)
        need(stat_key(before) == stat_key(os.fstat(fd)), "same fd seven-stat after read")
        need(sha(raw) == expected_sha, "complete input SHA256")
        return raw
    finally:
        os.close(fd)


class Output:
    def __init__(self, path, caps):
        self.root, self.caps, self.meta = Path(path), caps, {}
        self.root.mkdir(mode=0o700)
        self.total = 0
        self.stream_tails = {}

    def put(self, name, raw, final=False):
        need(name in self.caps and "/" not in name, "output exact namespace")
        need(name not in self.meta, "create-only output")
        reserve = 0 if final else 327680
        if len(raw) > self.caps[name] or self.total + len(raw) > LIMITS["total_output_bytes"] - reserve:
            raise Unknown("output_byte_limit")
        with (self.root / name).open("xb") as handle:
            handle.write(raw)
        self.total += len(raw)
        self.meta[name] = {"bytes": len(raw), "sha256": sha(raw),
                           "computed_git_object": hashlib.sha1(
                               b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}

    def json(self, name, value, final=False):
        self.put(name, encoded(value), final)

    def event(self, name, value):
        raw = encoded(value)
        previous = self.meta[name]["bytes"]
        if previous + len(raw) > self.caps[name] or self.total + len(raw) > LIMITS["total_output_bytes"] - 327680:
            raise Unknown("event_byte_limit")
        with (self.root / name).open("ab") as handle:
            handle.write(raw)
        self.total += len(raw)
        self.meta[name]["bytes"] += len(raw)
        self.meta[name]["sha256"] = None
        self.meta[name]["computed_git_object"] = None

    def seal_streams(self):
        actual_names = {p.name for p in self.root.iterdir()}
        if actual_names != set(self.meta):
            raise Unknown("unaccounted_output_prefix")
        for name in ("QUERIES.jsonl", "PIVOTS.jsonl"):
            if name not in self.meta:
                continue
            fd = os.open(self.root / name, os.O_RDONLY | os.O_NOFOLLOW)
            digest = hashlib.sha256()
            try:
                before = os.fstat(fd)
                need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "regular own stream")
                if before.st_size > self.caps[name]:
                    raise Unknown("actual_stream_cap")
                git_digest = hashlib.sha1(b"blob "+str(before.st_size).encode()+b"\0")
                actual, tail = 0, b""
                while True:
                    chunk = os.read(fd, 65536)
                    if not chunk:
                        break
                    actual += len(chunk)
                    if actual > self.caps[name]:
                        raise Unknown("actual_stream_cap")
                    digest.update(chunk)
                    git_digest.update(chunk)
                    tail = chunk[-1:]
                need(actual == before.st_size and stat_key(before) == stat_key(os.fstat(fd)),
                     "stream actual bytes and same-fd seven-stat")
            finally:
                os.close(fd)
            self.meta[name]["bytes"] = actual
            self.meta[name]["sha256"] = digest.hexdigest()
            self.meta[name]["computed_git_object"] = git_digest.hexdigest()
            self.stream_tails[name] = {"ends_at_record_boundary": actual == 0 or tail == b"\n"}
            if actual and tail != b"\n":
                raise Unknown("incomplete_jsonl_record")
        self.total = sum(v["bytes"] for v in self.meta.values())
        if self.total > LIMITS["total_output_bytes"]:
            raise Unknown("actual_total_output_cap")


def row(terms, rhs, kind):
    return {"terms": sorted(terms), "rhs": F(rhs), "kind": kind}


def row_key(item):
    return (tuple((j, q.numerator, q.denominator) for j, q in item["terms"]),
            item["rhs"].numerator, item["rhs"].denominator)


def row_value(item, x):
    return total(mul(q, x[j]) for j, q in item["terms"])


def matrix_rows(context, pairs):
    eq, minimum, caps, ordered = [], [], [], []
    for h in range(9):
        terms = [(5*h+i, F(1)) for i in range(5)]
        if h:
            terms.append(((h-1)//2, F(-1, 2)))
        eq.append(row(terms, 0 if h else 1, "flow"))
    for minus, plus in pairs:
        for i in range(5):
            eq.append(row([(5*minus+i, F(-1)), (5*plus+i, F(1))], 0, "alias"))
    for h in range(9):
        for i in range(5):
            t = [(5*h+i, F(1))]
            if h:
                t.append(((h-1)//2, F(-1, 32)))
            minimum.append(row(t, 0 if h else F(1, 16), "minimum"))
            t = [(5*h+i, F(-1))]
            if h:
                t.append(((h-1)//2, F(10, 32)))
            caps.append(row(t, 0 if h else F(-10, 16), "cap"))
        for i in range(5):
            for j in range(5):
                if i == j:
                    continue
                t = [(5*h+i, F(-2)), (5*h+j, F(-1))]
                if h:
                    t.append(((h-1)//2, F(22, 32)))
                ordered.append(row(t, 0 if h else F(-22, 16), "pair"))
    return eq, minimum, caps, ordered


def localize(item, context):
    terms = []
    for entry in item["terms"]:
        need(type(entry) is list and len(entry) == 3, "matrix term")
        j, n, d = entry
        need(type(j) is int and 45*context <= j < 45*(context+1), "single-root row")
        terms.append((j-45*context, rational([n, d])))
    need(len({j for j, _ in terms}) == len(terms), "unique nonzero row columns")
    need(all(q != 0 for _, q in terms), "nonzero stored terms")
    return row(terms, rational(item["rhs"]), item["kind"])


def p_counts(counts):
    return (len(counts) == 5 and all(type(x) is int and 1 <= x <= 10 for x in counts)
            and sum(counts) == 16
            and all(2*counts[i]+counts[j] <= 22 for i in range(5) for j in range(5) if i != j))


def occupancy(counts):
    need(len(counts) == 9 and all(p_counts(r) for r in counts), "nine P count tables")
    x = [F(0)] * 45
    for i in range(5):
        x[i] = F(counts[0][i], 16)
    for h in range(1, 9):
        reach = div(x[(h-1)//2], F(2))
        for i in range(5):
            x[5*h+i] = mul(reach, F(counts[h][i], 16))
    return x


def counts_from(x):
    out = []
    for h in range(9):
        reach = F(1) if h == 0 else div(x[(h-1)//2], F(2))
        need(reach > 0, "strictly positive saved reach")
        words = [div(mul(F(16), x[5*h+i]), reach) for i in range(5)]
        need(all(q.denominator == 1 for q in words), "saved D16 integers")
        out.append([q.numerator for q in words])
    need(all(p_counts(r) for r in out), "saved baseline lies in P")
    need(occupancy(out) == x, "exact baseline occupancy reconstruction")
    return out


def verify_local_primal(block, x):
    need(len(x) == 45 and all(q >= 0 for q in x), "45 nonnegative occupancies")
    for r in block["E"]:
        need(row_value(r, x) == r["rhs"], "all flow/alias rows")
    for r in block["F"]:
        need(row_value(r, x) >= r["rhs"], "all 270 local P rows")


def column(block, counts, identifier):
    x = occupancy(counts)
    verify_local_primal(block, x)
    q = [dot(values, x) for values in block["Q"]]
    lo, hi = dot(block["lower"], x), dot(block["upper"], x)
    need(0 < lo <= hi <= 1 and all(0 <= v <= 1 for v in q), "bounded whole-policy column")
    need((mul(lo, F(S))).denominator == 1 and
         all(mul(v, F(H)).denominator == 1 for v in q), "column coefficient lattices")
    return {"id": identifier, "kind": "policy", "counts": counts, "occupancy": x,
            "a": [F(1)] + q, "cost": lo, "upper_cost": hi}


def admission(raw, out):
    prior_manifest = json.loads(raw["prior_manifest"])
    need(prior_manifest["manifest_excludes_itself"] is True, "saved prior manifest self boundary")
    prior_rows = prior_manifest["files"]
    need(len(prior_rows) == len({r["name"] for r in prior_rows}), "unique prior original names")
    prior = {r["name"]: r for r in prior_rows}
    selected = {"public_mapping": "mapping.original.json", "exp_cache": "exp_cache.original.json",
                "saved_certificates": "CERTIFICATES.json", "baseline_interval": "baseline_interval.original.json",
                "prior_admission": "ADMISSION.json", "prior_receipt": "RECEIPT.json",
                "operator_source": "operator.original.py", "prior_solver_source": "source.original.py"}
    for role, name in selected.items():
        need(name in prior and len(raw[role]) == prior[name]["bytes"]
             and sha(raw[role]) == prior[name]["sha256"], "eight selected originals match prior manifest")
    saved_admission = json.loads(raw["prior_admission"])
    need(saved_admission["D"] == str(D) and saved_admission["H"] == str(H)
         and saved_admission["S"] == str(S), "saved denominator identity")
    saved_receipt = json.loads(raw["prior_receipt"])
    need(saved_receipt["exit_code"] == 0
         and saved_receipt["source"]["sha256"] == sha(raw["prior_solver_source"]),
         "prior completed carrier/source binding, not a new optimum certificate")
    public = json.loads(raw["public_mapping"])
    feature = json.loads(raw["feature_mapping"])
    cache = json.loads(raw["exp_cache"])
    oldcert = json.loads(raw["saved_certificates"])
    oldint = json.loads(raw["baseline_interval"])
    need(public["Q"] == 1 << 32 and public["center_q32_raw"] == 2662452046
         and rational(public["global_context_probability"]) == F(1, 8), "fixed Q32 center/prior")
    need(feature["public_matrix_git"] == "65a2eaf2c33de1966550cf7c0e3637001e1339d6",
         "feature/public matrix provenance")
    for key in public:
        if key not in ("equalities", "schema"):
            need(public[key] == feature[key], "same fixed matrix data except alias")
    need(len(public["variables"]) == 360 and len(public["leaves"]) == 584
         and len(public["equalities"]) == 112 and len(feature["equalities"]) == 232
         and len(public["greater_equal_inequalities"]) == 392, "exact fixed matrix sizes")
    need(public["variables"] == [{"action": i, "context": c, "index": 45*c+5*h+i, "node": h}
                                for c in range(8) for h in range(9) for i in range(5)],
         "exact variable order")
    need(cache["grid_bits"] == 192 and cache["center_q32_raw"] == 2662452046
         and len(cache["rows"]) == 408, "complete fixed saved exponent cache")
    table = {}
    for r in cache["rows"]:
        key = r["reward_q32_raw"]
        need(type(key) is int and key not in table, "unique reward key")
        nums = []
        for name in ("lower_grid_integer", "upper_grid_integer"):
            value = r[name]
            need(type(value) is str and 0 < len(value) <= 60 and str(int(value)) == value,
                 "canonical saved exponent endpoint")
            nums.append(int(value))
        need(0 < nums[0] <= nums[1] <= GRID, "saved positive exponent interval")
        table[key] = nums
    lower, upper = [F(0)]*360, [F(0)]*360
    qualities = [[F(0)]*360 for _ in range(4)]
    expected_objective = [[] for _ in range(360)]
    used = set()
    paths = [(["STOP"], 4, F(1))]
    for a in range(4):
        for si, sigma in enumerate((-1, 1)):
            h = 1+2*a+si
            paths.append(([a, sigma, "STOP"], 5*h+4, F(1)))
            for b in range(4):
                for next_sigma in (-1, 1):
                    paths.append(([a, sigma, b, next_sigma], 5*h+b, F(1, 2)))
    for index, leaf in enumerate(public["leaves"]):
        c, number = divmod(index, 73)
        path, j, chance = paths[number]
        j += 45*c
        need(leaf["index"] == index and leaf["context"] == c and leaf["leaf"] == number
             and leaf["path"] == path and leaf["variable"] == j
             and rational(leaf["chance"]) == chance, "all complete legal leaf/chance mappings")
        reward = leaf["reward_q32_raw"]
        need(type(reward) is int and reward in table
             and leaf["shifted_exponent_numerator_q32"] == reward-2662452046
             and 0 <= reward-2662452046 < (1 << 31), "same reward and exponent center")
        used.add(reward)
        lo, hi = table[reward]
        lower[j] = add(lower[j], mul(chance, F(lo, GRID)))
        upper[j] = add(upper[j], mul(chance, F(hi, GRID)))
        q = [rational(v) for v in leaf["quality"]]
        need(len(q) == 4 and all(0 <= v <= 1 and D % v.denominator == 0 for v in q),
             "four saved rational qualities, not new scoring")
        for m in range(4):
            qualities[m][j] = add(qualities[m][j], mul(chance, q[m]))
        weight = div(chance, F(8))
        expected_objective[j].append([index, str(weight.numerator), str(weight.denominator)])
    need(used == set(table), "all 408 cache entries used by complete 584 leaves")
    need(expected_objective == public["objective_terms_by_variable"], "global prior only objective mapping")
    baseline = [rational(v) for v in public["baseline_occupancy"]]
    need(len(baseline) == 360, "baseline dimension")
    blocks, baseline_records = [], []
    for domain, original in zip(DOMAINS, (public, feature)):
        pairs = [(1, 2)] if domain == "public_history" else [(1, 2), (3, 4), (5, 6), (7, 8)]
        for c in range(8):
            eq, minimum, caps, ordered = matrix_rows(c, pairs)
            old_e = [localize(r, c) for r in original["equalities"]
                     if r["terms"] and r["terms"][0][0]//45 == c]
            old_f = [r for r in original["greater_equal_inequalities"]
                     if r["terms"] and r["terms"][0][0]//45 == c]
            need(sorted(row_key(r) for r in old_e) == sorted(row_key(r) for r in eq),
                 "all actual equalities match supported equal-reach alias topology")
            old_min = [localize(r, c) for r in old_f if r["kind"] == "minmass"]
            need(sorted(row_key(r) for r in old_min) == sorted(row_key(r) for r in minimum),
                 "all original minimum rows retained")
            quality_rows = [r for r in old_f if r["kind"] == "quality"]
            need(len(old_f) == 49 and len(quality_rows) == 4, "all old inequalities retained")
            qr, kappa = [], []
            for m in range(4):
                matches = [r for r in quality_rows if r["context"] == c and r["modality"] == m]
                need(len(matches) == 1, "one original context-specific floor per modality")
                r = localize(matches[0], c)
                values = qualities[m][45*c:45*c+45]
                expected = row([(j, v) for j, v in enumerate(values) if v], r["rhs"], "quality")
                need(row_key(r) == row_key(expected) and 0 <= r["rhs"] <= 1
                     and D % r["rhs"].denominator == 0
                     and all(D % v.denominator == 0 for v in values), "exact original quality matrix/floor")
                qr.append(values)
                kappa.append(r["rhs"])
            block = {"domain": domain, "context": c, "pairs": pairs, "E": eq,
                     "F": minimum+caps+ordered, "Q": qr, "kappa": kappa,
                     "lower": lower[45*c:45*c+45], "upper": upper[45*c:45*c+45]}
            need(len(block["E"]) == (14 if domain == "public_history" else 29)
                 and len(block["F"]) == 270, "complete lifted matrix dimensions")
            counts = counts_from(baseline[45*c:45*c+45])
            base = column(block, counts, "baseline")
            need(all(q >= k for q, k in zip(base["a"][1:], kappa)), "baseline all four original floors")
            saved = oldcert["roots"][domain][c]
            bsave = saved["baseline_feasible"]
            need(saved["context"] == c and saved["domain"] == domain
                 and bsave["origin"] == "original_677d_baseline"
                 and [rational(v) for v in bsave["occupancy"]] == base["occupancy"]
                 and [rational(v) for v in bsave["quality_means"]] == base["a"][1:]
                 and [rational(v) for v in bsave["cost_interval"]] == [base["cost"], base["upper_cost"]],
                 "saved actual baseline reconstructed without DP/exp/model")
            block["baseline"] = base
            block["matrix_sha256"] = sha(encoded({k: block[k] for k in ("E", "F", "Q", "kappa", "lower", "upper")}))
            blocks.append(block)
            baseline_records.append({"domain": domain, "context": c, "counts": counts,
                                     "quality": base["a"][1:], "kappa": kappa,
                                     "initial_basic_values": [F(1)]+[sub(q, k) for q, k in zip(base["a"][1:], kappa)],
                                     "cost_interval": [base["cost"], base["upper_cost"]],
                                     "matrix_sha256": block["matrix_sha256"]})
    for name, vector in (("lower", lower), ("upper", upper)):
        value = div(dot(vector, baseline), F(8))
        endpoint = oldint["partition_interval"][name]
        need(value == F(int(endpoint["numerator"]), int(endpoint["denominator"])),
             "original saved baseline partition endpoint")
    out.json("BASELINE.json", {"records": baseline_records, "actual_F32_ratio_guard_verified": False})
    out.json("ADMISSION.json", {"schema": SCHEMA+".admission", "current": CURRENT,
        "floor_center": FLOOR_CENTER, "domains": list(DOMAINS), "roots_per_domain": 8,
        "source_rows_per_root": [14, 29, 45, 4], "lifted_inequalities_per_root": 274,
        "saved_cache_rows": 408, "conditional_root_mass": F(1), "global_prior": F(1, 8),
        "D": str(D), "H": str(H), "S": str(S), "raw_media_rescored": False,
        "prior_manifest_selected_files_reverified": 8,
        "prior_manifest_all_files_read_here": False,
        "raw_public_history_revalidated_here": False, "fixed_matrix_alias_binding_verified": True,
        "new_exp_log_model_codec_actor_HIA_calls": 0})
    return blocks


def local_p50(values):
    need(len(values) == 5, "five local costs")
    order = sorted(range(5), key=lambda i: (values[i], i))
    w = [values[i] for i in order]
    mu, nu, tau = [F(0)]*5, [F(0)]*5, [[F(0)]*5 for _ in range(5)]
    if add(sub(w[0], mul(F(2), w[1])), w[2]) <= 0:
        family, ns, y = "A", [10, 2, 2, 1, 1], w[2]
        tau[0][1] = sub(w[2], w[1])
        nu[0] = sub(sub(mul(F(2), w[1]), w[2]), w[0])
        mu[3], mu[4] = sub(w[3], w[2]), sub(w[4], w[2])
    else:
        family, ns = "B", [9, 4, 1, 1, 1]
        y = sub(mul(F(2), w[1]), w[0])
        tau[0][1] = sub(w[1], w[0])
        for i in (2, 3, 4):
            mu[i] = sub(w[i], y)
    counts, minimum, cap = [0]*5, [F(0)]*5, [F(0)]*5
    pair = [[F(0)]*5 for _ in range(5)]
    for i in range(5):
        counts[order[i]], minimum[order[i]], cap[order[i]] = ns[i], mu[i], nu[i]
        for j in range(5):
            pair[order[i]][order[j]] = tau[i][j]
    need(p_counts(counts) and all(q >= 0 for q in minimum+cap+
                                [pair[i][j] for i in range(5) for j in range(5)]),
         "local P primal and nonnegative dual")
    for i in range(5):
        got = sub(add(y, minimum[i]), cap[i])
        got = sub(got, mul(F(2), total(pair[i][j] for j in range(5) if i != j)))
        got = sub(got, total(pair[j][i] for j in range(5) if i != j))
        need(got == values[i], "all five local dual columns")
    t = dot([F(n, 16) for n in counts], values)
    dual = add(y, div(total(minimum), F(16)))
    dual = sub(dual, mul(F(10, 16), total(cap)))
    dual = sub(dual, mul(F(22, 16), total(pair[i][j] for i in range(5) for j in range(5) if i != j)))
    need(t == dual, "local P primal dual equality")
    return {"family": family, "counts": counts, "y": y, "minimum": minimum,
            "cap": cap, "pair": pair, "t": t}


def transpose_rows(rows, multipliers):
    need(len(rows) == len(multipliers), "full dual row dimensions")
    values = [F(0)]*45
    for r, lam in zip(rows, multipliers):
        for j, q in r["terms"]:
            values[j] = add(values[j], mul(q, lam))
    return values


def price(block, weights):
    need(len(weights) == 4 and all(q >= 0 for q in weights), "all four nonnegative pricing weights")
    d = [sub(block["lower"][j], total(mul(weights[m], block["Q"][m][j])
                                    for m in range(4))) for j in range(45)]
    nodes, alias = {}, []
    paired = set()
    for minus, plus in block["pairs"]:
        average = [div(add(d[5*minus+i], d[5*plus+i]), F(2)) for i in range(5)]
        item = local_p50(average)
        nodes[minus], nodes[plus] = item, item
        alias.extend(div(sub(d[5*plus+i], d[5*minus+i]), F(2)) for i in range(5))
        paired.update((minus, plus))
    for h in range(1, 9):
        if h not in paired:
            nodes[h] = local_p50(d[5*h:5*h+5])
    root_values = [add(d[a], div(add(nodes[1+2*a]["t"], nodes[2+2*a]["t"]), F(2)))
                   for a in range(4)] + [d[4]]
    nodes[0] = local_p50(root_values)
    counts = [nodes[h]["counts"] for h in range(9)]
    identifier = "policy:" + "".join(str(n).zfill(2) for ns in counts for n in ns)
    candidate = column(block, counts, identifier)
    equality = [nodes[h]["y"] for h in range(9)] + alias
    local_dual = ([q for h in range(9) for q in nodes[h]["minimum"]]
                  + [q for h in range(9) for q in nodes[h]["cap"]]
                  + [nodes[h]["pair"][i][j] for h in range(9)
                     for i in range(5) for j in range(5) if i != j])
    need(len(local_dual) == 270 and all(v >= 0 for v in local_dual), "all minimum/cap/pair multipliers")
    ed, fd = transpose_rows(block["E"], equality), transpose_rows(block["F"], local_dual)
    for j in range(45):
        complete = add(add(ed[j], fd[j]),
                       total(mul(weights[m], block["Q"][m][j]) for m in range(4)))
        need(complete == block["lower"][j], "all 45 lifted dual columns equal c-minus")
    t = nodes[0]["t"]
    need(sub(candidate["cost"], dot(weights, candidate["a"][1:])) == t, "complete-policy exact pricing witness")
    rhs = add(dot([r["rhs"] for r in block["E"]], equality),
              dot([r["rhs"] for r in block["F"]], local_dual))
    need(rhs == t, "root value equals all matrix row RHS")
    return {"column": candidate, "t": t, "equality_dual": equality,
            "local_dual": local_dual, "quality_dual": weights,
            "full_dual_value": add(t, dot(weights, block["kappa"])),
            "all_274_rows_available": True, "all_45_columns_verified": True,
            "pricing_policy_floors_required": False}


def inverse(matrix):
    need(len(matrix) == 5 and all(len(r) == 5 for r in matrix), "five-by-five basis")
    a = [list(r)+[F(int(i == j)) for j in range(5)] for i, r in enumerate(matrix)]
    for k in range(5):
        choices = [i for i in range(k, 5) if a[i][k] != 0]
        need(bool(choices), "nonsingular basis")
        i = choices[0]
        a[k], a[i] = a[i], a[k]
        pivot = a[k][k]
        a[k] = [div(v, pivot) for v in a[k]]
        for i in range(5):
            if i != k and a[i][k] != 0:
                scale = a[i][k]
                a[i] = [sub(x, mul(scale, y)) for x, y in zip(a[i], a[k])]
    inv = [r[5:] for r in a]
    for i in range(5):
        for j in range(5):
            need(dot(matrix[i], [inv[k][j] for k in range(5)]) == int(i == j),
                 "basis inverse exact")
    return inv


def lex_positive(values):
    for q in values:
        if q != 0:
            return q > 0
    return False


def basis_state(pool, basis, b, initial):
    need(len(basis) == len(set(basis)) == 5, "five distinct basic columns")
    matrix = [[pool[key]["a"][i] for key in basis] for i in range(5)]
    inv = inverse(matrix)
    x = [dot(r, b) for r in inv]
    transform = [[dot(inv[i], [initial[k][j] for k in range(5)]) for j in range(5)] for i in range(5)]
    need(all(v >= 0 for v in x), "unperturbed primal feasible")
    need(all(lex_positive([x[i]]+transform[i]) for i in range(5)), "fixed-B0 formal feasibility")
    costs = [pool[key]["cost"] for key in basis]
    dual = [dot([inv[i][j] for i in range(5)], costs) for j in range(5)]
    need(all(sub(pool[key]["cost"], dot(dual, pool[key]["a"])) == 0 for key in basis),
         "all basic reduced costs exactly zero")
    need(dot(costs, x) == dot(dual, b), "restricted basis primal dual equality")
    return {"inverse": inv, "x": x, "transform": transform, "dual": dual}


def reduced(col, dual):
    return sub(col["cost"], dot(dual, col["a"]))


def pivot(block, pool, basis, state, initial, b, entering, out):
    if COUNTERS["pivot_admission_attempts"] >= LIMITS["pivot_total"]:
        raise Unknown("pivot_limit")
    COUNTERS["pivot_admission_attempts"] += 1
    identifier = COUNTERS["pivot_admission_attempts"]
    rc = reduced(pool[entering], state["dual"])
    need(rc < 0 and entering not in basis, "strict negative nonbasic entering")
    out.event("PIVOTS.jsonl", {"kind": "BEGIN", "id": identifier, "domain": block["domain"],
              "context": block["context"], "basis": basis, "entering": entering, "reduced_cost": rc})
    d = [dot(r, pool[entering]["a"]) for r in state["inverse"]]
    eligible = [i for i in range(5) if d[i] > 0]
    need(bool(eligible), "bounded fixed master must have a positive direction component")
    ratios = {str(i): [div(state["x"][i], d[i])]+[div(v, d[i]) for v in state["transform"][i]]
              for i in eligible}
    leaving = min(eligible, key=lambda i: ratios[str(i)])
    need(sum(ratios[str(i)] == ratios[str(leaving)] for i in eligible) == 1,
         "unique exact lex leaving")
    need(lex_positive(ratios[str(leaving)]), "positive formal step")
    new_basis = list(basis)
    new_basis[leaving] = entering
    after = basis_state(pool, new_basis, b, initial)
    out.event("PIVOTS.jsonl", {"kind": "END", "id": identifier, "domain": block["domain"],
              "context": block["context"], "before_basis": basis, "after_basis": new_basis,
              "entering_column": pool[entering], "leaving_index": leaving, "leaving": basis[leaving],
              "reduced_cost": rc, "actual_x_before": state["x"], "actual_x_after": after["x"],
              "direction": d, "fixed_B0_transform": state["transform"], "ratios": ratios,
              "rhs": b, "epsilon_applied_to_real_floors": False,
              "entering_rule_is_Bland": False})
    COUNTERS["pivots_verified_saved"] += 1
    return new_basis, after


def compact_column(item):
    return {"id": item["id"], "kind": item["kind"], "counts": item.get("counts"),
            "quality": item["a"][1:], "cost": item["cost"], "upper_cost": item["upper_cost"]}


def final_certificate(block, pool, basis, state, priced):
    need(priced["t"] == state["dual"][0], "exact global pricing equality, not tolerance")
    need(all(reduced(col, state["dual"]) >= 0 for col in pool.values()), "all existing/slack reduced costs")
    weights = state["x"]
    x, slacks = [F(0)]*45, [F(0)]*4
    mass = F(0)
    for key, weight in zip(basis, weights):
        item = pool[key]
        if item["kind"] == "policy":
            mass = add(mass, weight)
            for j in range(45):
                x[j] = add(x[j], mul(weight, item["occupancy"][j]))
        else:
            m = item["slack_modality"]
            slacks[m] = add(slacks[m], weight)
    need(mass == 1 and all(v >= 0 for v in slacks), "complete mixture and quality slacks")
    verify_local_primal(block, x)
    qualities = [dot(r, x) for r in block["Q"]]
    for m in range(4):
        need(sub(qualities[m], slacks[m]) == block["kappa"][m], "all four original floors exactly retained")
        need(mul(state["dual"][m+1], slacks[m]) == 0, "floor complementary slackness")
    lo, hi = dot(block["lower"], x), dot(block["upper"], x)
    need(lo == dot([pool[k]["cost"] for k in basis], weights)
         == dot(state["dual"], [F(1)]+block["kappa"]) == priced["full_dual_value"],
         "full matrix and restricted master exact objective equality")
    need(hi == dot([pool[k]["upper_cost"] for k in basis], weights) and 0 < lo <= hi <= 1,
         "same final primal c-plus bound, not new optimization")
    p = priced["column"]
    return {"domain": block["domain"], "context": block["context"],
            "status": "RATIONAL_LOWER_LP_CLOSED", "matrix_sha256": block["matrix_sha256"],
            "basis": [compact_column(pool[k]) for k in basis], "basis_values": weights,
            "primal_occupancy": x, "quality": qualities, "original_kappa": block["kappa"],
            "quality_slack": slacks, "cost_interval_same_primal": [lo, hi],
            "master_v": state["dual"][0], "full_dual_value": priced["full_dual_value"],
            "pricing": {"counts": p["counts"], "occupancy": p["occupancy"],
                        "quality": p["a"][1:], "cost_interval": [p["cost"], p["upper_cost"]],
                        "t": priced["t"], "equality_dual": priced["equality_dual"],
                        "local_dual": priced["local_dual"], "quality_dual": priced["quality_dual"]},
            "conditional_root_mass": 1, "global_prior": F(1, 8),
            "policy_mixture_is_shared_NN_realization": False,
            "all_274_inequalities_verified": True, "all_45_dual_columns_verified": True}


def solve_root(block, out, record, catalogue):
    base = block["baseline"]
    pool = {"baseline": base}
    for m in range(4):
        a = [F(0)]*5
        a[m+1] = F(-1)
        key = "slack:"+str(m)
        pool[key] = {"id": key, "kind": "slack", "slack_modality": m, "a": a,
                     "cost": F(0), "upper_cost": F(0)}
    catalogue.append({"domain": block["domain"], "context": block["context"], "pool": pool})
    basis = ["baseline"]+["slack:"+str(m) for m in range(4)]
    initial = [[pool[key]["a"][i] for key in basis] for i in range(5)]
    b = [F(1)]+block["kappa"]
    initial_identity = sha(encoded(initial))
    state = basis_state(pool, basis, b, initial)
    record.update({"status": "SEARCHING", "fixed_B0_sha256": initial_identity,
                   "basis": list(basis), "basis_values": state["x"], "last_pricing": None})
    while True:
        clock()
        negatives = [(reduced(col, state["dual"]), key) for key, col in pool.items()
                     if key not in basis]
        negatives = [(rc, key) for rc, key in negatives if rc < 0]
        if negatives:
            _, entering = min(negatives)
        else:
            need(all(v >= 0 for v in state["dual"][1:]), "slack reduced costs force all lambda nonnegative")
            if COUNTERS["pricing_admission_attempts"] >= LIMITS["pricing_total"]:
                raise Unknown("pricing_limit")
            COUNTERS["pricing_admission_attempts"] += 1
            query_id = COUNTERS["pricing_admission_attempts"]
            out.event("QUERIES.jsonl", {"kind": "BEGIN", "id": query_id,
                      "domain": block["domain"], "context": block["context"], "basis": basis,
                      "lambda": state["dual"][1:], "v": state["dual"][0],
                      "fixed_B0_sha256": initial_identity})
            priced = price(block, state["dual"][1:])
            gap = sub(priced["t"], state["dual"][0])
            need(gap <= 0, "exact pricing cannot exceed optimal restricted-master v")
            out.event("QUERIES.jsonl", {"kind": "END", "id": query_id,
                      "domain": block["domain"], "context": block["context"], "basis": basis,
                      "v": state["dual"][0], "reduced_cost": gap, "certificate": priced,
                      "matrix_sha256": block["matrix_sha256"]})
            COUNTERS["pricing_verified_saved"] += 1
            record["last_pricing"] = {"id": query_id, "dual_value": priced["full_dual_value"],
                                      "lambda": state["dual"][1:], "t": priced["t"],
                                      "v": state["dual"][0], "reduced_cost": gap}
            if gap == 0:
                cert = final_certificate(block, pool, basis, state, priced)
                record["status"] = cert["status"]
                record["cost_interval_same_primal"] = cert["cost_interval_same_primal"]
                return cert
            candidate = priced["column"]
            entering = candidate["id"]
            need(entering not in pool, "negative priced policy not already in restricted master")
            need(not any(col["a"] == candidate["a"] and col["cost"] == candidate["cost"]
                         for col in pool.values()), "negative numeric column cannot duplicate an existing one")
            if COUNTERS["new_columns"] >= LIMITS["new_columns_total"]:
                raise Unknown("column_limit")
            pool[entering] = candidate
            COUNTERS["new_columns"] += 1
        basis, state = pivot(block, pool, basis, state, initial, b, entering, out)
        record["basis"], record["basis_values"] = list(basis), state["x"]


def global_bounds(certificates):
    result = {}
    for domain in DOMAINS:
        group = [c for c in certificates if c["domain"] == domain]
        if len(group) != 8:
            result[domain] = {"all_eight_roots_closed": False, "cost_interval": None}
            continue
        bits = LIMITS["global_fraction_bits"]
        values = [div(total((c["cost_interval_same_primal"][i] for c in group), bits), F(8), bits)
                  for i in range(2)]
        need(0 < values[0] <= values[1] <= 1, "positive global cost bounds")
        result[domain] = {"all_eight_roots_closed": True, "cost_interval": values,
                          "global_context_prior": F(1, 8), "original_quality_floors": 32,
                          "log_computed": False, "CE_bounds": None}
    return result


def alarm_handler(signum, frame):
    raise Unknown("signal_"+str(signum))


def install_limits():
    resource.setrlimit(resource.RLIMIT_AS, (LIMITS["address_space_bytes"], LIMITS["address_space_bytes"]))
    resource.setrlimit(resource.RLIMIT_CPU, (LIMITS["cpu_soft_seconds"], LIMITS["cpu_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_FSIZE, (LIMITS["file_bytes"], LIMITS["file_bytes"]))
    resource.setrlimit(resource.RLIMIT_NOFILE, (LIMITS["nofile"], LIMITS["nofile"]))
    cpus = sorted(os.sched_getaffinity(0))
    need(bool(cpus), "available CPU affinity")
    os.sched_setaffinity(0, {cpus[0]})
    nice = os.getpriority(os.PRIO_PROCESS, 0)
    if nice < LIMITS["nice_min"]:
        os.nice(LIMITS["nice_min"]-nice)
    signal.signal(signal.SIGALRM, alarm_handler)
    signal.signal(signal.SIGXCPU, alarm_handler)
    signal.signal(signal.SIGTERM, alarm_handler)
    signal.alarm(LIMITS["alarm_seconds"])
    return {"affinity": sorted(os.sched_getaffinity(0)),
            "nice": os.getpriority(os.PRIO_PROCESS, 0),
            "rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)),
            "rlimit_cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
            "rlimit_fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            "rlimit_nofile": list(resource.getrlimit(resource.RLIMIT_NOFILE)),
            "cgroup_group_memory_limit_claimed": False, "solver_processes": 1,
            "outer_supervisor_required": True}


def main():
    out, spec, runtime = None, None, None
    records, certificates, catalogue = [], [], []
    status, reason, exit_code, bounds = "INVALID_INPUT", None, 1, None
    try:
        need(len(sys.argv) == 6, "SOURCE sourceSHA INPUT inputSHA DATA_ROOT OUT")
        source_sha, input_path, input_sha, data_root, output_path = sys.argv[1:]
        source = read_fixed(Path(__file__), source_sha, cap=65536)
        input_raw = read_fixed(Path(input_path), input_sha, cap=32768)
        spec = json.loads(input_raw)
        need(spec["schema"] == SCHEMA+".input" and spec["source_sha256"] == source_sha
             and spec["current"] == CURRENT and spec["floor_center"] == FLOOR_CENTER
             and spec["limits"] == LIMITS and spec["new_exp_log_model_calls"] == 0,
             "frozen input identities and limits")
        need(sys.version_info[:3] == (3, 12, 16)
             and Path(sys.executable).resolve() == Path(spec["python"]).resolve()
             and sys.flags.isolated and sys.flags.no_site
             and sys.dont_write_bytecode and sys.stdout.write_through,
             "fixed Python 3.12.16 isolated no-site no-bytecode unbuffered executable")
        runtime = install_limits()
        caps = spec["output_caps"]
        need(sum(caps.values()) <= LIMITS["total_output_bytes"]
             and max(caps.values()) <= LIMITS["file_bytes"]
             and all(type(v) is int and v > 0 for v in caps.values()), "total and individual output caps")
        out = Output(output_path, caps)
        out.put("SOURCE.original.py", source)
        out.put("INPUT.original.json", input_raw)
        out.put("QUERIES.jsonl", b"")
        out.put("PIVOTS.jsonl", b"")
        roles = {"public_mapping", "feature_mapping", "exp_cache", "saved_certificates",
                 "baseline_interval", "prior_admission", "prior_manifest", "prior_receipt",
                 "operator_source", "prior_solver_source"}
        need(set(spec["files"]) == roles, "ten exact saved input roles")
        raw = {}
        for role in sorted(roles):
            clock()
            item = spec["files"][role]
            relative = Path(item["relative"])
            need(not relative.is_absolute() and all(p not in ("..", ".") for p in relative.parts),
                 "fixed data-relative path")
            raw[role] = read_fixed(Path(data_root)/relative, item["sha256"], item["bytes"])
            out.put(item["copy_name"], raw[role])
        need(json.loads(raw["exp_cache"])["core_sha256"] ==
             "bedcbc9ffecc0da83bcee840ff1539509535de3c15562415ad62790574afa87a",
             "original strict interval cache provenance")
        blocks = admission(raw, out)
        records = [{"domain": b["domain"], "context": b["context"], "status": "NOT_STARTED",
                    "baseline_cost_interval": [b["baseline"]["cost"], b["baseline"]["upper_cost"]],
                    "baseline_all_four_floors": True} for b in blocks]
        for block, record in zip(blocks, records):
            certificates.append(solve_root(block, out, record, catalogue))
        bounds = global_bounds(certificates)
        need(len(certificates) == 16 and all(v["all_eight_roots_closed"] for v in bounds.values()),
             "all sixteen complete exact root certificates")
        status, exit_code = "EXACT_ALL_ROOTS_CLOSED", 0
    except Unknown as exc:
        status, reason, exit_code = "UNKNOWN", str(exc)[:512], 2
    except MemoryError:
        status, reason, exit_code = "UNKNOWN", "resource_memory_exhausted", 2
    except OSError as exc:
        resource_errors = {errno.ENOMEM, errno.EMFILE, errno.ENFILE, errno.EFBIG,
                           errno.ENOSPC, errno.EDQUOT}
        if exc.errno in resource_errors:
            status, reason, exit_code = "UNKNOWN", "resource_OS_error_"+str(exc.errno), 2
        else:
            status, reason, exit_code = "UNKNOWN", "OS_error_"+str(exc.errno)+": "+str(exc)[:384], 2
    except Invalid as exc:
        status, reason, exit_code = "INVALID_INPUT_OR_CERTIFICATE", str(exc)[:512], 1
    except Exception as exc:
        status, reason, exit_code = "UNKNOWN", type(exc).__name__+": "+str(exc)[:512], 2
    finally:
        if out is not None:
            try:
                out.seal_streams()
                out.json("COLUMN_CATALOG.json", {"roots": [
                    {"domain": c["domain"], "context": c["context"],
                     "columns": [compact_column(v) for _, v in sorted(c["pool"].items())]}
                    for c in catalogue]})
                out.json("CERTIFICATES.json", {"schema": SCHEMA+".certificates",
                    "complete_roots_only": certificates, "partial_roots": records,
                    "true_exponential_optimum_claimed": False, "NN_realization_claimed": False})
                result = {"schema": SCHEMA+".result", "status": status, "reason": reason,
                    "all_roots_exact": status == "EXACT_ALL_ROOTS_CLOSED",
                    "records": records, "global_cost_bounds": bounds, "counters": dict(COUNTERS),
                    "checked_fraction_results": OPS, "explicit_need_calls": CHECKS, "current": CURRENT,
                    "counter_excludes_comparisons_constructors_negation_and_IO": True,
                    "saved_jsonl_record_termination": out.stream_tails,
                    "floor_center": FLOOR_CENTER, "quality_floor_count_per_domain": 32,
                    "completed_roots_with_same_primal_upper_cost": len(certificates),
                    "all_16_same_primal_upper_cost_evaluated": len(certificates) == 16,
                    "new_exp": 0, "new_log": 0,
                    "new_model_actor_codec_HIA": 0, "actor_F32_ratio_guard_verified": False,
                    "old_unguarded_F32_class_retroactively_certified": False,
                    "wall_seconds_before_publication": time.monotonic()-START,
                    "cpu_seconds_before_publication": time.process_time()-CPU_START,
                    "maxrss_native_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    "runtime": runtime, "limits": LIMITS,
                    "publication_complete": False}
                out.json("RESULT.json", result, final=True)
                out.json("RECEIPT.json", {"schema": SCHEMA+".receipt", "exit_code": exit_code,
                    "status": status, "input_sha256": sha(input_raw), "source_sha256": sha(source),
                    "argv": list(sys.argv),
                    "complete_before_receipt": dict(out.meta), "program_writes_input_files": False,
                    "whole_task_input_postimages_rechecked": False,
                    "input_identity_check_scope": "full SHA and same-fd seven-stat at each intake",
                    "outer_supervision_claimed_by_child": False}, final=True)
                out.json("ARTIFACT_MANIFEST.json", {"schema": SCHEMA+".artifacts",
                    "status": status, "complete_publication": True,
                    "manifest_excludes_itself": True,
                    "files": [{"name": k, **v} for k, v in sorted(out.meta.items())],
                    "total_before_manifest": sum(v["bytes"] for v in out.meta.values())}, final=True)
                print(json.dumps({"status": status, "exit_code": exit_code,
                    "manifest": out.meta["ARTIFACT_MANIFEST.json"], "files": len(out.meta),
                    "bytes": out.total, "new_exp_log_model_calls": 0}, separators=(",", ":")), flush=True)
            except Exception as exc:
                exit_code = 2
                print(json.dumps({"status": "UNKNOWN_PUBLICATION_PREFIX",
                    "error": type(exc).__name__+": "+str(exc)[:256],
                    "written_files": sorted(out.meta)}, separators=(",", ":")), flush=True)
        else:
            print(json.dumps({"status": status, "reason": reason, "output_created": False},
                             separators=(",", ":")), flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
