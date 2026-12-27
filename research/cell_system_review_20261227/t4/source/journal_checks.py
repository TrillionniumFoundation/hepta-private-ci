"""Two real scalar calls plus explicit Python journal/failure boundary controls."""
import hashlib
import json
from pathlib import Path
import sys
import time

from native_journal import JournaledNativeUpdates

ROOT = Path(__file__).resolve().parent


def check(output):
    output.mkdir(exist_ok=False)
    protocol = json.loads((ROOT / "PROTOCOL.json").read_text())
    wall, cpu = time.perf_counter(), time.process_time()
    real = JournaledNativeUpdates(protocol, output / "real.jsonl")
    try:
        values = [real.delta(0.25), real.delta(-0.25)]
        assert values == [-67108864, 67108864]
        try:
            real.delta(float("nan"))
            raise AssertionError("Nonfinite gradient admitted")
        except ValueError:
            pass
        real_receipt = real.receipt()
        assert real_receipt["calls"] == 2 and real_receipt["journal"]["all_intents_completed"]
    finally:
        real.close()
    rows = [json.loads(line) for line in (output / "real.jsonl").read_text().splitlines()]
    assert [row["phase"] for row in rows] == ["intent", "returned", "intent", "returned"]
    assert hashlib.sha256((output / "real.jsonl").read_bytes()).hexdigest() == real_receipt["journal"]["sha256"]
    failures = []
    for kind in ("python_function_raises", "intent_write_raises"):
        instance = JournaledNativeUpdates(protocol, output / (kind + ".jsonl"))
        invoked = []
        def controlled_function(*args):
            invoked.append(args)
            raise RuntimeError("Deliberately injected Python boundary failure")
        def failed_write(_):
            raise OSError("Deliberately injected intent write failure")
        instance.function = controlled_function
        if kind == "intent_write_raises":
            instance.append = failed_write
        try:
            try:
                instance.delta(0.25)
                raise AssertionError("Controlled failure was hidden")
            except (RuntimeError, OSError):
                pass
            calls_after_failure = len(invoked)
            try:
                instance.delta(0.25)
                raise AssertionError("Unresolved call was retried")
            except RuntimeError as error:
                assert "no retry" in str(error)
            assert len(invoked) == calls_after_failure
            assert calls_after_failure == (1 if kind == "python_function_raises" else 0)
            receipt = instance.receipt()
            assert receipt["calls"] == 0 and not receipt["journal"]["all_intents_completed"]
            failures.append({"kind": kind, "python_stub_invocations": calls_after_failure,
                             "actual_native_invocations": 0, "retry_fenced": True,
                             "receipt": receipt})
        finally:
            instance.close()
    result = {"schema": "hepta.cell.T4.native-journal-check.v1", "passed": True,
              "actual_native_scalar_calls": 2, "training_or_assessment_run": False,
              "real_call_receipt": real_receipt, "controlled_failures": failures,
              "nonfinite_rejected_before_intent": True,
              "cpu_seconds": time.process_time() - cpu,
              "wall_seconds": time.perf_counter() - wall,
              "python": sys.version,
              "source_sha256": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                                  for name in ("native_journal.py", "journal_checks.py", "native_updates.py", "PROTOCOL.json")},
              "journals": {path.name: {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                                        "raw_utf8": path.read_text()} for path in sorted(output.glob("*.jsonl"))}}
    with (ROOT / "JOURNAL_CHECK.json").open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps({"passed": True, "actual_native_scalar_calls": 2,
                      "cpu_seconds": result["cpu_seconds"], "wall_seconds": result["wall_seconds"]}))


if __name__ == "__main__":
    check(Path(sys.argv[1]))
