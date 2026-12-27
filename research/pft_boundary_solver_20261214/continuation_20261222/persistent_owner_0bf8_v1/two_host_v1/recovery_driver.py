"""Recovery adapter; no new gradient evaluations or scientific process launches."""
import argparse
import json
import time
from pathlib import Path
import numpy as np
import coordinator as c
from math_core import decode, digest, matrix_payload, matrix_values
from records import canonical, context, frames, load, once, record

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "run_v1"

def recover(model):
    surviving = load(OUT / "SURVIVING_RECEIPTS.json")
    for owner in (0, 1, "central"):
        old = surviving["original_starts"][str(owner)]
        record(OUT, model, owner, "start", "surviving_original_start", old)
        folder = OUT / ("owner_" + str(owner))
        binding = load(folder / "BINDING.json")
        raw = (OUT / ("RECOVERED_ARCHIVE_" + str(owner) + ".txt")).read_bytes()
        sequence_hashes = []
        for line in raw.splitlines(keepends=True):
            value = decode(line.decode("ascii"))
            assert all(value.get(k) == v for k, v in context(model, owner).items())
            seq = value["sequence"]
            assert seq == len(sequence_hashes)
            if seq == 0:
                assert value["pid"] == binding["pid"] and value["boot_sha256"] == binding["boot_sha256"]
                names = ("math_core.py", "reference.py") if owner == "central" else ("math_core.py", "tty_owner.py")
                assert value["source"] == {n:model["sources"][n] for n in names}
                expected_data = model["full_json_sha256"] if owner == "central" else model["shards"][str(owner)]
                assert value["shard_sha256"] == expected_data
            once(folder / "frames" / (str(seq).zfill(3) + ".line"), line)
            sequence_hashes.append(digest(line))
        assert len(sequence_hashes) == (1 if owner == "central" else 20)
        once(folder / "CURSOR.json", {"offset":len(raw),"buffer_hex":"","sequences":sequence_hashes})
    b = np.zeros(model["shape"])
    once(OUT / "states" / "000.json", {"round":0,"parameters":matrix_payload(b.tolist()),"previous_state_sha256":None})
    for iteration in range(19):
        state_path = OUT / "states" / (str(iteration).zfill(3) + ".json")
        state = load(state_path)
        gradient = model["mu"] * b
        hashes = []
        for owner in (0, 1):
            message = frames(OUT, owner)[iteration + 1]
            assert message["kind"] == "gradient" and message["round"] == iteration
            assert message["compute_calls"] == iteration + 1
            assert message["parameter_sha256"] == state["parameters"]["sha256"]
            local = np.array(matrix_values(message["gradient"]))
            assert list(local.shape) == model["shape"]
            gradient += local
            hashes.append(digest((OUT / ("owner_" + str(owner)) / "frames" / (str(iteration + 1).zfill(3) + ".line")).read_bytes()))
        b = b - model["step"] * gradient
        once(OUT / "states" / (str(iteration + 1).zfill(3) + ".json"),
             {"round":iteration+1,"parameters":matrix_payload(b.tolist()),
              "previous_state_sha256":digest(state_path.read_bytes()),"contribution_sha256":hashes})
    once(OUT / "RECOVERY_STATUS.json", {
        "recovered_rounds":19,"original_committed_rounds_before_loss":18,
        "state_provenance":"Replayed sums of original archived gradients, checked against each following input SHA; no gradient recomputation.",
        "lost_pre_migration_controller_timings":"unavailable","cost_accounting_complete":False,
        "original_prepared_clock":model["prepared_clock"],
        "original_prepare_to_result_monotonic_duration":None,
        "new_clock_domain":{"host":"rog","boot_sha256":digest(Path("/proc/sys/kernel/random/boot_id").read_bytes())},
        "recovery_unix_ns":time.time_ns(),"recovery_monotonic_ns":time.monotonic_ns()})
    return {"recovered_rounds":19,"next_requests":c.requests(OUT,model,19)}

def accept(model, document):
    for item in document["receipts"]:
        record(OUT,model,item["owner"],item["phase"],item["operation"],item["receipt"])
    if document.get("round") is not None:
        iteration = document["round"]
        assert 19 <= iteration < 24
        commit = c.advance(OUT,model,iteration)
        following = c.requests(OUT,model,iteration+1) if iteration < 23 else c.requests(OUT,model,command="stop")
        return {"commit":commit,"next_requests":following,"next_is_stop":iteration==23}
    return {"recorded":True,"functional_validation_pending":True,"cost_accounting_complete":False}

if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("command",choices=("recover","accept"))
    args=parser.parse_args()
    model=c.model_at(OUT)
    result=recover(model) if args.command=="recover" else accept(model,json.load(__import__("sys").stdin))
    print(json.dumps(result,sort_keys=True,allow_nan=False),flush=True)
