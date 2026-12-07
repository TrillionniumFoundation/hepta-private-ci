"""Actual host replay of a fixed selected-program confirmation population.

All tasks repeat the original population. No fit, threshold search, or new
independent sample is introduced. The original evidence remains immutable.
"""

import argparse
import json
from pathlib import Path
import platform
from types import SimpleNamespace

from .model_protocol import canonical, digest, file_sha
from .software_pair_evaluate import run as execute
from .software_service import read_pinned


def host_profile():
    path = Path("/proc/cpuinfo")
    names = sorted({line.split(":", 1)[1].strip() for line in path.read_text().splitlines()
        if line.startswith("model name")}) if path.exists() else []
    return dict(python=platform.python_version(), platform=platform.platform(),
                machine=platform.machine(), cpu_names=names, torch_threads=4)


def run(args):
    original_root = Path(args.original)
    original = read_pinned(original_root/"QUALIFICATION.json", args.qualification_sha)
    if original["schema"] != "hepta.selected-software-finite-qualification.v1":
        raise ValueError("selected-policy qualification required, never a candidate-mixture report")
    if (original["protocol_sha256"] != args.protocol_sha
            or original["origin_checkpoint_sha256"] != args.checkpoint_sha
            or original["observations_sha256"] != file_sha(original_root/"observations.jsonl")):
        raise ValueError("original selected population or checkpoint changed")
    for name, sha in original["source_sha256"].items():
        if Path(name).name != name or file_sha(Path(__file__).with_name(name)) != sha:
            raise ValueError("original execution source changed: "+name)
    old_rows = [json.loads(line) for line in (original_root/"observations.jsonl").read_text().splitlines()]
    before = {row["task_id"]: row for row in old_rows}
    if len(before) != len(old_rows):
        raise ValueError("original case identities are not unique")
    # The same finite evaluator genuinely reloads the model and executes every
    # registered pair. Its original operation counts are preserved as replay work.
    result = execute(SimpleNamespace(protocol=args.protocol, protocol_sha=args.protocol_sha,
        checkpoint=args.checkpoint, checkpoint_sha=args.checkpoint_sha,
        assets=args.assets, assets_sha=args.assets_sha, output=args.output))
    root = Path(args.output)
    summary = dict(schema="hepta.selected-software-host-replay.v1", status=result["status"],
        new_independent_cases=0, original_qualification_sha256=args.qualification_sha,
        original_observations_sha256=original["observations_sha256"],
        protocol_sha256=args.protocol_sha, origin_checkpoint_sha256=args.checkpoint_sha,
        numerical_profile=host_profile(), actual_counters=result["counters"],
        actual_program_executions=result["completed_programs"], fitting_steps=0,
        source_scope="all confirmation inputs repeat the sealed original populations; no new statistical sample")
    if result["status"] == "COMPLETED":
        new = json.loads((root/"QUALIFICATION.json").read_text())
        rows = [json.loads(line) for line in (root/"observations.jsonl").read_text().splitlines()]
        if set(before) != {row["task_id"] for row in rows} or len(rows) != len(old_rows):
            raise ValueError("host replay did not execute the complete original roster")
        checks = dict(original_measurements_pass=original["measurement_status"] == "MEASUREMENTS_PASS",
            host_measurements_pass=new["measurement_status"] == "MEASUREMENTS_PASS",
            exact_selector=new["selector"] == original["selector"],
            exact_exported_checkpoint=new["exported_checkpoint_sha256"] == original["exported_checkpoint_sha256"],
            exact_encoder=new["encoder_identity"] == original["encoder_identity"],
            exact_case_inputs=all(row["case"] == before[row["task_id"]]["case"] for row in rows),
            all_outcomes_reproduced=all(row["target"] == before[row["task_id"]]["target"] for row in rows),
            all_selected_actions_reproduced=all(row["selected"] == before[row["task_id"]]["selected"] for row in rows),
            complete_actual_forwards=new["actual_counters"]["forward_passes"] == len(old_rows),
            complete_actual_executions=new["actual_program_executions"] == len(old_rows))
        summary.update(gates=checks, measurement_status="MEASUREMENTS_PASS" if all(checks.values()) else "HOLD",
            maximum_absolute_feature_difference=max(abs(a-b) for row in rows
                for a, b in zip(row["features"], before[row["task_id"]]["features"])),
            maximum_absolute_raw_risk_difference=max(abs(row["raw_score"]-before[row["task_id"]]["raw_score"]) for row in rows),
            maximum_absolute_selected_risk_difference=max(abs(row["selected_pair_score"]-before[row["task_id"]]["selected_pair_score"])
                for row in rows if row["selected"] and before[row["task_id"]]["selected"]),
            host_observations_sha256=new["observations_sha256"], host_operations_sha256=new["operations_sha256"])
        new["measurement_status"] = summary["measurement_status"]
        new["host_replay"] = summary
        new["host_replay_source_sha256"] = file_sha(__file__)
        new["host_replay_binding_sha256"] = digest(summary)
        with (root/"HOST_SELECTED_QUALIFICATION.json").open("x") as stream:
            stream.write(canonical(new)+"\n")
    with (root/"HOST_SELECTED_REPLAY.json").open("x") as stream:
        stream.write(canonical(summary)+"\n")
    print(canonical(summary), flush=True)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("original", "qualification-sha", "protocol", "protocol-sha", "checkpoint",
                 "checkpoint-sha", "assets", "assets-sha", "output"):
        parser.add_argument("--"+name, required=True)
    run(parser.parse_args())
