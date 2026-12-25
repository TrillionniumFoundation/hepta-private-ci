"""Derive descriptive paired comparisons and disassembly counts from one run."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import statistics
import subprocess


def analyze(directory):
    result = json.loads((directory / "RESULT.json").read_text())
    timings = [json.loads(row) for row in (directory / "TIMINGS.jsonl").read_text().splitlines()]
    comparisons = []
    for path in ["unscaled", "scaled"]:
        for n in [1, 7, 64, 256]:
            rows = [r for r in timings if r["kind"] == "main" and r["path"] == path and r["groups"] == n]
            pairs = []
            for i in range(12):
                times = {r["implementation"]: r["cpu_ns"] / r["calls"] for r in rows if r["round"] == i}
                pairs.append(times["baseline"] / times["candidate"])
            medians = {name: statistics.median(r["cpu_ns"] / r["calls"] for r in rows if r["implementation"] == name) for name in ["baseline", "candidate", "rust"]}
            comparisons.append({"path": path, "groups": n, "median_cpu_ns_per_call": medians,
                                "ratio_of_medians_baseline_over_candidate": medians["baseline"] / medians["candidate"],
                                "median_paired_ratio": statistics.median(pairs), "min_paired_ratio": min(pairs), "max_paired_ratio": max(pairs),
                                "candidate_faster_pairs": sum(x > 1 for x in pairs), "pairs": len(pairs), "candidate_over_rust": medians["candidate"] / medians["rust"]})
    static = []
    for variant in ["baseline", "candidate"]:
        for function in ["rounded", "raw_delta", "word", "put"]:
            assembly = subprocess.check_output(["objdump", "-d", "--no-show-raw-insn", "-M", "intel", "--disassemble=" + function, str(directory / (variant + "-probe.so"))]).decode()
            (directory / (variant + "-" + function + ".asm")).write_text(assembly)
            instructions = []
            for line in assembly.splitlines():
                match = re.match(r"\s*([0-9a-f]+):\s+(\w+)\s*(.*)", line)
                if match:
                    instructions.append((int(match[1], 16), match[2], match[3]))
            backward = []
            for address, op, operand in instructions:
                if op.startswith("j"):
                    try:
                        if int(operand.split()[0], 16) < address:
                            backward.append(address)
                    except (ValueError, IndexError):
                        pass
            frames = [int(re.search(r"0x([0-9a-f]+)", operand)[1], 16) for _, op, operand in instructions if op == "sub" and operand.startswith("rsp,")]
            static.append({"variant": variant, "function": function, "machine_instruction_count_static": len(instructions),
                           "stack_operand_instructions_static": sum("[rbp-" in operand for _, _, operand in instructions),
                           "backward_jump_sites": len(backward), "stack_frame_bytes": frames,
                           "idiv_sites": sum(op == "idiv" for _, op, _ in instructions),
                           "sar_sites": sum(op == "sar" for _, op, _ in instructions),
                           "and_sites": sum(op == "and" for _, op, _ in instructions),
                           "disassembly_sha256": hashlib.sha256(assembly.encode()).hexdigest()})
    analysis = {"paired_main_comparisons": comparisons, "static_code_observations": static,
                "candidate_source_sha256": result["candidate_source_sha256"],
                "summary_scope": "Finite host run; descriptive paired distributions, no cross-host or training speedup claim."}
    (directory / "ANALYSIS.json").write_text(json.dumps(analysis, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_directory", type=Path)
    analyze(parser.parse_args().run_directory)
