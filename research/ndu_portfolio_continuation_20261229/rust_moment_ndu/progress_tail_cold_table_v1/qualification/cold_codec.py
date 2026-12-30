"""Independent new result schema and actual shared-table accounting."""
from fractions import Fraction
import hashlib
from tail_codec import SCALE, integer, number, words, encode

def decode(raw, case, input_raw, stderr):
    if not raw or len(raw) > 8_388_608 or not raw.endswith(b"\n") or b"\r" in raw or b" " in raw:
        raise ValueError("output framing")
    rows = [x.split("\t") for x in raw.decode("ascii")[:-1].split("\n")]
    if any(not x[0] or sum(map(len, x))+len(x)-1 > 1024 for x in rows):
        raise ValueError("output line framing")
    offset, bound = 0, case["profile"][4]
    def take(tag, count):
        nonlocal offset
        if offset >= len(rows) or len(rows[offset]) != count or rows[offset][0] != tag:
            raise ValueError("output record mismatch: "+tag)
        row = rows[offset][1:]; offset += 1; return row
    def interval(text):
        lo, hi = map(number, text)
        if not -bound <= lo <= hi <= 0:
            raise ValueError("negative interval domain")
        return [lo, hi]
    take("HEPTA_PROGRESS_TAIL_TABLE_NDU_RESULT_V1", 1)
    if take("BIND", 5) != case["bindings"] or take("INPUT", 2) != [hashlib.sha256(input_raw).hexdigest()]:
        raise ValueError("input identity")
    if take("PROFILE", 7) != words(case["profile"]):
        raise ValueError("profile identity")
    if list(map(integer, take("COUNTS", 4))) != [case["layers"], len(case["nodes"]), case["counts"]["edges"]]:
        raise ValueError("count identity")
    row = take("ROOT", 9)
    root_id, work, gate = integer(row[0]), integer(row[6]), integer(row[7])
    opt, policy, gap = interval(row[1:3]), interval(row[3:5]), number(row[5])
    if root_id != case["initial"] or not 0 < work <= 10_000_000 or gate not in (0, 1):
        raise ValueError("root counter or identity")
    if not 0 <= gap <= bound or gap < max(0.0, opt[1]-policy[0]) or gate != int(gap <= 1e-8):
        raise ValueError("root loss or precision flag")
    stats = dict(zip(("center_point_calls", "linear_backups", "cosh_terms", "log_terms",
                     "geometric_nodes", "tail_scalar_steps"), map(integer, take("NUMERIC", 7))))
    table_words = take("TABLE", 15)
    keys = ("enabled","cold_roots","zero_nodes","windows","interpolated","fallback",
            "window_rejections","geometric_rows","tail_lookups","cold_started","cold_operations")
    table = dict(zip(keys,map(integer,table_words[:11])))
    table.update(zip(("domain","first","remainder"),map(number,table_words[11:])))
    if len(stderr)>2048 or not stderr.endswith(b"\n") or stderr.decode("ascii").splitlines() != [
            "COLD_TABLE_V1\t"+"\t".join(table_words)]:
        raise ValueError("cold diagnostic binding")
    if (table["enabled"] not in (0,1) or not 0<=table["domain"]<=bound
            or table["first"]>0 or table["remainder"]<0
            or not 0<table["cold_started"]<table["cold_started"]+table["cold_operations"]<work):
        raise ValueError("cold phase/domain accounting")
    if take("AUTHORITY", 2) != ["DENY_ALL"]:
        raise ValueError("authority")
    states, selected_services, refined_steps = [], 0, 0
    for n in case["nodes"]:
        row = take("STATE", 8); i = n["id"]
        if list(map(integer, row[:2])) != [i, n["layer"]]:
            raise ValueError("state order")
        choice = row[2] if row[2] in ("-", "TAIL") else integer(row[2])
        r = dict(choice=choice, optimal=interval(row[3:5]), policy=interval(row[5:7]), actions=[])
        if r["optimal"][1] < r["policy"][0]:
            raise ValueError("contradictory state intervals")
        if n["layer"] == case["layers"]-1:
            if choice != "-" or r["optimal"] != r["policy"]:
                raise ValueError("terminal shape")
        else:
            for j, _ in enumerate(n["actions"]):
                row = take("ACTION", 5)
                if list(map(integer, row[:2])) != [i, j]:
                    raise ValueError("action order")
                r["actions"].append(interval(row[2:4]))
            row = take("TAIL", 7); remaining = case["layers"]-1-n["layer"]
            if list(map(integer, row[:2])) != [i, remaining]:
                raise ValueError("tail identity")
            tail, pruned, refined = interval(row[2:4]), integer(row[4]), integer(row[5])
            if pruned not in (0, 1) or refined not in (0, 1) or pruned+refined > 1:
                raise ValueError("tail flags")
            if pruned and (not r["actions"] or tail[1] > max(x[0] for x in r["actions"])):
                raise ValueError("unsupported pruning")
            if refined != int(case["profile"][2] > 0 and not pruned):
                raise ValueError("nonlinear refinement flag")
            r.update(tail=tail, pruned=pruned, refined=refined)
            alternatives = [*r["actions"], tail]
            best = max(range(len(alternatives)), key=lambda j: alternatives[j][0])
            selected = "TAIL" if best == len(n["actions"]) else best
            if choice != selected or r["optimal"] != [alternatives[best][0], max(x[1] for x in alternatives)]:
                raise ValueError("max-lower choice or optimal interval")
            if choice == "TAIL" and r["policy"] != tail:
                raise ValueError("macro fixed-policy interval")
            selected_services += int(choice != "TAIL"); refined_steps += remaining*refined
        states.append(r)
    if offset != len(rows) or states[root_id]["optimal"] != opt or states[root_id]["policy"] != policy:
        raise ValueError("extra output or conflicting root")
    services = sum(len(n["actions"]) for n in case["nodes"])
    backups = services+selected_services+refined_steps
    nonlinear = case["profile"][2] > 0
    if (table["interpolated"]+table["fallback"] != backups
            or table["tail_lookups"] != sum(n["layer"]<case["layers"]-1 for n in case["nodes"])
            or table["geometric_rows"] != (2 if nonlinear else 1)*(case["layers"]-1)
            or stats["center_point_calls"] != table["cold_roots"]+(table["fallback"] if nonlinear else 0)
            or stats["linear_backups"] != (0 if nonlinear else table["fallback"])
            or stats["geometric_nodes"] != 0 or stats["tail_scalar_steps"] != refined_steps
            or stats["cosh_terms"]>32*stats["center_point_calls"]
            or stats["log_terms"]>256*stats["center_point_calls"]):
        raise ValueError("new scalar and shared-table diagnostic accounting")
    if table["enabled"]:
        if (not nonlinear or not 3<=table["cold_roots"]<=256 or table["zero_nodes"] != 1
                or table["windows"] != table["cold_roots"]-2
                or table["first"] != -table["cold_roots"]/64
                or table["window_rejections"] != table["fallback"]
                or table["remainder"]>1e-10):
            raise ValueError("enabled cold table shape")
    elif any(table[k] for k in ("cold_roots","zero_nodes","windows","interpolated","window_rejections")):
        raise ValueError("disabled table performed cold/query work")
    if table["cold_operations"] < table["cold_roots"]+table["windows"]+table["geometric_rows"]:
        raise ValueError("uncharged cold construction")
    f = Fraction.from_float
    terminal = max(-n["terminal"] for n in case["nodes"])
    fee = max([0]+[n["wait_fee"] for n in case["nodes"] if n["layer"]<case["layers"]-1]+
              [a["fee"] for n in case["nodes"] for a in n["actions"]])
    required = min(f(bound),Fraction(terminal+(case["layers"]-1)*fee,SCALE))
    if f(table["domain"]) < required:
        raise ValueError("unjustified whole-graph range")
    if table["enabled"]:
        rho,lam=map(f,case["profile"][1:3]);a=1+rho-lam
        exact_remainder=(15*lam**3/a**7+20*lam**2/a**6+6*lam/a**5)/Fraction(24*64**4)
        if f(table["remainder"]) < exact_remainder or f(table["first"]) < -f(bound):
            raise ValueError("cubic real remainder or grid domain")
    for state in states:
        intervals=[state["optimal"],state["policy"],*state["actions"]]
        if "tail" in state: intervals.append(state["tail"])
        if any(x[0] < -table["domain"] for x in intervals):
            raise ValueError("state outside justified shared range")
    return dict(root_id=root_id, optimal=opt, policy=policy, gap=gap, work=work,
                precision=bool(gate), stats=stats, table=table, states=states)
