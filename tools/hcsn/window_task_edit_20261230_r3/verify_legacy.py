"""Rejudge the original candidate from exact saved data; zero model calls."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
from guard import admit_task

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ORIGINAL = ROOT/"tools/hcsn/free_boundary_renewal_network_20261230_r2/RESULTS.json"
ORIGINAL_SHA256 = "7a5cfcec4b5c56e244423df2392984fb86806a86dce3df8de33e6a1ebc1e671f"


def verify():
    data = ORIGINAL.read_bytes()
    if hashlib.sha256(data).hexdigest() != ORIGINAL_SHA256:
        raise RuntimeError("Original frozen qualification differs")
    old = json.loads(data)
    rows = old["four_input_panel"]
    result = admit_task([row["before"] for row in rows],[row["after"] for row in rows],
                        [row["target"] for row in rows],old["parameters"],old["edit"]["parameters"])
    increase_proved = all(Fraction(row["loss_change_interval"][0]) > 0 for row in result["rows"])
    if result["accepted"] or not increase_proved:
        raise ArithmeticError("Registered legacy rejection was not established")
    if ORIGINAL.read_bytes() != data:
        raise RuntimeError("Original artifact changed during read-only review")
    result.update(schema="hepta.hcsn.window-task-edit.legacy-guard.v1",
        original_commit="190ee3510770dfcc8a4cbb990c3b9193215584cc",
        original_results_sha256=ORIGINAL_SHA256,
        original_execution_id=old["execution_id"],
        old_numeric_edit_status=old["edit"]["status"],
        old_target_residual_upper=old["edit"]["target_residual_upper"],
        original_mean_loss_before=old["four_input_mean_loss_before"],
        original_mean_loss_after=old["four_input_mean_loss_after"],
        all_four_increases_strictly_proved=increase_proved,
        original_artifact_bytes_preserved=True,source_model_evaluations=0,
        new_oracle_calls=0,scientific_reexecution=False,
        evaluation_identity="legacy-fraction-task-guard-20261230-r3-v1")
    return result


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    result=verify()
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open("x") as output:
        output.write(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({"accepted":result["accepted"],"all_four_increases_strictly_proved":
                      result["all_four_increases_strictly_proved"],"new_oracle_calls":0}))
