"""Compile the independent bounded phase-memory HIA profile."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from build import PIN


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists() or args.receipt.exists():
        raise FileExistsError("choose new output and receipt paths")
    revision = subprocess.check_output(["git", "-C", str(args.compiler), "rev-parse", "HEAD"], text=True).strip()
    if revision != PIN:
        raise RuntimeError("compiler revision differs from pinned contract")
    dirty = subprocess.check_output(["git", "-C", str(args.compiler), "status", "--porcelain", "--untracked-files=no"], text=True)
    if dirty:
        raise RuntimeError("compiler tracked source is modified")
    sys.path.insert(0, str(args.compiler.resolve()))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import build_program_machine
    source = Path(__file__).with_name("mem_phase_ring.hepta")
    raw = source.read_bytes()
    program = assemble_program(raw.decode(), source_name=source.name)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    build_program_machine(program.as_dict(), args.out, foreign_buffer_exports=(("mem_phase_step", 1 << 20),))
    if source.read_bytes() != raw:
        raise RuntimeError("source changed during build")
    result = {"schema": "hepta.mem-phase-ring.build.v1", "compiler_commit": revision,
              "source_sha256": hashlib.sha256(raw).hexdigest(),
              "image_sha256": hashlib.sha256(args.out.read_bytes()).hexdigest(),
              "image_bytes": args.out.stat().st_size, "foreign_export": "mem_phase_step",
              "profile": "mem-phase-ring-q24-v1", "max_buffer_bytes": 1 << 20,
              "route": "HIA assembly to direct x86 machine code; system ELF linker"}
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    with args.receipt.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2)
        output.write("\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
