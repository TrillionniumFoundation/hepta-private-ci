"""Read and pin existing fair-budget inputs. Never generate data, fit or run HIA."""

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PROTOCOL = HERE.parent / "fair_budget_study/PROTOCOL.json"
SEEDS = tuple(range(2026122141, 2026122149))
FAMILIES = ("single", "repeated_seen", "burst_unseen", "sparse_reset_unseen")
CAPTURES = (8, 16, 32, 64, 128)
PIN_SCHEMA = "hepta.persistent-pair.saved-fair-inputs.v1"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def filenames():
    return [f"seed_{seed}/{name}" for seed in SEEDS
            for name in ["test_raw.npz", *[family + "__memory_trace.csv" for family in FAMILIES]]]


def pin_inputs(source):
    cfg = json.loads(PROTOCOL.read_bytes())
    require(cfg["seeds"] == list(SEEDS) and cfg["test_families"] == list(FAMILIES)
            and cfg["test_events"] == list(CAPTURES) and cfg["input_scale"] == 2048,
            "existing frozen fair protocol changed")
    records = {}
    for name in filenames():
        raw = (source / name).read_bytes()
        require(0 < len(raw) < 480000, "bounded preserved fair input " + name)
        records[name] = dict(bytes=len(raw), sha256=sha(raw))
    return dict(schema=PIN_SCHEMA, protocol_sha256=sha(PROTOCOL.read_bytes()), files=records,
                scope="first sequence only; 8 seeds x 4 families x 128 events; no refit or generation")


def load_trials(source, pin):
    require(pin["schema"] == PIN_SCHEMA and set(pin["files"]) == set(filenames())
            and pin["protocol_sha256"] == sha(PROTOCOL.read_bytes()), "pinned input scope")
    data = {}
    for name in filenames():
        raw = (source / name).read_bytes()
        require(dict(bytes=len(raw), sha256=sha(raw)) == pin["files"][name], "preserved input mismatch " + name)
        data[name] = raw
    trials = []
    for seed in SEEDS:
        prefix = f"seed_{seed}/"
        with np.load(io.BytesIO(data[prefix + "test_raw.npz"]), allow_pickle=False) as saved:
            require(set(saved.files) == {"codes", *[f + "__" + k for f in FAMILIES for k in ("write", "reset")]}, "raw array names")
            raw_codes = saved["codes"]
            require(raw_codes.shape == (256, 128) and raw_codes.dtype == np.int16
                    and np.max(np.abs(raw_codes.astype(np.int32))) <= 2048, "raw exact int16 code bounds")
            codes = [int(value) for value in raw_codes[0]]
            for family in FAMILIES:
                gates = [saved[family + "__" + key] for key in ("write", "reset")]
                require(all(gate.shape == (256, 128) and gate.dtype == np.bool_ for gate in gates), "raw gate layout")
                writes, resets = [[bool(value) for value in gate[0]] for gate in gates]
                require(writes[0] and not resets[0], "frozen first-event gate")
                trace = list(csv.DictReader(io.StringIO(data[prefix + family + "__memory_trace.csv"].decode())))
                require(len(trace) == 128, "complete preserved first-sequence trace")
                rows = []
                for index in range(128):
                    # Direct event-index selection; no call to the study feature recurrence.
                    begin = max([0, *[i for i in range(index + 1) if resets[i]]])
                    eligible = [i for i in range(begin, index + 1) if writes[i]]
                    expected = [codes[eligible[0]] * 8192, codes[eligible[-1]] * 8192] if eligible else [0, 0]
                    row = {key: int(value) for key, value in trace[index].items()}
                    wanted = dict(event=index, input_code=codes[index], write=int(writes[index]), reset=int(resets[index]),
                                  first_q24=expected[0], latest_q24=expected[1],
                                  first_present=int(bool(eligible)), latest_present=int(bool(eligible)))
                    require(row == wanted, "saved trace differs from direct raw-event oracle")
                    rows.append(dict(event=index, input_code=codes[index], write=writes[index],
                                     global_reset=resets[index], value_q24=codes[index] * 8192,
                                     capture=index + 1 in CAPTURES, expected_q24=expected,
                                     expected_present=bool(eligible), first_new_write=writes[index] and eligible[0] == index))
                trials.append(dict(seed=seed, family=family, run=f"s{seed}:{family}", rows=rows))
    require(len(trials) == 32 and sum(len(item["rows"]) for item in trials) == 4096, "full declared 4096 event projection")
    return trials


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source, output = args.source.resolve(strict=True), args.output.resolve()
    require(source != output and source not in output.parents, "pin output must be outside preserved scientific inputs")
    pin = pin_inputs(source)
    trials = load_trials(source, pin)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x") as stream:
        json.dump(pin, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps(dict(status="PASS_READ_ONLY", files=len(pin["files"]), macro_events=4096,
                         pin_sha256=sha(output.read_bytes()), native_calls=0, new_fits=0,
                         projected_native_calls=sum(2 * row["global_reset"] + row["first_new_write"]
                                                    + 2 * row["write"] + 2 * row["capture"]
                                                    for trial in trials for row in trial["rows"]))))


if __name__ == "__main__":
    main()
