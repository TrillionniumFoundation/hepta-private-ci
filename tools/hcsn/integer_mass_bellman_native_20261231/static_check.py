"""Structural source checks only; this is not the HIA compiler or an executor."""
import hashlib
import json
import re
from pathlib import Path
from . import build, layout as L


def fields(raw):
    return [tuple(x.split(":")) for x in raw.split(",") if x]


def parse(source):
    functions = {}
    current = block = None
    for number, line in enumerate(source.splitlines(), 1):
        if line.startswith("hia-asm."):
            continue
        found = re.fullmatch(r"fn (\w+)\((.*)\) -> \((\w+)\) effects\((.*)\) entry\((\w+)\)", line)
        if found:
            name, args, result, effects, entry = found.groups()
            if name in functions:
                raise AssertionError("duplicate function")
            current = dict(args=fields(args), result=result, effects=set(effects.split(",")), entry=entry, blocks={})
            functions[name] = current
            continue
        found = re.fullmatch(r"block (\w+)\((.*)\)", line)
        if found:
            name, args = found.groups()
            if name in current["blocks"]:
                raise AssertionError("duplicate block")
            block = dict(args=fields(args), instructions=[], line=number)
            current["blocks"][name] = block
            continue
        if line == "end":
            current = block = None
            continue
        if not line.strip():
            continue
        if current is None or block is None:
            raise AssertionError((number, "instruction outside block"))
        block["instructions"].append((number, line.strip()))
    return functions


def check(source):
    functions = parse(source)
    calls = {name: set() for name in functions}
    instructions = branches = 0
    primitive = {"u8", "u32", "u64", "usize"}
    for name, function in functions.items():
        if function["blocks"][function["entry"]]["args"] != function["args"]:
            raise AssertionError("entry parameters differ")
        seen = set()
        for block_name, block in function["blocks"].items():
            kinds = dict(block["args"])
            if len(kinds) != len(block["args"]):
                raise AssertionError("duplicate block parameter")
            if seen.intersection(kinds):
                raise AssertionError("redefined SSA value")
            seen.update(kinds)
            terminated = False

            def edge(target, arguments):
                if target not in function["blocks"]:
                    raise AssertionError("missing branch target")
                actual = [kinds[a] for a in arguments.split(",") if a]
                expected = [kind for _, kind in function["blocks"][target]["args"]]
                if actual != expected:
                    raise AssertionError((name, block_name, target, actual, expected))

            for number, line in block["instructions"]:
                if terminated:
                    raise AssertionError((number, "instruction after terminator"))
                instructions += 1
                found = re.fullmatch(r"jump (\w+)\((.*)\)", line)
                if found:
                    edge(*found.groups()); terminated = True; branches += 1; continue
                found = re.fullmatch(r"branch (\w+) (\w+)\((.*?)\) (\w+)\((.*?)\)", line)
                if found:
                    condition, yes, ya, no, na = found.groups()
                    if kinds[condition] != "bool":
                        raise AssertionError("branch condition type")
                    edge(yes, ya); edge(no, na); terminated = True; branches += 2; continue
                found = re.fullmatch(r"ret\((\w+)\)", line)
                if found:
                    if kinds[found[1]] != function["result"]:
                        raise AssertionError("return type differs")
                    terminated = True; continue
                found = re.fullmatch(r"(?:(\w+):(\w+)|(_)) = ([\w.]+)\((.*?)\)(?: (\{.*\}))?", line)
                if not found:
                    raise AssertionError((number, line))
                value, result, discard, operation, arguments, attributes = found.groups()
                args = [x for x in arguments.split(",") if x]
                types = [kinds[x] for x in args]
                attrs = json.loads(attributes) if attributes else {}
                if operation == "const":
                    if types or result not in primitive or type(attrs.get("value")) is not int:
                        raise AssertionError("integer constant type")
                elif operation == "call":
                    target = attrs["function"]
                    if target not in functions or types != [kind for _, kind in functions[target]["args"]] or result != functions[target]["result"]:
                        raise AssertionError((number, "call signature", target))
                    if not functions[target]["effects"] <= function["effects"]:
                        raise AssertionError("undeclared callee effects")
                    calls[name].add(target)
                    if name == "integer_mass_bellman" and block_name not in ("initialize", "complete", "commit") and not block_name.startswith("run_"):
                        if "write" in functions[target]["effects"]:
                            raise AssertionError("write reachable in admission block")
                elif operation == "buffer.len":
                    if len(types) != 1 or types[0] not in ("readbuf", "mutbuf") or result != "usize":
                        raise AssertionError("buffer length type")
                elif operation == "buffer.load":
                    if len(types) != 2 or types[0] not in ("readbuf", "mutbuf") or types[1] != "usize" or result != "u8":
                        raise AssertionError("load type")
                elif operation == "buffer.store":
                    if types != ["mutbuf", "usize", "u8"] or discard != "_":
                        raise AssertionError("store type")
                elif operation == "int.cast":
                    if len(types) != 1 or types[0] not in primitive or result not in primitive or attrs != {"mode": "wrap"}:
                        raise AssertionError("integer cast type")
                elif operation.startswith("int."):
                    if operation not in {"int."+x+".checked" for x in ("add", "sub", "mul", "shl", "shr")} or types != [result, result] or result not in primitive:
                        raise AssertionError((number, "integer operation", operation, types, result))
                elif operation.startswith("compare."):
                    if len(types) != 2 or types[0] != types[1] or types[0] not in primitive or result != "bool":
                        raise AssertionError("compare type")
                elif operation == "bit.or":
                    if types != [result, result] or result not in primitive:
                        raise AssertionError("bitwise type")
                elif operation == "bool.and":
                    if types != ["bool", "bool"] or result != "bool":
                        raise AssertionError("Boolean type")
                else:
                    raise AssertionError((number, "unrecognized operation", operation))
                if value:
                    if value in seen:
                        raise AssertionError("redefined SSA value")
                    seen.add(value); kinds[value] = result
            if not terminated:
                raise AssertionError((name, block_name, "unterminated block"))
    visiting, visited = set(), set()

    def visit(name):
        if name in visiting:
            raise AssertionError("recursive call cycle")
        if name in visited:
            return
        visiting.add(name)
        for child in calls[name]:
            visit(child)
        visiting.remove(name); visited.add(name)

    for name in functions:
        visit(name)
    for depth in range(4):
        expected = {"im_node_"+str(depth-1)} if depth else set()
        if {name for name in calls["im_node_"+str(depth)] if name.startswith("im_node_")} != expected:
            raise AssertionError("depth call relation differs")
    if L.NODE_BASE+L.MAX_NODES*L.FRAME_BYTES != L.WORK_BASE or L.FRAME_SCALE+L.UNSIGNED_BYTES != L.FRAME_BYTES:
        raise AssertionError("frame extent differs")
    if L.WORK_PRODUCT+8*L.SCORE_LIMBS != L.OUTPUT_BYTES or L.OUTPUT_BYTES != 106136:
        raise AssertionError("last temporary extent differs")
    return dict(status="passed", generated_source_sha256=hashlib.sha256(source.encode()).hexdigest(),
        functions=len(functions), instructions=instructions, control_edges=branches, callgraph_acyclic=True,
        output_bytes=L.OUTPUT_BYTES, no_float_or_division=True, no_admission_write=True,
        hia_compiler_invocations=0, native_calls=0, model_queries=0,
        limitation="structural checker is not the HIA compiler and does not execute numerical semantics")


if __name__ == "__main__":
    source = build.source()
    result = check(source)
    print(json.dumps(result, sort_keys=True))
