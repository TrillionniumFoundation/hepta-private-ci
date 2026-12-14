"""Construct the actual documented HIA primitive Core (no source frontend)."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
from gate import U64_MAX
from test_gate import native_cases, oracle

def param(name, typ="u64"):
    return {"name": name, "type": typ}

def op(name, args, out, typ="u64", **attrs):
    return {"op": name, "args": list(args), "out": [param(out, typ)], "attrs": attrs}

def const(name, value, typ="u64"):
    return op("const", [], name, typ, value=value)

def branch(cond, yes, yes_args, no="refuse", no_args=()):
    return {"op": "branch", "cond": cond,
            "then": {"target": yes, "args": list(yes_args)},
            "else": {"target": no, "args": list(no_args)}}

def jump(target, args):
    return {"op": "jump", "target": target, "args": list(args)}

def block(name, params, ops, term):
    return {"id": name, "params": [param(n) for n in params], "ops": ops, "term": term}

def program():
    args = ["m", "h", "ua_hi", "ua_lo", "ub_hi", "ub_lo"]
    blocks = [
        block("entry", args, [
            const("zero", 0), const("one", 1), const("m_cap", 2**28),
            const("h_cap", 128),
            op("compare.ge", ["m", "one"], "m_positive", "bool"),
            op("compare.le", ["m", "m_cap"], "m_bounded", "bool"),
            op("compare.ge", ["h", "one"], "h_positive", "bool"),
            op("compare.le", ["h", "h_cap"], "h_bounded", "bool"),
            op("compare.eq", ["ua_hi", "zero"], "ua_high_zero", "bool"),
            op("compare.eq", ["ub_hi", "zero"], "ub_high_zero", "bool"),
            op("bool.and", ["m_positive", "m_bounded"], "m_valid", "bool"),
            op("bool.and", ["h_positive", "h_bounded"], "h_valid", "bool"),
            op("bool.and", ["ua_high_zero", "ub_high_zero"], "highs_zero", "bool"),
            op("bool.and", ["m_valid", "h_valid"], "domain_valid", "bool"),
            op("bool.and", ["domain_valid", "highs_zero"], "entry_valid", "bool"),
        ], branch("entry_valid", "cap_check", ["m", "h", "ua_lo", "ub_lo"])),
        block("cap_check", ["c_m", "c_h", "c_a", "c_b"], [
            const("c_cap", 2**28),
            op("compare.eq", ["c_m", "c_cap"], "at_cap", "bool"),
        ], branch("at_cap", "cap_value", ["c_h", "c_a", "c_b"],
                  "small_value", ["c_m", "c_h", "c_a", "c_b"])),
        block("cap_value", ["cap_h", "cap_a", "cap_b"], [
            const("cap_zm1", U64_MAX),
        ], jump("threshold", ["cap_zm1", "cap_h", "cap_a", "cap_b"])),
        block("small_value", ["s_m", "s_h", "s_a", "s_b"], [
            const("shift_eight", 8), const("s_one", 1),
            op("int.mul.checked", ["s_m", "s_m"], "m_squared"),
            op("int.shl.checked", ["m_squared", "shift_eight"], "z_small"),
            op("int.sub.checked", ["z_small", "s_one"], "small_zm1"),
        ], jump("threshold", ["small_zm1", "s_h", "s_a", "s_b"])),
        block("threshold", ["t_zm1", "t_h", "t_a", "t_b"], [
            const("two", 2),
            op("int.mul.checked", ["two", "t_h"], "denominator"),
            op("int.div.checked", ["t_zm1", "denominator"], "limit"),
            op("compare.le", ["t_a", "limit"], "first_fits", "bool"),
        ], branch("first_fits", "last_check", ["limit", "t_a", "t_b"])),
        block("last_check", ["last_limit", "last_a", "last_b"], [
            op("int.sub.checked", ["last_limit", "last_a"], "remaining"),
            op("compare.le", ["last_b", "remaining"], "accepted", "bool"),
        ], {"op": "ret", "values": ["accepted"]}),
        block("refuse", [], [const("refused", False, "bool")],
              {"op": "ret", "values": ["refused"]}),
    ]
    return {"schema": "hepta.hia.program.v1", "module": "r17_two_norm_gate",
            "exports": ["two_norm_gate"],
            "functions": [{"name": "two_norm_gate", "params": [param(n) for n in args],
                           "returns": ["bool"], "effects": ["trap"], "entry": "entry",
                           "blocks": blocks}]}

def evaluate_local_core(core, args):
    # Small independent reader of this actual JSON graph, not a HIA admission
    # or native validator. Only documented operations used by this core exist.
    fn = core["functions"][0]
    blocks = {b["id"]: b for b in fn["blocks"]}
    bid, incoming = fn["entry"], tuple(args)
    seen = set()
    while True:
        if bid in seen:
            raise ValueError("unexpected loop")
        seen.add(bid)
        b = blocks[bid]
        if len(incoming) != len(b["params"]):
            raise ValueError("edge arity")
        values = {p["name"]: v for p, v in zip(b["params"], incoming)}
        for ins in b["ops"]:
            name = ins["op"]
            av = [values[n] for n in ins["args"]]
            if name == "const":
                v = ins["attrs"]["value"]
            elif name == "compare.eq":
                v = av[0] == av[1]
            elif name == "compare.le":
                v = av[0] <= av[1]
            elif name == "compare.ge":
                v = av[0] >= av[1]
            elif name == "bool.and":
                v = av[0] and av[1]
            elif name == "int.mul.checked":
                v = av[0] * av[1]
                if not 0 <= v <= U64_MAX:
                    raise ArithmeticError("Core multiply trap")
            elif name == "int.sub.checked":
                v = av[0] - av[1]
                if not 0 <= v <= U64_MAX:
                    raise ArithmeticError("Core subtraction trap")
            elif name == "int.div.checked":
                if av[1] == 0:
                    raise ArithmeticError("Core division trap")
                v = av[0] // av[1]
            elif name == "int.shl.checked":
                if not 0 <= av[1] < 64:
                    raise ArithmeticError("Core shift trap")
                v = (av[0] << av[1]) & U64_MAX
                if v != av[0] << av[1]:
                    raise ArithmeticError("reached lost-bit shift")
            else:
                raise ValueError("unexpected operation: "+name)
            out = ins["out"][0]
            if out["type"] == "bool" and type(v) is not bool:
                raise ValueError("non-bool output")
            if out["type"] == "u64" and (type(v) is not int or not 0 <= v <= U64_MAX):
                raise ValueError("non-u64 output")
            values[out["name"]] = v
        term = b["term"]
        if term["op"] == "ret":
            return tuple(values[n] for n in term["values"])
        if term["op"] == "branch":
            edge = term["then"] if values[term["cond"]] else term["else"]
        elif term["op"] == "jump":
            edge = term
        else:
            raise ValueError("unexpected terminator")
        bid, incoming = edge["target"], tuple(values[n] for n in edge["args"])

if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    frozen = json.loads((root/"FROZEN_IMPLEMENTATION.json").read_text())
    for name, sha in frozen["sources"].items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest() != sha:
            raise ValueError("frozen source changed")
    core = program()
    raw = (json.dumps(core, sort_keys=True, separators=(",", ":"))+"\n").encode()
    (root/"two_norm_gate.hia.json").write_bytes(raw)
    observed = []
    for label, args in native_cases():
        got = evaluate_local_core(core, args)
        want = (oracle(*args),)
        if got != want:
            raise RuntimeError("actual Core graph mismatch: "+repr(args))
        observed.append(got[0])
    result = {"core_source_sha256": hashlib.sha256(raw).hexdigest(),
              "bytes": len(raw), "schema": core["schema"],
              "functions": 1, "blocks": len(core["functions"][0]["blocks"]),
              "operations": sum(len(b["ops"]) for b in core["functions"][0]["blocks"]),
              "local_graph_cases": len(observed), "local_graph_disagreements": 0,
              "native_execution": False, "HIA_admission": False}
    (root/"results").mkdir(exist_ok=True)
    (root/"results/core_construction.json").write_text(
        json.dumps(result, sort_keys=True, indent=2)+"\n")
    print(json.dumps(result, sort_keys=True))

