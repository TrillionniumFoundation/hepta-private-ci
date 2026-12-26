"""Original curator JSONL -> label-free A2 windows; no fitting or reprocessing."""
import pathlib
import re
from dataclasses import dataclass
from bindings import Q, PROTOCOL, require, integer, pinned, decode, sha, numeric_sha

DATA_SOURCE = "818e71113ea0dc4b4a500e7534e6301d198e050e98c7c450031a0ca9fa2b6a88"
DESIGN = "54cfc72d3147ff3532396f8dbdaba47f00dc0e34684e3490c967fcf7032d20bd"
ID = re.compile(r"(train|test):[0-9]{5}\Z")
CHANNELS = ("body_acc_x", "body_acc_y", "body_acc_z", "body_gyro_x", "body_gyro_y", "body_gyro_z")
FEATURE_KEYS = {"schema", "id", "subject", "split", "original_row_index_zero_based",
                "normalizer_sha256", "archive_sha256", "rows", "width", "x_q24",
                "modality", "attention", "mask", "time_micros", "xy"}
TRAIN = {"T1": "train/T1.jsonl", "T2": "train/T2.jsonl", "G2": "train/G2.jsonl"}
EVAL = {"V1": "validation/V1.inputs.jsonl", "V2": "validation/V2.inputs.jsonl", "E": "sealed/E.inputs.jsonl"}
LABELS = {"V1": "evaluator/V1.labels.jsonl", "V2": "evaluator/V2.labels.jsonl", "E": "sealed/E.labels.jsonl"}

@dataclass(frozen=True)
class Window:
    original: dict
    original_line_sha256: str
    values: tuple
    target: object

    def a2(self):
        return {"window_id": self.original["id"], "source_sha256": self.original_line_sha256,
                "numeric_le_sha256": numeric_sha(list(self.values)), "values_q24": list(self.values)}

class CuratorInputs:
    def __init__(self, curator_result_pin, shared_profile_pin):
        self.result_pin, self.profile_pin = dict(curator_result_pin), dict(shared_profile_pin)
        self.result = decode(pinned(curator_result_pin))
        self.profile = decode(pinned(shared_profile_pin, 65536))
        result, profile = self.result, self.profile
        require(result["schema"] == "hepta.learn.har-curator.result.v1"
                and result["status"] == "DATA_PREPARED_NO_MODEL_EXECUTION"
                and result["source_manifest_sha256"] == DATA_SOURCE
                and result["design_freeze_sha256"] == DESIGN
                and result["model_calls"] == result["native_calls"] == result["training_runs"] == 0,
                "actual original authorized curator terminal")
        require(profile["source_kind"] == "har_science" and profile["protocol_sha256"] == PROTOCOL
                and profile["normalizer_fit_split"] == "T1"
                and profile["shared_across_all_arms_and_seeds"] is True,
                "one original protocol/global T1 profile")
        require(result["archive_sha256"] == profile["source_archive_sha256"], "same actual source archive")
        require(profile["normalizer_fit_receipt"] == curator_result_pin, "original fit receipt")
        raw = pinned(result["normalizer"], 1048576)
        require(profile["encodings"]["normalizer"]["sha256"] == sha(raw), "one actual normalizer")
        self.normalizer = decode(raw)
        self._validate_normalizer()
        self.root = pathlib.Path(curator_result_pin["path"]).parent
        self.role_pins, self._released = result["outputs"], None

    def _validate_normalizer(self):
        n = self.normalizer
        require(n["schema"] == "hepta.learn.har.normalizer.v1"
                and n["archive_sha256"] == self.result["archive_sha256"]
                and n["fit_role"] == "T1" and n["fit_samples_per_channel"] == 256 * 128
                and len(n["fit_record_ids"]) == len(set(n["fit_record_ids"])) == 256
                and n["feature_order"] == list(CHANNELS)
                and n["features_per_channel"] == ["signed_mean", "mean_absolute"]
                and n["block_samples"] == 8 and n["rows"] == 16 and n["width"] == 12
                and n["feature_divisor"] == 48 and n["Q"] == Q and n["feature_abs_limit"] == 349525,
                "original T1 fit contract; no refit or raw sensor access")

    def bind_unique_e_release(self, chain, original_release_pin, references):
        require(type(chain) is references["chain_ledger"].StudyChain, "actual qualified chain class")
        require(self._released is None and chain.phase == "E", "one E unlock after all selections")
        require(chain.events and chain.events[-1]["kind"] == "E_RELEASED"
                and chain.events[-1]["closed_units"] == 56 and chain.events[-1]["closed_generations"] == 112,
                "qualified chain's actual release event")
        raw = pinned(original_release_pin, 65536)
        require(sha(raw) == chain.events[-1]["coordinator_receipt_sha256"], "exact coordinator release original")
        self._released = (chain, dict(original_release_pin))

    def _role_bytes(self, name, role):
        if role == "E":
            require(self._released is not None and self._released[0].phase == "E",
                    "E artifact remains unopened before unique complete release")
        record = self.role_pins[name]
        require(pathlib.Path(record["path"]) == self.root / name, "original curator output location")
        return pinned(record)

    def rows(self, role):
        require(role in TRAIN or role in EVAL, "declared frozen role")
        raw = self._role_bytes((TRAIN | EVAL)[role], role)
        lines = raw.splitlines(keepends=True)
        cap = 256 if role in TRAIN else 1152 if role == "E" else 192
        require(0 < len(lines) <= cap and all(line.endswith(b"\n") for line in lines),
                "complete bounded original JSONL")
        result, seen = [], set()
        for line in lines:
            row = decode(line)
            require(set(row) == FEATURE_KEYS | ({"target", "original_label"} if role in TRAIN else set()),
                    "original feature schema with labels absent for V/E")
            key = row["id"]
            require(type(key) is str and ID.fullmatch(key) and key not in seen, "unique canonical ID")
            index = integer(row["original_row_index_zero_based"], 0, 10298, "original row")
            require(key == row["split"] + ":" + str(index).zfill(5) and index % 2 == 0,
                    "original selected even global row")
            require(row["split"] == ("test" if role == "E" else "train"), "role source split")
            integer(row["subject"], 1, 30, "original subject")
            require(row["schema"] == "hepta.learn.har.input.v1" and row["rows"] == 16 and row["width"] == 12
                    and row["normalizer_sha256"] == self.result["normalizer"]["sha256"]
                    and row["archive_sha256"] == self.result["archive_sha256"]
                    and row["modality"] == "Multimodal" and row["attention"] == "Causal"
                    and row["mask"] == [1] * 16 and row["xy"] == [[0, 0]] * 16
                    and row["time_micros"] == [i * 160000 for i in range(16)], "original feature contract")
            matrix = row["x_q24"]
            require(type(matrix) is list and len(matrix) == 16, "sixteen rows")
            for values in matrix:
                require(type(values) is list and len(values) == 12, "twelve columns")
                for number in values:
                    integer(number, -349525, 349525, "original Q/48 coordinate")
                require(sum(abs(number) for number in values) <= Q // 4, "original row L1 bound")
            target = None
            if role in TRAIN:
                integer(row["original_label"], 2, 3, "two original target classes")
                target = integer(row["target"], 0, 1, "binary training target")
                require(target == int(row["original_label"] == 2), "original training target mapping")
            result.append(Window(row, sha(line), tuple(x for values in matrix for x in values), target))
            seen.add(key)
        require(len(result) == self.result["role_counts"][role], "complete original role, not a subset")
        if role in TRAIN:
            require(len(result) == 256, "fixed training population")
        if role == "T1":
            require(sorted(seen) == self.normalizer["fit_record_ids"], "actual T1 fit identities")
        return result

    def labels_after_predictions(self, role, prediction_ids):
        require(role in EVAL, "independent evaluator role")
        feature_rows = self.rows(role)
        require(prediction_ids == [w.original["id"] for w in feature_rows], "all actual frozen-order predictions")
        raw = self._role_bytes(LABELS[role], role)
        rows = [decode(line) for line in raw.splitlines()]
        require([r["id"] for r in rows] == prediction_ids, "original independent label order")
        require(all(set(r) == {"id", "subject", "target", "original_label"} for r in rows), "original labels")
        return rows
