"""Compile the checked-in HIA program with the fixed v11 research backend."""
import ctypes
from contextlib import contextmanager
from hashlib import sha1, sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from guard import ARGS, source

HERE = Path(__file__).resolve().parent
PIN_SHA = "76047893e34e1f7fb1f1240d6fefee2b9d1b23d6410da4a6e0c5f2ea828ec529"


@contextmanager
def build(backend, *, program_path=None, expected_bytes=None, argc=None, entry="choose"):
    """Use a fresh interpreter. Load the pinned sources and a new local image."""
    if any(k == "hepta" or k.startswith("hepta.") for k in sys.modules):
        raise RuntimeError("start a fresh Python process for the pinned compiler")
    raw = (HERE.parents[1] / "v7/runtime/hia_blobs.json").read_bytes()
    if sha256(raw).hexdigest() != PIN_SHA:
        raise ValueError("unexpected compiler pin manifest")
    sources = json.loads(raw)
    with TemporaryDirectory() as temp:
        directory = Path(temp)
        for name, pin in sources.items():
            data = (Path(backend) / name).read_bytes()
            if sha1(b"blob %d\0" % len(data) + data).hexdigest() != pin:
                raise ValueError(f"wrong compiler input {name}")
            dest = directory / name
            dest.parent.mkdir(exist_ok=True)
            dest.write_bytes(data)
        sys.path.insert(0, temp)
        try:
            from hepta.hia_agent_assembly import assemble_program
            from hepta.hia_program import execute_program
            from hepta.hia_program_native import build_program_machine

            if program_path is None:
                program_path, expected_bytes, argc = HERE / "choose.hepta", source(), len(ARGS)
            if type(argc) is not int or argc < 1:
                raise ValueError("expected positive i64 argument count")
            data = Path(program_path).read_bytes()
            if expected_bytes != data:
                raise ValueError("checked-in HIA assembly differs from generator")
            program = assemble_program(data)
            path = directory / "decision.so"
            detail = build_program_machine(program, path, linker="ld")
            flags = detail["claims"]
            if (detail["exports"] != [entry] or flags["fallback_used"]
                    or not flags["direct_machine_code"] or not flags["standalone_core_reverified"]
                    or sha256(path.read_bytes()).hexdigest() != detail["artifact_sha256"]):
                raise ValueError("unexpected compiler output")
            report = {k: detail[k] for k in
                      ("target", "core_sha256", "machine_text_bytes", "artifact_sha256")}
            report.update(source_sha256=sha256(data).hexdigest(), pinned_objects=len(sources))
            choose = getattr(ctypes.CDLL(str(path)), entry)
            choose.argtypes = [ctypes.c_int64] * argc
            choose.restype = ctypes.c_int64

            def interpret(*args):
                result = execute_program(program, entry, list(args))
                if result["status"] != "returned":
                    raise RuntimeError(result["status"])
                return result["values"][0]

            yield choose, interpret, report
        finally:
            sys.path.remove(temp)
