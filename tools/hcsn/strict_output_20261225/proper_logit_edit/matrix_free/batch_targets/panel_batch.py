"""Run the registered all-six-condition paired target implementation comparison."""
import argparse
import hashlib
import json
from pathlib import Path
from random import Random
import subprocess
import sys
from time import perf_counter


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(data, output):
    started = perf_counter()
    module = Path(__file__).resolve().parent
    output = Path(output); output.mkdir(parents=True, exist_ok=False)
    protocol = json.loads((module/"PROTOCOL.json").read_text())
    prereg = json.loads((module/"PRE_RUN.json").read_text())
    for name, expected in prereg["source_sha256"].items():
        assert digest(module/name) == expected
    random = Random(protocol["method_order_seed"])
    schedule = []
    for speaker in protocol["speakers"]:
        for protected in protocol["protected"]:
            order = protocol["variants"][:]; random.shuffle(order)
            schedule.extend(dict(speaker=speaker, protected=protected, variant=variant) for variant in order)
    result = dict(schema="hcsn.batch-targets.panel.v1", complete=False, protocol=protocol,
                  protocol_sha256=digest(module/"PROTOCOL.json"), pre_run_sha256=digest(module/"PRE_RUN.json"),
                  schedule=schedule, records=[])
    with (output/"records.jsonl").open("x") as journal:
        for index, case in enumerate(schedule):
            name = f"{index:02d}_{case['variant']}_s{case['speaker']}_p{int(case['protected'])}"
            destination = output/(name+".json")
            command = [sys.executable, str(module/"worker_batch.py"), "--data", str(data),
                       "--speaker", str(case["speaker"]), "--protected", str(int(case["protected"])),
                       "--variant", case["variant"], "--out", str(destination)]
            at = perf_counter()
            with (output/(name+".log")).open("xb") as log:
                try:
                    process = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT,
                                             timeout=protocol["process_guard_seconds"], check=False)
                    status = dict(exit_code=process.returncode, timed_out=False)
                except subprocess.TimeoutExpired:
                    status = dict(exit_code=None, timed_out=True)
            record = dict(case=case, process_wall_seconds=perf_counter()-at, **status,
                          log_sha256=digest(output/(name+".log")))
            if destination.exists():
                record.update(result=json.loads(destination.read_text()), result_sha256=digest(destination))
            result["records"].append(record)
            journal.write(json.dumps(record, allow_nan=False)+"\n"); journal.flush()
            result["elapsed_seconds"] = perf_counter()-started
            (output/"result.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
            print(json.dumps(dict(completed=index+1, total=len(schedule), **case, **status,
                                  status=record.get("result", {}).get("audit", {}).get("status"),
                                  seconds=record["process_wall_seconds"])), flush=True)
    result.update(complete=True, elapsed_seconds=perf_counter()-started)
    (output/"result.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("--data", required=True); parser.add_argument("--out", required=True)
    args = parser.parse_args(); result = run(args.data, args.out)
    print(json.dumps(dict(complete=result["complete"], fits=len(result["records"]), seconds=result["elapsed_seconds"])))
