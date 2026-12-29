"""Build this admitted Core program with HIA's direct x86-64 emitter."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--linker", default="ld")
    args = parser.parse_args()
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import build_program_machine
    from generate_hia import generate

    source = Path(__file__).with_name("temporal_credit_q16.hiaasm")
    text = source.read_text(encoding="utf-8")
    if text != generate():
        raise ValueError("checked-in HIA source differs from its deterministic spelling generator")
    program = assemble_program(text, source_name=str(source))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    receipt = build_program_machine(program.as_dict(), str(args.output), linker=args.linker,
                                    foreign_buffer_exports=(("learn_episode", 8192),))
    receipt["experiment_source_sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
    receipt["experiment_scope"] = "bounded two-state temporal credit kernel; native execution requires a separate receipt"
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({key: receipt[key] for key in ("ok", "status", "core_sha256", "implementation_sha256", "artifact_sha256", "artifact_bytes")}))


if __name__ == "__main__":
    main()
