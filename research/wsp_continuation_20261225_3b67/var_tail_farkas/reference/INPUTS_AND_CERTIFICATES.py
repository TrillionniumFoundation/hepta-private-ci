"""Pinned-input decoding and exact certificate arithmetic; no solver or policy."""
from fractions import Fraction as F
from hashlib import sha256
import gzip, io, json, math, struct, zipfile

ZERO, ONE = F(0), F(1)
MAX_BITS = 65536


def need(ok, message):
    if not ok:
        raise ValueError(message)


def checked(q):
    need(type(q) is F and
         max(abs(q.numerator).bit_length(), q.denominator.bit_length()) <= MAX_BITS,
         "exact rational type/extent")
    return q


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def q_binary(q):
    checked(q)
    n, d = abs(q.numerator), q.denominator
    a = n.to_bytes(max(1, (n.bit_length()+7)//8), "big")
    b = d.to_bytes(max(1, (d.bit_length()+7)//8), "big")
    return struct.pack(">BII", int(q < 0), len(a), len(b)) + a + b


def record(q):
    checked(q)
    try:
        view = float(q)
        if not math.isfinite(view):
            view = None
    except OverflowError:
        view = None
    n, d = q.numerator * (1 << 64), q.denominator
    return {"negative": q < 0, "numerator_hex": format(abs(q.numerator), "x"),
            "denominator_hex": format(q.denominator, "x"),
            "sha256": sha256(q_binary(q)).hexdigest(),
            "Q64": [n//d, -((-n)//d)], "display": view}


def decoded(ref, dictionary=None):
    value = dictionary[ref["sha256"]] if dictionary is not None else ref
    n, d = int(value["numerator_hex"], 16), int(value["denominator_hex"], 16)
    need(d > 0 and math.gcd(n, d) == 1 and not (n == 0 and value["negative"]),
         "canonical saved rational")
    q = checked(F(-n if value["negative"] else n, d))
    need(sha256(q_binary(q)).hexdigest() == ref["sha256"], "saved rational hash")
    if "Q64" in ref:
        need(record(q)["Q64"] == ref["Q64"], "saved Q64 outward endpoints")
    return q


def serial(value):
    if type(value) is F:
        return record(value)
    if isinstance(value, dict):
        return {str(k): serial(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serial(v) for v in value]
    return value


def json_bytes(value):
    return (json.dumps(serial(value), sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


class Reader:
    def __init__(self, raw):
        self.raw, self.position = raw, 0

    def take(self, n):
        need(type(n) is int and n >= 0 and self.position+n <= len(self.raw), "binary extent")
        value = self.raw[self.position:self.position+n]
        self.position += n
        return value

    def unpack(self, fmt):
        return struct.unpack(fmt, self.take(struct.calcsize(fmt)))

    def rational(self):
        sign, na, nb = self.unpack(">BII")
        need(sign in (0, 1) and 1 <= na <= 8192 and 1 <= nb <= 8192,
             "binary rational extent")
        a, b = self.take(na), self.take(nb)
        need((na == 1 or a[0]) and (nb == 1 or b[0]), "minimal binary integers")
        n, d = int.from_bytes(a, "big"), int.from_bytes(b, "big")
        need(d > 0 and math.gcd(n, d) == 1 and not (sign and n == 0),
             "canonical binary rational")
        return checked(F(-n if sign else n, d))

    def finish(self):
        need(self.position == len(self.raw), "no binary trailer")


def read_original_matrix(raw):
    r = Reader(raw)
    magic = b"HEPTA-JOINT-ETA1-LP-V1\0"
    need(r.take(len(magic)) == magic, "archived matrix schema")
    n, tau, neq, nub = r.unpack(">4I")
    need((n, tau, neq, nub) == (1469, 1468, 401, 39), "archived extent")
    groups = []
    for nr in (neq, nub):
        rows = []
        for _ in range(nr):
            length, = r.unpack(">I")
            need(1 <= length <= 100, "label extent")
            label, rhs = r.take(length).decode("ascii"), r.rational()
            size, = r.unpack(">I")
            need(size <= n, "row extent")
            row, previous = {}, -1
            for _ in range(size):
                col, = r.unpack(">I")
                need(previous < col < n, "ordered unique column")
                coefficient = r.rational()
                need(coefficient != 0, "nonzero stored coefficient")
                row[col], previous = coefficient, col
            rows.append((label, row, rhs))
        need(len({row[0] for row in rows}) == nr, "unique row labels")
        groups.append(rows)
    r.finish()
    return {"n": n, "tau": tau, "eq": groups[0], "ub": groups[1]}


def matrix_bytes(problem):
    body = bytearray(b"HEPTA-VAR-INTERVAL-OUTER-LP-V1\0")
    body.extend(struct.pack(">4I", problem["n"], problem["tau"],
                            len(problem["eq"]), len(problem["ub"])))
    for rows in (problem["eq"], problem["ub"]):
        for label, row, rhs in rows:
            name = label.encode("ascii")
            body.extend(struct.pack(">I", len(name))); body.extend(name)
            body.extend(q_binary(rhs)); body.extend(struct.pack(">I", len(row)))
            for col, coefficient in sorted(row.items()):
                need(coefficient != 0 and 0 <= col < problem["n"], "matrix coefficient")
                body.extend(struct.pack(">I", col)); body.extend(q_binary(coefficient))
    return bytes(body)


def vector_bytes(values):
    out = bytearray(b"HEPTA-EXACT-RATIONAL-VECTOR-V1\0")
    out.extend(struct.pack(">I", len(values)))
    for q in values:
        out.extend(q_binary(q))
    return bytes(out)


def columns(problem, y, w, count):
    need(len(y) == len(problem["eq"]) and len(w) == len(problem["ub"]), "dual lengths")
    values, rhs = [ZERO] * problem["n"], ZERO
    for weight, (_, row, b) in list(zip(y, problem["eq"])) + list(zip(w, problem["ub"])):
        checked(weight)
        rhs = checked(rhs + weight*b)
        for j, coefficient in row.items():
            values[j] = checked(values[j] + weight*coefficient)
        count("dual_sparse_terms", len(row))
    count("dual_columns", problem["n"])
    return values, rhs


def prepare_inputs(raw, protocol, count):
    q1 = json.loads(raw["Q1_RESULT.json"])
    dictionary = json.loads(raw["Q1_FRACTIONS.private.json"])["fractions"]
    olddual = json.loads(raw["U11_EXACT_DUAL.json"])
    q = lambda value: decoded(value, dictionary)
    need(q1["experiment_completed"] and q1["eta_pair"] == [1, 1] and
         olddual == q1["U11_dual"] and olddual["verified"], "old completed U11")
    need({k:q1["matrices"]["U11"]["identity"][k] for k in ("bytes","sha256")} ==
         protocol["inputs"]["U11_MATRIX.private.bin"], "old matrix pin")
    audit = json.loads(raw["Q1_ROOT_AUDIT.private.json"])
    screen_audit = json.loads(raw["ALL_ETA_ROOT_AUDIT.json"])
    need(audit["passed"] and audit["original_result"] == protocol["inputs"]["Q1_RESULT.json"],
         "original independent joint audit")
    need(screen_audit["passed"] and screen_audit["screen"] == protocol["inputs"]["ALL_ETA_SCREEN.json"],
         "original independent all-eta audit")
    with zipfile.ZipFile(io.BytesIO(raw["SUPPORT_INPUT.private.zip"])) as archive:
        need(len(archive.namelist()) == len(set(archive.namelist())), "source archive unique names")
        manifest_raw = archive.read("MANIFEST.json")
        need(pin(manifest_raw) == protocol["support_manifest"], "source manifest")
        manifest = json.loads(manifest_raw)["files"]
        source = {}
        for name in ("CLOSURE_LAYOUT.private.json", "world.json.gz"):
            need(archive.getinfo(name).file_size <= 4*1024**2, "source member extent")
            body = archive.read(name)
            need(pin(body) == {k:manifest[name][k] for k in ("bytes","sha256")},
                 "source member pin")
            if name.endswith(".gz"):
                body = gzip.decompress(body)
                need(len(body) <= 4*1024**2, "decompressed world extent")
            source[name] = json.loads(body)
    with zipfile.ZipFile(io.BytesIO(raw["POTENTIAL_Q1.private.zip"])) as archive:
        expected = protocol["potential_members"]
        need(len(archive.namelist()) == len(set(archive.namelist())) and
             set(archive.namelist()) == set(expected)|{"ORIGINAL_FILE_MANIFEST.json"},
             "original potential member domain")
        need(json.loads(archive.read("ORIGINAL_FILE_MANIFEST.json")) == expected,
             "potential manifest")
        saved = {}
        for name, identity in expected.items():
            need(archive.getinfo(name).file_size == identity["bytes"], "potential member size")
            b = archive.read(name); need(pin(b) == identity, "potential member pin")
            saved[name] = json.loads(b)
    potential = saved["RESULT.json"]
    pdict = saved["FRACTIONS.private.json"]["fractions"]
    pq = lambda value: decoded(value, pdict)
    need(potential["status"] == "completed_exact_diagnostic" and
         potential["outcome"] == "counterexample_found", "potential source status")
    need(potential["input_archive"] == protocol["inputs"]["SUPPORT_INPUT.private.zip"] and
         q1["input_identities"]["potential"] == protocol["inputs"]["POTENTIAL_Q1.private.zip"],
         "source archive linkage")
    pre = saved["PRECHECK.json"]
    need(pre["primary_reachable"] == pre["secondary_reachable"] == 396 and
         pre["observable_state_fee_aliases"] == [], "same observable common state domain")
    layout = source["CLOSURE_LAYOUT.private.json"]["nodes"]
    world = source["world.json.gz"]
    independent = world["raw_laws"]["independent"]["posterior"]
    need(len(layout) == len(potential["nodes"]) == len(potential["terminal_coefficients"]) == 396,
         "complete source nodes")
    nodes, rho = [], []
    for i, (node, prior, terminal) in enumerate(zip(layout,potential["nodes"],potential["terminal_coefficients"])):
        fee, state = F(node["fee"]), node["state"]
        need(prior["node"] == terminal["node"] == i and prior["state"] == state and
             F(prior["fee"]) == fee == pq(terminal["fee"]) and prior["tick"] == node["tick"],
             "node, state, tick and fee binding")
        p0, p1 = pq(terminal["positive_primary"]), pq(terminal["positive_secondary"])
        need(p1 == F(float(independent[state])) and 0 <= p0 <= 1 and 0 <= p1 <= 1,
             "separate posterior identities")
        need(terminal["calls_if_terminal"] == node["tick"]+1 and 0 <= node["tick"] <= 6,
             "terminal call index")
        nodes.append({"node":i,"state":state,"tick":node["tick"],"fee":fee,
                      "positive":(p0,p1),"legal":tuple(node["legal"])})
        rho.append(pq(prior["rho"]))
    defects, seen = [], set()
    edge_rows = potential["aggregate_edge_checks"]
    need(len(edge_rows) == 437, "complete saved aggregate edges")
    for row in edge_rows:
        u, a, v = row["parent"],row["action"],row["child"]
        need((u,a,v) not in seen, "unique aggregate edge"); seen.add((u,a,v))
        p0,p1 = pq(row["primary_probability"]),pq(row["secondary_probability"])
        need(0<p0<=1 and 0<p1<=1,"original positive edge probabilities")
        g = pq(row["residual"])
        need(g == rho[v]*p0-rho[u]*p1 and row["equal_exactly"] == (g == 0),
             "exact original edge defect")
        if g:
            need(g>0 and p0==p1==1 and nodes[u]["tick"]==5 and nodes[v]["tick"]==6 and
                 nodes[v]["legal"]==(0,4,5) and layout[v]["edges"]=={}, "terminal defect contract")
            defects.append({"parent":u,"action":a,"child":v,"g":g})
    count("saved_edge_identities",437); count("saved_terminal_posteriors",792)
    base = read_original_matrix(raw["U11_MATRIX.private.bin"])
    labels = {label:i for i,(label,_,_) in enumerate(base["ub"])}
    y = [q(value) for value in olddual["equality_duals"]]
    w = [q(value) for value in olddual["inequality_duals"]]
    need(all(value >= 0 for value in w), "old nonnegative inequality dual")
    c, objective = columns(base,y,w,count)
    need(c[base["tau"]]==1 and min(c[:base["tau"]])>=0 and
         objective==q(olddual["bound"]) and
         min(c[:base["tau"]])==q(olddual["minimum_nonnegative_column_after"]),
         "retained U11 exact dual independently revalidated")
    budgets = [{key:q(value) for key,value in entry["E6_budgets"].items()}
               for entry in q1["baselines"]]
    roots = [{key:q(value) for key,value in entry["root_SUBMIT0"].items()}
             for entry in q1["baselines"]]
    for budget, root in zip(budgets, roots):
        need(root["CVaR"] == root["hinge1"] == 1 and root["calls"] == 1 and
             root["mean"] >= budget["mean"] and root["CVaR"] <= budget["CVaR"] and
             root["calls"] <= budget["calls"] and
             root["J"] == root["mean"]-root["CVaR"]/4-root["calls"]/100,
             "saved feasible zero-gain reference and original objective")
    baseline_J = [entry["J"] for entry in roots]
    screen, old = json.loads(raw["ALL_ETA_SCREEN.json"]),json.loads(raw["ETA_RESULTS.json"])
    need(screen["completed"] and len(screen["rows"])==len(old["rows"])==276 and
         screen["retained_primary_ordinals"]==[184], "complete inherited primary reduction")
    for key, name in (("eta_results","ETA_RESULTS.json"),("q1_result","Q1_RESULT.json"),
                      ("support_archive","SUPPORT_INPUT.private.zip")):
        need(screen["input_pins"][key]==protocol["inputs"][name], "screen source binding")
    etas = sorted({node["fee"]+delta for node in nodes for delta in (-1,0,1)})
    need(len(etas)==276, "original full support")
    for i,(eta,shown,oldrow) in enumerate(zip(etas,screen["rows"],old["rows"])):
        need(i==shown["ordinal"]==oldrow["ordinal"] and
             eta==F(shown["eta"])==F(oldrow["eta"]) and
             shown["original_upper"]==oldrow["rigorous_upper"], "saved support/source identity")
    count("old_eta_identity_records",276)
    need(baseline_J[0]==decoded(screen["primary_baseline_J"]) and
         budgets[1]["CVaR"]==decoded(screen["secondary_risk_cap"]), "old metrics binding")
    primary_upper = checked(F(old["rows"][184]["rigorous_upper"]["Q64"][1],1<<64)-baseline_J[0])
    need(primary_upper==q(q1["inherited_primary_gain_upper"]) and primary_upper>=0,
         "inherited primary upper")
    center_upper = q(q1["fixed_eta_joint_upper"])
    need(center_upper==min(primary_upper,objective) and center_upper>=0, "retained center bound")
    return {"base":base,"nodes":nodes,"rho":rho,"defects":defects,"budgets":budgets,
            "baseline_J":baseline_J,"screen":screen,"primary_upper":primary_upper,
            "center_upper":center_upper,"old_dual_bound":objective,
            "old_dual_exact_minimum_column":min(c[:base["tau"]])}


def numerical_problem(problem, np, sparse):
    matrices, rhs = [], []
    for rows in (problem["eq"],problem["ub"]):
        rr,cc,data = [],[],[]
        for i,(_,row,_) in enumerate(rows):
            for j,q in sorted(row.items()):
                rr.append(i);cc.append(j);data.append(float(q))
        need(all(math.isfinite(x) for x in data), "finite matrix proposal")
        matrices.append(sparse.csc_matrix((data,(rr,cc)),shape=(len(rows),problem["n"])))
        values=np.asarray([float(row[2]) for row in rows],dtype=np.float64)
        need(np.isfinite(values).all(), "finite rhs proposal");rhs.append(values)
    objective=np.zeros(problem["n"],dtype=np.float64);objective[problem["tau"]]=-1.0
    return {"c":objective,"A_eq":matrices[0],"b_eq":rhs[0],"A_ub":matrices[1],"b_ub":rhs[1],
            "bounds":[(0.0,None)]*problem["tau"]+[(None,None)]}

