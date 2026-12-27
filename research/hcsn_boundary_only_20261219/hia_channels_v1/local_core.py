"""Small independent evaluator for the emitted scalar subset; NOT HIA admission."""


class CoreTrap(RuntimeError):
    pass


def _typed(value, kind):
    if kind == "bool" and type(value) is bool:
        return value
    if kind == "i64" and type(value) is int:
        if -(1 << 63) <= value < (1 << 63):
            return value
        raise CoreTrap("overflow")
    raise TypeError((kind, value))


def check_emitted_shape(program):
    """Check the narrow producer shape, SSA visibility and reachable block graph."""
    if set(program) != {"schema", "module", "functions", "exports"}:
        raise ValueError("unexpected top-level fields")
    if program["schema"] != "hepta.hia.program.v6":
        raise ValueError("unexpected schema")
    functions = {f["name"]: f for f in program["functions"]}
    if len(functions) != len(program["functions"]) or len(set(program["exports"])) != len(program["exports"]):
        raise ValueError("duplicate function or export")
    if not set(program["exports"]) <= functions.keys():
        raise ValueError("undefined export")
    for function in functions.values():
        if set(function) != {"name", "params", "returns", "effects", "entry", "blocks"}:
            raise ValueError("unexpected function fields")
        blocks = {b["id"]: b for b in function["blocks"]}
        if len(blocks) != len(function["blocks"]) or blocks[function["entry"]]["params"] != function["params"]:
            raise ValueError("block identity or entry mismatch")
        names, edges = set(), {}
        for block in function["blocks"]:
            if set(block) != {"id", "params", "ops", "term"}:
                raise ValueError("unexpected block fields")
            local = set()
            for param in block["params"]:
                if set(param) != {"name", "type"} or param["name"] in names:
                    raise ValueError("invalid block parameter")
                names.add(param["name"])
                local.add(param["name"])
            for instruction in block["ops"]:
                if set(instruction) != {"op", "args", "out", "attrs"} or not set(instruction["args"]) <= local:
                    raise ValueError("instruction fields or nonlocal input")
                for output in instruction["out"]:
                    if set(output) != {"name", "type"} or output["name"] in names:
                        raise ValueError("invalid SSA definition")
                    names.add(output["name"])
                    local.add(output["name"])
            term = block["term"]
            branches = [term["then"], term["else"]] if term["op"] == "branch" else []
            if term["op"] == "ret" and not set(term["values"]) <= local:
                raise ValueError("nonlocal return")
            if term["op"] == "branch" and term["cond"] not in local:
                raise ValueError("nonlocal condition")
            for edge in branches:
                if edge["target"] == function["entry"] or edge["target"] not in blocks:
                    raise ValueError("invalid block edge")
                if not set(edge["args"]) <= local or len(edge["args"]) != len(blocks[edge["target"]]["params"]):
                    raise ValueError("invalid edge arguments")
            edges[block["id"]] = [edge["target"] for edge in branches]
        reachable, pending = set(), [function["entry"]]
        while pending:
            current = pending.pop()
            if current not in reachable:
                reachable.add(current)
                pending.extend(edges[current])
        if reachable != blocks.keys():
            raise ValueError("unreachable block")


def evaluate(program, name, arguments, stats=None, internal=False):
    """Execute only the given JSON operations, using checked scalar semantics."""
    if not internal and name not in program["exports"]:
        raise ValueError("function is not exported")
    function = next(f for f in program["functions"] if f["name"] == name)
    if len(arguments) != len(function["params"]):
        raise ValueError("argument arity")
    blocks = {b["id"]: b for b in function["blocks"]}
    current = function["entry"]
    for _ in range(16):
        block = blocks[current]
        values = {p["name"]: _typed(value, p["type"]) for p, value in zip(block["params"], arguments)}
        for instruction in block["ops"]:
            op, attrs = instruction["op"], instruction["attrs"]
            args = [values[key] for key in instruction["args"]]
            if stats is not None:
                stats[op] = stats.get(op, 0) + 1
            if op == "const":
                result = attrs["value"]
            elif op == "call":
                result = evaluate(program, attrs["function"], args, stats, internal=True)[0]
            elif op == "select":
                result = args[1] if _typed(args[0], "bool") else args[2]
            elif op == "bool.and":
                result = _typed(args[0], "bool") and _typed(args[1], "bool")
            elif op == "compare.ge":
                result = args[0] >= args[1]
            elif op == "compare.le":
                result = args[0] <= args[1]
            elif op == "int.add.checked":
                result = args[0] + args[1]
            elif op == "int.sub.checked":
                result = args[0] - args[1]
            elif op == "int.mul.checked":
                result = args[0] * args[1]
            elif op == "int.div.checked":
                if args[1] == 0:
                    raise CoreTrap("division_by_zero")
                quotient = abs(args[0]) // abs(args[1])
                result = -quotient if (args[0] < 0) != (args[1] < 0) else quotient
            else:
                raise ValueError("unsupported local evaluator operation: " + op)
            output, = instruction["out"]
            values[output["name"]] = _typed(result, output["type"])
        term = block["term"]
        if term["op"] == "ret":
            return [_typed(values[key], kind) for key, kind in zip(term["values"], function["returns"])]
        if term["op"] == "trap":
            raise CoreTrap(term["code"])
        if term["op"] != "branch":
            raise ValueError("unsupported local evaluator terminator")
        edge = term["then"] if _typed(values[term["cond"]], "bool") else term["else"]
        current, arguments = edge["target"], [values[key] for key in edge["args"]]
    raise RuntimeError("local block-step limit exceeded")
