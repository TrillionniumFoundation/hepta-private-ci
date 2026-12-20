"""Construct fixed Core JSON only. Never interpret Core or compute any utility."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

CORE_SCHEMA = "hepta.hia.program.v1"
MODULE = "hia_q16_exact"
FUNCTION = "ndu_q16_exact"
Q = 65536
MENU_SHA256 = "059f3c17613389706b94e5a969f62b21b47036023e9436c31e994bd1a148b0b2"
LIVE_PINS = {
    "CORE_LANGUAGE_PART1.md": "cfb1bdaac0199e8a4288063d1c07b68e4fdddec6fbec310939099e0b60601d91",
    "BACKEND.json": "570b70a1ed35b8e61057d135730e81a86fe19a005d6ce194e303ebb90cc53f1b",
    "VALIDATION.json": "b896957f7cdf7894c5420ccbe5f78f41f8c93743de16d95bacecdd6dbdba6c7e",
    "WORKLOAD_SCHEMA.json": "2ea49753d2ac8988e510c1e69b045443a305f9fb3e2dabc9f75039ea0d2b92ca",
    "TARGET.json": "8c85ce876ef967d602c3e78eeb26151f51d20bc870273db94907455bb5c75a10",
}
ALLOWED = {
    "const", "int.cast", "int.add.checked", "int.sub.checked",
    "int.mul.checked", "int.div.checked", "int.rem.checked",
    "compare.le", "compare.lt", "compare.ge", "compare.eq", "bool.and", "bool.or", "select",
}


def typed(name, type_name):
    return {"name": name, "type": type_name}


def instruction(name, opcode, args, type_name, attrs=None):
    return {
        "op": opcode,
        "args": list(args),
        "out": [typed(name, type_name)],
        "attrs": {} if attrs is None else dict(attrs),
    }


def construct():
    if CORE_SCHEMA == "__LIVE_SCHEMA_PENDING__":
        raise RuntimeError("live Core schema must be bound before metadata generation")
    params = [typed("p", "u32"), typed("a", "u32"), typed("b", "u32")]
    entry_ops = [
        instruction("entry_q", "const", [], "u32", {"value": Q}),
        instruction("entry_p_ok", "compare.le", ["p", "entry_q"], "bool"),
        instruction("entry_a_ok", "compare.le", ["a", "entry_q"], "bool"),
        instruction("entry_b_ok", "compare.le", ["b", "entry_q"], "bool"),
        instruction("entry_pa_ok", "bool.and", ["entry_p_ok", "entry_a_ok"], "bool"),
        instruction("entry_all_ok", "bool.and", ["entry_pa_ok", "entry_b_ok"], "bool"),
    ]
    entry = {
        "id": "entry",
        "params": params,
        "ops": entry_ops,
        "term": {
            "op": "branch",
            "cond": "entry_all_ok",
            "then": {"target": "body", "args": ["p", "a", "b"]},
            "else": {"target": "invalid", "args": []},
        },
    }
    body_params = [typed("body_p", "u32"), typed("body_a", "u32"), typed("body_b", "u32")]
    ops = []

    def emit(name, opcode, args, type_name="u64", attrs=None):
        ops.append(instruction(name, opcode, args, type_name, attrs))
        return name

    constants = [
        ("c_zero", 0), ("c_one", 1), ("c_q", 65536),
        ("c_four_q2", 17179869184), ("c_d", 1125899906842624),
        ("c_du", 137438953472), ("c_36q2", 154618822656),
        ("c_rem_scale", 8192),
    ]
    for name, value in constants:
        emit(name, "const", [], attrs={"value": value})
    emit("p64", "int.cast", ["body_p"], attrs={"mode": "checked"})
    emit("a64", "int.cast", ["body_a"], attrs={"mode": "checked"})
    emit("b64", "int.cast", ["body_b"], attrs={"mode": "checked"})
    emit("q_minus_p", "int.sub.checked", ["c_q", "p64"])
    emit("a_ge_b", "compare.ge", ["a64", "b64"], "bool")
    emit("payoff_max", "select", ["a_ge_b", "a64", "b64"])
    emit("payoff_min", "select", ["a_ge_b", "b64", "a64"])
    emit("payoff_diff", "int.sub.checked", ["payoff_max", "payoff_min"])
    emit("p_times_a", "int.mul.checked", ["p64", "a64"])
    emit("complement_times_b", "int.mul.checked", ["q_minus_p", "b64"])
    emit("s_numerator", "int.add.checked", ["p_times_a", "complement_times_b"])
    emit("probability_product", "int.mul.checked", ["p64", "q_minus_p"])
    emit("payoff_diff_squared", "int.mul.checked", ["payoff_diff", "payoff_diff"])
    emit("n_numerator", "int.mul.checked", ["probability_product", "payoff_diff_squared"])
    emit("mean_floor", "int.div.checked", ["s_numerator", "c_q"])
    emit("mean_remainder", "int.rem.checked", ["s_numerator", "c_q"])
    emit("risk_floor", "int.div.checked", ["n_numerator", "c_d"])
    emit("risk_remainder", "int.rem.checked", ["n_numerator", "c_d"])
    emit("scaled_mean_remainder", "int.mul.checked", ["c_four_q2", "mean_remainder"])
    emit("borrow_bool", "compare.lt", ["scaled_mean_remainder", "risk_remainder"], "bool")
    emit("borrow_u64", "select", ["borrow_bool", "c_one", "c_zero"])
    emit("ce_preborrow_floor", "int.sub.checked", ["mean_floor", "risk_floor"])
    emit("ce_floor", "int.sub.checked", ["ce_preborrow_floor", "borrow_u64"])
    emit("mean_rem_ge_risk_rem", "compare.ge", ["scaled_mean_remainder", "risk_remainder"], "bool")
    emit("rem_max", "select", ["mean_rem_ge_risk_rem", "scaled_mean_remainder", "risk_remainder"])
    emit("rem_min", "select", ["mean_rem_ge_risk_rem", "risk_remainder", "scaled_mean_remainder"])
    emit("rem_abs_difference", "int.sub.checked", ["rem_max", "rem_min"])
    emit("rem_complement", "int.sub.checked", ["c_d", "rem_abs_difference"])
    emit("ce_remainder", "select", ["mean_rem_ge_risk_rem", "rem_abs_difference", "rem_complement"])
    previous = "c_zero"
    stage_names = []
    for bit in range(15, -1, -1):
        prefix = "bit" + str(bit).zfill(2) + "_"
        bit_value = emit(prefix + "value", "const", [], attrs={"value": 1 << bit})
        trial = emit(prefix + "trial", "int.add.checked", [previous, bit_value])
        squared = emit(prefix + "trial_squared", "int.mul.checked", [trial, trial])
        cubed = emit(prefix + "trial_cubed", "int.mul.checked", [squared, trial])
        linear = emit(prefix + "linear", "int.mul.checked", ["c_36q2", trial])
        numerator = emit(prefix + "numerator", "int.add.checked", [linear, cubed])
        quotient = emit(prefix + "quotient", "int.div.checked", [numerator, "c_du"])
        remainder = emit(prefix + "unscaled_remainder", "int.rem.checked", [numerator, "c_du"])
        scaled = emit(prefix + "scaled_remainder", "int.mul.checked", [remainder, "c_rem_scale"])
        floor_less = emit(prefix + "floor_less", "compare.lt", [quotient, "ce_floor"], "bool")
        floor_equal = emit(prefix + "floor_equal", "compare.eq", [quotient, "ce_floor"], "bool")
        remainder_le = emit(prefix + "remainder_le", "compare.le", [scaled, "ce_remainder"], "bool")
        equal_and_le = emit(prefix + "equal_and_le", "bool.and", [floor_equal, remainder_le], "bool")
        accept = emit(prefix + "accept", "bool.or", [floor_less, equal_and_le], "bool")
        previous = emit(prefix + "k", "select", [accept, trial, previous])
        stage_names.append(previous)
    emit("result_u32", "int.cast", [previous], "u32", {"mode": "checked"})
    body = {
        "id": "body", "params": body_params, "ops": ops,
        "term": {"op": "ret", "values": ["result_u32"]},
    }
    invalid = {"id": "invalid", "params": [], "ops": [], "term": {"op": "trap", "code": "bounds"}}
    core = {
        "schema": CORE_SCHEMA, "module": MODULE,
        "functions": [{
            "name": FUNCTION, "params": params, "returns": ["u32"],
            "effects": ["trap"], "entry": "entry", "blocks": [entry, body, invalid],
        }],
    }
    return core, stage_names


def inspect_structure(core, stage_names):
    """Check declared names/edges only; this is not a Core interpreter or verifier."""
    function = core["functions"][0]
    blocks = {block["id"]: block for block in function["blocks"]}
    if list(blocks) != ["entry", "body", "invalid"]:
        raise ValueError("fixed block order changed")
    if blocks["entry"]["params"] != function["params"]:
        raise ValueError("function and entry declarations differ")
    globally_defined = set()
    all_ops = Counter()
    typed_names = {}
    for block in function["blocks"]:
        local = {}
        for declaration in block["params"]:
            name, type_name = declaration["name"], declaration["type"]
            if name in globally_defined:
                raise ValueError("duplicate SSA definition")
            globally_defined.add(name)
            local[name] = type_name
        for op in block["ops"]:
            if op["op"] not in ALLOWED or len(op["out"]) != 1:
                raise ValueError("unexpected opcode or result count")
            if any(name not in local for name in op["args"]):
                raise ValueError("implicit cross-block or forward operand")
            declaration = op["out"][0]
            name, type_name = declaration["name"], declaration["type"]
            if name in globally_defined:
                raise ValueError("duplicate SSA definition")
            if type_name not in {"u32", "u64", "bool"}:
                raise ValueError("unexpected type")
            if op["op"] == "const":
                if op["args"] or set(op["attrs"]) != {"value"}:
                    raise ValueError("bad const declaration")
                value = op["attrs"]["value"]
                bits = 32 if type_name == "u32" else 64
                if type(value) is not int or not 0 <= value < (1 << bits):
                    raise ValueError("constant does not fit its declared integer type")
            elif op["op"] == "int.cast":
                if op["attrs"] != {"mode": "checked"}:
                    raise ValueError("cast must be checked")
            elif op["attrs"] != {}:
                raise ValueError("unexpected attrs")
            globally_defined.add(name)
            local[name] = type_name
            all_ops[op["op"]] += 1
        term = block["term"]
        if term["op"] == "branch":
            if local[term["cond"]] != "bool":
                raise ValueError("branch condition is not bool")
            for arm_name in ["then", "else"]:
                arm = term[arm_name]
                expected = blocks[arm["target"]]["params"]
                if len(arm["args"]) != len(expected):
                    raise ValueError("block-argument arity")
                if any(local[arg] != decl["type"] for arg, decl in zip(arm["args"], expected)):
                    raise ValueError("block-argument type")
        elif term["op"] == "ret":
            if [local[name] for name in term["values"]] != function["returns"]:
                raise ValueError("return declarations")
        elif term != {"op": "trap", "code": "bounds"}:
            raise ValueError("unexpected terminator")
        typed_names[block["id"]] = local
    if len(stage_names) != 16 or stage_names[-1] != "bit00_k":
        raise ValueError("greedy stage declarations")
    return {
        "block_count": len(blocks), "function_count": 1,
        "instruction_count": sum(all_ops.values()), "opcode_counts": dict(sorted(all_ops.items())),
        "ssa_definition_count": len(globally_defined),
        "greedy_stage_count": len(stage_names), "stage_names": stage_names,
        "all_core_arithmetic_unevaluated": True,
        "symbolic_names_and_edges_only": True,
        "native_validation_or_lowering_proof": False,
    }


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def write_new(path, data):
    if len(data) > 1048576:
        raise ValueError("single output exceeds fixed one-MiB cap")
    with path.open("xb") as stream:
        stream.write(data)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--live-dir", required=True)
    args = parser.parse_args()
    live = Path(args.live_dir)
    live_records = []
    live_objects = {}
    for name, expected_sha in LIVE_PINS.items():
        raw = (live / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected_sha:
            raise ValueError("live contract metadata pin mismatch: " + name)
        live_records.append({"name": name, "bytes": len(raw), "sha256": expected_sha})
        if name.endswith(".json"):
            live_objects[name] = json.loads(raw)
    if not ALLOWED.issubset(set(live_objects["BACKEND.json"]["opcodes"])):
        raise ValueError("generated opcode absent from pinned live backend")
    if CORE_SCHEMA not in live_objects["BACKEND.json"]["core_schemas"]:
        raise ValueError("Core schema absent from pinned live backend")
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=False)
    core, stages = construct()
    checks = inspect_structure(core, stages)
    core_bytes = json_bytes(core)
    source_bytes = Path(__file__).read_bytes()
    report = {
        "schema": "hia_q16_exact_core_metadata_build_v1",
        "status": "CORE_JSON_CONSTRUCTED_NO_CORE_OR_ORACLE_EXECUTION",
        "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
        "core_sha256": hashlib.sha256(core_bytes).hexdigest(),
        "core_bytes": len(core_bytes),
        "menu_sha256": MENU_SHA256,
        "live_contract_local_files": live_records,
        "independent_native_profile_operation_cap": live_objects["VALIDATION.json"]["independent_native_refinement"]["limits"]["operations"],
        "not_an_independent_native_refinement_result": True,
        "scope": "JSON construction and symbolic structure inspection only",
        "checks": checks,
    }
    write_new(out / "CORE.json", core_bytes)
    write_new(out / "CORE_BUILD.json", json_bytes(report))
    print(json.dumps({"status": report["status"], "core_sha256": report["core_sha256"], "core_bytes": len(core_bytes)}))


if __name__ == "__main__":
    main()
