"""Read externally pinned migration evidence without importing producers."""

import hashlib
import json
from pathlib import Path

from review_math import require

OLD_PINS = {
    "FIT_SEAL.json": "4e790efd254b7dbf8ccd4282c603ee8a6758787095bfc81187cd2627626571d5",
    "PROTOCOL.json": "24862179ffe42f080af75df64678b1b43f0b7836d966d7e071d56cfb31c79dd7",
    "SOURCE_MANIFEST.json": "29fa42ece419d348843e5467317f7a89734ec44594bdf39d6475313b84d5a524",
    "RESULT.json": "5312d40fe5df88dbff22384f99dc0f5c82fd4ac7a69391ce8581a5be0494d45e",
    "ARTIFACT_MANIFEST.json": "d85f4831889a882b5591e2b81c61ccebdba8ee053f0f3e8433c88067debef598",
}
LIBRARY_PIN = "39ef2699d0be455e915990f2dbe2d55601f2ae2153890a6455311cb1fca8dfb9"
BUILD_PIN = "33c6c6150461baaa6a478e16323529991f8d1df1bb57cbfe046a691e418944d6"
SOURCE_FILES = {
    "migration_io.py",
    "study_inputs.py",
    "stored_candidate.py",
    "native_dependency.py",
    "run.py",
    "protocol.json",
    "README.md",
    "CONTRACT_ZH.md",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class Reader:
    def __init__(self):
        self.files = {}

    def raw(self, path, pin=None, size=None):
        path = Path(path).resolve()
        raw = path.read_bytes()
        require(pin is None or sha(raw) == pin, "input pin: " + str(path))
        require(size is None or len(raw) == size, "input size: " + str(path))
        row = {"bytes": len(raw), "sha256": sha(raw)}
        require(
            str(path) not in self.files or self.files[str(path)] == row, "read changed"
        )
        self.files[str(path)] = row
        return raw

    def json(self, path, pin=None):
        return json.loads(self.raw(path, pin))

    def jsonl(self, path):
        return [json.loads(line) for line in self.raw(path).splitlines()]

    def unchanged(self):
        for path, row in self.files.items():
            raw = Path(path).read_bytes()
            require(
                len(raw) == row["bytes"] and sha(raw) == row["sha256"],
                "postcheck: " + path,
            )


def file_map(rows):
    result = {x["path"]: x for x in rows}
    require(len(rows) == len(result), "unique artifact names")
    for name in result:
        require(
            not Path(name).is_absolute() and ".." not in Path(name).parts,
            "relative artifact",
        )
    return result


def bind_sources(args, reader):
    result = reader.json(args.result_root / "RESULT.json", args.result_pin)
    require(
        result["status"] == "PASS" and not result["postcheck_errors"],
        "actual migration pass",
    )
    require(
        result["source_pin"] == args.source_pin and result["source_unchanged"],
        "source binding",
    )
    require(result["captured_inputs_unchanged"] is True, "actual final input checks")
    manifest = reader.json(
        args.source_capsule / "SOURCE_MANIFEST.json", args.source_pin
    )
    require(
        set(manifest["files"]) == SOURCE_FILES, "complete eight-file source capsule"
    )
    require(
        result["publication_commit"] == manifest["publication_commit"],
        "publication binding",
    )
    for name, entry in manifest["files"].items():
        reader.raw(
            args.source_capsule / "source" / name, entry["sha256"], entry["bytes"]
        )
    protocol = reader.json(args.source_capsule / "source/protocol.json")
    require(
        protocol["original_study"]["root_files"] == OLD_PINS, "original study identity"
    )
    require(protocol["native"]["library_pin"] == LIBRARY_PIN, "qualified new library")
    require(protocol["native"]["build_pin"] == BUILD_PIN, "original build result")
    require(result["native_library_pin"] == LIBRARY_PIN, "executed library identity")
    artifact = file_map(result["files"])
    for name, entry in artifact.items():
        reader.raw(args.result_root / name, entry["sha256"], entry["bytes"])
    captured = reader.json(args.result_root / "INPUT_MANIFEST.json")
    require(captured["cost"] == result["input_cost"], "input-cost receipt")
    for name, entry in captured["files"].items():
        snapshot = reader.raw(
            args.result_root / "INPUTS" / name, entry["sha256"], entry["bytes"]
        )
        require(
            reader.raw(entry["original_path"], entry["sha256"], entry["bytes"])
            == snapshot,
            "original/snapshot equality",
        )
    for stage in ("BEFORE", "AFTER"):
        origins = reader.json(args.result_root / f"IMPORTED_ORIGINS_{stage}.json")
        require(len(origins) == 5, "complete actual helper origins")
        for entry in origins.values():
            reader.raw(entry["path"], entry["sha256"])
    require(
        reader.raw(
            args.result_root / "INPUTS/native/libtemporal_iv_w_q8.so", LIBRARY_PIN
        )[:4]
        == b"\x7fELF",
        "saved actual ELF",
    )
    return result, protocol, captured


def original_cases(args, reader, protocol):
    old = {
        name: reader.json(args.study_root / name, pin) for name, pin in OLD_PINS.items()
    }
    require(protocol["seed_indices"] == list(range(8)), "original eight seeds")
    require(
        protocol["amplitudes_q24"] == [0, 83886, 838861, 3355443],
        "original four amplitudes",
    )
    seal = old["FIT_SEAL.json"]
    art = file_map(old["ARTIFACT_MANIFEST.json"]["files"])
    cases = file_map(seal["cases"])
    runs = file_map(seal["seed_run_receipts"])
    require(len(cases) == 32 and len(runs) == 8, "complete original seal")
    outputs = []
    for seed in range(8):
        run_name = f"runs/fit-seed-{seed}/RUN.json"
        entry = runs[run_name]
        require(entry == art[run_name], "run final artifact binding")
        run = reader.json(args.study_root / run_name, entry["sha256"])
        require(
            run["status"] == "PASS"
            and run["seed_index"] == seed
            and run["stage"] == "fit",
            "original successful fit",
        )
        require(
            run["result"] == art[run["result"]["path"]], "original seed result index"
        )
        retained = reader.json(
            args.study_root / run["result"]["path"], run["result"]["sha256"]
        )
        seed_files = file_map(retained["files"])
        require(
            not retained["failed_amplitudes"] and len(retained["cases"]) == 4,
            "all original amplitudes retained",
        )
        for amplitude in protocol["amplitudes_q24"]:
            prefix = f"fit/seed-{seed}/A-{amplitude}"
            entry = cases[prefix + "/INDEX.json"]
            require(
                entry == art[entry["path"]] and entry in retained["cases"],
                "case whole-chain index",
            )
            index = reader.json(args.study_root / entry["path"], entry["sha256"])
            members = file_map(index["files"])
            require(
                len(members) == 8
                and index["seed"] == seed
                and index["amplitude_q24"] == amplitude,
                "case identity",
            )
            blobs = {}
            for name, row in members.items():
                require(
                    dict(row, path=prefix + "/" + name) == art[prefix + "/" + name],
                    "case final index",
                )
                require(
                    dict(row, path=f"A-{amplitude}/" + name)
                    == seed_files[f"A-{amplitude}/" + name],
                    "case seed index",
                )
                blobs[name] = reader.raw(
                    args.study_root / prefix / name, row["sha256"], row["bytes"]
                )
            outputs.append(
                {
                    "seed": seed,
                    "amplitude": amplitude,
                    "index_pin": entry["sha256"],
                    "rows": json.loads(blobs["OBSERVATIONS.json"]),
                    "model": json.loads(blobs["MODELS.json"])["instrument_u_host"],
                    "coefficients": blobs["instrument_u_host.bin"],
                }
            )
    return outputs
