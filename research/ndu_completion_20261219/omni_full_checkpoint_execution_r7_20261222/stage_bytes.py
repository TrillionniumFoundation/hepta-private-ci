"""Byte-only preparation: create ordinary files, AST-parse, freeze; never import them."""
import argparse
import ast
import base64
import hashlib
import json
import os
from pathlib import Path
import sys

NAMES = ("full_common.py", "import_policy.py", "worker.py", "launch.py", "checkpoint_http.py", "text_loop.py",
         "PROTOCOL_ZH.md", "RUNTIME_GATE_ZH.md", "EXECUTION_PROTOCOL_ZH.md", "BASE_RUNTIME.json",
         "WHEELS.json", "INPUT_BINDINGS.json", "torch_wire.py", "torch_overlay.py", "TORCH_WIRE.json",
         "TORCH_OVERLAY_PROTOCOL_ZH.md", "official_wheels.py", "loaded_closure.py", "native_abi.py",
         "NATIVE_CLOSURE_PROTOCOL_ZH.md", "dependency_preflight.py")


def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--payload", type=Path, required=True)
    p.add_argument("--payload-sha256", required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    raw = args.payload.read_bytes()
    assert ident(raw)["sha256"] == args.payload_sha256 and len(raw) <= 2 << 20
    plan = json.loads(raw)
    assert plan["schema"] == "hepta.omni.fulltext.byte-transfer.v1" and len(plan["files"]) == 51
    assert {n for n in plan["files"] if n.startswith("source/")} == {"source/" + n for n in NAMES}
    assert not args.output.exists() and not args.output.is_symlink() and not sys.flags.optimize
    args.output.mkdir(parents=True)
    observed, origins = {}, {}
    for name, row in sorted(plan["files"].items()):
        relative = Path(name)
        assert not relative.is_absolute() and ".." not in relative.parts
        if "data_base64" in row:
            data = base64.b64decode(row["data_base64"], validate=True)
            origins[name] = "transport_embedded_exact_bytes"
        else:
            source = Path(row["remote_origin"])
            assert source.is_file() and not source.is_symlink() and source.stat().st_size <= 16 << 20
            data = source.read_bytes()
            origins[name] = str(source)
        expected = {k: row[k] for k in ("bytes", "sha256")}
        assert ident(data) == expected
        save(args.output / relative, data)
        observed[name] = ident((args.output / relative).read_bytes())
        assert observed[name] == expected
        if name.startswith("source/") and name.endswith(".py"):
            ast.parse(data.decode(), filename=name)
    sources = {n: observed["source/" + n] for n in NAMES}
    inputs = {n[len("inputs/"):]: item for n, item in observed.items() if n.startswith("inputs/")}
    bindings = json.loads((args.output / "source/INPUT_BINDINGS.json").read_bytes())
    assert len(inputs) == 30 and bindings["files"] == inputs and bindings["input_has_checkpoint_tensors"] is False
    freeze = {"schema": "hepta.omni.fulltext.freeze.v1", "sources": sources, "inputs": inputs}
    frozen = (json.dumps(freeze, sort_keys=True, separators=(",", ":")) + "\n").encode()
    save(args.output / "source/SOURCE_FREEZE.json", frozen)
    result = {"schema": "hepta.omni.fulltext.byte-stage-result.v1", "passed": True,
              "payload": ident(raw), "source_files": 21, "input_files": 30, "AST_files": 12,
              "source_freeze": ident(frozen), "all_copied_bytes": observed, "origins": origins,
              "candidate_imports": 0, "model_calls": 0, "network_calls": 0, "python": sys.version}
    save(args.output / "STAGING_RESULT.json", (json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n").encode())
    print(json.dumps({k: v for k, v in result.items() if k not in ("origins", "all_copied_bytes")}))


if __name__ == "__main__":
    main()
