"""Extract registered final and learning-curve tables from the original report."""
import csv
import hashlib
import json
from pathlib import Path
from statistics import mean
import sys

SOURCE_HASH = "8e4d62ecd15313553eef7d3505c65deeb4f462e2256f47b0fd36226e03072ad2"
OUT = Path(__file__).resolve().parent


def write_tsv(path, rows):
    with path.open("w") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def summarize(path):
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == SOURCE_HASH
    r = json.loads(raw)
    cfg = r["configuration"]
    assert r["status"] == "COMPLETED" and len(r["completed_arm_seeds"]) == 18 and not cfg["smoke"]
    final_step = str(cfg["stops"][-1])
    curves, final, paired, direct = [], [], [], []
    for seed in cfg["seeds"]:
        for arm in cfg["arms"]:
            a = r["arms"][f"{arm}-{seed}"]
            for n in cfg["stops"]:
                pt = a["points"][str(n)]
                row = dict(seed=seed, arm=arm, step=n, training_targets=pt["targets"],
                           bp_steps=pt["bp_steps"], distinct_input_windows=pt["distinct_input_windows"],
                           train_index_sha256=pt["index_sha256"], fit_seconds=pt["fit_seconds"],
                           validation_panel_bpb=pt["validation"]["bpb"], test_panel_bpb=pt["test"]["bpb"],
                           peak_device_mib=pt["peak_cuda_bytes_this_segment"] / 2**20)
                curves.append(row)
            p = a["points"][final_step]
            deploy = a["deploy"]
            final.append(dict(**row, parameters=a["parameters"], trunk_parameters=a["trunk_parameters"],
                              test_all_windows_bpb=p["whole_test"]["bpb"], test_all_targets=p["whole_test"]["targets"],
                              cold_test_all_windows_bpb=deploy["cold_whole_test"]["bpb"],
                              weights_name=deploy["file"], weights_sha256=deploy["sha256"], weights_bytes=deploy["bytes"]))
            if arm == "hybrid":
                direct.append(dict(seed=seed, **a["training_metadata"]["direct"]))
        for n, v in r["statistical_reference"][str(seed)].items():
            ev = v["evaluation"]
            curves.append(dict(seed=seed, arm="direct_bigram_statistical_table", step=int(n),
                               training_targets=v["training_targets"], bp_steps=0,
                               distinct_input_windows=None, train_index_sha256=v["trained_index_sha256"],
                               fit_seconds=v["fit_seconds_cumulative"], validation_panel_bpb=ev["validation"]["bpb"],
                               test_panel_bpb=ev["test"]["bpb"], peak_device_mib=None))
        for n, vals in r["paired_test_full_minus"][str(seed)].items():
            for comparator, diff in vals.items():
                paired.append(dict(seed=seed, step=n, comparator=comparator,
                    held_windows=diff["held_windows"], full_minus_comparator_bpb=diff["mean_full_minus_comparator"],
                    paired_window_ci_low=diff["paired95"][0], paired_window_ci_high=diff["paired95"][1]))
    write_tsv(OUT / "learning-curves.tsv", curves)
    write_tsv(OUT / "final-seeds.tsv", final)
    write_tsv(OUT / "paired-panel-contrasts.tsv", paired)
    measurements = ["validation_panel_bpb","test_panel_bpb","test_all_windows_bpb","cold_test_all_windows_bpb",
                    "fit_seconds","peak_device_mib","bp_steps","parameters","trunk_parameters"]
    grouped = {arm:{k:mean(v[k] for v in final if v["arm"]==arm) for k in measurements} for arm in cfg["arms"]}
    refs = [r["statistical_reference"][str(s)][final_step] for s in cfg["seeds"]]
    reference = {"test_all_windows_bpb":mean(v["evaluation"]["whole_test"]["bpb"] for v in refs),
                 "test_panel_bpb":mean(v["evaluation"]["test"]["bpb"] for v in refs),
                 "counting_fit_seconds":mean(v["fit_seconds_cumulative"] for v in refs)}
    summary = dict(source_sha256=SOURCE_HASH, config=cfg, gpu=r["gpu_name"], capability=r["gpu_capability"],
                 torch=r["torch"], cuda=r["cuda_version"], execution_seconds=r["execution_seconds_this_invocation"],
                 full_test_targets=r["partitions"]["test"]["scorable_target_bytes"],
                 full_test_windows=r["partitions"]["test"]["windows"], paired_panel_windows=r["panels_scored"],
                 final_by_arm=grouped, standalone_direct_counting=reference, hybrid_direct_stage=direct)
    (OUT / "final-summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False)+"\n")
    return summary


if __name__ == "__main__":
    summarize(Path(sys.argv[1]))
