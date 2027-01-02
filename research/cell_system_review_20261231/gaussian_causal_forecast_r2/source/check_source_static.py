"""Text/AST identity and conservative source-step accounting; no HIA evaluation."""
import ast
import hashlib
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE_SHA = "522c41deeb3846e587ccc004b846cc3a1fcbfd97d794b6d45b45146002c564f4"
REUSED = ("add64", "mish_log32_shrjam_r46_v1", "mul64", "multiply_high", "pack64",
          "shrjam", "gp_pairwise", "gp_scan_range", "gp_equal_words", "gp_copy_words",
          "gp_predict_minus", "gp_model_valid")


def need(condition, message):
    if not condition:
        raise ValueError(message)


def split_functions(raw):
    parts = re.split(r"(?m)(?=^fn )", raw.decode("ascii"))
    result = {}
    for part in parts[1:]:
        name = re.match(r"fn ([A-Za-z0-9_]+)\(", part).group(1)
        need(name not in result, "unique function names")
        result[name] = part
    return result


def inventory(source):
    result = {}
    function = block = None
    for line in source.splitlines():
        if line.startswith("fn "):
            function = line.split("(", 1)[0][3:]
            result[function] = {}
        elif line.startswith("block "):
            block = line.split("(", 1)[0][6:]
            need(block not in result[function], "unique block names")
            result[function][block] = {"ticks": 0, "calls": []}
        elif line.startswith("  "):
            result[function][block]["ticks"] += 1
            if re.search(r"\bcall\(", line):
                result[function][block]["calls"].append(json.loads(line[line.index("{"):])["function"])
    return result


def conservative_steps(blocks):
    def base(name):
        return 1 + sum(row["ticks"] for row in blocks[name].values())

    def tick(name, block):
        return blocks[name][block]["ticks"]

    jam = base("shrjam") + base("mish_log32_shrjam_r46_v1")
    pack = base("pack64") + tick("pack64", "b3") + 2 * jam
    complement_pack = pack + 11 * tick("pack64", "b6") + 10 * tick("pack64", "b7")
    add = base("add64") + jam + pack
    add_complement = base("add64") + jam + complement_pack
    multiply = base("mul64") + base("multiply_high") + pack

    def scan(n):
        return base("gp_scan_range") + n * tick("gp_scan_range", "scan") + (n - 1) * tick("gp_scan_range", "load")

    def equal(n):
        return base("gp_equal_words") + n * tick("gp_equal_words", "scan") + (n - 1) * tick("gp_equal_words", "load")

    def copy(n):
        return base("gp_copy_words") + n * tick("gp_copy_words", "scan") + (n - 1) * tick("gp_copy_words", "copy")

    def tree(n):
        count, levels, visits = n, 0, 0
        while count > 1:
            count = (count + 1) // 2
            levels += 1
            visits += count
        b = blocks["gp_pairwise"]
        cost = (1 + b["entry"]["ticks"] + (levels + 1) * b["level"]["ticks"] +
                (visits + levels) * b["scan"]["ticks"] + visits * b["load"]["ticks"] +
                (n - 1) * b["pair"]["ticks"] + visits * b["write"]["ticks"] +
                levels * b["next"]["ticks"] + b["done"]["ticks"] + (n - 1) * add)
        return cost

    model = (base("gp_model_valid") + 33 * tick("gp_model_valid", "complements") +
             32 * tick("gp_model_valid", "check") + 6 * scan(33) + 66 * add_complement)
    predict = base("gp_predict_minus") + 2 * multiply + add
    core = (base("gp_forecast") + 1089 * tick("gp_forecast", "scan") +
            1088 * tick("gp_forecast", "node") + model + equal(4) + scan(2178) +
            copy(2178) + tree(2178) + tree(1089) + 2178 * predict + 2178 * multiply + 1089 * add)
    packed = base("f0") + copy(214) + copy(2198) + core
    return {"add_positive": add, "add_complement": add_complement, "multiply_normal": multiply,
            "tree1089": tree(1089), "tree2178": tree(2178), "model_check": model,
            "forecast_core_upper": core, "packed_f0_upper": packed,
            "assumptions": ["all accepted forward products and sums are positive normal",
                            "at most one right pack iteration, no positive left normalization",
                            "complement difference at least 2^-11, at most eleven left pack iterations",
                            "all-block sums deliberately include mutually exclusive paths"],
            "scope": "source-count conditional bound, not official parse, VM or native timing"}


def main():
    baseline = (ROOT / "baseline/hia/gaussian_pairwise_frame.hepta").read_bytes()
    candidate = (ROOT / "gaussian_pairwise_forecast.hepta").read_bytes()
    need(hashlib.sha256(baseline).hexdigest() == BASE_SHA, "fixed baseline")
    old, new = split_functions(baseline), split_functions(candidate)
    need(len(old) == 19 and set(new) == set(REUSED) | {"f0", "gp_forecast"}, "function closure")
    reused = []
    for name in REUSED:
        need(old[name] == new[name], "reused function differs: " + name)
        raw = new[name].encode("ascii")
        reused.append({"name": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
    op_pattern = r"(?m)^  (?:[A-Za-z0-9_]+:[A-Za-z0-9_]+|_) = ([A-Za-z0-9_.]+)\("
    old_ops = set(re.findall(op_pattern, baseline.decode("ascii")))
    new_ops = set(re.findall(op_pattern, candidate.decode("ascii")))
    need(new_ops <= old_ops, "all candidate opcodes occur in the fixed real Core")
    blocks = inventory(candidate.decode("ascii"))
    calls = {name for fn in blocks.values() for row in fn.values() for name in row["calls"]}
    need(calls <= new.keys(), "closed direct call names")
    need(not any(name in new for name in ("gp_seed", "gp_step", "gp_div_normal")), "no transition/division function")
    parsed = {}
    for name in ("generate_forecast.py", "forecast_reference.py", "materialize_panel.py", "check_source_static.py"):
        raw = (ROOT / name).read_bytes()
        tree = ast.parse(raw, filename=name)
        parsed[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        if name == "materialize_panel.py":
            definition = next(node for node in tree.body if isinstance(node, ast.Assign)
                              and any(isinstance(target, ast.Name) and target.id == "NEGATIVES" for target in node.targets))
            names = [node.elts[0].value for node in definition.value.elts]
            need(len(names) == len(set(names)) == 34, "frozen rejection definition count")
    limits = conservative_steps(blocks)
    need(limits["packed_f0_upper"] < 10_000_000, "static ten-million step cap")
    result = {"schema": "gaussian-causal-forecast.static-check.r0", "status": "source_checks_passed",
              "candidate_bytes": len(candidate), "candidate_sha256": hashlib.sha256(candidate).hexdigest(),
              "functions": len(blocks), "blocks": sum(len(fn) for fn in blocks.values()),
              "operations_and_terminators": sum(row["ticks"] for fn in blocks.values() for row in fn.values()),
              "reused_functions": reused, "opcodes": sorted(new_ops), "python_AST": parsed,
              "step_bound": limits, "planned_distinct_positive": 6, "planned_reject": 34,
              "planned_native_calls": 46, "reference_numeric_execution": 0,
              "official_parse": 0, "compile": 0, "VM": 0, "native": 0,
              "scientific_samples": 0, "owner_adoption": 0}
    raw = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
    with (ROOT / "STATIC_CHECK_RESULT_R0.json").open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({key: value for key, value in result.items()
                      if key not in ("reused_functions", "python_AST", "opcodes")}, sort_keys=True))


if __name__ == "__main__":
    main()
