"""Bounded JSON CLI for verified handles; no private/model inputs or networking."""
import dataclasses
import hashlib
import json
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from legacy_bindings import ledger_model as model, bootstrap_audit
from verified_handles import Arena
from handle_records import ArenaLimits

MAX_INPUT = 8388608
MAX_MESSAGES = 32
MAX_ACTIONS = 64
MAX_EXPORTS = 2


def shape(value, keys):
    if type(value) is not dict or set(value) != set(keys):
        raise ValueError("unknown or missing CLI fields")


def label(value):
    if type(value) is not str or re.fullmatch("[A-Za-z][A-Za-z0-9_]{0,31}", value) is None:
        raise ValueError("invalid CLI state/export label")
    return value


def main():
    result = dict(schema="hepta.verified-handles.cli-result.v1", status="running",
        completed=False, errors=[], calls=[], exports=[],
        api_attempted=0, api_completed=0, input_bytes_observed=0,
        context_bytes_serialized=0, message_bytes_serialized=0,
        restored_state_bytes_serialized=0, model_forwards=0, npz_reads=0,
        physical_network_measured=False, bootstrap=bootstrap_audit())
    arena = None

    def call(fn, *args, **kwargs):
        trace = {}
        result["calls"].append(trace)
        result["api_attempted"] += 1
        answer = fn(*args, trace=trace, **kwargs)
        result["api_completed"] += 1
        return answer

    try:
        raw = sys.stdin.buffer.read(MAX_INPUT + 1)
        result["input_bytes_observed"] = len(raw)
        if len(raw) > MAX_INPUT:
            raise ValueError("CLI raw input cap exceeded")
        data = json.loads(raw.decode("utf-8"))
        shape(data, ("schema", "context", "binding", "limits", "messages", "actions"))
        if data["schema"] != "hepta.verified-handles.cli.v1":
            raise ValueError("CLI schema")
        shape(data["limits"], [f.name for f in dataclasses.fields(ArenaLimits)])
        limits = ArenaLimits(**data["limits"])
        if type(data["messages"]) is not list or len(data["messages"]) > MAX_MESSAGES:
            raise ValueError("CLI message count")
        if type(data["actions"]) is not list or len(data["actions"]) > MAX_ACTIONS:
            raise ValueError("CLI action count")
        context_raw = model.canonical_json(data["context"])
        result["context_bytes_serialized"] = len(context_raw)
        arena = call(Arena.open, context_raw, binding=data["binding"], limits=limits)
        messages = []
        for message in data["messages"]:
            encoded = model.canonical_json(message)
            result["message_bytes_serialized"] += len(encoded)
            messages.append(call(arena.admit_message_json, encoded))
        states, export_names = {}, set()
        for action in data["actions"]:
            if type(action) is not dict or type(action.get("kind")) is not str:
                raise ValueError("CLI action type")
            kind = action["kind"]
            if kind in ("empty", "apply", "restore"):
                name = label(action.get("out"))
                if name in states:
                    raise ValueError("CLI state label overwrite")
            if kind == "empty":
                shape(action, ("kind", "out"))
                states[name] = call(arena.empty_state)
            elif kind == "apply":
                shape(action, ("kind", "state", "message_index", "out"))
                source = label(action["state"])
                index = action["message_index"]
                if source not in states or type(index) is not int or not 0 <= index < len(messages):
                    raise ValueError("CLI state/message reference")
                states[name] = call(arena.apply, states[source], messages[index])
            elif kind == "restore":
                shape(action, ("kind", "wire", "out"))
                encoded = model.canonical_json(action["wire"])
                result["restored_state_bytes_serialized"] += len(encoded)
                states[name] = call(arena.admit_state_json, encoded)
            elif kind == "export":
                shape(action, ("kind", "state", "export_id"))
                source, name = label(action["state"]), label(action["export_id"])
                if source not in states or name in export_names or len(export_names) >= MAX_EXPORTS:
                    raise ValueError("CLI export reference/count")
                encoded = call(arena.export_state_json, states[source])
                result["exports"].append(dict(export_id=name, bytes=len(encoded),
                    sha256=hashlib.sha256(encoded).hexdigest(),
                    canonical_state=json.loads(encoded)))
                export_names.add(name)
            else:
                raise ValueError("unsupported CLI action")
        result.update(status="completed", completed=True)
    except BaseException as error:
        result["errors"].append(dict(type=type(error).__name__, message=str(error)))
        result.update(status="failed", completed=False)
    finally:
        if arena is not None:
            for key, fn in (("final_usage", arena.usage), ("closed", arena.close)):
                try:
                    result[key] = call(fn)
                except BaseException as error:
                    result["errors"].append(dict(stage=key, type=type(error).__name__,
                                                 message=str(error)))
                    result.update(status="failed", completed=False)
    sys.stdout.write(json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n")
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
