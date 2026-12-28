"""Bounded sequential GPU evaluation; construction is completed separately on CPU."""
import argparse
import json
from pathlib import Path
import subprocess
import time

from artifact import canonical, sha


def run(args):
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).parent
    execution = []
    def execute(name, script, arguments, timeout):
        command = [args.gpu_python, str(source / script), *arguments]
        started = time.monotonic()
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
        execution.append(dict(name=name, command=command, returncode=result.returncode,
            stdout=result.stdout, stderr=result.stderr, elapsed_seconds=time.monotonic() - started,
            timeout_seconds=timeout, source_sha256=sha(source / script)))
        (output / "EXECUTION.json").write_bytes(canonical(execution) + b"\n")
        if result.returncode != 0:
            raise RuntimeError(name + " failed: " + result.stderr)
        report = json.loads((output / name / "QUALIFICATION.json").read_text())
        if report["passed"] is not True:
            raise RuntimeError(name + " did not pass its declared checks")
        return report
    common = ["--weights", args.weights, "--cases", args.cases]
    compact = execute("compact", "qualify_compact.py", [*common, "--output", str(output / "compact"),
        "--native-source", args.native_source, "--native-bundle", args.native_bundle, "--native-binding", args.native_binding], 180)
    dense = []
    for size in ("0p1B", "0p5B", "1B"):
        dense.append(execute(size, "qualify_dense_projective.py", [*common, "--output", str(output / size),
            "--parent", str(Path(args.parent_root) / size), "--readout", str(Path(args.readout_root) / size),
            "--source-root", args.source_root], 240))
    result = dict(schema="hcsn.projective-campaign.v1", passed=True,
        compact_identity=compact["model_identity"], cases_sha256=sha(args.cases),
        compact_events=compact["totals"]["events"], execution_sha256=sha(output / "EXECUTION.json"),
        original_dense_parameters=[r["original_dense_parameters"] for r in dense],
        dense_results=[dict(preset=r["parent_preset"], directory=size, identity=r["composition_identity"],
            qualification_sha256=sha(output / size / "QUALIFICATION.json"))
            for size, r in zip(("0p1B", "0p5B", "1B"), dense)],
        optimizer_steps=0, gpu_weight_updates=0, cpu_authored_only=True,
        foundation_capability_closed=False, dense_quality_gain_proved=False)
    (output / "CAMPAIGN.json").write_bytes(canonical(result) + b"\n")
    print(json.dumps(result))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("weights", "cases", "output", "gpu-python", "native-source", "native-bundle", "native-binding",
                 "parent-root", "readout-root", "source-root"):
        parser.add_argument("--" + name, required=True)
    run(parser.parse_args())
