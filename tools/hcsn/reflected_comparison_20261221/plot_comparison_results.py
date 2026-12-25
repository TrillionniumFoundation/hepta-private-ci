#!/usr/bin/env python3
"""Render future real comparison evidence; never run a model or synthesize data.

Needs the records audit RESULTS.json, its PAIRED.csv, the Direct algebra audit
REPORT.json, and raw native SUMMARY/TIMING files. Incomplete inputs produce
explicitly incomplete evidence panels and exit 1, with no missing value set to 0.
"""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import re
import sys
import time

from plot_comparison_data import Evidence, load_data


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)+"\n")


def identity(path):
    raw = path.read_bytes()
    return {"file": path.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records-audit", type=Path, required=True)
    parser.add_argument("--direct-audit", type=Path)
    parser.add_argument("--paired", type=Path)
    parser.add_argument("--execution", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--stem", default="HCSN_REFLECTED_COMPARISON_20261221")
    parser.add_argument("--dpi", type=int, default=300)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.stem) or not 150 <= args.dpi <= 600:
        raise ValueError("Use a plain filename stem and a 150..600 DPI resolution")
    execution, output = args.execution.resolve(), args.output.resolve()
    if output == execution or execution in output.parents:
        raise ValueError("Plot output must be new and outside raw execution evidence")
    output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.monotonic(), time.process_time()
    evidence = Evidence()
    manifest = {"schema": "hepta.reflected-comparison.plot-manifest.v1", "rendered": False,
        "publication_ready": False, "inputs": evidence.inputs, "issues": evidence.issues,
        "operations": {"model_forwards": 0, "new_model_finite_differences": 0, "vjp": 0,
                       "jvp": 0, "regression_solves": 0, "training_updates": 0},
        "scope": "Existing endpoint metrics, work/time receipts and saved paired-example arithmetic only",
        "timing_scope": "After argument parsing and output-directory creation through PNG/PDF writes; excludes final manifest write and is not model-training cost",
        "outputs": {}, "environment": {"python": sys.version, "platform": platform.platform()}}
    figure = None
    try:
        for name in (Path(__file__).name, "plot_comparison_data.py", "plot_comparison_panels.py"):
            evidence.read(Path(__file__).with_name(name), "source:"+name)
        paired = args.paired if args.paired is not None else args.records_audit.parent / "PAIRED.csv"
        data = load_data(evidence, args.records_audit, args.direct_audit, paired, execution)
        manifest["plotted_data"] = data
        changed = evidence.unchanged()
        if changed:
            data["publication_ready"] = False
        import matplotlib
        matplotlib.use("Agg")
        from plot_comparison_panels import render
        manifest["environment"]["matplotlib"] = matplotlib.__version__
        figure = render(data)
        # Rechecking files does not recompute or replace any plotted observation.
        changed = evidence.unchanged()
        if changed:
            data["publication_ready"] = False
            figure.text(.5, .875, "INPUT SNAPSHOT CHANGED — FIGURE IS NOT VERIFIED", ha="center",
                        fontsize=12, fontweight="bold", color="#D55E00", bbox={"facecolor": "white", "alpha": .95})
        png, pdf = output / (args.stem+".png"), output / (args.stem+".pdf")
        figure.savefig(png, dpi=args.dpi, bbox_inches="tight", metadata={
            "Description": "Saved reflected-HCSN comparison evidence; see COMPARISON_PLOT_MANIFEST.json"})
        manifest["outputs"]["png"] = identity(png)
        figure.savefig(pdf, bbox_inches="tight", metadata={"Title": "Reflected HCSN matched upper32 comparison",
            "Subject": "Single warm-start run; exposed development; separate quality and measured cost",
            "CreationDate": None, "ModDate": None})
        manifest["outputs"]["pdf"] = identity(pdf)
        manifest["rendered"] = True
        manifest["publication_ready"] = data["publication_ready"] and not any(row["severity"] == "error" for row in evidence.issues)
        manifest["resolution_dpi"] = args.dpi
    except BaseException as error:
        manifest["error"] = {"type": type(error).__name__, "message": str(error)}
        evidence.problem("render", type(error).__name__+": "+str(error))
    finally:
        if figure is not None:
            import matplotlib.pyplot as plt
            plt.close(figure)
    manifest["wall_seconds_before_manifest_write"] = time.monotonic()-started
    manifest["cpu_seconds_before_manifest_write"] = time.process_time()-cpu
    save_json(output / "COMPARISON_PLOT_MANIFEST.json", manifest)
    print(json.dumps({"rendered": manifest["rendered"], "publication_ready": manifest["publication_ready"],
                      "issues": len(evidence.issues), "output": str(output)}, ensure_ascii=False))
    return 0 if manifest["rendered"] and manifest["publication_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
