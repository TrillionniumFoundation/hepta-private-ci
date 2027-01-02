"""Source-only checks. No official HIA parser, model calculation, or native call."""

import argparse
import ast
import hashlib
import json
from pathlib import Path
import re

import abi
from generate_core import original_functions, render

ROOT = Path(__file__).resolve().parent


def arguments(text):
    if not text:
        return {}
    result = {}
    for item in text.split(","):
        name, kind = item.split(":")
        if name in result:
            raise ValueError("duplicate argument")
        result[name] = kind
    return result


def require(condition, message):
    if not condition:
        raise ValueError(message)


def split_target(text):
    match = re.fullmatch(r"([A-Za-z0-9_]+)\(([^()]*)\)", text)
    require(match is not None, "malformed block target")
    return match.group(1), [] if not match.group(2) else match.group(2).split(",")


def inspect_function(name, text, signatures):
    lines = text.splitlines()
    blocks = {}
    body = {}
    current = None
    for line in lines[1:-1]:
        if line.startswith("block "):
            label, params = split_target(line[6:])
            require(label not in blocks, "duplicate block")
            blocks[label] = arguments(",".join(params))
            body[label] = []
            current = label
        else:
            require(current is not None, "instruction before entry block")
            body[current].append(line.strip())
    operations = 0
    edges = 0
    for label, instructions in body.items():
        env = dict(blocks[label])
        require(instructions, "empty block")
        terminated = False
        for line in instructions:
            require(not terminated, "instruction after terminator")
            targets = []
            if line.startswith("jump "):
                targets.append(split_target(line[5:]))
                terminated = True
            elif line.startswith("branch "):
                pieces = line[7:].split(" ")
                require(len(pieces) == 3 and env.get(pieces[0]) == "bool",
                        "branch condition/type")
                targets.extend(split_target(target) for target in pieces[1:])
                terminated = True
            elif line.startswith("ret("):
                require(line.endswith(")"), "malformed return")
                actual = [] if line == "ret()" else line[4:-1].split(",")
                expected = signatures[name][1]
                require([env.get(value) for value in actual] == expected,
                        "return type mismatch")
                terminated = True
            else:
                match = re.fullmatch(
                    r"(_|[A-Za-z0-9_]+)(?::([A-Za-z0-9_]+))? = "
                    r"([A-Za-z0-9_.]+)\(([^()]*)\)(?: (\{.*\}))?", line
                )
                require(match is not None, f"unsupported instruction syntax: {line}")
                result, kind, operation, raw_args, annotation = match.groups()
                actual = [] if not raw_args else raw_args.split(",")
                require(all(value in env for value in actual),
                        f"undefined value in {name}/{label}")
                if operation == "call":
                    target = json.loads(annotation)["function"]
                    require(target in signatures, "missing callee")
                    expected_args, expected_return = signatures[target]
                    require([env[value] for value in actual] == expected_args,
                            f"call argument type mismatch: {name}->{target}")
                    require(([kind] if kind else []) == expected_return,
                            "call result type mismatch")
                if result != "_":
                    require(kind is not None and result not in env,
                            "duplicate or untyped value")
                    env[result] = kind
                operations += 1
            for target, actual in targets:
                require(target in blocks, "missing block")
                require([env.get(value) for value in actual]
                        == list(blocks[target].values()),
                        f"edge argument mismatch: {name}/{label}->{target}")
                edges += 1
        require(terminated, "unterminated block")
    return {"functions": 1, "blocks": len(blocks), "operations": operations, "edges": edges}


def inspect_core(text):
    functions = original_functions(text)
    signatures = {}
    for name, content in functions.items():
        match = re.match(r"fn [^(]+\(([^()]*)\) -> \(([^()]*)\)", content)
        require(match is not None, "malformed signature")
        signatures[name] = (
            list(arguments(match.group(1)).values()),
            [] if not match.group(2) else match.group(2).split(","),
        )
    counts = {"functions": 0, "blocks": 0, "operations": 0, "edges": 0}
    for name, content in functions.items():
        for key, count in inspect_function(name, content, signatures).items():
            counts[key] += count
    return counts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-name", default="SOURCE_CHECKS_R0.json")
    args = parser.parse_args()
    require(Path(args.output_name).name == args.output_name, "local report name required")
    python_rows = []
    for path in sorted(ROOT.glob("*.py")):
        raw = path.read_bytes()
        tree = ast.parse(raw, filename=path.name)
        require(not any(isinstance(node, ast.ImportFrom)
                        and node.module == "__future__" for node in ast.walk(tree)),
                "future import prohibited")
        require(len(raw.splitlines()) < 500, "Python file size convention")
        python_rows.append({"path": path.name, "bytes": len(raw),
                            "sha256": hashlib.sha256(raw).hexdigest()})
    original = (ROOT / "original_gaussian_pairwise_frame.hepta").read_text()
    expected, reuse = render(original)
    actual = (ROOT / "gaussian_prior_migration_words_r0.hepta").read_text()
    require(actual == expected, "generated source drift")
    actual_functions = original_functions(actual)
    originals = original_functions(original)
    require(all(actual_functions[name] == originals[name]
                for name in abi.REUSED_FUNCTIONS), "original helper modified")
    report = {
        "schema": "hepta.prior-migration-source-checks.v1",
        "status": "source_checks_passed",
        "python": python_rows,
        "core": {"bytes": len(actual.encode()),
                 "sha256": hashlib.sha256(actual.encode()).hexdigest(),
                 **inspect_core(actual)},
        "reused_functions": len(reuse["functions"]),
        "checked": ["Python AST", "source regeneration", "exact helper bodies",
                    "block-local defined values", "call/edge/return arity and types"],
        "not_checked": ["official parser/type/effect/loan verification",
                        "compilation", "RNE helper correctness", "numerical behavior",
                        "native ABI", "owner provenance or adoption"],
        "model_native_training_owner_calls": 0,
    }
    with (ROOT / args.output_name).open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report["core"], sort_keys=True))


if __name__ == "__main__":
    main()
