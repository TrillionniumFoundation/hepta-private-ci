"""Recover only the failed aggregate path mapping from completed qualified GPU runs."""
import argparse
import json
from pathlib import Path

from artifact import canonical, load_artifact, sha


def seal(weights, cases, output):
    output = Path(output)
    artifact = load_artifact(weights)
    execution = json.loads((output / "EXECUTION.json").read_text())
    sizes = ("0p1B", "0p5B", "1B")
    if [r["name"] for r in execution] != ["compact", *sizes] or any(r["returncode"] != 0 for r in execution):
        raise ValueError("all four recorded forward-only child processes must have exited zero")
    reports = []
    for record in execution:
        name = record["name"]
        expected_script = "qualify_compact.py" if name == "compact" else "qualify_dense_projective.py"
        if Path(record["command"][1]).name != expected_script or record["source_sha256"] != sha(Path(__file__).with_name(expected_script)):
            raise ValueError("recorded child source differs from the retained qualified source")
        directory = output / name
        report = json.loads((directory / "QUALIFICATION.json").read_text())
        protocol = json.loads((directory / "PROTOCOL.json").read_text())
        if report["passed"] is not True or not all(report["checks"].values()) or report["protocol"] != protocol:
            raise ValueError("child qualification or protocol did not pass")
        if protocol["cases_sha256"] != sha(cases) or report["forward_arrays_sha256"] != sha(directory / "FORWARD_ARRAYS.npz"):
            raise ValueError("case or retained forward-array digest mismatch")
        if (report["model_identity"] if name == "compact" else report["core_identity"]) != artifact.identity:
            raise ValueError("children used different projective weights")
        if report["optimizer_steps"] != 0 or report["gpu_weight_updates"] != 0:
            raise ValueError("unexpected weight optimization")
        reports.append(report)
    compact, dense = reports[0], reports[1:]
    result = dict(schema="hcsn.projective-campaign.v1", passed=True,
        compact_identity=artifact.identity, cases_sha256=sha(cases),
        compact_events=compact["totals"]["events"], execution_sha256=sha(output / "EXECUTION.json"),
        original_dense_parameters=[r["original_dense_parameters"] for r in dense],
        dense_results=[dict(preset=r["parent_preset"], directory=size, identity=r["composition_identity"],
            qualification_sha256=sha(output / size / "QUALIFICATION.json")) for size, r in zip(sizes, dense)],
        optimizer_steps=0, gpu_weight_updates=0, cpu_authored_only=True,
        foundation_capability_closed=False, dense_quality_gain_proved=False,
        aggregation_repair=dict(reason="Original collector used display label 0.1B as directory instead of 0p1B.",
            all_completed_child_results_reused=True, child_processes_rerun=0,
            original_exit_code=1, sealer_source_sha256=sha(__file__),
            original_collector_sha256="56d433f46335d4b3f3eee5b762aab224d21c839fa13f96ae3644044c1165ff74",
            fixed_collector_sha256=sha(Path(__file__).with_name("run_campaign.py"))))
    with (output / "CAMPAIGN.json").open("xb") as stream:
        stream.write(canonical(result) + b"\n")
    print(json.dumps(result))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("weights", "cases", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    seal(args.weights, args.cases, args.output)
