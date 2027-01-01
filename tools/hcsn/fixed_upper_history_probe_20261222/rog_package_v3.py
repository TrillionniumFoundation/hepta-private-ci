"""Build the sealed history-v3 ROG package without fitting or changing runtime configuration.

The published root review pins all algorithms. Readback bytes of the final
protocol and root review are required; Git is neither invoked nor mutated.
The generated per-seed wrappers run once through HeptaRuntime process_start.
"""
import argparse
import ast
import base64
import copy
import hashlib
import io
import json
from pathlib import Path
import zipfile

PROTOCOL_SHA = "1997a3aa33f8a1a240a4ca0fcb0191001fc368da78366d6ff6c67b923e6234c6"
REVIEW_SHA = "4bc844c0a4004cf09da809c50933b13bfe1f8d575bcb0dac971728be1b763d80"
FROZEN_COMMIT = "103a342e116a3747f85b7d304c82658d2f49520e"
SEEDS = (29, 47, 71, 101)
HERE_REL = "tools/hcsn/fixed_upper_history_probe_20261222/"
ENVIRONMENT_ID = "hcsn-rog-cpu-py3144-np235-sp1163-mp130-20261222-v1"
WRAPPER_TEMPLATE = "\"\"\"Frozen HCSN fixed-H history probe on task-owned ROG CPU; public UCI PenDigits data only.\nData: Alpaydin and Alimoglu (1996), DOI 10.24432/C5MG6K, CC BY 4.0.\n\"\"\"\nimport base64, hashlib, io, json, os\nfrom pathlib import Path\nimport shutil, subprocess, sys, time, traceback, zipfile\nimport importlib.metadata, platform, resource\nfor key in (\"OMP_NUM_THREADS\", \"OPENBLAS_NUM_THREADS\", \"MKL_NUM_THREADS\", \"VECLIB_MAXIMUM_THREADS\", \"NUMEXPR_NUM_THREADS\"):\n    os.environ[key] = \"1\"\nos.environ[\"PYTHONDONTWRITEBYTECODE\"] = \"1\"\nSEED = SEED_LITERAL\nEXPECTED = METADATA_LITERAL\nREQUEST_ID = REQUEST_LITERAL\nENVIRONMENT_ID = ENVIRONMENT_LITERAL\nGATE_PATH = Path(GATE_PATH_LITERAL)\nGATE_SHA = GATE_SHA_LITERAL\nroot = Path.cwd() / (\"fixed_h_history_seed_\" + str(SEED))\nartifact = root / \"result\" / (\"HISTORY_SEED_\" + str(SEED) + \".zip\")\ntarget = Path.cwd() / artifact.name\ncaptured = {\"stdout\": b\"\", \"stderr\": b\"\"}\nchild_exit, child_status, wrapper_error = None, \"not_started\", None\nfresh_root, retained, target_owned = False, False, False\nstarted = time.monotonic()\nstarted_unix = time.time()\nenvironment = None\ncommand = None\ntry:\n    gate_raw = GATE_PATH.read_bytes()\n    assert hashlib.sha256(gate_raw).hexdigest() == GATE_SHA\n    gate = json.loads(gate_raw)\n    assert gate[\"phase_all_terminal\"] and gate[\"phase_seeds\"] == [11, 29, 47, 71, 101]\n    environment = {\n        \"id\": ENVIRONMENT_ID, \"host\": \"rog\", \"route\": \"rog\",\n        \"python\": platform.python_version(), \"executable\": sys.executable,\n        \"resolved_executable\": str(Path(sys.executable).resolve()),\n        \"executable_sha256\": hashlib.sha256(Path(sys.executable).resolve().read_bytes()).hexdigest(),\n        \"libraries\": {name: importlib.metadata.version(name) for name in (\"numpy\", \"scipy\", \"mpmath\")},\n        \"platform\": platform.platform(), \"machine\": platform.machine(),\n        \"logical_cpus\": os.cpu_count(), \"load_average_at_start\": os.getloadavg(),\n        \"blas_thread_environment\": {key: os.environ[key] for key in\n            (\"OMP_NUM_THREADS\", \"OPENBLAS_NUM_THREADS\", \"MKL_NUM_THREADS\",\n             \"VECLIB_MAXIMUM_THREADS\", \"NUMEXPR_NUM_THREADS\")},\n        \"identity_scope\": \"Observed interpreter and library versions; full package closure and unrelated host load are not claimed frozen.\"\n    }\n    assert environment[\"python\"] == \"3.14.4\"\n    assert environment[\"executable_sha256\"] == \"52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41\"\n    assert environment[\"libraries\"] == {\"numpy\": \"2.3.5\", \"scipy\": \"1.16.3\", \"mpmath\": \"1.3.0\"}\n    assert all(value == \"1\" for value in environment[\"blas_thread_environment\"].values())\n    RAW = base64.b64decode(PAYLOAD_LITERAL, validate=True)\n    assert hashlib.sha256(RAW).hexdigest() == BUNDLE_SHA_LITERAL\n    root.mkdir(mode=0o700)\n    fresh_root = True\n    with zipfile.ZipFile(io.BytesIO(RAW)) as archive:\n        assert len(archive.infolist()) == len(EXPECTED)\n        assert set(archive.namelist()) == set(EXPECTED)\n        for name in sorted(EXPECTED):\n            raw = archive.read(name)\n            assert len(raw) == EXPECTED[name][\"bytes\"]\n            assert hashlib.sha256(raw).hexdigest() == EXPECTED[name][\"sha256\"]\n            path = root / name\n            path.parent.mkdir(parents=True, exist_ok=True)\n            with path.open(\"xb\") as stream:\n                stream.write(raw)\n    command = [sys.executable, str(root / \"tools/hcsn/fixed_upper_history_probe_20261222/run_seed.py\"),\n               \"--seed\", str(SEED), \"--data\", str(root / \"data\"), \"--out\", str(root / \"result\"),\n               \"--protocol-sha256\", PROTOCOL_SHA_LITERAL, \"--frozen-commit\", FROZEN_COMMIT_LITERAL]\n    child_status = \"started\"\n    try:\n        result = subprocess.run(command, check=False, capture_output=True,\n                                timeout=max(1., 585. - (time.monotonic() - started)))\n        captured = {\"stdout\": result.stdout, \"stderr\": result.stderr}\n        child_exit = result.returncode\n        child_status = \"exited\"\n    except subprocess.TimeoutExpired as error:\n        captured = {\"stdout\": error.stdout or b\"\", \"stderr\": error.stderr or b\"\"}\n        child_status = \"wrapper_timeout_child_terminated\"\n        raise\nexcept BaseException as error:\n    wrapper_error = {\"type\": type(error).__name__, \"message\": str(error)[:4096],\n                     \"traceback\": traceback.format_exc()[-16384:]}\nfinally:\n    bounded = {name: (raw if len(raw) <= 65536 else raw[:32768] + raw[-32768:])\n               for name, raw in captured.items()}\n    if fresh_root and artifact.is_file() and not artifact.is_symlink():\n        try:\n            assert artifact.stat().st_size <= 16777216\n            with artifact.open(\"rb\") as src, target.open(\"xb\") as dst:\n                target_owned = True\n                shutil.copyfileobj(src, dst)\n            retained = True\n        except BaseException as error:\n            wrapper_error = {\"type\": type(error).__name__, \"message\": str(error)[:4096],\n                             \"traceback\": traceback.format_exc()[-16384:]}\n            if target_owned:\n                target.unlink()\n    if not retained:\n        failure = {\"schema\": \"hepta.hcsn.fixed-H.history-probe-wrapper-failure.v1\", \"seed\": SEED,\n                   \"status\": \"wrapper_failure\", \"scientific_success\": False,\n                   \"child_status\": child_status, \"child_exit_code\": child_exit,\n                   \"wrapper_error\": wrapper_error, \"runner_artifact_missing\": not artifact.is_file(),\n                   \"bundle_sha256\": BUNDLE_SHA_LITERAL, \"elapsed_seconds\": time.monotonic() - started,\n                   \"logs\": {name: {\"total_bytes\": len(raw), \"retained_bytes\": len(bounded[name]),\n                                    \"sha256\": hashlib.sha256(raw).hexdigest(),\n                                    \"truncated\": len(raw) > 65536,\n                                    \"retention\": \"whole when <=65536; otherwise first32768 and last32768\"}\n                            for name, raw in captured.items()}}\n        with zipfile.ZipFile(target, \"x\", compression=zipfile.ZIP_DEFLATED) as archive:\n            archive.writestr(\"WRAPPER_FAILURE.json\", json.dumps(failure, indent=2, allow_nan=False))\n            for name, raw in bounded.items():\n                archive.writestr(name + \".log\", raw)\n    usage = resource.getrusage(resource.RUSAGE_CHILDREN)\n    wrapper_receipt = {\n        \"schema\": \"hepta.hcsn.history-v3-rog-wrapper-receipt.v1\",\n        \"seed\": SEED, \"request_id\": REQUEST_ID, \"frozen_commit\": FROZEN_COMMIT_LITERAL,\n        \"protocol_sha256\": PROTOCOL_SHA_LITERAL, \"bundle_sha256\": BUNDLE_SHA_LITERAL,\n        \"environment\": environment, \"queue_gate_sha256\": GATE_SHA,\n        \"child_command\": command, \"child_status\": child_status, \"child_exit_code\": child_exit,\n        \"scientific_submissions\": int(child_status != \"not_started\"),\n        \"automatic_retry\": False, \"runner_artifact_retained\": retained,\n        \"wrapper_error\": wrapper_error,\n        \"artifact\": {\"name\": target.name, \"bytes\": target.stat().st_size,\n                     \"sha256\": hashlib.sha256(target.read_bytes()).hexdigest()},\n        \"started_unix\": started_unix, \"ended_unix\": time.time(),\n        \"wrapper_wall_seconds\": time.monotonic() - started,\n        \"child_user_seconds\": usage.ru_utime, \"child_system_seconds\": usage.ru_stime,\n        \"child_max_rss_kib\": usage.ru_maxrss,\n        \"resource_contract\": {\"cpu_quota_percent\": 100, \"memory_max_bytes\": 1073741824,\n                              \"process_timeout_seconds\": 600, \"child_deadline_seconds\": 585},\n        \"resource_release\": \"This task uses a supervised ROG process, no Colab/Kaggle allocation. Terminal supervisor state is required before the next seed.\",\n        \"logs\": {name: {\"total_bytes\": len(raw), \"sha256\": hashlib.sha256(raw).hexdigest(),\n                        \"retained_bytes\": len(bounded[name]), \"truncated\": len(raw) > 65536}\n                 for name, raw in captured.items()}\n    }\n    with (Path.cwd() / \"WRAPPER_RECEIPT.json\").open(\"x\", encoding=\"utf-8\") as stream:\n        json.dump(wrapper_receipt, stream, indent=2, allow_nan=False)\n        stream.write(\"\\n\")\n    for name, raw in bounded.items():\n        with (Path.cwd() / (\"runner.\" + name)).open(\"xb\") as stream:\n            stream.write(raw)\n    for name, stream in ((\"stdout\", sys.stdout), (\"stderr\", sys.stderr)):\n        stream.write(bounded[name].decode(\"utf-8\", errors=\"replace\"))\n        stream.flush()\n    print(json.dumps({\"seed\": SEED, \"artifact\": target.name, \"bytes\": target.stat().st_size,\n                      \"sha256\": hashlib.sha256(target.read_bytes()).hexdigest(),\n                      \"child_exit_code\": child_exit, \"child_status\": child_status,\n                      \"runner_artifact_retained\": retained, \"wrapper_error\": wrapper_error}), flush=True)\nsys.exit(0 if retained and child_exit == 0 and wrapper_error is None else 1)\n"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def regular(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError("expected regular file: " + str(path))
    return path.read_bytes()


def new_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def build(args):
    assert not args.out.exists(), "new package directory required"
    protocol_raw = regular(args.stage / "GITHUB_PROTOCOL.json")
    review_raw = regular(args.stage / "GITHUB_REVIEW.json")
    assert sha(protocol_raw) == PROTOCOL_SHA and sha(review_raw) == REVIEW_SHA
    assert protocol_raw == regular(args.repo / HERE_REL / "PROTOCOL.json")
    assert review_raw == regular(args.repo / HERE_REL / "TRANSPORT_V3_REVIEW.json")
    spec, review = json.loads(protocol_raw), json.loads(review_raw)
    assert review["status"] == "passed_sealed_before_remaining_fits"
    assert spec["execution_amendment_v3"]["status"] == "sealed_by_root_before_remaining_four_fits"
    assert spec["execution_amendment_v3"]["runnable_seeds"] == list(SEEDS)
    gate_raw = regular(args.stage / "PHASE_QUEUE_GATE.json")
    gate = json.loads(gate_raw)
    assert gate["phase_all_terminal"] and gate["phase_seeds"] == [11, 29, 47, 71, 101]
    assert all(item["state"] == "succeeded" and item["terminal_publication_confirmed"]
               and item["output_complete"] for item in gate["durable_statuses"])
    publication = json.loads(regular(args.stage / "PUBLICATION.json"))
    assert publication["frozen_commit"] == FROZEN_COMMIT
    files = {}
    for name, identity in review["unchanged_scientific_files"].items():
        raw = regular(args.repo / name)
        assert len(raw) == identity["bytes"] and sha(raw) == identity["sha256"], name
        raw.decode("utf-8")
        files[name] = raw
    assert len(files) == 9
    files[HERE_REL + "PROTOCOL.json"] = protocol_raw
    for name, identity in review["unchanged_data"].items():
        raw = regular(args.data / Path(name).name)
        assert len(raw) == identity["bytes"] and sha(raw) == identity["sha256"], name
        files[name] = raw
    assert len(files) == 12
    old_wrapper = regular(args.previous_package / "seed_11.py")
    assert sha(old_wrapper) == "3a3aefa3ccfd37edbd9d17ab655c70df017f1d8b1924bb222a2ba93ad7dd51de"
    calls = [node for node in ast.walk(ast.parse(old_wrapper)) if isinstance(node, ast.Call)
             and isinstance(node.func, ast.Attribute) and node.func.attr == "b64decode"]
    assert len(calls) == 1
    old_payload = base64.b64decode(ast.literal_eval(calls[0].args[0]), validate=True)
    assert sha(old_payload) == "3ae956c2cda2b910071db46e8d5adabb172f7562fa0cead1e4de5db89748d578"
    with zipfile.ZipFile(io.BytesIO(old_payload)) as archive:
        for name, raw in files.items():
            if name != HERE_REL + "PROTOCOL.json":
                assert raw == archive.read(name), name
        old_spec = json.loads(archive.read(HERE_REL + "PROTOCOL.json"))
    projection = copy.deepcopy(spec)
    projection.pop("execution_amendment_v3")
    projection["cloud"]["request_id_template"] = old_spec["cloud"]["request_id_template"]
    projection["limits"]["route"] = old_spec["limits"]["route"]
    assert projection == old_spec, "scientific projection differs"
    seed11 = regular(args.repo / HERE_REL / "results/HISTORY_SEED_11.zip")
    assert sha(seed11) == review["seed11_preserved"]["artifact_sha256"]
    payload_buffer = io.BytesIO()
    with zipfile.ZipFile(payload_buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, (2026, 12, 22, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100600 << 16
            archive.writestr(info, files[name])
    payload = payload_buffer.getvalue()
    metadata = {name: {"bytes": len(raw), "sha256": sha(raw)} for name, raw in files.items()}
    args.out.mkdir(mode=0o700)
    with (args.out / "BUNDLE.zip").open("xb") as stream:
        stream.write(payload)
    tasks, expressions = [], []
    for seed in SEEDS:
        request_id = spec["cloud"]["request_id_template"].format(seed=seed)
        assert request_id == "hcsn-c0011f66-fixedh-history-probe-20261222-s" + str(seed) + "-v3"
        replacements = {
            "SEED_LITERAL": str(seed), "METADATA_LITERAL": repr(metadata),
            "PAYLOAD_LITERAL": repr(base64.b64encode(payload).decode("ascii")),
            "BUNDLE_SHA_LITERAL": repr(sha(payload)), "PROTOCOL_SHA_LITERAL": repr(PROTOCOL_SHA),
            "FROZEN_COMMIT_LITERAL": repr(FROZEN_COMMIT), "REQUEST_LITERAL": repr(request_id),
            "ENVIRONMENT_LITERAL": repr(ENVIRONMENT_ID),
            "GATE_PATH_LITERAL": repr(str((args.stage / "PHASE_QUEUE_GATE.json").resolve())),
            "GATE_SHA_LITERAL": repr(sha(gate_raw))
        }
        source = WRAPPER_TEMPLATE
        for key, value in replacements.items():
            source = source.replace(key, value)
        raw = source.encode("utf-8")
        filename = "seed_" + str(seed) + ".py"
        tree = ast.parse(source, filename=filename)
        compile(tree, filename, "exec")
        assert len(raw) <= 262144
        commands = [node.value for node in ast.walk(tree) if isinstance(node, ast.Assign)
                    and any(isinstance(target, ast.Name) and target.id == "command" for target in node.targets)
                    and isinstance(node.value, ast.List)]
        assert len(commands) == 1
        expression = ast.unparse(commands[0])
        assert PROTOCOL_SHA in expression and FROZEN_COMMIT in expression
        with (args.out / filename).open("xb") as stream:
            stream.write(raw)
        tasks.append({"seed": seed, "request_id": request_id, "host": "rog", "route": "rog",
                      "environment_id": ENVIRONMENT_ID, "source": filename,
                      "source_sha256": sha(raw), "source_bytes": len(raw),
                      "artifact": "HISTORY_SEED_" + str(seed) + ".zip",
                      "cwd": str(args.stage / "runs" / ("SEED_" + str(seed))),
                      "scientific_submissions_allowed": 1})
        expressions.append({"seed": seed, "runner_command_expression": expression})
    manifest = {
        "schema": "hepta.hcsn.fixed-H.history-probe-rog-package.v1",
        "commit": FROZEN_COMMIT, "protocol_sha256": PROTOCOL_SHA,
        "bundle_sha256": sha(payload), "bundle_bytes": len(payload), "files": metadata,
        "provider": "hepta-runtime", "host": "rog", "environment_id": ENVIRONMENT_ID,
        "resource_contract": spec["execution_amendment_v3"]["subsequent_execution"],
        "queue_gate_sha256": sha(gate_raw), "publication": publication, "tasks": tasks,
        "preserved_seed11": review["seed11_preserved"], "scientific_projection_equal_to_v2": True,
        "cross_host_timing_pooling_prohibited": True, "automatic_scientific_retry": False}
    new_json(args.out / "CLOUD_PACKAGE.json", manifest)
    package_review = {
        "schema": "hepta.hcsn.history-v3-rog-package-review.v1",
        "manifest_path": str(args.out / "CLOUD_PACKAGE.json"),
        "manifest_sha256": sha(regular(args.out / "CLOUD_PACKAGE.json")),
        "bundle_sha256": sha(payload), "file_count": len(files), "source_count": 10,
        "unchanged_algorithm_count": 9, "unchanged_data_count": 2,
        "exact_scientific_projection_equal_to_v2": True, "seed11_preserved_not_rerun": True,
        "runnable_seeds": list(SEEDS), "entrypoints": expressions,
        "phase_gate_sha256": sha(gate_raw), "compile_only_all_four_wrappers": True,
        "real_fitting_performed": False, "git_invoked": False}
    new_json(args.out / "PACKAGE_REVIEW.json", package_review)
    print(json.dumps(package_review, allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "stage", "data", "out", "previous-package"):
        parser.add_argument("--" + name, type=Path, required=True)
    build(parser.parse_args())
