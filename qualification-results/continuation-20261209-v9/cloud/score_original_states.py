"""Score original HCSN states against the fixed independent numerical references."""
from pathlib import Path
import argparse
import contextlib
import hashlib
import io
import json
import os
import resource
import sys
import time
import traceback
import zipfile

START_WALL = time.monotonic_ns()
START_CPU = time.process_time_ns()
THREAD_VARIABLES = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")
PREVIOUS_THREADS = {name: os.environ.get(name) for name in THREAD_VARIABLES}
for variable in THREAD_VARIABLES:
    os.environ[variable] = "1"
PLAN_SHA256 = "36e53ce59cc47b1901de2373eb3207a2f6129ee25f25682bc9df6cb5480b67d1"
PROGRAM_SHA256 = "17ee530c448c1d82511ac9a90cf01d0b54ab22c2146379c214a1b2977c9af66c"
TRANSPORT_SHA256 = "f2a4c15d8ecb06102063bd15c939811933f0f9aee8cb8adc601dfff076be8e56"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    raw = value if isinstance(value, bytes) else (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def pinned_original(record):
    path = Path(record["owner_path"])
    if path.resolve(strict=True) != path:
        raise ValueError("original reference path changed")
    body = path.read_bytes()
    if len(body) != record["bytes"] or sha(body) != record["sha256"]:
        raise ValueError("original external reference bytes changed")
    return body


def cloud_states(archive_path, status_path, plan):
    import numpy as np

    status_raw = status_path.read_bytes()
    status = json.loads(status_raw)
    raw = archive_path.read_bytes()
    if (status.get("schema") != "hepta.hcsn.original75.cloud-state-bootstrap.v4"
            or status.get("source_sha256") != PROGRAM_SHA256
            or status.get("plan_sha256") != PLAN_SHA256
            or status.get("transport_sha256") != TRANSPORT_SHA256
            or status.get("originals_sha256") != sha(raw)
            or status.get("originals_bytes") != len(raw)
            or status.get("child_return_code") != 0
            or status.get("cloud_state_stage_completed") is not True
            or status.get("qualification_passed") is not None):
        raise ValueError("original cloud completion is incomplete or differs")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        names = {info.filename for info in infos}
        if (len(names) != len(infos) or len(names) > 100
                or sum(info.file_size for info in infos) > 16 * 1024 * 1024
                or any(info.file_size > 4 * 1024 * 1024 or info.is_dir() for info in infos)):
            raise ValueError("original cloud archive extent differs")
        index_raw = archive.read("state-results/INDEX.json")
        index = json.loads(index_raw)
        state_members = {f"state-{number:02d}.npy" for number in range(75)}
        state_members.update({"ENVIRONMENT.json", "CROSS-ENVIRONMENT-RECONSTRUCTION.json", "EVENTS.jsonl", "RESULT.json"})
        if set(index) != state_members:
            raise ValueError("original state-stage index is incomplete")
        expected = {"INVOCATION.json", "stdout.log", "stderr.log", "BOOTSTRAP-OUTCOME.json", "state-results/INDEX.json"}
        expected.update("state-results/" + name for name in index)
        if names != expected:
            raise ValueError("cloud archive roster is incomplete")
        for name, record in index.items():
            body = archive.read("state-results/" + name)
            if len(body) != record["bytes"] or sha(body) != record["sha256"]:
                raise ValueError("original cloud member bytes differ")
        result_raw = archive.read("state-results/RESULT.json")
        result = json.loads(result_raw)
        if (sha(result_raw) != status["child_result_sha256"]
                or result.get("schema") != plan["schema"]
                or result.get("plan_sha256") != PLAN_SHA256
                or result.get("cloud_state_stage_completed") is not True
                or result.get("actual_state_reconstructions") != 75
                or result.get("actual_steps") != 600
                or result.get("actual_git_head_evaluations") != 0
                or result.get("new_scientific_samples") != 0
                or result.get("current_authority") != 0
                or result.get("qualification_passed") is not None
                or len(result.get("rows", [])) != 75
                or result.get("postchecks") != [{"name": name, "matches": True} for name in plan["files"]]
                or any(result.get(name) != plan[name] for name in (
                    "external_state_reference", "external_frozen_head", "external_reference_probabilities", "external_reference_q24"))):
            raise ValueError("cloud trajectory accounting differs")
        outcome = json.loads(archive.read("BOOTSTRAP-OUTCOME.json"))
        if any(status.get(name) != value for name, value in outcome.items()):
            raise ValueError("outer status differs from its original bootstrap outcome")
        if json.loads(archive.read("state-results/ENVIRONMENT.json")) != result["environment"]:
            raise ValueError("original cloud environment records differ")
        records = [json.loads(line) for line in archive.read("state-results/EVENTS.jsonl").splitlines()]
        if records != result["rows"]:
            raise ValueError("original event stream differs from the sealed result")
        values = []
        for index, record in enumerate(records):
            name = f"state-{index:02d}.npy"
            state = np.load(io.BytesIO(archive.read("state-results/" + name)), allow_pickle=False)
            if (record["index"] != index or record["original_panel_index"] != 294 + index
                    or record["event"] != f"evt-{294 + index:04d}"
                    or record["state_file"] != name or record["kinetic"]["steps"] != 8
                    or list(state.shape) != [4, 226] or state.dtype.str != "<f8"
                    or not np.isfinite(state).all()
                    or record["state_raw_sha256"] != sha(state.tobytes())):
                raise ValueError("original cloud state or event binding differs")
            values.append(state)
    return np.stack(values), {
        "archive_sha256": sha(raw), "archive_bytes": len(raw),
        "status_sha256": sha(status_raw), "result_sha256": sha(result_raw),
        "environment": result["environment"], "source_index_sha256": sha(index_raw),
        "original_stage_cpu_ns": result["cpu_ns_before_final_write"],
        "original_stage_wall_ns": result["wall_ns_before_final_write"],
        "original_state_reconstructions": 75, "original_state_steps": 600,
    }


def main(arguments):
    import numpy as np

    output = arguments.output.resolve()
    output.mkdir(mode=0o700)
    active = {"actual_head_evaluations": 0}
    try:
        plan_raw = arguments.plan.read_bytes()
        if sha(plan_raw) != PLAN_SHA256:
            raise ValueError("fixed state-stage registration changed")
        plan = json.loads(plan_raw)
        if sys.version_info[:3] != (3, 14, 4) or np.__version__ != "2.3.5":
            raise ValueError("independent scoring requires the original numerical environment")
        reference_records = {name: plan[name] for name in (
            "external_frozen_head", "external_state_reference", "external_reference_probabilities", "external_reference_q24"
        )}
        originals = {name: pinned_original(record) for name, record in reference_records.items()}
        reference = np.load(io.BytesIO(originals["external_state_reference"]), allow_pickle=False)
        probability_reference = np.load(io.BytesIO(originals["external_reference_probabilities"]), allow_pickle=False)
        q24_reference = np.load(io.BytesIO(originals["external_reference_q24"]), allow_pickle=False)
        with np.load(io.BytesIO(originals["external_frozen_head"]), allow_pickle=False) as model:
            head = {name: model[name] for name in model.files}
        if reference.shape != (75, 4, 226) or probability_reference.shape != (75,) or q24_reference.shape != (75,):
            raise ValueError("original numerical reference dimensions differ")
        source = {"kind": "original_reference_control", "original_state_reconstructions": 0, "original_state_steps": 0}
        states = reference
        if arguments.cloud_archive is not None:
            states, source = cloud_states(arguments.cloud_archive, arguments.status, plan)
            source["kind"] = "original_cloud_artifact"
        config = io.StringIO()
        with contextlib.redirect_stdout(config):
            np.show_config()
        environment = {
            "python": sys.version, "python_executable": sys.executable, "numpy": np.__version__,
            "numpy_configuration": config.getvalue(), "threads": {name: os.environ[name] for name in THREAD_VARIABLES},
            "previous_threads": PREVIOUS_THREADS, "pid": os.getpid(),
        }
        save(output / "ENVIRONMENT.json", environment)
        rows, predicted, quantized = [], [], []
        for index, state in enumerate(states):
            mask = head["keep"]
            standardized = (state.reshape(1, -1)[:, mask] - head["mu"][mask]) / head["std"][mask]
            weights = head["w"]
            logits = weights[0] + (standardized @ head["basis"].T) @ weights[1:]
            probability = np.exp(-np.logaddexp(0.0, -logits))
            active["actual_head_evaluations"] += 1
            if probability.shape != (1,) or not np.isfinite(probability).all() or not 0 <= probability[0] <= 1:
                raise ValueError("original head produced an invalid probability")
            q24 = int(np.rint(probability[0] * (1 << 24)))
            difference = np.abs(state - reference[index])
            allowance = plan["state_atol"] + plan["state_rtol"] * np.abs(reference[index])
            probability_error = abs(float(probability[0]) - float(probability_reference[index]))
            row = {
                "index": index, "event": f"evt-{294 + index:04d}",
                "state_max_absolute_error": float(np.max(difference)),
                "state_max_scaled_error": float(np.max(difference / allowance)),
                "state_changed_words": int(np.count_nonzero(state.astype("<f8").view("<u8") != reference[index].astype("<f8").view("<u8"))),
                "states_within_tolerance": bool(np.all(difference <= allowance)),
                "probability": float(probability[0]), "probability_word": probability.astype("<f8").tobytes().hex(),
                "reference_probability_word": probability_reference[index:index + 1].astype("<f8").tobytes().hex(),
                "probability_absolute_error": probability_error,
                "probability_within_tolerance": probability_error <= plan["probability_atol"],
                "q24": q24, "reference_q24": int(q24_reference[index]), "q24_exact": q24 == int(q24_reference[index]),
            }
            rows.append(row)
            predicted.append(float(probability[0]))
            quantized.append(q24)
        for name, record in reference_records.items():
            if pinned_original(record) != originals[name]:
                raise ValueError("an independent scoring reference changed during the call")
        for name, array in (("STATES.npy", states), ("PROBABILITIES.npy", np.asarray(predicted, dtype="<f8")), ("Q24.npy", np.asarray(quantized, dtype="<i8"))):
            with (output / name).open("xb") as stream:
                np.save(stream, array, allow_pickle=False)
                stream.flush()
                os.fsync(stream.fileno())
        passed = all(row["states_within_tolerance"] and row["probability_within_tolerance"] and row["q24_exact"] for row in rows)
        result = {
            "schema": "hepta.hcsn.original75.independent-state-scoring.v1", "source": source,
            "plan_sha256": PLAN_SHA256, "scorer_sha256": sha(Path(__file__).read_bytes()),
            "external_reference_records": reference_records, "actual_head_evaluations": active["actual_head_evaluations"],
            "actual_new_state_reconstructions": 0, "new_scientific_samples": 0, "training_rows": 0,
            "new_target_labels_opened": 0, "current_authority": 0, "numeric_comparison_passed": passed,
            "cloud_numeric_comparison_passed": passed if source["kind"] == "original_cloud_artifact" else None,
            "cloud_provider_identity_verified": None,
            "cloud_migration_qualification_passed": None,
            "all_state_words_exact": all(row["state_changed_words"] == 0 for row in rows),
            "all_probability_words_exact": all(row["probability_word"] == row["reference_probability_word"] for row in rows),
            "all_q24_exact": all(row["q24_exact"] for row in rows), "rows": rows,
            "wall_ns_before_result": time.monotonic_ns() - START_WALL,
            "cpu_ns_before_result": time.process_time_ns() - START_CPU,
            "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        }
        save(output / "RESULT.json", result)
        print(json.dumps({key: value for key, value in result.items() if key != "rows"}, sort_keys=True), flush=True)
        return 0 if passed else 1
    except BaseException:
        save(output / "FAILURE.json", {"traceback": traceback.format_exc(), "active": active,
            "wall_ns": time.monotonic_ns() - START_WALL, "cpu_ns": time.process_time_ns() - START_CPU})
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--original-reference-control", action="store_true")
    modes.add_argument("--cloud-archive", type=Path)
    parser.add_argument("--status", type=Path)
    args = parser.parse_args()
    if (args.cloud_archive is None) != (args.status is None):
        parser.error("the original cloud archive and its status must be supplied together")
    sys.exit(main(args))
