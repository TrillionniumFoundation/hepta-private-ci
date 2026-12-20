"""Authorized read-only independent review of complete macro-replay results."""
import argparse
from collections import Counter
from datetime import datetime, UTC
import json
import math
from pathlib import Path
import shutil
import sys
import time
import numpy as np
from independent_math import calibration_diagnostics, require, scores
from read_evidence import ARMS, Evidence


class Review(Evidence):
    def confirmation(self):
        result = self.pinned(self.root / "RESULT.json", self.args.result_pin)
        require(result["source_pin"] == self.args.source_pin and result["candidate_pin"] == self.args.candidate_pin
                and result["calibration_pin"] == self.args.calibration_pin and
                result["protocol_sha256"] == self.protocol_pin and result["status"] == "completed",
                "complete result external dependency closure")
        require([row["case"] for row in result["cases"]] == self.registry, "complete confirmation cases")
        observations, panel_details = [], []
        for entry in result["cases"]:
            case = entry["case"]
            directory = self.root / "confirmation" / case["name"]
            self.directory(directory, entry["index_sha256"])
            record = self.pinned(directory / "RECORD.json", entry["record_sha256"])
            require(record["case"] == case and record["source_pin"] == self.args.source_pin and
                    record["candidate_pin"] == self.args.candidate_pin and
                    record["calibration_pin"] == self.args.calibration_pin and record["status"] == "completed",
                    "confirmation case dependency closure")
            require([(row["task"], row["family"]) for row in record["panels"]] ==
                    [(task, family) for task in (0, 1) for family in (0, 1)], "four complete confirmation panels")
            for panel in record["panels"]:
                task, family = panel["task"], panel["family"]
                descriptor = panel["input"]
                require(descriptor["rows"] == 64, "fixed confirmation panel size")
                data = self.panel(directory / "panels", descriptor, {
                    "role": "confirmation", "task": task, "batch": 0, "clock": 9, "family": family})
                path = directory / "predictions" / (descriptor["name"] + ".npz")
                require(self.sha(path) == panel["predictions_sha256"], "retained predictions SHA")
                saved = self.npz(path)
                expected = {arm+"__"+version for arm in ARMS for version in ("raw", "calibrated")} | {
                    "labels", "uniform__uniform"} | ({"ordinary_source__raw"} if task == 0 else set())
                require(set(saved) == expected and np.array_equal(saved["labels"], data["labels"]),
                        "all raw, calibrated, uniform and old-source profiles")
                require(np.array_equal(saved["uniform__uniform"], np.zeros(64)), "exact uniform prediction")
                for arm in ARMS:
                    margin = self.forward(self.models[case["name"]][arm], data["episodes"])
                    self.close(margin, saved[arm+"__raw"], "independent final full-episode forward")
                    alpha = self.profiles[case["name"]][arm]["alpha"]
                    self.close(alpha*margin, saved[arm+"__calibrated"], "independent fixed calibrated forward")
                    require(np.array_equal(alpha*saved[arm+"__raw"], saved[arm+"__calibrated"]),
                            "retained raw/scalar arithmetic exactly matches the fixed profile")
                if task == 0:
                    self.close(self.forward(self.models[case["name"]]["ordinary_source"], data["episodes"]),
                               saved["ordinary_source__raw"], "ordinary warmup source diagnostic")
                values = {key.replace("__", ":"): value for key, value in saved.items() if key != "labels"}
                computed = {}
                require(set(panel["scores"]) == set(values), "complete panel score set")
                for profile, margin in values.items():
                    computed[profile] = scores(margin, saved["labels"])
                    computed[profile]["accuracy"] = 1-computed[profile]["error"]
                    for metric, score in computed[profile].items():
                        self.close(score, panel["scores"][profile][metric], "independent panel probability score")
                observations.append({"seed": case["seed"], "rho": case["rho"], "task": task,
                    "family": family, "labels": saved["labels"], "predictions": values})
                panel_details.append({"case": case, "task": task, "family": family, "scores": computed})
            require(sum(v for key, v in record["costs"].items() if key.endswith("_dense_mac")) == 980736,
                    "all actual confirmation forwards, including ordinary source diagnostic")
        self.panel_details = panel_details
        report = self.pinned(self.root / "REPORT.json", result["report_sha256"])
        groups = self.aggregate(observations, report)
        self.comparisons(report, result, groups)
        expected_cost = {"training": len(self.registry)*121412532,
                         "calibration": self.expected_calibration_dense_mac,
                         "confirmation": len(self.registry)*980736}
        expected_cost["successful_stages_total"] = sum(expected_cost.values())
        for key, value in expected_cost.items():
            require(result["executed_dense_mac"][key] == value, "independent complete phase cost")
        failed, known = [], 0
        for entry in result["retained_failures"]:
            failure = self.pinned(self.root / entry["path"], entry["sha256"])
            partial = (failure.get("partial_operator_receipt") or {}).get("costs", {})
            completed = sum(v for key, v in failure["costs"].items() if key.endswith("_dense_mac")) + partial.get("dense_mac", 0)
            upper = sum(v for key, v in failure["costs"].items() if key.endswith("_incomplete_dense_mac_upper_bound")) + partial.get("incomplete_dense_mac_upper_bound", 0)
            require(completed == entry["known_completed_dense_mac"] and upper == entry["incomplete_dense_mac_upper_bound"],
                    "failed active work and separate incomplete upper bound")
            known += completed
            failed.append({"path": entry["path"], "completed_dense_mac": completed, "incomplete_upper_bound": upper})
        require(known == result["executed_dense_mac"]["failed_invocations_known"], "all listed failed completed MAC")
        expected_cost["failed_invocations_known"] = known
        self.costs, self.failures = expected_cost, failed
        return result, report, groups

    def aggregate(self, observations, report):
        specifications = {"all": {}, "old": {"task": 0}, "new": {"task": 1},
            "gaussian": {"family": 0}, "shifted_laplace": {"family": 1}}
        specifications.update({f"task{task}_family{family}": {"task": task, "family": family}
                               for task in (0, 1) for family in (0, 1)})
        specifications.update({f"rho{rho}": {"rho": rho} for rho in range(len(self.p["correlations"]))})
        require(set(report["groups"]) == set(specifications), "complete diagnostic grouping")
        groups = {}
        for name, filters in specifications.items():
            selected = [row for row in observations if all(row[key] == value for key, value in filters.items())]
            profiles = set.intersection(*(set(row["predictions"]) for row in selected))
            require(set(report["groups"][name]) == profiles, "all applicable profiles in each group")
            groups[name] = {}
            for profile in sorted(profiles):
                computed = []
                retained = report["groups"][name][profile]
                require([row["seed"] for row in retained["seeds"]] == self.p["seeds"] and
                        retained["sampling_units"] == len(self.p["seeds"]), "seed statistical unit")
                for seed, row in zip(self.p["seeds"], retained["seeds"], strict=True):
                    parts = [part for part in selected if part["seed"] == seed]
                    labels = np.concatenate([part["labels"] for part in parts])
                    margin = np.concatenate([part["predictions"][profile] for part in parts])
                    values = scores(margin, labels)
                    values.update(accuracy=1-values["error"],
                                  ece_10bin=calibration_diagnostics(margin, labels)["ece"])
                    require(row["rows"] == len(labels), "retained within-seed panel rows")
                    for metric, value in values.items():
                        self.close(value, row[metric], "independent within-seed aggregate")
                    computed.append({"seed": seed, "rows": len(labels), **values})
                mean = {metric: math.fsum(row[metric] for row in computed)/len(computed)
                        for metric in ("nll", "brier", "error", "accuracy", "ece_10bin")}
                for metric, value in mean.items():
                    self.close(value, retained["mean"][metric], "equal weight eight-seed mean")
                groups[name][profile] = {"mean": mean, "seeds": computed}
        return groups

    def comparisons(self, report, result, groups):
        expected = {}
        for metric in ("nll", "brier"):
            for arm in ("ordinary26", "parallel_joint", "coupled_joint"):
                expected[f"new_calibrated_{arm}_minus_uniform_{metric}"] = (
                    "new", arm+":calibrated", "uniform:uniform", metric)
            for other in ("parallel_joint", "ordinary26"):
                expected[f"new_calibrated_coupled_joint_minus_{other}_{metric}"] = (
                    "new", "coupled_joint:calibrated", other+":calibrated", metric)
        for arm in ("parallel_joint", "coupled_joint", "ordinary26"):
            expected["raw_old_change_"+arm] = ("old", arm+":raw",
                "ordinary_source:raw" if arm == "ordinary26" else "frozen_joint:raw", "nll")
        retained = report["comparisons"]["predeclared_secondary"]
        require(set(retained) == set(expected), "fixed comparison family including strong controls")
        computed = {}
        for name, (group, left, right, metric) in expected.items():
            a, b = groups[group][left]["seeds"], groups[group][right]["seeds"]
            delta = [{"seed": x["seed"], "difference": x[metric]-y[metric]}
                     for x, y in zip(a, b, strict=True)]
            signs = {"negative": sum(row["difference"] < 0 for row in delta),
                     "positive": sum(row["difference"] > 0 for row in delta),
                     "zero": sum(row["difference"] == 0 for row in delta)}
            mean = math.fsum(row["difference"] for row in delta)/len(delta)
            row = retained[name]
            require((row["group"], row["left"], row["right"], row["metric"]) ==
                    (group, left, right, metric), "comparison meaning")
            self.close(mean, row["mean"], "independent paired seed mean difference")
            for sign, value in signs.items():
                require(row[sign] == value, "independent paired seed signs")
            require([v["seed"] for v in row["seeds"]] == self.p["seeds"], "comparison ordered seeds")
            self.close([v["difference"] for v in delta], [v["difference"] for v in row["seeds"]],
                       "all retained paired seed differences")
            computed[name] = {"mean": mean, "seeds": delta, **signs}
        primary = "new_calibrated_coupled_joint_minus_uniform_nll"
        require(report["comparisons"]["primary_name"] == self.p["primary_comparison"] and
                report["comparisons"]["primary"] == retained[primary] == result["primary"],
                "unchanged primary with new-task and uniform reference")
        for arm in ARMS:
            values = [self.profiles[c["name"]][arm]["alpha"] for c in self.registry]
            summary = report["alphas"][arm]
            self.close(values, summary["values"], "all frozen calibration alphas")
            require(summary["zero"] == sum(v == 0 for v in values) and
                    summary["one"] == sum(v == 1 for v in values), "alpha endpoint counts")
        self.computed_comparisons = computed

    def artifacts(self):
        manifest = self.read(self.root / "ARTIFACT_MANIFEST.json")
        require(manifest["result_sha256"] == self.args.result_pin and manifest["source_pin"] == self.args.source_pin,
                "complete artifact manifest result/source association")
        total = 0
        for name, row in manifest["files"].items():
            path = (self.root / name).resolve()
            require(path.is_relative_to(self.root) and self.sha(path) == row["sha256"] and
                    path.stat().st_size == row["bytes"], "all advertised artifact bytes")
            total += row["bytes"]
        require(total == manifest["bytes_excluding_this_manifest"], "artifact byte total")
        return {"files": len(manifest["files"]), "bytes_excluding_manifest": total,
                "manifest_bytes": (self.root / "ARTIFACT_MANIFEST.json").stat().st_size}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    for name in ("source", "candidate", "calibration", "result"):
        parser.add_argument("--"+name+"-pin", required=True)
    parser.add_argument("--authorized-confirmation", action="store_true")
    parser.add_argument("--fixture", action="store_true")
    args = parser.parse_args()
    require(args.authorized_confirmation, "root must explicitly authorize complete result reading first")
    output = args.output.resolve()
    require(output != args.run_root.resolve() and not output.is_relative_to(args.run_root.resolve()),
            "review outputs cannot alter the sealed experiment")
    output.mkdir(parents=True, exist_ok=False)
    source = output / "SOURCE_SNAPSHOT"
    source.mkdir()
    for path in Path(__file__).parent.glob("*.py"):
        shutil.copyfile(path, source / path.name)
    start, cpu = time.perf_counter(), time.process_time()
    started = datetime.now(UTC).isoformat()
    review = Review(args)

    def save(name, value):
        with (output / name).open("x") as stream:
            json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")

    save("REQUEST.json", {key: str(value) if isinstance(value, Path) else value for key, value in vars(args).items()})
    try:
        review.source()
        candidate = review.fit()
        calibration = review.calibration()
        result, report, groups = review.confirmation()
        artifacts = review.artifacts()
        save("FIT_REPLAY.json", review.fit_details)
        save("ALPHA_REVIEW.json", review.alpha_details)
        save("PANEL_REVIEW.json", review.panel_details)
        save("GROUP_REVIEW.json", groups)
        save("PAIRED_COMPARISONS.json", review.computed_comparisons)
        save("READ_MANIFEST.json", review.files)
        outcome = {"status": "PASS", "fixture": args.fixture,
            "formal_data_generated": False, "confirmation_refit": False,
            "independent_full_episode_forward": True, "independent_weighted_linear_replay": True,
            "maximum_numerical_error": review.maximum_error, "cases": len(review.registry),
            "seed_sampling_units": len(review.p["seeds"]), "counters": dict(review.counter),
            "primary": review.computed_comparisons["new_calibrated_coupled_joint_minus_uniform_nll"],
            "new_task_means": {arm: row["mean"] for arm, row in groups["new"].items()},
            "old_task_means": {arm: row["mean"] for arm, row in groups["old"].items()},
            "macro_means": {arm: row["mean"] for arm, row in groups["all"].items()},
            "actual_dense_mac": review.costs, "retained_failures": review.failures,
            "artifact_inventory": artifacts,
            "fit_stage_recorded_cpu_seconds": math.fsum(row["timing"]["process_cpu_seconds"] for row in candidate["fit_invocations"]),
            "calibration_stage_recorded_cpu_seconds": calibration["timing"]["process_cpu_seconds"],
            "confirmation_stage_recorded_cpu_seconds": result["timing"]["process_cpu_seconds"],
            "scope": ["No experiment package imported; no generator or calibration refit.",
                "GD replay reconstructs expected updates from saved released training rows; it is not direct observation of unpersisted intermediate parameters.",
                "Recorded core stage times exclude external launcher/startup overhead; provider receipts require separate review.",
                "Descriptive seed comparisons, not a significance test, causal isolation or RSI proof."],
            "review_timing": {"utc_start": started, "utc_end": datetime.now(UTC).isoformat(),
                "wall_seconds": time.perf_counter()-start, "process_cpu_seconds": time.process_time()-cpu,
                "python": sys.version, "numpy": np.__version__, "argv": sys.argv}}
        save("INDEPENDENT_REVIEW.json", outcome)
        print(json.dumps({key: outcome[key] for key in ("status", "fixture", "cases", "seed_sampling_units",
            "maximum_numerical_error", "actual_dense_mac")}, sort_keys=True))
    except Exception as error:
        save("FAILURE.json", {"error": repr(error), "formal_data_generated": False,
                              "read_manifest": review.files})
        raise


if __name__ == "__main__":
    main()
