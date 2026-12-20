"""Render sealed circuit observations without generating data or executing a model."""

import argparse
import hashlib
import json
import math
import time
from fractions import Fraction
from pathlib import Path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--review-pin", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started, cpu = time.perf_counter(), time.process_time()
    if sha(args.review) != args.review_pin:
        raise ValueError("independent review pin differs")
    review = json.loads(args.review.read_bytes())
    if review["status"] != "PASS" or not review["retained_bytes_unchanged"]:
        raise ValueError("successful retained circuit review required")
    paths, rows = {}, []
    for stage in ("warm", "cold"):
        path = args.root / stage / "FRAMES.jsonl"
        matches = [value for name, value in review["watched_files"].items()
                   if name.endswith("/result-v1/" + stage + "/FRAMES.jsonl")]
        if len(matches) != 1 or sha(path) != matches[0]:
            raise ValueError("retained frame identity")
        paths[str(path)] = matches[0]
        rows.extend(json.loads(line) for line in path.read_text().splitlines())
    if [row["frame"]["step"] for row in rows] != list(range(64)):
        raise ValueError("complete fixed 64-step circuit")
    scale = 1 << 24
    points = [dict(step=0, maximum_state_norm=1.0, paired_gap=2.0, upper_bound=2.0)]
    for row in rows:
        allowance = row["paired_allowance"]
        bound = Fraction(int(allowance["numerator"]), int(allowance["denominator"]))
        maximum = max(math.hypot(*state) / scale
                      for states in row["after"].values() for state in states)
        points.append(dict(step=row["frame"]["step"] + 1,
                           maximum_state_norm=maximum,
                           paired_gap=math.sqrt(int(row["paired_gap_squared_q48"])) / scale,
                           upper_bound=float(bound)))
    args.output.mkdir(parents=True, exist_ok=False)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(1, 2, figsize=(11.8, 4.5), layout="constrained")
    steps = [point["step"] for point in points]
    axes[0].plot(steps, [p["maximum_state_norm"] for p in points],
                 color="#176b87", lw=2, label="Observed maximum node norm")
    axes[0].axhline(2, color="#ad5b14", ls="--", lw=1.5, label="Invariant radius = 2")
    axes[0].set(title="State amplitude", xlabel="Completed ticks",
                ylabel="Euclidean state norm", ylim=(-0.02, 2.12))
    axes[1].plot(steps, [p["upper_bound"] for p in points],
                 color="#ad5b14", lw=2, label="Rational rounding-error bound")
    axes[1].plot(steps, [p["paired_gap"] for p in points],
                 color="#176b87", lw=2, label="Observed paired trajectory gap")
    axes[1].set_yscale("symlog", linthresh=1e-8)
    axes[1].set(title="Same drive, different initial states", xlabel="Completed ticks",
                ylabel="Maximum paired node distance")
    for axis in axes:
        axis.axvline(32, color="#6d6d6d", ls=":", lw=1.2)
        axis.grid(axis="y", alpha=0.2)
        axis.set_xlim(0, 64)
        axis.legend(loc="upper right", frameon=False, fontsize=8)
    fig.suptitle("Seven-node HIA circuit: a retained functional run", fontsize=15)
    fig.supxlabel("At tick 32: fresh-process resume and preset hop 1 → 2. "
                  "128 native batch calls / 896 cell updates.\n"
                  "A zero observed final gap is a fixture result, not a strict quantized-contraction theorem.",
                  fontsize=8.5)
    products = []
    for extension in ("png", "svg", "pdf"):
        path = args.output / ("Hepta_Native_Tissue_20261220." + extension)
        fig.savefig(path, dpi=170)
        products.append(dict(path=str(path), bytes=path.stat().st_size, sha256=sha(path)))
    plt.close(fig)
    (args.output / "PLOT_DATA.json").write_text(json.dumps(points, indent=2) + "\n")
    if any(sha(Path(path)) != pin for path, pin in paths.items()):
        raise ValueError("retained observations changed during plotting")
    result = dict(status="PASS", scope="posthoc rendering of sealed functional evidence",
                  review_sha256=args.review_pin, inputs=paths, products=products,
                  matplotlib=matplotlib.__version__, new_native_calls=0, new_data=0,
                  wall_seconds=time.perf_counter() - started,
                  process_cpu_seconds=time.process_time() - cpu)
    (args.output / "PLOT_RECEIPT.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
