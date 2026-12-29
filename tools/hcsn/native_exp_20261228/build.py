"""Build with the unchanged source-pinned HIA direct x86-64 emitter."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import time

from core import document, SYMBOL

COMPILER_COMMIT = "321daf28ef230a532f0f382469a9f6fc4f4fa249"
IMPLEMENTATION = "929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe"


def pin(path):
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler-root", required=True)
    ap.add_argument("--compiler-pins", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    started = time.perf_counter()
    compiler, out = Path(args.compiler_root).resolve(), Path(args.out).resolve()
    pins = json.loads(Path(args.compiler_pins).read_bytes())
    for name, item in pins.items():
        if pin(compiler / "hepta" / name) != {k: item[k] for k in ("bytes", "sha256")}:
            raise ValueError("compiler source differs: " + name)
    if "hepta" in sys.modules:
        raise RuntimeError("fresh process without a preloaded compiler required")
    sys.path.insert(0, str(compiler))
    from hepta.hia_program import verify_program
    from hepta.hia_program_native import emit_program_machine, compile_program_machine, _implementation_hash
    if _implementation_hash() != IMPLEMENTATION:
        raise ValueError("compiler implementation differs")
    out.mkdir(parents=True, exist_ok=False)
    source = json.dumps(document(), sort_keys=True, separators=(",", ":")).encode()
    (out / "SOURCE.core.json").write_bytes(source + b"\n")
    checked = verify_program(source)
    image = emit_program_machine(checked)
    (out / "CANONICAL.core.json").write_bytes(checked.canonical_bytes)
    (out / "EXP.o").write_bytes(image.object_bytes)
    (out / "EXP.text.bin").write_bytes(image.text_bytes)
    linker = Path(shutil.which("ld")).resolve()
    commands = []
    result = compile_program_machine(image, program=checked, output=out / "EXP.so",
        kind="shared", linker=str(linker), command_log=commands, timeout_seconds=30)
    receipt = dict(schema="hepta.hcsn.native-exp-build.v1", compiler_commit=COMPILER_COMMIT,
        compiler_pins=pins, implementation_sha256=IMPLEMENTATION, symbol=SYMBOL,
        source=pin(out / "SOURCE.core.json"), canonical=pin(out / "CANONICAL.core.json"),
        native=pin(out / "EXP.so"), object=pin(out / "EXP.o"), text=pin(out / "EXP.text.bin"),
        generator=pin(Path(__file__).with_name("core.py")), build_source=pin(__file__),
        linker=dict(name=linker.name, identity=pin(linker)), build_result=result,
        commands=commands, wall_seconds=time.perf_counter() - started,
        registered_runtime_entry=False, production_slot_changed=False,
        independent_machine_refinement_proved=False, new_native_calls=0)
    (out / "BUILD_RECEIPT.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(json.dumps({k: receipt[k] for k in ("symbol", "native", "wall_seconds")}))


if __name__ == "__main__":
    main()
