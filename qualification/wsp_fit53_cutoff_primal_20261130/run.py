"""One newly owned feasibility probe on the retained 46-row relaxation."""
from fractions import Fraction
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import time
import zipfile


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def write(path, raw):
    with path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    assert path.read_bytes() == raw
    return pin(raw)


def main():
    cpu, wall = time.process_time(), time.monotonic()
    protocol_path, expected, inputs_path, output_path = sys.argv[1:]
    raw = Path(protocol_path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("exact frozen protocol bytes required")
    protocol = json.loads(raw)
    if protocol["status"] != "FROZEN_FOR_ONE_LOCAL_STUDY":
        raise ValueError("draft scientific study")
    source = Path(__file__).resolve().parent
    for name, identity in protocol["source_files"].items():
        if Path(name).name != name or pin((source / name).read_bytes()) != identity:
            raise ValueError("exact frozen source closure")
    output = Path(output_path); output.mkdir(mode=0o700)
    result = dict(schema="hepta.fit53.cutoff1.new-primal-study.v1", status="FAILED", work={},
        protocol_sha256=expected, new_worlds=0, neural_forwards=0, neural_gradients=0,
        parameter_writes=0, actual_checkpoint_edits=0, original_model_quality_claim=False,
        stronger_global_value_claim=False, production_adoption=False)

    def budget():
        if time.process_time()-cpu > 110 or time.monotonic()-wall > 125:
            raise TimeoutError("bounded one-primal-proposal body")

    def progress(stage):
        with (output / "PROGRESS.jsonl").open("ab") as stream:
            stream.write(encode(dict(stage=stage, work=result["work"]))+b"\n")
            stream.flush(); os.fsync(stream.fileno())

    try:
        import numpy as np
        import primal
        profile = dict(python=sys.version.split()[0], numpy=np.__version__)
        if profile != protocol["numerical_versions"]:
            raise ValueError("frozen numerical profile")
        result["numerical_versions"] = profile
        config = json.loads(Path(inputs_path).read_bytes())
        if set(config) != {"reconstruction_archive"}:
            raise ValueError("one private retained archive locator")
        path = Path(config["reconstruction_archive"])
        with path.open("rb") as stream:
            archive_bytes = stream.read((2 << 20)+1)
        if pin(archive_bytes) != protocol["input_archive"]:
            raise ValueError("whole original newly retained numerical archive identity")
        arrays = {}
        with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
            names = archive.namelist()
            if len(names) != len(set(names)) or len(names) != 70:
                raise ValueError("retained original archive membership")
            for name, expected_pin in protocol["input_members"].items():
                data = archive.read(name)
                if pin(data) != expected_pin:
                    raise ValueError("retained numerical member identity")
                if name.endswith(".npz"):
                    with np.load(io.BytesIO(data), allow_pickle=False) as npz:
                        arrays[name] = {k:npz[k] for k in npz.files}
                elif name == "RESULT.json":
                    prior = json.loads(data)
        if (prior["status"] != "COMPLETE" or not prior["all_original_numerical_word_identities_match"]
                or prior["protocol_sha256"] != protocol["previous_protocol_sha256"]):
            raise ValueError("successful predecessor with exact original premises")
        reconstructed = arrays["RECONSTRUCTED.npz"]
        full_a, full_b, q = reconstructed["matrix"], reconstructed["outer"], reconstructed["parent_q"]
        if full_a.shape != (657,147) or full_b.shape != (657,) or q.shape != (3,49):
            raise ValueError("complete retained matrix layout")
        expected_words = protocol["previous_word_pins"]
        for key, value in (("matrix_sha256", full_a), ("outer_rhs_sha256", full_b), ("parent_q_sha256", q)):
            if primal.sha_words(value) != expected_words[key]:
                raise ValueError("exact original word identity")
        rows = protocol["selected_rows"]
        if len(rows) != 46 or len(set(rows)) != 46 or any(type(i) is not int or not 0<=i<657 for i in rows):
            raise ValueError("one predeclared historical row subset")
        a, b = full_a[rows], full_b[rows]
        direction = arrays["NEW_MULTIPLIERS.npz"]["multipliers"]
        if primal.sha_words(direction) != protocol["retained_direction_sha256"]:
            raise ValueError("one predeclared retained new dual direction")
        radius = sum((Fraction.from_float(float(v))**2 for v in q.flat), Fraction(0))/4
        if primal.pair(radius) != protocol["radius_squared"]:
            raise ValueError("unchanged exact original radius")
        result["input_archive"] = protocol["input_archive"]
        result["previous_word_pins"] = expected_words
        progress("RETAINED_ORIGINAL_NUMERICAL_PREMISES_ADMITTED")
        budget()
        point, singular, strengthened, numerical = primal.propose(a, b, direction, result["work"], budget)
        result["numerical"] = numerical
        buffer = io.BytesIO()
        np.savez_compressed(buffer, point=point, singular_values=singular, strengthened_active_rhs=strengthened)
        result["NEW_PRIMAL.npz"] = write(output/"NEW_PRIMAL.npz", buffer.getvalue())
        progress("ONE_NUMERICAL_PRIMAL_POINT_RETAINED")
        budget()
        result["exact_certificate"] = primal.certify(a, b, point, radius, budget)
        if pin(path.read_bytes()) != protocol["input_archive"]:
            raise ValueError("retained predecessor archive changed")
        result["input_archive_unchanged"] = True
        result["status"] = "COMPLETE"
    except BaseException as error:
        result["error"] = dict(type=type(error).__name__, message=str(error))
    finally:
        result["body_cpu_seconds"] = time.process_time()-cpu
        result["body_wall_seconds"] = time.monotonic()-wall
        result["body_cost_excludes_initial_imports_and_final_write"] = True
        if result["body_cpu_seconds"] > 110 or result["body_wall_seconds"] > 125:
            result["status"] = "FAILED"
        write(output/"RESULT.json", encode(result)+b"\n")
        print(json.dumps(dict(status=result["status"], work=result["work"])), flush=True)
    return 0 if result["status"] == "COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
