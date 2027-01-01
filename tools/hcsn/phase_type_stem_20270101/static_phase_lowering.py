"""Deterministically inline only the five frozen Phase four-result helpers.

This is a source transformation for one hash-locked numerical profile. It does
not add language support, rewrite arithmetic, or change the selfhost compiler.
Every original instruction is copied with SSA renaming; only calls, returns,
and edges gain explicit continuation/capture plumbing.
"""

import json
import re


INLINE = frozenset({"full_normalize4", "full_convolve4", "full_poisson4",
                    "full_propagate4", "full_sensor4"})
VARIABLE = re.compile(r"\bv[0-9]+\b")


def typed(text):
    return [tuple(item.split(":")) for item in text.split(",")] if text else []


def edges(line):
    if line.startswith("jump "):
        match = re.fullmatch(r"jump (\w+)\(([^)]*)\)", line)
        return [(match[1], match[2].split(",") if match[2] else [])]
    if line.startswith("branch "):
        match = re.fullmatch(r"branch (v[0-9]+) (\w+)\(([^)]*)\) (\w+)\(([^)]*)\)", line)
        return [(match[2], match[3].split(",") if match[3] else []),
                (match[4], match[5].split(",") if match[5] else [])]
    return []


def parse(name, raw):
    lines = raw.decode("ascii").splitlines()
    header = re.fullmatch(r"fn (\w+)\(([^)]*)\) -> \(([^)]*)\) effects\(read,write,trap\) entry\(entry\)", lines[0])
    if header is None or header[1] != name:
        raise ValueError("unexpected frozen header: " + name)
    blocks, types = {}, {}
    for number, line in enumerate(lines[1:-1], 2):
        if line.startswith("block "):
            match = re.fullmatch(r"block (\w+)\(([^)]*)\)", line)
            current = {"params": typed(match[2]), "instructions": []}
            blocks[match[1]] = current
            types.update(current["params"])
        else:
            text = line.strip()
            current["instructions"].append((number, text))
            if " = " in text:
                left = text.split(" = ", 1)[0]
                if left != "_":
                    types.update(typed(left))
    return {"name": name, "blocks": blocks, "types": types,
            "returns": header[3].split(","), "params": typed(header[2])}


def capture_aliases(definition, actual, captures):
    """Must-alias analysis only across existing block-argument copy edges."""
    universe = set(range(len(captures)))
    aliases = {name: set() for name in definition["types"]}
    incoming = {label: [] for label in definition["blocks"]}
    for label, block in definition["blocks"].items():
        if label != "entry":
            for name, _ in block["params"]:
                aliases[name] = universe.copy()
        for target, args in edges(block["instructions"][-1][1]):
            incoming[target].append(args)
    for (name, _), value in zip(definition["params"], actual):
        aliases[name] = {index for index, capture in enumerate(captures) if value == capture}
    changed = True
    while changed:
        changed = False
        for label, block in definition["blocks"].items():
            if label == "entry":
                continue
            if not incoming[label]:
                raise ValueError("unexpected unreachable frozen block")
            for index, (name, _) in enumerate(block["params"]):
                value = set.intersection(*(aliases[args[index]] for args in incoming[label]))
                if value != aliases[name]:
                    aliases[name] = value
                    changed = True
    return {
        label: {index: next((name for name, _ in block["params"]
                             if index in aliases[name]), None)
                for index in range(len(captures))}
        for label, block in definition["blocks"].items()
    }


class Lowering:
    def __init__(self, functions):
        self.definitions = {name: parse(name, functions[name])
                            for name in INLINE | {"phase_full_step"}}
        self.lines, self.mapping, self.instances = [], [], []
        self.next_value = self.next_instance = self.next_continuation = 0
        self.types = {}

    def names(self, types):
        result = []
        for typ in types:
            name = "v" + str(self.next_value)
            self.next_value += 1
            self.types[name] = typ
            result.append(name)
        return result

    def emit(self, text):
        self.lines.append(text)

    @staticmethod
    def rename(text, mapping):
        return VARIABLE.sub(lambda match: mapping[match[0]], text)

    def block(self, label, types, names=None):
        names = self.names(types) if names is None else names
        if len(names) > 16:
            raise ValueError("selfhost block parameter limit exceeded")
        self.emit("block " + label + "(" + ",".join(
            name + ":" + typ for name, typ in zip(names, types)) + ")")
        return names

    def edge_args(self, args):
        loans = [arg for arg in args if self.types[arg] in {"readbuf", "mutbuf"}]
        if len(args) > 16 or len(loans) != len(set(loans)):
            raise ValueError("invalid continuation arity or duplicate loan")
        return ",".join(args)

    def instance(self, name, actual, captures, continuation=None, top=False):
        definition = self.definitions[name]
        number = self.next_instance
        self.next_instance += 1
        labels = {old: ("entry" if top and old == "entry" else f"i{number}_{old}")
                  for old in definition["blocks"]}
        aliases = capture_aliases(definition, actual, captures)
        extras = {label: [index for index, alias in rows.items() if alias is None]
                  for label, rows in aliases.items()}
        instance_record = {"instance": number, "source_function": name,
                           "block_labels": labels, "capture_aliases": aliases,
                           "arguments": actual, "captures": captures,
                           "continuation": continuation, "blocks": []}
        self.instances.append(instance_record)
        if not top:
            entry_args = actual + [captures[index] for index in extras["entry"]]
            self.emit("  jump " + labels["entry"] + "(" + self.edge_args(entry_args) + ")")
        for old_label, block in definition["blocks"].items():
            param_types = [typ for _, typ in block["params"]]
            param_types += [self.types[captures[index]] for index in extras[old_label]]
            values = self.names(param_types)
            if top and old_label == "entry":
                arguments = ",".join(v + ":" + t for v, t in zip(values, param_types))
                self.emit("fn phase_full_step(" + arguments + ") -> (u32) "
                          "effects(read,write,trap) entry(entry)")
            self.block(labels[old_label], param_types, values)
            local = dict(zip((v for v, _ in block["params"]), values))
            extra_values = dict(zip(extras[old_label], values[len(block["params"]):]))
            carried = [local[aliases[old_label][index]] if aliases[old_label][index]
                       else extra_values[index] for index in range(len(captures))]
            instance_record["blocks"].append({"source_block": old_label,
                "target_block": labels[old_label], "ssa": dict(local),
                "capture_values": list(carried)})
            current_label = labels[old_label]
            for position, (line_number, text) in enumerate(block["instructions"]):
                record = {"instance": number, "source_function": name,
                          "source_block": old_label, "source_line": line_number,
                          "source": text, "target_block": current_label}
                if " = " in text:
                    left, right = text.split(" = ", 1)
                    result = typed(left) if left != "_" else []
                    call = re.fullmatch(r"call\(([^)]*)\) (.*)", right)
                    target = json.loads(call[2])["function"] if call else None
                    if target in INLINE:
                        remaining = block["instructions"][position + 1:]
                        used = set()
                        for _, later in remaining:
                            used.update(VARIABLE.findall(later.split(" = ", 1)[-1]))
                        live = [value for old, value in local.items() if old in used]
                        live = list(dict.fromkeys(live + carried))
                        after = "continue" + str(self.next_continuation)
                        self.next_continuation += 1
                        args = [local[v] for v in call[1].split(",")]
                        record.update({"kind": "inline_call", "callee": target,
                                       "callee_instance": self.next_instance,
                                       "arguments": args, "captures": live,
                                       "continuation": after})
                        self.mapping.append(record)
                        self.instance(target, args, live, after)
                        types = [typ for _, typ in result] + [self.types[v] for v in live]
                        new_values = self.block(after, types)
                        substitution = dict(zip(live, new_values[len(result):]))
                        local = {old: substitution[value] for old, value in local.items()
                                 if value in substitution}
                        carried = [substitution[value] for value in carried]
                        local.update(zip((old for old, _ in result), new_values))
                        current_label = after
                        continue
                    new_values = self.names([typ for _, typ in result])
                    renamed = self.rename(right, local)
                    local.update(zip((old for old, _ in result), new_values))
                    new_left = ",".join(v + ":" + t for v, (_, t) in zip(new_values, result)) or "_"
                    rendered = new_left + " = " + renamed
                    record.update({"kind": "copied_instruction", "target": rendered,
                                   "ssa": {old: local[old] for old in VARIABLE.findall(text)}})
                elif text.startswith("ret("):
                    args = [local[v] for v in VARIABLE.findall(text)]
                    rendered = ("ret(" + ",".join(args) + ")" if top else
                                "jump " + continuation + "(" + self.edge_args(args + carried) + ")")
                    record.update({"kind": "return", "target": rendered})
                else:
                    rendered_edges = []
                    for label, args in edges(text):
                        passed = [local[v] for v in args] + [carried[i] for i in extras[label]]
                        rendered_edges.append(labels[label] + "(" + self.edge_args(passed) + ")")
                    if text.startswith("branch "):
                        rendered = "branch " + local[text.split()[1]] + " " + " ".join(rendered_edges)
                    elif text.startswith("jump "):
                        rendered = "jump " + rendered_edges[0]
                    else:
                        raise ValueError("unexpected frozen terminator")
                    record.update({"kind": "edge", "target": rendered})
                record["target_line"] = len(self.lines) + 1
                if record["kind"] != "copied_instruction":
                    record["ssa"] = {old: local[old] for old in VARIABLE.findall(text)}
                    record["capture_values"] = list(carried)
                self.emit("  " + rendered)
                self.mapping.append(record)
        if top:
            self.emit("end")

    def generate(self):
        self.instance("phase_full_step", [], [], top=True)
        if self.next_value > 2048:
            raise ValueError("selfhost SSA name limit exceeded")
        return "\n".join(self.lines) + "\n", self.instances, self.mapping
