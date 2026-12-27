"""Read three pinned SDK files as data. Do not import or execute the upstream tree."""
import ast
import hashlib
import json
from pathlib import Path
import sys
import tomllib

from .projection import KINDS, TARGET

COMMIT = "bc66eb31a815c818e1b5c22a712114dfd0e725a2"
PINS = {
    "src/agents/stream_events.py": "d28151397c5d15da9e11ee3c5ea6f917a2005b6f614a9c6d0fed32ee380e0aee",
    "src/agents/items.py": "5343fa21b6ee4f5afd18313c56018c1d59b28707c29d6b6cdc2114bb4c36e701",
    "pyproject.toml": "cb013f4988b3c240d94f3d2858c5396058d8a22fe73f274e23a2be2b11fd82fb",
}


def fields(node):
    return {item.target.id:item for item in node.body if isinstance(item, ast.AnnAssign)}


def verify(folder):
    classes = {}
    data = {}
    for path, pin in PINS.items():
        buf = (folder/path).read_bytes()
        if hashlib.sha256(buf).hexdigest() != pin:
            raise ValueError("SDK source differs")
        if path.endswith(".py"):
            tree = data[path] = ast.parse(buf)
            classes.update({n.name:n for n in tree.body if isinstance(n, ast.ClassDef)})
        else:
            if tomllib.loads(buf.decode())["project"]["version"] != TARGET:
                raise ValueError("SDK version differs")
    event = fields(classes["RunItemStreamEvent"])
    names = ast.literal_eval(event["name"].annotation.slice)
    if not (set(KINDS) <= set(names) and "item" in event and
            event["type"].value.value == "run_item_stream_event"):
        raise ValueError("event schema")
    links = {"message_output_created":"MessageOutputItem", "tool_called":"ToolCallItem",
             "tool_output":"ToolCallOutputItem"}
    for name, cls in links.items():
        component = fields(classes[cls])
        if "raw_item" not in component or component["type"].value.value != KINDS[name][0]:
            raise ValueError("item schema")
    members = {k.name for k in classes["ToolCallItem"].body if isinstance(k, ast.FunctionDef)}
    if "agent" not in fields(classes["RunItemBase"]) or "tool_name" not in members:
        raise ValueError("missing metadata")
    outputs = [v.value for v in ast.walk(data["src/agents/items.py"])
               if isinstance(v, ast.AnnAssign) and ast.unparse(v.target) == "output_item"
               and isinstance(v.value, ast.Dict)]
    found = False
    for item in outputs:
        mapping = {k.value:v for k, v in zip(item.keys, item.values, strict=True)}
        found |= (getattr(mapping.get("type"), "value", None) == "function_call_output" and
                  ast.unparse(mapping["call_id"]) == "tool_call.call_id")
    if not found:
        raise ValueError("output correlation")
    return dict(commit=COMMIT, version=TARGET, files=PINS, run_item_events=links, static=True,
                source_lines={k:classes[k].lineno for k in (*links.values(), "RunItemStreamEvent")},
                raw_return_has_call_id=True, sdk_execution=False)


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1])), sort_keys=True, indent=2))
