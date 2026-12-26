"""Offline evaluator for the emitted unsigned acyclic subset, not HIA admission."""


class CoreTrap(RuntimeError):
    pass


def check_shape(program):
    if set(program) != {"schema", "module", "exports", "functions"} or program["schema"] != "hepta.hia.program.v6":
        raise ValueError("unexpected module shape")
    function, = program["functions"]
    if set(function) != {"name", "params", "returns", "effects", "entry", "blocks"}:
        raise ValueError("unexpected function fields")
    if program["exports"] != [function["name"]] or function["returns"] != ["u64"]:
        raise ValueError("unexpected public signature")
    blocks = {block["id"]: block for block in function["blocks"]}
    if set(blocks) != {"entry", "calculate", "invalid"} or function["entry"] != "entry":
        raise ValueError("unexpected CFG")
    if blocks["entry"]["params"] != function["params"]:
        raise ValueError("entry signature mismatch")
    names = set()
    for block in function["blocks"]:
        if set(block) != {"id", "params", "ops", "term"}:
            raise ValueError("unexpected block fields")
        local = set()
        for parameter in block["params"]:
            if set(parameter) != {"name", "type"} or parameter["name"] in names:
                raise ValueError("invalid block parameter")
            names.add(parameter["name"])
            local.add(parameter["name"])
        for instruction in block["ops"]:
            if set(instruction) != {"op", "args", "out", "attrs"} or not set(instruction["args"]) <= local:
                raise ValueError("unexpected instruction or nonlocal input")
            output, = instruction["out"]
            if set(output) != {"name", "type"} or output["name"] in names:
                raise ValueError("invalid SSA definition")
            names.add(output["name"])
            local.add(output["name"])
        term = block["term"]
        if term["op"] == "ret" and not set(term["values"]) <= local:
            raise ValueError("nonlocal return")
        if term["op"] == "branch":
            if term["cond"] not in local:
                raise ValueError("nonlocal branch condition")
            for edge in (term["then"], term["else"]):
                if edge["target"] not in {"calculate", "invalid"} or not set(edge["args"]) <= local:
                    raise ValueError("invalid branch edge")
                if len(edge["args"]) != len(blocks[edge["target"]]["params"]):
                    raise ValueError("edge arity mismatch")


def evaluate(program, encoded_margin, stats=None):
    if type(encoded_margin) is not int or not 0 <= encoded_margin < 1 << 64:
        raise TypeError("argument is not a u64 ABI value")
    function, = program["functions"]
    blocks = {block["id"]: block for block in function["blocks"]}
    current, arguments = function["entry"], [encoded_margin]
    for _ in range(3):
        block = blocks[current]
        values = {parameter["name"]: value for parameter, value in zip(block["params"], arguments)}
        for instruction in block["ops"]:
            op = instruction["op"]
            args = [values[name] for name in instruction["args"]]
            if stats is not None:
                stats[op] = stats.get(op, 0) + 1
            if op == "const":
                value = instruction["attrs"]["value"]
            elif op == "compare.le":
                value = args[0] <= args[1]
            elif op == "select":
                value = args[1] if args[0] else args[2]
            elif op == "int.sub.checked":
                value = args[0] - args[1]
            elif op == "int.add.checked":
                value = args[0] + args[1]
            elif op == "int.mul.checked":
                value = args[0] * args[1]
            elif op == "int.div.checked":
                if args[1] == 0:
                    raise CoreTrap("division_by_zero")
                value = args[0] // args[1]
            else:
                raise ValueError("unsupported local opcode: " + op)
            output, = instruction["out"]
            if output["type"] == "bool":
                if type(value) is not bool:
                    raise TypeError("invalid Boolean result")
            elif output["type"] != "u64" or type(value) is not int or not 0 <= value < 1 << 64:
                raise CoreTrap("overflow or invalid unsigned result")
            values[output["name"]] = value
        term = block["term"]
        if term["op"] == "ret":
            name, = term["values"]
            return values[name]
        if term["op"] == "trap":
            raise CoreTrap(term["code"])
        edge = term["then"] if values[term["cond"]] else term["else"]
        current, arguments = edge["target"], [values[name] for name in edge["args"]]
    raise RuntimeError("unexpected local control-flow depth")
