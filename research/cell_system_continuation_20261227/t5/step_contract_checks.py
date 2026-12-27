"""Check fixed rates and actual integer steps without generating task families."""
import hashlib
import json
from pathlib import Path
import tempfile

from native_journal import JournaledNativeUpdates
from native_updates import S
from ndu_model import exact_checks
from optimizer_control import controlled_gradient, native_protocol, require_equal_step, unclamped_ascent_q32

ROOT = Path(__file__).resolve().parent


def main():
    protocol = json.loads((ROOT / "PROTOCOL.json").read_text())
    vectors = [[.2, .7], [-.3, .4], [0.0, 0.0], [1e-12, -1e-12], [12.0, 0.0]]
    records = []
    with tempfile.TemporaryDirectory(prefix="hepta-t5-step-check-") as directory:
        for optimizer in protocol["optimizer_order"]:
            selected = native_protocol(protocol, optimizer)
            try:
                selected["learning_rate_q32"] = 1
            except TypeError:
                pass
            else:
                raise AssertionError("Selected native rate is mutable")
            path = Path(directory) / (optimizer + ".jsonl")
            native = JournaledNativeUpdates(selected, path)
            try:
                rows = []
                for gradient in vectors:
                    controlled, norm = controlled_gradient(gradient, optimizer)
                    delta = [native.delta(-x) for x in controlled]
                    rate, bound = selected["learning_rate_q32"], selected["delta_bound_q32"]
                    expected = [max(-bound, min(bound, unclamped_ascent_q32(x, rate))) for x in controlled]
                    if delta != expected:
                        raise AssertionError("Actual rate or sign differs")
                    if optimizer == "l2_normalized":
                        require_equal_step(delta, rate, protocol["step_norm_tolerance_q32_units"], norm == 0)
                    rows.append({"gradient": gradient, "controlled": controlled, "actual_delta_q32": delta})
                before = (native.calls, native.sequence, path.stat().st_size)
                for value in (float("inf"), 13.0):
                    try:
                        native.delta(value)
                    except ValueError:
                        pass
                    else:
                        raise AssertionError("Invalid scalar was admitted")
                if before != (native.calls, native.sequence, path.stat().st_size):
                    raise AssertionError("Invalid scalar caused intent or dispatch")
                records.append({"optimizer": optimizer, "learning_rate_q32": rate,
                    "rows": rows, "receipt": native.receipt(), "journal": path.read_text()})
            finally:
                native.close()
    wrong = json.loads(json.dumps(protocol))
    wrong["optimizers"]["l2_normalized"]["learning_rate_q32"] += 1
    try:
        native_protocol(wrong, "l2_normalized")
    except ValueError:
        pass
    else:
        raise AssertionError("Different rate accepted")
    try:
        require_equal_step([S // 32, 0], S // 64, 4, False)
    except AssertionError:
        pass
    else:
        raise AssertionError("Doubled step accepted")
    result = {"schema": "hepta.cell.T5.step-contract-checks.v1", "passed": True,
        "training_or_assessment_run": False, "actual_native_calls": sum(x["receipt"]["calls"] for x in records),
        "exact_model_checks": exact_checks(), "rate_mutation_rejected": True,
        "changed_rate_rejected": True, "invalid_scalars_before_intent": True,
        "double_step_rejected_by_integer_gate": True, "arms": records,
        "source_sha256": {n: hashlib.sha256((ROOT / n).read_bytes()).hexdigest() for n in
             ("optimizer_control.py", "native_journal.py", "native_updates.py", "step_contract_checks.py")}}
    with (ROOT / "STEP_CONTRACT_CHECKS.json").open("x") as out:
        json.dump(result, out, sort_keys=True, indent=2, allow_nan=False)
        out.write("\n")
    print(json.dumps({"passed": True, "actual_native_calls": result["actual_native_calls"],
                      "training_or_assessment_run": False}))


if __name__ == "__main__":
    main()
