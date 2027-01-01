"""Summarize all saved scan measurements; no model or device calls."""
import hashlib
import json
import statistics
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RAW = HERE.parent / "runtime" / "rocm_scan"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def analyze():
    benchmark = json.loads((RAW / "BENCHMARK.json").read_text())
    qualification = json.loads((RAW / "QUALIFICATION.json").read_text())
    assert benchmark["status"] == "complete" and benchmark["source_unchanged"]
    assert qualification["status"] == "passed" and len(qualification["checks"]) == 80
    for name, expected in benchmark["source"].items():
        assert sha(ROOT / name) == expected, name
    protocol = benchmark["protocol"]
    assert [c["shape"] for c in benchmark["cases"]] == protocol["benchmark_shapes"]
    rows = []
    for case in benchmark["cases"]:
        assert list(case["arms"]) == protocol["benchmark_modes"]
        for mode, arm in case["arms"].items():
            assert arm["status"] == "complete"
            assert len(arm["samples"]) == protocol["benchmark_repeats"]
            assert len(arm["warmups"]) == protocol["benchmark_warmups"]
            all_samples = arm["samples"] + arm["warmups"]
            assert all(r[k]["numerical_gate"] for r in all_samples
                       for k in ("forward", "forward_backward"))
            row = {"shape": case["shape"], "mode": mode,
                   "measured_samples": len(arm["samples"]), "warmups": len(arm["warmups"])}
            for phase in ("forward", "forward_backward"):
                samples = [r[phase]["seconds"] * 1000 for r in arm["samples"]]
                memory = [r[phase]["cuda_peak_allocated_bytes_above_inputs"] / 2**20
                          for r in arm["samples"]]
                row[phase] = {"median_ms": statistics.median(samples),
                              "minimum_ms": min(samples), "maximum_ms": max(samples),
                              "samples_ms": samples, "maximum_incremental_mib": max(memory)}
            rows.append(row)
    comparisons = []
    for shape in protocol["benchmark_shapes"]:
        pair = {r["mode"]: r for r in rows if r["shape"] == shape}
        old = pair["parallel"]["forward_backward"]
        new = pair["manual"]["forward_backward"]
        comparisons.append({"shape": shape,
                            "old_parallel_over_manual_time": old["median_ms"] / new["median_ms"],
                            "old_parallel_over_manual_memory": old["maximum_incremental_mib"] / new["maximum_incremental_mib"]})
    fig, axes = plt.subplots(1, 2, figsize=(15, 5.9))
    colors = {"sequential": "#666666", "parallel": "#be5428", "tree": "#5f73a1", "manual": "#007b79"}
    labels = {"sequential": "Sequential autograd", "parallel": "Previous parallel autograd",
              "tree": "Linear-work tree autograd", "manual": "Linear-work + manual adjoint"}
    x = np.arange(len(protocol["benchmark_shapes"]))
    for index, mode in enumerate(protocol["benchmark_modes"]):
        selected = [r for r in rows if r["mode"] == mode]
        values = [r["forward_backward"]["median_ms"] for r in selected]
        errors = [[v - r["forward_backward"]["minimum_ms"] for v, r in zip(values, selected)],
                  [r["forward_backward"]["maximum_ms"] - v for v, r in zip(values, selected)]]
        axes[0].errorbar(x + (index - 1.5) * .035, values, yerr=errors, color=colors[mode],
                        marker="o", capsize=3, label=labels[mode], linewidth=1.6)
        memory = [r["forward_backward"]["maximum_incremental_mib"] for r in selected]
        axes[1].plot(x, memory, marker="o", color=colors[mode], label=labels[mode], linewidth=1.6)
    for axis in axes:
        axis.set_yscale("log")
        axis.set_xticks(x, [" × ".join(map(str, shape)) for shape in protocol["benchmark_shapes"]])
        axis.set_xlabel("Batch × sequence length × width (shapes vary together)")
        axis.grid(axis="y", which="major", alpha=.22)
        axis.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Forward + backward (ms; median and full sample range)")
    axes[1].set_ylabel("Incremental PyTorch device allocation (MiB)")
    axes[0].set_title("Complete first-order scan and adjoint")
    axes[1].set_title("Peak above all resident reference/input tensors")
    axes[0].legend(fontsize=9, loc="upper left")
    fig.suptitle("Renewal scan · AMD Radeon 890M · Torch 2.13 / ROCm 7.14", fontsize=15)
    fig.text(.5, .025, "7 measured samples + 2 warmups per arm; all retained. Scan only; excludes dense layers, channel setup and CPU graph memory.",
             ha="center", fontsize=10, color="#4a5158")
    fig.tight_layout(rect=(0, .07, 1, .94))
    for extension in ("png", "svg"):
        fig.savefig(HERE / ("GPU_SCAN_COST." + extension), dpi=160)
    plt.close(fig)
    result = {"schema": "hepta.hcsn.scan.saved-gpu-analysis.v1", "rows": rows,
              "comparisons": comparisons, "qualification_checks": 80,
              "measured_samples": sum(r["measured_samples"] for r in rows),
              "warmup_samples": sum(r["warmups"] for r in rows),
              "model_calls": 0, "benchmark_wall_seconds": benchmark["total_wall_seconds"],
              "profile": benchmark["profile"],
              "inputs": {str((RAW / name).relative_to(ROOT)): sha(RAW / name)
                         for name in ("BENCHMARK.json", "QUALIFICATION.json")},
              "script_sha256": sha(Path(__file__)),
              "figures": {name: sha(HERE / name) for name in ("GPU_SCAN_COST.png", "GPU_SCAN_COST.svg")},
              "limits": ["One shared ROCm device; not a cross-hardware claim.",
                         "Ranges are measured min/max, not confidence intervals.",
                         "Incremental allocated device memory excludes all resident reference/input tensors and CPU memory.",
                         "Smallest shape's manual adjoint is slower than previous parallel autograd.",
                         "No end-to-end training, energy, or semantic quality claim."]}
    (HERE / "GPU_SAVED_ANALYSIS.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"cases": len(comparisons), "measured_samples": result["measured_samples"],
                      "model_calls": 0, "comparisons": comparisons}))


if __name__ == "__main__":
    analyze()
