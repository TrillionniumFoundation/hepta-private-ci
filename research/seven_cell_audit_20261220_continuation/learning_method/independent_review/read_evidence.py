"""Read-only macro-replay evidence reader; never imports experiment code."""
from collections import Counter
import json
import math
from pathlib import Path
import numpy as np
from independent_math import (canonical_digest, close, composed_margin,
    context_features26, file_sha256, load_npz, mem_features, pair_identity,
    parameter_digest, require, scores, verify_alpha_receipt, weighted_replay)

REL = Path("research/seven_cell_audit_20261220_continuation/learning_method")
ARMS = ("frozen_joint", "ordinary26", "parallel_joint", "coupled_joint")
TRACES = {"neural_source": "TRACE_NEURAL_WARMUP.json",
          "ordinary_source": "TRACE_ORDINARY_WARMUP.json",
          "ordinary26": "TRACE_ORDINARY_NEW.json",
          "parallel_joint": "TRACE_PARALLEL.json", "coupled_joint": "TRACE_COUPLED.json"}


class Evidence:
    def __init__(self, args):
        self.args, self.root = args, args.run_root.resolve()
        self.files, self.counter, self.maximum_error = {}, Counter(), 0.0
        self.models, self.identities, self.fit_details, self.alpha_details = {}, {}, {}, {}

    def sha(self, path):
        path = Path(path)
        digest = file_sha256(path)
        self.files[str(path)] = {"sha256": digest, "bytes": path.stat().st_size}
        return digest

    def read(self, path):
        self.sha(path)
        return json.loads(Path(path).read_text())

    def npz(self, path):
        self.sha(path)
        return load_npz(path)

    def close(self, actual, expected, label):
        self.maximum_error = max(self.maximum_error, close(actual, expected, label))

    def pinned(self, path, expected):
        require(isinstance(expected, str) and len(expected) == 64 and self.sha(path) == expected,
                "external or retained pin: " + str(path))
        return self.read(path)

    def directory(self, directory, pin):
        index = self.pinned(directory / "INDEX.json", pin)
        actual = {str(p.relative_to(directory)) for p in directory.rglob("*")
                  if p.is_file() and p.name != "INDEX.json"}
        require(actual == set(index["files"]), "complete sealed directory inventory")
        for name, entry in index["files"].items():
            path = (directory / name).resolve()
            require(path.is_relative_to(directory.resolve()), "artifact relative path")
            require(self.sha(path) == entry["sha256"] and path.stat().st_size == entry["bytes"],
                    "retained artifact bytes")
        self.counter["sealed_directories"] += 1
        self.counter["sealed_files"] += len(index["files"])

    def source(self):
        source = self.pinned(self.root / "SOURCE_MANIFEST.json", self.args.source_pin)
        directory = self.root / "source"
        actual = {str(p.relative_to(directory)) for p in directory.rglob("*")
                  if p.is_file() and p.suffix in (".py", ".md", ".json")}
        require(actual == set(source["files"]), "complete frozen source closure")
        for name, row in source["files"].items():
            path = (directory / name).resolve()
            require(path.is_relative_to(directory.resolve()) and self.sha(path) == row["sha256"]
                    and path.stat().st_size == row["bytes"], "pinned source bytes")
        self.p = self.pinned(self.root / "PROTOCOL.json", source["run_protocol_sha256"])
        original = self.pinned(directory / REL / "protocol.json", source["source_protocol_sha256"])
        if self.args.fixture:
            original.update(fixture_mode="deterministic_sinusoidal_smoke_v1",
                            seeds=[82593], correlations=[0.0], case_count=1)
            require(source["fixture"], "fixture output marker")
        else:
            require(not source["fixture"] and self.p["seeds"] == list(range(2026122091, 2026122099))
                    and self.p["case_count"] == 24, "reserved complete formal case set")
        require(original == self.p, "source and run protocol object equality")
        self.registry = [{"index": i*len(self.p["correlations"])+j, "seed": seed,
                          "rho": j, "name": f"{seed}-{j}"}
                         for i, seed in enumerate(self.p["seeds"])
                         for j in range(len(self.p["correlations"]))]
        self.protocol_pin = self.sha(self.root / "PROTOCOL.json")
        return source

    def panel(self, directory, descriptor, expected_metadata):
        name = descriptor["name"]
        path = directory / (name + ".npz")
        require(self.sha(path) == descriptor["npz_sha256"] and
                descriptor["metadata"] == expected_metadata, "panel provenance and namespace")
        saved = self.read(directory / (name + ".json"))
        require(saved == {key: descriptor[key] for key in ("metadata", "rows", "npz_sha256")},
                "panel sidecar association")
        arrays = self.npz(path)
        require(set(arrays) == {"features", "episodes", "labels"}, "exact panel arrays")
        count = descriptor["rows"]
        require(arrays["episodes"].shape == (count, 6, 5) and arrays["labels"].shape == (count,)
                and arrays["features"].shape == (count, 11), "retained panel shapes")
        require(np.isin(arrays["labels"], (0, 1)).all(), "binary labels")
        require(np.array_equal(arrays["features"], mem_features(arrays["episodes"])),
                "independent public feature derivation")
        require(np.all(arrays["episodes"][:, :, 2+expected_metadata["task"]] == 1),
                "declared public task context")
        self.counter["panels"] += 1
        return arrays

    def checkpoints(self, directory, case):
        metadata = self.read(directory / "MODELS.json")
        require(set(metadata) == set(TRACES), "three joint and two ordinary checkpoints")
        values, identities = {}, {}
        shape = {"Wz": (5, 6), "Uz": (6, 6), "bz": (6,), "Wr": (5, 6), "Ur": (6, 6),
                 "br": (6,), "Wn": (5, 6), "Un": (6, 6), "bn": (6,), "Wh": (7, 6),
                 "bh": (6,), "Wy": (6, 2), "by": (2,)}
        for name, row in metadata.items():
            require(row["path"] == "models/"+name+".npz", "checkpoint role path")
            path = directory / row["path"]
            require(self.sha(path) == row["sha256"], "checkpoint retained SHA")
            arrays = self.npz(path)
            require(all(np.isfinite(a).all() for a in arrays.values()), "finite complete checkpoint")
            if name.startswith("ordinary"):
                require(set(arrays) == {"beta"} and arrays["beta"].shape == (26,), "ordinary26 shape")
                identity = parameter_digest(arrays["beta"])
            else:
                expected = {"mem_weight": (11, 2), "mem_bias": (2,), "pred_steps": ()}
                expected.update({"pred_"+group+"__"+key: dims for group in ("params", "m", "v")
                                 for key, dims in shape.items()})
                require(set(arrays) == set(expected), "complete GRU and Adam array set")
                for key, dimensions in expected.items():
                    require(arrays[key].shape == dimensions and arrays[key].dtype ==
                            (np.int64 if key == "pred_steps" else np.float64), "model/Adam dtype and shape")
                require(row["configuration"] == {"kind": "gru", "input_dim": 5, "action_dim": 1,
                    "output_dim": 2, "hidden_dim": 6, "seed": case["seed"]}, "GRU source configuration")
                identity = pair_identity(arrays, row["configuration"])
            require(identity == row["identity"], "full checkpoint semantic identity")
            values[name], identities[name] = arrays, identity
        values["frozen_joint"], identities["frozen_joint"] = values["neural_source"], identities["neural_source"]
        return values, identities, metadata

    @staticmethod
    def forward(model, episodes):
        return (np.einsum("ij,j->i", context_features26(episodes), model["beta"])
                if set(model) == {"beta"} else composed_margin(episodes, model))

    def fit(self):
        seal = self.pinned(self.root / "CANDIDATE_SEAL.json", self.args.candidate_pin)
        require(seal["source_pin"] == self.args.source_pin and seal["protocol_sha256"] == self.protocol_pin
                and seal["status"] == "completed" and not seal["calibration_data_generated"]
                and not seal["confirmation_data_generated"], "pre-calibration candidate barrier")
        require([row["case"] for row in seal["cases"]] == self.registry, "complete ordered candidate cases")
        original_receipts = {}
        for entry in seal["fit_invocations"]:
            invocation = self.pinned(self.root / entry["path"], entry["sha256"])
            require(invocation["status"] == "completed" and invocation["source_pin"] == self.args.source_pin,
                    "original fit invocation status/source")
            require(len(invocation["cases"]) == len(invocation["case_indices"]), "original shard length")
            require(invocation["costs"]["casework_training_dense_mac"] == 121412532*len(invocation["cases"]),
                    "original invocation actual training count")
            for index, receipt in zip(invocation["case_indices"], invocation["cases"], strict=True):
                require(index not in original_receipts and receipt["case"] == self.registry[index],
                        "original shard exactly-once case association")
                original_receipts[index] = receipt
        require(sorted(original_receipts) == list(range(len(self.registry))), "complete shard coverage")
        for entry in seal["cases"]:
            case = entry["case"]
            directory = self.root / "cases" / case["name"]
            self.directory(directory, entry["index_sha256"])
            record = self.pinned(directory / "RECORD.json", entry["record_sha256"])
            require(original_receipts[case["index"]] == {"case": case,
                "index_sha256": entry["index_sha256"], "record_sha256": entry["record_sha256"],
                "source_pin": self.args.source_pin, "status": "completed"}, "sealed original receipt binding")
            require(record["case"] == case and record["source_pin"] == self.args.source_pin and
                    record["protocol_sha256"] == self.protocol_pin and record["status"] == "completed",
                    "case source/protocol/status")
            models, identities, metadata = self.checkpoints(directory, case)
            require(metadata == record["models"] == entry["models"] and record["costs"] == entry["fit_costs"],
                    "candidate checkpoint/cost binding")
            panels = {}
            for desc, name, task, count, tick in zip(record["panels"], ("warmup", "train"),
                    (0, 1), (64, 24), (None, 2), strict=True):
                require(desc["name"] == name and desc["rows"] == count, "released training panel size")
                panels[name] = self.panel(directory / "panels", desc,
                    {"role": name, "task": task, "batch": 0, "clock": tick, "family": 0})
            replay = {key: np.concatenate([panels[n][key] for n in ("warmup", "train")])
                      for key in ("features", "episodes", "labels")}
            weights = self.npz(directory / "TRAINING_WEIGHTS.npz")
            require(set(weights) == {"warmup", "replay", "replay_tasks"}, "retained weighting arrays")
            self.close(weights["warmup"], np.full(64, 1/64), "warmup uniform task0 weights")
            self.close(weights["replay"], np.r_[np.full(64, 0.5/64), np.full(24, 0.5/24)],
                       "macro task-balanced replay weights")
            require(np.array_equal(weights["replay_tasks"], np.r_[np.zeros(64), np.ones(24)]),
                    "replay tasks aligned with original rows")
            traces = {name: self.read(directory / path) for name, path in TRACES.items()}
            total_cost = Counter()
            details = {}
            for name, trace in traces.items():
                warm = name in ("neural_source", "ordinary_source")
                count = 64 if warm else 88
                steps = (128 if warm else 256) if name.startswith("ordinary") else (64 if warm else 128)
                require(trace["status"] == "completed" and len(trace["iterations"]) == steps
                        and trace["result"] == identities[name], "fixed endpoint trace/checkpoint association")
                event_total = Counter()
                for event in trace["events"]:
                    require(all(type(v) is int and v >= 0 for k, v in event.items() if k != "operation"),
                            "nonnegative completed operation counts")
                    event_total.update({k: v for k, v in event.items() if k != "operation"})
                require(dict(event_total) == trace["costs"], "trace cost equals retained operator events")
                if name.startswith("ordinary"):
                    expected_mac = 54*count + 26 + steps*(53*count + 52)
                    gradient_rows = count*steps
                else:
                    expected_mac = steps*((4496 if name == "coupled_joint" else 4474)*count + 278) + 1265*count
                    gradient_rows = 2*count*steps
                    require(trace["mode"] == ("coupled_joint" if name == "coupled_joint" else "parallel_joint"),
                            "fixed neural update order")
                    clock = 0 if warm else int(models["neural_source"]["pred_steps"])
                    for i, update in enumerate(trace["iterations"]):
                        require(update["cycle"] == i and update["pred_adam_clock_before"] == clock,
                                "continuous optimizer clock")
                        require(update["pred_adam_clock_after"]-clock in (0, 1), "one legal Adam tick")
                        clock = update["pred_adam_clock_after"]
                        require(update["mem_peer_pred_identity"] == update["pred_before"] and
                            update["pred_peer_mem_identity"] == update["mem_after" if name == "coupled_joint" else "mem_before"],
                            "actual updated peer versus old-peer trace")
                    require(clock == int(models[name]["pred_steps"]), "checkpoint optimizer clock")
                    data, a = (panels["warmup"], weights["warmup"]) if warm else (replay, weights["replay"])
                    margin = self.forward(models[name], data["episodes"])
                    signed = margin*(1-2*data["labels"])
                    loss = math.fsum(float(w*v) for w, v in zip(a, np.logaddexp(0, signed), strict=True))/a.sum()
                    self.close(loss, trace["final"]["prediction_loss"], "independent terminal composed risk")
                require(trace["costs"]["dense_mac"] == expected_mac and
                        trace["costs"]["gradient_loss_rows"] == gradient_rows,
                        "independent executed operator MAC/row derivation")
                total_cost.update(trace["costs"])
            for name in ("parallel_joint", "coupled_joint"):
                require(traces[name]["source"] == identities["neural_source"], "shared joint warmup source")
            require(traces["ordinary26"]["source"] == identities["ordinary_source"], "ordinary actual warm-start")
            for name, data, a, parent in [("ordinary_source", panels["warmup"], weights["warmup"], np.zeros(26)),
                    ("ordinary26", replay, weights["replay"], models["ordinary_source"]["beta"])]:
                details[name] = weighted_replay(data["episodes"], data["labels"], parent,
                    models[name]["beta"], traces[name], a)
                self.maximum_error = max(self.maximum_error, details[name]["maximum_error"])
            require(total_cost["dense_mac"] == 121412532 and total_cost["gradient_loss_rows"] == 83968,
                    "shared-source actual per-case training total")
            require(all(record["costs"]["training_"+key] == value for key, value in total_cost.items()),
                    "case actual completed cost aggregation")
            self.models[case["name"]], self.identities[case["name"]] = models, identities
            self.fit_details[case["name"]] = {"ordinary_replay": details, "actual_training_costs": dict(total_cost)}
        require(seal["executed_training_dense_mac"] == len(self.registry)*121412532,
                "complete 24-case actual training budget")
        return seal

    def calibration(self):
        seal = self.pinned(self.root / "CALIBRATION_SEAL.json", self.args.calibration_pin)
        require(seal["source_pin"] == self.args.source_pin and seal["candidate_pin"] == self.args.candidate_pin
                and seal["protocol_sha256"] == self.protocol_pin and not seal["confirmation_data_generated"]
                and seal["status"] == "completed", "calibration barrier and external candidate binding")
        require([row["case"] for row in seal["cases"]] == self.registry, "complete calibrated registry")
        self.profiles, expected_total = {}, 0
        for entry in seal["cases"]:
            case = entry["case"]
            directory = self.root / "calibration" / case["name"]
            self.directory(directory, entry["index_sha256"])
            record = self.pinned(directory / "RECORD.json", entry["record_sha256"])
            require(record["case"] == case and record["source_pin"] == self.args.source_pin and
                    record["candidate_pin"] == self.args.candidate_pin and record["status"] == "completed",
                    "calibration original record")
            require(len(record["panels"]) == 2, "two calibration tasks")
            panels = [self.panel(directory / "panels", descriptor, {
                "role": "old", "task": task, "batch": 7, "clock": 9, "family": 0})
                for task, descriptor in enumerate(record["panels"])]
            require(all(len(row["labels"]) == 64 for row in panels), "equal task calibration panel sizes")
            combined = {key: np.concatenate([row[key] for row in panels]) for key in ("episodes", "labels")}
            profiles = self.read(directory / "PROFILES.json")
            require(set(profiles) == set(ARMS), "all four fixed scalar profiles")
            raw = self.npz(directory / "RAW_MARGINS.npz")
            require(self.sha(directory / "RAW_MARGINS.npz") == record["raw_margins_sha256"] and
                    set(raw) == set(ARMS) | {"labels"} and np.array_equal(raw["labels"], combined["labels"]),
                    "complete raw calibration predictions")
            expected_cost = 3*1264*128 + 26*128
            details = {}
            for arm, profile in profiles.items():
                independent = self.forward(self.models[case["name"]][arm], combined["episodes"])
                self.close(independent, raw[arm], "independent calibration forward")
                alpha = profile["alpha"]
                require(math.isfinite(alpha) and 0 <= alpha <= 1, "bounded fixed alpha")
                expected_identity = canonical_digest({
                    "schema": "hepta.macro-calibrated-profile.v1",
                    "model_identity": self.identities[case["name"]][arm], "alpha": alpha,
                    "panels": record["panels"], "candidate_pin": self.args.candidate_pin,
                    "protocol_pin": self.protocol_pin, "scope": "prediction-only; no owner qualification"})
                require(profile["model_identity"] == self.identities[case["name"]][arm] and
                        profile["identity"] == expected_identity and profile["calibration"]["alpha"] == alpha,
                        "complete scalar profile/model/source binding")
                require(record["profiles"][arm] == entry["profiles"][arm] ==
                        {key: profile[key] for key in ("alpha", "identity", "model_identity")},
                        "profile agreement with external seal")
                details[arm] = verify_alpha_receipt(independent, combined["labels"], profile["calibration"])
                self.maximum_error = max(self.maximum_error, details[arm]["maximum_metric_error"])
                queries = len(profile["calibration"]["search_trace"])
                require(record["costs"]["alpha_"+arm+"_dense_mac"] == 128*queries,
                        "actual calibrated derivative MAC without padding")
                expected_cost += 128*queries
            require(sum(value for key, value in record["costs"].items() if key.endswith("_dense_mac")) == expected_cost,
                    "case calibration inference and derivative total")
            expected_total += expected_cost
            self.profiles[case["name"]], self.alpha_details[case["name"]] = profiles, details
        require(sum(value for key, value in seal["costs"].items() if key.endswith("_dense_mac")) == expected_total,
                "complete actual calibration total")
        self.expected_calibration_dense_mac = expected_total
        return seal
