"""Build the separate affine simplex HIA profile with the pinned compiler."""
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
    revision = subprocess.check_output(
        ["git", "-C", str(args.compiler), "rev-parse", "HEAD"], text=True).strip()
    if revision != PIN:
        raise RuntimeError(f"expected compiler {PIN}, found {revision}")
    dirty = subprocess.check_output(
        ["git", "-C", str(args.compiler), "status", "--porcelain", "--untracked-files=no"],
        text=True)
    if dirty:
        raise RuntimeError("compiler tracked files are modified")
    sys.path.insert(0, str(args.compiler.resolve()))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import build_program_machine
    source = Path(__file__).with_name("readout_simplex.hepta")
    program = assemble_program(source.read_text(), source_name=source.name)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    build_program_machine(program.as_dict(), args.out,
                          foreign_buffer_exports=(("readout_simplex", 1 << 20),))
    receipt = {"compiler_commit": revision,
               "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
               "image_sha256": hashlib.sha256(args.out.read_bytes()).hexdigest(),
               "image_bytes": args.out.stat().st_size,
               "profile": "simplex-affine-q24-v1",
               "route": "HIA assembly to direct x86 machine code; system ELF linker",
               "foreign_export": "readout_simplex",
               "output_words": "u64 little-endian Q24; each row sums exactly to 2^24",
               "max_buffer_bytes": 1 << 20}
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
