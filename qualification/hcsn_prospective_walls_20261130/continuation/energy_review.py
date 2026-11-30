"""Reintegrate anonymous native power samples and compare only equal registered stages."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics


SEEDS = (1543, 1559, 1571)
ARMS = ("full", "noprice", "lif", "attention")


def trapezoid(samples, idx, picks):
    return math.fsum((samples[j][0] - samples[i][0]) * (samples[j][idx] + samples[i][idx]) * .5
                     for i, j in zip(picks, picks[1:]))


def review(data):
    obj = json.loads(data)
    samples = obj["samples"]
    if len(samples) != obj["sample_count"] or len(samples) < 3:
        raise ValueError("missing original sensor samples")
    head, tail = obj["initial"], obj["final"]
    if (head["seed"], head["arm"]) != (tail["seed"], tail["arm"]):
        raise ValueError("different endpoint arms")
    steps = tail["step"] - head["step"]
    seconds = tail["active_s"] - head["active_s"]
    t0 = obj["stage_from_s"]
    if (steps != obj["steps"] or not 119 <= seconds <= 122 or not obj["preselected_window"]
            or not t0 + 115 <= head["active_s"] <= t0 + 125
            or not t0 + 235 <= tail["active_s"] <= t0 + 245):
        raise ValueError("not the registered matched progress window")
    if any(b[0] <= a[0] for a, b in zip(samples, samples[1:])):
        raise ValueError("sensor time did not strictly advance")
    seen = [r[-1] for r in samples]
    if all(x is not None for x in seen) and max(seen) != obj["maximum_other_kfd_clients"]:
        raise ValueError("inconsistent other-compute-client count")
    full = list(range(len(samples)))
    coarse = [sorted({0, *range(phase, len(samples), 2), len(samples)-1}) for phase in (0, 1)]
    energy = {}
    for idx, field in enumerate(obj["sensor_fields"], start=1):
        if field not in obj["power"]:
            continue
        measured = trapezoid(samples, idx, full)
        sent = obj["power"][field]
        # Packed time offsets are rounded to six decimal places.
        tolerance = (len(samples)-1) * 1.01e-6 * max(row[idx] for row in samples)
        if abs(measured-sent["joules"]) > tolerance:
            raise ValueError(f"independent integration mismatch for {field}")
        subsample = max(abs(trapezoid(samples,idx,picks)-measured) for picks in coarse)
        energy[field] = dict(joules=measured, joules_per_update=measured/steps,
                             mean_w=measured/(samples[-1][0]-samples[0][0]),
                             two_second_grid_max_relative_difference=subsample/measured)
    return dict(seed=head["seed"],arm=head["arm"],stage_from_s=t0,steps=steps,optimizer_s=seconds,
                checkpoint_span_s=samples[-1][0]-samples[0][0],sample_count=len(samples),
                maximum_gap_s=max(b[0]-a[0] for a,b in zip(samples,samples[1:])),
                event_lag_s=obj["event_lag_s"],observer_cpu_s=obj["observer_cpu_s"],
                original_worker_continuous=obj["continuous_original_worker"],
                original_compute_client_all_samples=obj["original_kfd_all_samples"],
                other_compute_clients_max=obj["maximum_other_kfd_clients"],
                quality_gate=obj["synchronized_window_quality"],raw_sha256=hashlib.sha256(data).hexdigest(),
                graphics_or_host_background_excluded=False,power=energy)


def stage(folder,t0):
    rows, missing = [], []
    for seed in SEEDS:
        for arm in ARMS:
            path = folder / f"matched-{t0}-{seed}-{arm}.json"
            if path.is_file():
                row = review(path.read_bytes())
                if (row["seed"],row["arm"],row["stage_from_s"]) != (seed,arm,t0):
                    raise ValueError("wrong archived identity")
                rows.append(row)
            else:
                missing.append(f"{seed}-{arm}")
    complete = [s for s in SEEDS if sum(r["seed"]==s for r in rows)==len(ARMS)]
    paired = {}
    for arm in ARMS:
        group = [r for r in rows if r["seed"] in complete and r["arm"]==arm]
        if group:
            paired[arm] = {f:statistics.mean(r["power"][f]["joules_per_update"] for r in group)
                           for f in set.intersection(*(set(r["power"]) for r in group))}
    return dict(stage_from_s=t0,missing=missing,complete_seeds=complete,
                rows=rows,equal_complete_seed_mean_joules_per_update=paired)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path)
    parser.add_argument("--from-seconds",type=int,choices=(240,960,3840),required=True)
    args = parser.parse_args()
    print(json.dumps(stage(args.directory,args.from_seconds),indent=2,allow_nan=False))
