"""Recreate only previously used public schedules; never draw fresh entropy."""
import argparse
import ast
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
import time
import traceback
import urllib.request

ROOT = Path(__file__).resolve().parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(path, data):
    with Path(path).open("xb") as stream:
        stream.write(data)


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def original_function(path, name, namespace):
    tree = ast.parse(Path(path).read_bytes(), filename=str(path))
    found = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name]
    if len(found) != 1 or found[0].decorator_list:
        raise ValueError("exact original public function required")
    exec(compile(ast.Module(body=found, type_ignores=[]), str(path), "exec"), namespace)
    return namespace[name]


def replay(output):
    started, cpu = time.monotonic(), time.process_time()
    protocol_bytes = (ROOT / "HISTORY_PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_bytes)
    if sha(Path(__file__).read_bytes()) != protocol["source_sha256"]:
        raise ValueError("history recreation source changed")
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    identity = output.stat().st_dev, output.stat().st_ino
    record = dict(schema="hepta-confirmation-used-history-v1",
        history_protocol_sha256=sha(protocol_bytes), metadata_replayed_worlds=0,
        entropy_calls=0, new_confirmation_worlds=0, model_reads=0,
        hidden_forwards=0, head_forwards=0, policy_DPs=0, gradients=0)
    try:
        import numpy as np
        if np.__version__ != "2.3.5":
            raise ValueError("fixed history reconstruction NumPy version")
        record["download_bytes"] = 0
        record["authenticated_sources"] = {}
        for pin in protocol["public_sources"]:
            relative = Path(pin["local_path"])
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("bounded source path")
            target = output / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            url = ("https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"
                   + pin["commit"] + "/" + pin["path"])
            with urllib.request.urlopen(url, timeout=30) as stream:
                data = stream.read(pin["bytes"] + 1)
            record["download_bytes"] += len(data)
            if len(data) != pin["bytes"] or sha(data) != pin["sha256"]:
                raise ValueError("historical public source changed: " + pin["local_path"])
            write(target, data)
            record["authenticated_sources"][pin["local_path"]] = sha(data)
        spec = importlib.util.spec_from_file_location("history_original_contract",
            output / "original/vendor/data_contract.py")
        dc = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(dc)
        old = dc.read(output / "original/PROTOCOL_FROZEN.json")
        entropy = dc.read(output / "prior/records/ENTROPY.json")
        seal = dc.read(output / "prior/records/MODEL_SEAL.json")
        pins = dc.read(output / "prior/records/ORIGINAL_RECORD_PINS.json")
        if entropy["model_seal"] != seal["sha256"]:
            raise ValueError("old entropy was not bound to the old model seal")
        historical = set(old["known_schedule_hashes"])
        for phase in ("selection", "confirmation"):
            old_worlds = dc.read(output / "original/evidence/run" /
                (phase + "_attempt001/output/WORLDS_FROZEN.json"))
            for groups in old_worlds["groups"].values():
                for group in groups.values():
                    historical.update(row["schedule_sha256"] for row in group["worlds"])
        if len(historical) != 3956:
            raise ValueError("previously verified history union changed")
        sampler = original_function(output / "original/vendor/public_sampling.py",
            "public_world", dict(np=np))
        namespace = dict(SOURCE=output / "original", np=np, hashlib=hashlib,
            canonical=dc.canonical, digest=dc.digest, read=dc.read, save=dc.save,
            public_world=sampler, WORLD_COUNT=16)
        make_cases = original_function(output / "prior/experiment.py", "make_cases", namespace)
        destination = output / "old_distill_recreation"
        destination.mkdir(mode=0o700)
        record.update(metadata_replay_attempted=True, metadata_schedule_ceiling=160,
                      partial_metadata_count_known=False)
        cases = make_cases(old, seal["sha256"], destination, bytes.fromhex(entropy["entropy"]))
        record["partial_metadata_count_known"] = True
        record["metadata_replayed_worlds"] = len(cases)
        actual = (destination / "WORLDS.json").read_bytes()
        expected = pins["WORLDS.json"]
        if len(actual) != expected["bytes"] or sha(actual) != expected["sha256"]:
            raise ValueError("historical160-world archive failed original byte identity")
        fingerprints = [row["fingerprint"] for row in cases]
        if (len(cases) != 160 or len(set(fingerprints)) != 160
                or historical.intersection(fingerprints)):
            raise ValueError("old schedule counts or collision exclusion differ")
        historical.update(fingerprints)
        hashes = json_bytes(sorted(historical))
        write(output / "HISTORY_SET.json", hashes)
        record.update(status="HISTORICAL_METADATA_BYTE_REPLAY_PASS",
            original_distill_worlds_sha256=sha(actual), original_distill_worlds_bytes=len(actual),
            total_preconfirmation_schedule_hashes=len(historical),
            history_set_sha256=sha(hashes), history_set_bytes=len(hashes),
            numpy=np.__version__, new_entropy_used=False,
            scope="Replays existing public metadata only; no old outcome becomes a new confirmation sample.")
    except Exception:
        record.update(status="FAILED_METADATA_REPLAY", error=traceback.format_exc())
        raise
    finally:
        try:
            if (output.stat().st_dev, output.stat().st_ino) != identity:
                raise RuntimeError("owned history directory changed")
            record.update(cpu_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-started)
            write(output / "RESULT.json", json_bytes(record))
        except Exception as evidence_error:
            if record.get("status") != "FAILED_METADATA_REPLAY":
                raise
            print("Original failure retained; receipt write failed: " + repr(evidence_error), file=sys.stderr)
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(replay(args.output), sort_keys=True))
