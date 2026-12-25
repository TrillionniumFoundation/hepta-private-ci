"""Full artificial-data contract check before any Metro archive is accessed."""
import argparse
from datetime import datetime, timedelta
from hashlib import sha256
import io
import json
from pathlib import Path
import time
from types import SimpleNamespace
import zipfile

import numpy as np

from experiment_metro_r3 import run

FILES = ["NEXT_PRED_PROTOCOL_ZH.md", "PRED_DEVELOPMENT_R3_ZH.md", "NEXT_PRED_DATA_HISTORY_ZH.md",
         "metro_state.py", "metro_analysis.py", "metro_streaming.py", "experiment_metro_r3.py",
         "adapter.py", "signed_adapter.py", "readout_signed.hepta", "build_signed.py",
         "test_metro_state.py", "test_metro_analysis.py", "smoke_metro_r3.py"]


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def fixture(path, count):
    buffer = io.StringIO()
    buffer.write("temp,rain_1h,snow_1h,clouds_all,traffic_volume,date_time\n")
    initial = datetime(2015, 1, 1)
    for t in range(count):
        temperature = 280 + 10 * np.sin(2 * np.pi * t / 8760)
        rain = 1 + .5 * np.sin(2 * np.pi * t / 37)
        clouds = 50 + 20 * np.cos(2 * np.pi * t / 24)
        traffic = 1000 + 100 * np.sin(2 * np.pi * t / 24) + 50 * np.cos(2 * np.pi * t / 168) + 3 * np.sin(2 * np.pi * t / 13)
        stamp = (initial + timedelta(hours=t)).strftime("%Y-%m-%d %H:%M:%S")
        buffer.write(f"{temperature:.12f},{rain:.12f},0,{clouds:.12f},{traffic:.12f},{stamp}\n")
    with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        info = zipfile.ZipInfo("synthetic_hourly.csv", date_time=(2000, 1, 1, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        archive.writestr(info, buffer.getvalue().encode())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", required=True)
    parser.add_argument("--receipt", required=True)
    parser.add_argument("--workdir", required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    root = Path(__file__).resolve().parent
    work = Path(args.workdir)
    work.mkdir(parents=True, exist_ok=False)
    manifest = work / "synthetic_source_manifest.json"
    manifest.write_text(json.dumps({"files": {name: digest(root / name) for name in FILES}}, sort_keys=True))
    common = dict(source_manifest=str(manifest), expected_manifest_sha256=digest(manifest),
                  release_commit="unpublished-synthetic-development", native=args.image,
                  build_receipt=args.receipt, synthetic_fixture=True)
    complete_archive, complete = work / "synthetic_complete.zip", work / "complete"
    fixture(complete_archive, 12000)
    complete_args = SimpleNamespace(**common, archive=str(complete_archive), output=str(complete))
    if run(complete_args) != 0:
        raise AssertionError("synthetic complete pipeline failed")
    execution = json.loads((complete / "run.json").read_text())
    scores = json.loads((complete / "final.json").read_text())
    checks = json.loads((complete / "checks.json").read_text())
    if execution["outcome"] != "completed" or len(scores["scores"]) != 20 or len(scores["float64_same_models"]) != 16:
        raise AssertionError("synthetic pipeline omitted a predefined condition")
    if len(checks["recovery"]) != 4 or not all(r["same_quantized_features_and_native_scores"] for r in checks["recovery"].values()):
        raise AssertionError("synthetic fresh-process recovery was not complete")
    saved_hash = digest(complete / "final.json")
    try:
        run(complete_args)
    except FileExistsError:
        pass
    else:
        raise AssertionError("pipeline allowed an existing final output to be overwritten")
    if saved_hash != digest(complete / "final.json"):
        raise AssertionError("repeat refusal changed the completed final artifact")
    small_archive, small = work / "synthetic_small.zip", work / "small"
    fixture(small_archive, 2000)
    if run(SimpleNamespace(**common, archive=str(small_archive), output=str(small))) != 3:
        raise AssertionError("small synthetic data did not stop at qualification")
    if (small / "fit.json").exists() or (small / "FINAL_SCORE_ONCE.json").exists():
        raise AssertionError("qualification failure reached fitting or final scoring")
    report = {"synthetic_only": True, "real_data_accessed": False,
              "complete_pipeline": "passed", "complete_counts": execution["counts"],
              "all_16_candidates_and_four_baselines": True, "four_fresh_process_recoveries": True,
              "same_output_retry_refused_without_rescore": True, "insufficient_data_stops_before_fit": True,
              "source_manifest_sha256": digest(manifest), "source_files": json.loads(manifest.read_text())["files"],
              "image_sha256": digest(args.image), "complete_run_sha256": digest(complete / "run.json"),
              "complete_final_sha256": saved_hash, "seconds": time.perf_counter() - started}
    (work / "smoke_summary.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
