"""Strict bounded codec for the separately specified progress-tail probe."""
import hashlib
import math
import re
import struct

SCALE = 10_000_000_000


def words(profile):
    return [struct.pack(">d", x).hex() for x in profile]


def encode(case):
    lines = [["HEPTA_PROGRESS_TAIL_NDU_V1"], ["BIND", *case["bindings"]],
        ["PROFILE", *words(case["profile"])],
        ["GRAPH", case["layers"], len(case["nodes"]), case["counts"]["edges"], case["initial"], SCALE]]
    for n in case["nodes"]:
        lines.append(["NODE", n["id"], n["layer"], len(n["actions"])])
        if n["layer"] == case["layers"]-1:
            lines.append(["TERMINAL", n["id"], n["terminal"]])
        else:
            lines.append(["TAIL", n["id"], n["terminal"], n["wait_fee"]])
            lines.extend(["ACTION", n["id"], j, a["fee"], a["next"]] for j, a in enumerate(n["actions"]))
    raw = ("\n".join("\t".join(map(str, x)) for x in lines)+"\n").encode("ascii")
    if len(raw) > 2_097_152 or max(map(len, raw.splitlines())) > 512:
        raise ValueError("input framing bound")
    return raw


def integer(word):
    if re.fullmatch(r"0|[1-9][0-9]*", word) is None:
        raise ValueError("noncanonical integer")
    return int(word)


def number(word):
    if re.fullmatch(r"-?[0-9]\.[0-9]{17}e[+-]?[0-9]{1,3}", word) is None:
        raise ValueError("noncanonical endpoint")
    x = float(word)
    if not math.isfinite(x):
        raise ValueError("nonfinite endpoint")
    return x


def decode(raw, case, input_raw):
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
    take("HEPTA_PROGRESS_TAIL_NDU_RESULT_V1", 1)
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
    expected_geom = (2 if nonlinear else 1)*sum((case["layers"]-1-n["layer"]).bit_length()+1
        for n in case["nodes"] if n["layer"] < case["layers"]-1)
    if (stats["center_point_calls"] != (backups if nonlinear else 0)
            or stats["linear_backups"] != (0 if nonlinear else backups)
            or stats["tail_scalar_steps"] != refined_steps or stats["geometric_nodes"] != expected_geom
            or stats["cosh_terms"] > 32*stats["center_point_calls"]
            or stats["log_terms"] > 256*stats["center_point_calls"]):
        raise ValueError("numeric diagnostic accounting")
    return dict(root_id=root_id, optimal=opt, policy=policy, gap=gap, work=work,
                precision=bool(gate), stats=stats, states=states)
