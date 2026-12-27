"""Prepare saved-observation GN capsules without importing or executing science."""

import argparse
import ast
import base64
import hashlib
import json
import io
import stat
import zipfile
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import time
import zlib


EXPERIMENT = "research/hcsn_boundary_only_20261219/qvi_unknown_state_gn_v1"
LEGACY = "research/hcsn_boundary_only_20261219/qvi_unknown_state_v1"
TRAINING = "research/hcsn_boundary_only_20261219/qvi_dynamic_v1/run_training.py"
SCHEMA = "hcsn.unknown-state.saved-gn-holdout.v1"
SOURCE_LIMIT = 262144


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def git_oid(kind, data):
    return hashlib.sha1(kind.encode() + b" " + str(len(data)).encode() + b"\0" + data).hexdigest()


def tree_entries(data):
    entries, offset = {}, 0
    while offset < len(data):
        space, zero = data.index(b" ", offset), data.index(b"\0", offset)
        mode, name = data[offset:space].decode(), data[space + 1:zero].decode()
        if zero + 21 > len(data) or name in entries or "/" in name:
            raise ValueError("Invalid Git tree entry")
        entries[name] = (mode, data[zero + 1:zero + 21].hex())
        offset = zero + 21
    return entries


def source_inventory(adapter_bytes, protocol, experiment):
    tree = ast.parse(adapter_bytes.decode())
    declarations = [ast.literal_eval(node.value) for node in tree.body
                    if isinstance(node, ast.Assign)
                    and any(isinstance(target, ast.Name) and target.id == "SOURCE_PATHS"
                            for target in node.targets)]
    if (len(declarations) != 1 or not isinstance(declarations[0], list)
            or len(declarations[0]) != 16 or len(set(declarations[0])) != 16
            or any(not isinstance(name, str) for name in declarations[0])):
        raise ValueError("Expected the adapter's exact sixteen literal source paths")
    paths = sorted(declarations[0])
    required = {experiment + "/" + name for name in
                ("qualify_saved.py", "fit_gn.py", "HOLDOUT_PROTOCOL.json", "HOLDOUT_INTENT.json")}
    if not required.issubset(paths):
        raise ValueError("Adapter inventory omits its protocol, intent or entrypoint")
    return paths


def verify_git_sources(payload):
    commit = payload["source_commit"]
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("A full published Git commit identity is required")
    proof = payload["git_proof"]
    commit_bytes = base64.b64decode(proof["commit_base64"], validate=True)
    if git_oid("commit", commit_bytes) != commit:
        raise ValueError("Git commit object identity differs")
    root = re.fullmatch(rb"tree ([0-9a-f]{40})", commit_bytes.split(b"\n", 1)[0])
    if root is None:
        raise ValueError("Git commit lacks its root tree")
    trees = {}
    for oid, encoded in proof["trees_base64"].items():
        body = base64.b64decode(encoded, validate=True)
        if git_oid("tree", body) != oid:
            raise ValueError("Git tree identity differs")
        trees[oid] = tree_entries(body)
    sources = {}
    for name, spec in payload["files"].items():
        path = PurePosixPath(name)
        if (path.is_absolute() or str(path) != name or ".." in path.parts
                or ".git" in path.parts or not name.startswith("research/")):
            raise ValueError("Invalid source member")
        body = base64.b64decode(spec["base64"], validate=True)
        if len(body) != spec["bytes"] or sha256(body) != spec["sha256"]:
            raise ValueError("Source SHA256 or length differs: " + name)
        oid = root.group(1).decode()
        for index, part in enumerate(path.parts):
            mode, oid = trees[oid][part]
            expected = ("100644", "100755") if index == len(path.parts) - 1 else ("40000",)
            if mode not in expected:
                raise ValueError("Source path is not a regular Git file")
        if git_oid("blob", body) != oid or oid != spec["git_blob"]:
            raise ValueError("Source is absent from the actual Git commit: " + name)
        sources[name] = body
    return sources


def verify_saved_input(payload):
    evidence = payload["input_evidence"]
    case = payload["case"]
    case_id = "qualification_seed%d_level%d" % (case["seed"], case["level"])
    observation = base64.b64decode(evidence["observations_base64"], validate=True)
    admission_bytes = base64.b64decode(evidence["main_admission_base64"], validate=True)
    binding_bytes = base64.b64decode(evidence["main_input_admission_base64"], validate=True)
    if (evidence["case_id"] != case_id or len(observation) != evidence["observations_bytes"]
            or sha256(observation) != evidence["observations_sha256"]
            or sha256(admission_bytes) != evidence["main_admission_sha256"]
            or sha256(binding_bytes) != evidence["main_input_admission_sha256"]):
        raise ValueError("Saved input or independent admission bytes differ")
    admission = json.loads(admission_bytes)
    binding = json.loads(binding_bytes)
    if (binding.get("input_binding_schema") != "hcsn.saved-observation-binding.v1"
            or binding.get("prior_main_admission_sha256") != evidence["main_admission_sha256"]
            or any(binding.get(key) != value for key, value in admission.items())
            or binding.get("observations_member") != evidence["observations_member"]
            or binding.get("observations_sha256") != evidence["observations_sha256"]
            or binding.get("observations_bytes") != len(observation)
            or evidence["observations_member"] != "seed%d_level%d/observations.npz" % (case["seed"], case["level"])):
        raise ValueError("Independent observation binding does not match embedded bytes and prior admission")
    if (admission["schema"] not in ("hcsn.main-cloud-admission.v1", "hcsn.main-local-admission.v1")
            or admission["source_and_provider_join"] != "passed"
            or admission["case_returned"] is not True
            or admission["case_id"] != case_id
            or admission["provider"] != evidence["upstream_provider"]
            or admission["source_commit"] != evidence["upstream_science_commit"]
            or admission["request_id"] != evidence["upstream_request_id"]
            or admission["archive_sha256"] != evidence["archive_sha256"]
            or admission["archive_bytes"] != evidence["archive_bytes"]
            or admission["scientific_gate_used_for_admission"] is not False):
        raise ValueError("Independent upstream admission does not bind this input")
    return observation


def verify_payload(payload):
    sources = verify_git_sources(payload)
    experiment = payload["experiment_path"]
    protocol_bytes = sources[experiment + "/HOLDOUT_PROTOCOL.json"]
    protocol = json.loads(protocol_bytes)
    adapter_bytes = sources[experiment + "/qualify_saved.py"]
    if sorted(sources) != source_inventory(adapter_bytes, protocol, experiment):
        raise ValueError("Exact adapter source inventory differs")
    expected_manifest = [{"path": name, "bytes": len(body), "sha256": sha256(body),
                          "git_blob": git_oid("blob", body)} for name, body in sorted(sources.items())]
    if payload["source_manifest"] != expected_manifest or sha256(protocol_bytes) != payload["protocol_sha256"]:
        raise ValueError("Source manifest or protocol identity differs")
    if (protocol["schema"] != "hcsn.unknown-state.saved-gn-holdout.v1"
            or protocol["arms"] != ["latent_gn"] or len(protocol["initial_parameters"]) != 2
            or payload["mode"] != "qualification"):
        raise ValueError("Frozen single-arm, two-start GN qualification protocol required")
    intent = json.loads(sources[experiment + "/HOLDOUT_INTENT.json"])
    if (protocol["intent_commit"] != payload["intent_commit"]
            or protocol["upstream_science_commit"] != intent["upstream_science_commit"]
            or protocol["upstream_science_commit"] != payload["input_evidence"]["upstream_science_commit"]
            or sha256(sources[experiment + "/fit_gn.py"]) != protocol["fit_gn_sha256"]
            or protocol["fit_gn_sha256"] != intent["fit_gn_sha256"]
            or intent["method_source_commit"] != payload["method_source_commit"]):
        raise ValueError("Frozen method or upstream intent linkage differs")
    case = payload["case"]
    if (type(case["seed"]) is not int or case["seed"] not in protocol["qualification_seeds"]
            or type(case["level"]) is not int
            or not 0 <= case["level"] < len(protocol["noise_standard_deviations"])
            or case["noise_std"] != protocol["noise_standard_deviations"][case["level"]]):
        raise ValueError("Case is outside the frozen qualification matrix")
    functions = [node for node in ast.parse(adapter_bytes.decode()).body
                 if isinstance(node, ast.FunctionDef) and node.name == "run_case"]
    expected_arguments = ["training", "fitting", "legacy", "protocol", "seed", "level",
                          "observations_bytes", "observations_sha256", "directory", "startup_seconds"]
    if (len(functions) != 1 or [argument.arg for argument in functions[0].args.args] != expected_arguments
            or functions[0].args.vararg or functions[0].args.kwarg):
        raise ValueError("Expected the unchanged ten-argument saved-observation adapter")
    verify_saved_input(payload)
    return sources, protocol


WORKER_IMPORTS = """import ast,base64,hashlib,importlib,json,os,platform,re,signal,sys,time,traceback
from pathlib import Path,PurePosixPath
"""

WORKER_BODY = r'''
def write_json(path, value):
    with path.open("x") as stream:
        stream.write(json.dumps(value, indent=2, allow_nan=False) + "\n")


def check_snapshot(root, sources):
    actual = {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}
    if actual != set(sources) or any(path.is_symlink() for path in root.rglob("*")):
        raise ValueError("Fresh source tree contains unexpected files, bytecode or symlinks")
    if any((root / name).read_bytes() != body for name, body in sources.items()):
        raise ValueError("Frozen source bytes changed")


def check_modules(root, sources, required=()):
    admitted = {(root / name).resolve() for name in sources}
    if any(Path(module.__file__).resolve() not in admitted for module in required):
        raise ValueError("Unmanifested research module admitted")
    controller = Path(__file__).resolve()
    for name, module in tuple(sys.modules.items()):
        filename = getattr(module, "__file__", None)
        if filename:
            path = Path(filename).resolve()
            if name == "__main__" and path == controller:
                continue
            if "/research/" in str(path) and path not in admitted:
                raise ValueError("Research module outside the frozen source snapshot")


class CaseInterrupted(BaseException):
    pass


def interrupt(signum, frame):
    raise CaseInterrupted("Worker received signal " + str(signum))


def worker_main(payload_path, payload_digest, record, parent_started):
    sys.dont_write_bytecode = True
    started = time.monotonic()
    receipt = {"schema": "hcsn.unknown-state.saved-gn-worker.v1",
               "science_call_started": False, "run_case_returned": False,
               "source_guard_validated": False, "status": "preparing"}
    code = 1
    try:
        raw = payload_path.read_bytes()
        if sha256(raw) != payload_digest:
            raise ValueError("Worker payload identity differs")
        payload = json.loads(raw)
        sources, protocol = verify_payload(payload)
        root = record / "source_snapshot"
        check_snapshot(root, sources)
        forbidden = ("qualify_saved", "fit_gn", "block_jacobian", "run_forecast", "run_training",
                     "latent_fit", "qvi_dynamic", "test_qvi_dynamic",
                     "_hcsn_gn_latent_fit", "_hcsn_gn_block_jacobian")
        if any(name in sys.modules for name in forbidden):
            raise ValueError("Research module was preloaded before fresh snapshot admission")
        observations_bytes = verify_saved_input(payload)
        if (record / "input_observations.npz").read_bytes() != observations_bytes:
            raise ValueError("Restored saved observations differ before imports")
        sys.path[:0] = [str(root / payload["experiment_path"]),
                       str(root / payload["legacy_path"]),
                       str((root / payload["training_path"]).parent)]
        runner = importlib.import_module("qualify_saved")
        training = importlib.import_module("run_training")
        fitting = importlib.import_module("fit_gn")
        legacy = importlib.import_module("run_forecast")
        layer, core = training.model.modules()
        reference = layer.reference()
        modules = (runner, training, fitting, legacy, fitting.latent, fitting.block,
                   training.model, sys.modules["test_qvi_dynamic"],
                   layer, core, reference, reference.positive_reference)
        check_modules(root, sources, modules)
        check_snapshot(root, sources)
        receipt.update(source_guard_validated=True, source_commit=payload["source_commit"],
            protocol_schema=protocol["schema"], case=payload["case"], mode=payload["mode"], protocol=protocol,
            python=sys.version, numpy=runner.np.__version__, scipy=importlib.import_module("scipy").__version__,
            platform=platform.platform(), cpu_count=os.cpu_count(),
            admitted_research_modules=[str(Path(module.__file__).resolve().relative_to(root)) for module in modules],
            thread_environment={key: os.environ.get(key) for key in
                                ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")},
            cloud_git_reachability_checked=False,
            publication_evidence=payload["publication_evidence"],
            observations_sha256=payload["input_evidence"]["observations_sha256"],
            upstream_archive_sha256=payload["input_evidence"]["archive_sha256"],
            main_admission_sha256=payload["input_evidence"]["main_admission_sha256"],
            main_input_admission_sha256=payload["input_evidence"]["main_input_admission_sha256"],
            original_upstream_request_id=payload["input_evidence"]["upstream_request_id"])
        write_json(record / "environment_and_admission.json", receipt)
        signal.signal(signal.SIGTERM, interrupt)
        signal.signal(signal.SIGINT, interrupt)
        case = payload["case"]
        directory = record / ("seed%d_level%d" % (case["seed"], case["level"]))
        directory.mkdir(exist_ok=False)
        write_json(record / "science_prelaunch.json",
                   {"case": case, "source_commit": payload["source_commit"],
                    "prelaunch_seconds": time.monotonic() - parent_started,
                    "scope": "Before prelaunch record write; charged startup is recorded by the worker receipt.",
                    "automatic_retries": 0})
        receipt["science_call_started"] = True
        before = time.monotonic()
        startup = before - parent_started
        try:
            result = runner.run_case(training, fitting, legacy, protocol, case["seed"], case["level"],
                                     observations_bytes, payload["input_evidence"]["observations_sha256"],
                                     directory, startup)
        finally:
            receipt["startup_seconds_charged_per_arm"] = startup
            receipt["run_case_elapsed_seconds"] = time.monotonic() - before
        receipt.update(run_case_returned=True, status="case_returned",
                       endpoint_pass_by_arm={name: result["methods"][name]["endpoint_pass"]
                                             for name in protocol["arms"]})
        legacy.save_json(record / "summary.json",
                         {"cases": [result], "process_wall_seconds": time.monotonic() - parent_started,
                          "boundary": "through worker summary preparation; collection excluded"})
        check_snapshot(root, sources)
        check_modules(root, sources, modules)
        receipt["sources_unchanged_after_case"] = True
        if (record / "input_observations.npz").read_bytes() != observations_bytes:
            raise ValueError("Saved input bytes changed during the case")
        receipt["input_bytes_unchanged_after_case"] = True
        code = 0
    except BaseException as error:
        receipt.update(status="incomplete", exception_type=type(error).__name__,
                       exception=str(error), incomplete_fields_are_unknown=True)
        (record / "worker_exception.txt").write_text(traceback.format_exc())
    finally:
        receipt["worker_wall_seconds_before_receipt"] = time.monotonic() - started
        receipt["unknown_costs"] = ["failed-call internal work not retained by frozen science",
            "in-flight work interrupted before persistence", "energy", "agent/API work",
            "upstream training", "provider allocation/transport/collection/release time",
            "final receipt serialization"]
        write_json(record / "worker_receipt.json", receipt)
    return code


if __name__ == "__main__":
    raise SystemExit(worker_main(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), float(sys.argv[4])))
'''

PARENT_BODY = r'''
def write_json(path, value):
    with path.open("x") as stream:
        stream.write(json.dumps(value, indent=2, allow_nan=False) + "\n")


def parent_main():
    started = time.monotonic()
    started_unix = time.time()
    raw = zlib.decompress(base64.b64decode(PAYLOAD_BASE64, validate=True))
    if sha256(raw) != PAYLOAD_SHA256:
        raise ValueError("Embedded payload identity differs")
    payload = json.loads(raw)
    sources, protocol = verify_payload(payload)
    case = payload["case"]
    stem = "unknown_state_gn_%s_seed%d_level%d" % (payload["mode"], case["seed"], case["level"])
    archive, external_receipt = Path.cwd() / (stem + ".zip"), Path.cwd() / (stem + "_receipt.json")
    if archive.exists() or external_receipt.exists():
        raise FileExistsError("Declared create-only outputs already exist")
    owned = Path(tempfile.mkdtemp(prefix=stem + "_", dir=Path.cwd()))
    record = owned / "record"
    record.mkdir()
    receipt = {"schema": "hcsn.unknown-state.saved-gn-capsule-receipt.v1", "case": case,
        "source_commit": payload["source_commit"], "protocol_sha256": payload["protocol_sha256"],
        "payload_sha256": PAYLOAD_SHA256, "generator_sha256": payload["generator_sha256"],
        "worker_source_sha256": sha256(WORKER_SOURCE.encode()), "mode": payload["mode"],
        "started_unix_seconds": started_unix, "workspace_record_directory": str(record),
        "expected_arms": protocol["arms"], "parameter_starts_per_fit": len(protocol["initial_parameters"]),
        "provider_requested": "colab", "execution_route_requested": "google_colab_via_hepta_runtime",
        "provider_execution_attested": False, "provider_receipt_required_separately": True,
        "cloud_git_reachability_checked": False, "publication_evidence": payload["publication_evidence"],
        "provider_wall_cap_seconds": 600, "supervisor_budget_seconds": payload["supervisor_budget_seconds"],
        "collection_budget_bytes": payload["collection_budget_bytes"],
        "automatic_retries": 0, "worker_started": False, "timed_out": False,
        "worker_exit_code": None, "status": "preparing",
        "phase_seconds": {"payload_and_git_verification": time.monotonic() - started}}
    child = None
    code = 1
    try:
        tick = time.monotonic()
        snapshot = record / "source_snapshot"
        for name, body in sources.items():
            path = snapshot / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(body)
        write_json(record / "source_manifest.json", payload["source_manifest"])
        write_json(record / "git_object_proof.json", payload["git_proof"])
        write_json(record / "protocol.json", protocol)
        evidence = payload["input_evidence"]
        with (record / "input_observations.npz").open("xb") as stream:
            stream.write(verify_saved_input(payload))
        with (record / "upstream_main_admission.json").open("xb") as stream:
            stream.write(base64.b64decode(evidence["main_admission_base64"], validate=True))
        with (record / "upstream_main_input_admission.json").open("xb") as stream:
            stream.write(base64.b64decode(evidence["main_input_admission_base64"], validate=True))
        provenance = {key: value for key, value in evidence.items()
                      if key not in ("observations_base64", "main_admission_base64", "main_input_admission_base64")}
        write_json(record / "input_provenance.json", provenance)
        receipt["input_provenance"] = provenance
        write_json(record / "launch_receipt.json", receipt)
        with (owned / "payload.json").open("xb") as stream:
            stream.write(raw)
        with (record / "worker_source.py").open("x") as stream:
            stream.write(WORKER_SOURCE)
        receipt["phase_seconds"]["restore_and_persist_sources"] = time.monotonic() - tick
        environment = os.environ.copy()
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
            environment[key] = "1"
        remaining = payload["supervisor_budget_seconds"] - (time.monotonic() - started)
        if remaining <= 0:
            raise TimeoutError("Preparation exhausted the supervisor budget")
        command = [sys.executable, "-I", "-B", str(record / "worker_source.py"),
                   str(owned / "payload.json"), PAYLOAD_SHA256, str(record), str(started)]
        tick = time.monotonic()
        with (record / "worker_stdout.txt").open("xb") as stdout, (record / "worker_stderr.txt").open("xb") as stderr:
            child = subprocess.Popen(command, cwd=owned, env=environment, stdout=stdout, stderr=stderr)
            receipt["worker_started"] = True
            try:
                child.wait(timeout=remaining)
            except subprocess.TimeoutExpired:
                receipt["timed_out"] = True
                child.terminate()
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait(timeout=5)
        receipt["phase_seconds"]["worker_supervision"] = time.monotonic() - tick
        receipt["worker_exit_code"] = child.returncode
        worker_path = record / "worker_receipt.json"
        worker = json.loads(worker_path.read_text()) if worker_path.is_file() else None
        receipt["worker_receipt_available"] = worker is not None
        receipt["worker"] = worker
        receipt["status"] = ("case_returned" if child.returncode == 0 and worker
                             and worker.get("run_case_returned") is True else "incomplete")
        code = 0 if receipt["status"] == "case_returned" else 1
    except BaseException as error:
        receipt.update(status="incomplete", exception_type=type(error).__name__, exception=str(error))
        (record / "supervisor_exception.txt").write_text(traceback.format_exc())
    finally:
        if child is not None and child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=5)
        receipt["unknown_costs"] = ["unpersisted in-flight/failed fit work", "provider identity until joined to receipt",
            "provider allocation/transport/collection/release", "energy", "agent/API work",
            "upstream training", "final external receipt serialization"]
        receipt["missing_result_or_counts_mean_unknown_not_zero"] = True
        if not (record / "summary.json").exists():
            write_json(record / "summary.json", {"cases": [], "case": case, "status": "incomplete",
                "partial_case_directory": "seed%d_level%d" % (case["seed"], case["level"]),
                "missing_results_are_unknown": True,
                "process_wall_seconds": time.monotonic() - started})
        receipt["wall_seconds_before_archive"] = time.monotonic() - started
        write_json(record / "receipt_before_archive.json", receipt)
        tick = time.monotonic()
        files = []
        for path in sorted(record.rglob("*")):
            if path.is_symlink():
                raise ValueError("Artifact symlink rejected")
            if path.is_file():
                body = path.read_bytes()
                files.append({"path": path.relative_to(record).as_posix(),
                              "bytes": len(body), "sha256": sha256(body)})
        write_json(record / "FILES.json", {"files": files, "self_excluded": True})
        receipt["phase_seconds"]["artifact_inventory"] = time.monotonic() - tick
        tick = time.monotonic()
        with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as bundle:
            for path in sorted(record.rglob("*")):
                if path.is_file():
                    bundle.write(path, path.relative_to(record).as_posix())
        receipt["phase_seconds"]["archive"] = time.monotonic() - tick
        receipt["archive"] = {"name": archive.name, "bytes": archive.stat().st_size,
                              "sha256": sha256(archive.read_bytes())}
        receipt["archive_exceeds_collection_budget"] = archive.stat().st_size > payload["collection_budget_bytes"]
        receipt["wrapper_wall_seconds_before_final_receipt"] = time.monotonic() - started
        receipt["workspace_record_retained"] = True
        receipt["finished_unix_seconds_before_final_receipt"] = time.time()
        write_json(external_receipt, receipt)
        print(json.dumps({"case": case, "status": receipt["status"], "archive": receipt["archive"],
                          "receipt": external_receipt.name}), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(parent_main())
'''


def git(repo, *args):
    environment = {**os.environ, "GIT_NO_LAZY_FETCH": "1"}
    return subprocess.run(["git", *args], cwd=repo, env=environment,
                          capture_output=True, check=True, timeout=30).stdout



def checked_file(entry, field, base, maximum):
    path = Path(entry[field])
    if not path.is_absolute():
        path = base / path
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        raise ValueError("Input evidence must be a bounded regular file: " + field)
    body = path.read_bytes()
    if sha256(body) != entry[field + "_sha256"]:
        raise ValueError("Explicit input evidence digest differs: " + field)
    return body


def admit_input(entry, base, upstream_manifest, protocol, repo, published_tip):
    seed, level = entry["seed"], entry["level"]
    case_id = "qualification_seed%d_level%d" % (seed, level)
    upstream_cases = [case for case in upstream_manifest["cases"]
                      if case["seed"] == seed and case["level"] == level]
    if len(upstream_cases) != 1:
        raise ValueError("Upstream frozen capsule manifest case is absent or ambiguous")
    upstream = upstream_cases[0]
    archive_bytes = checked_file(entry, "archive", base, 10485760)
    external_bytes = checked_file(entry, "external_receipt", base, 131072)
    provider_bytes = checked_file(entry, "provider_receipt", base, 262144)
    admission_bytes = checked_file(entry, "main_admission", base, 65536)
    binding_bytes = checked_file(entry, "main_input_admission", base, 65536)
    external, provider, admission = (json.loads(body) for body in
                                     (external_bytes, provider_bytes, admission_bytes))
    actual_provider = entry["upstream_provider"]
    if actual_provider not in ("colab", "local_cpu"):
        raise ValueError("Explicit supported upstream execution provider required")
    case = {"seed": seed, "level": level, "noise_std": protocol["noise_standard_deviations"][level]}
    if (external["source_commit"] != protocol["upstream_science_commit"]
            or external["mode"] != "qualification" or external["case"] != case
            or external["payload_sha256"] != upstream["payload_sha256"]
            or external["generator_sha256"] != upstream_manifest["generator_sha256"]
            or external["archive"]["sha256"] != sha256(archive_bytes)
            or external["archive"]["bytes"] != len(archive_bytes)
            or external["worker_exit_code"] != 0 or external["timed_out"] is not False):
        raise ValueError("Upstream capsule/external receipt identity differs")
    worker = external["worker"]
    if not all(worker.get(field) is True for field in
               ("source_guard_validated", "run_case_returned", "sources_unchanged_after_case")):
        raise ValueError("Upstream fresh-source completion was not admitted")
    local_fallback = None
    if actual_provider == "colab":
        if (provider["provider"] != "colab" or provider["state"] != "COLLECTED"
                or provider["source_sha256"] != upstream["sha256"]
                or provider["outcome"]["compute_succeeded"] is not True):
            raise ValueError("Actual Colab provider/source completion join differs")
        request_id = provider["request_id"]
        outputs = {record["name"]: record for record in provider["outputs"]["files"]}
        actual_route = "google_colab_via_hepta_runtime"
    else:
        rejected_bytes = checked_file(entry, "original_rejection", base, 131072)
        rejected = json.loads(rejected_bytes)
        fallback_intent_bytes = checked_file(entry, "fallback_intent", base, 131072)
        fallback_intent = json.loads(fallback_intent_bytes)
        if (provider["schema"] != "hcsn.local-fallback-execution.v1"
                or provider["provider"] != "local_cpu" or provider["exit_code"] != 0
                or provider["process_stopped"] is not True
                or provider["process_cleanup"]["parent_process_stopped"] is not True
                or provider["process_cleanup"]["process_group_present_after_cleanup"] is not False
                or provider.get("error") is not None or provider["automatic_retries"] != 0
                or provider["capsule_sha256"] != upstream["sha256"]
                or provider["intent"] != fallback_intent or provider["original_rejection"] != rejected
                or provider["actual_route"] != fallback_intent["actual_fallback_route"]
                or fallback_intent["actual_fallback_provider"] != "local_cpu"
                or fallback_intent["case_id"] != case_id
                or fallback_intent["seed"] != seed or fallback_intent["level"] != level
                or fallback_intent["science_commit"] != protocol["upstream_science_commit"]
                or fallback_intent["capsule_sha256"] != upstream["sha256"]
                or fallback_intent["payload_sha256"] != upstream["payload_sha256"]
                or rejected["request_id"] != fallback_intent["original_request_id"]
                or rejected["source_sha256"] != upstream["sha256"]
                or rejected["state"] != "REJECTED"
                or rejected["outcome"]["provider_terminal_state"] != "not_dispatched"
                or rejected["outcome"]["error_code"] != "COLAB_RUNTIME_NOT_TASK_OWNED"
                or rejected["receipts"]["allocate"]["runtime_submit_attempts"] != 0
                or rejected["receipts"]["allocate"]["kernel_submit_attempts"] != 0
                or sha256(rejected_bytes) != fallback_intent["original_rejection_sha256"]):
            raise ValueError("Actual local fallback receipt, published case or raw no-dispatch rejection differs")
        intent_commit = provider["intent_commit"]
        if not re.fullmatch(r"[0-9a-f]{40}", intent_commit):
            raise ValueError("Full published local fallback intent commit required")
        git(repo, "merge-base", "--is-ancestor", intent_commit, published_tip)
        if git(repo, "show", intent_commit + ":" + entry["fallback_intent_repository_path"]) != fallback_intent_bytes:
            raise ValueError("Fallback intent differs from actual published Git bytes")
        if git(repo, "show", intent_commit + ":" + fallback_intent["original_rejection_path"]) != rejected_bytes:
            raise ValueError("Raw original rejection differs from the published fallback record")
        request_id = fallback_intent["fallback_operation_key"]
        outputs = {Path(record["path"]).name: record for record in provider["files"]}
        if len(outputs) != len(provider["files"]):
            raise ValueError("Local artifact inventory has ambiguous basenames")
        actual_route = provider["actual_route"]
        local_fallback = {"original_rejection_sha256": sha256(rejected_bytes),
                          "fallback_intent_sha256": sha256(fallback_intent_bytes),
                          "fallback_intent_commit": intent_commit,
                          "original_colab_request_id": rejected["request_id"],
                          "actual_execution_provider": "local_cpu",
                          "actual_route": actual_route,
                          "requested_colab_metadata_in_unchanged_capsule_is_not_provider_attestation": True}
    if admission["request_id"] != request_id:
        raise ValueError("Main admission does not identify the actual upstream execution")
    for name, body in ((upstream["declared_artifacts"][0], archive_bytes),
                       (upstream["declared_artifacts"][1], external_bytes)):
        if name not in outputs or outputs[name]["sha256"] != sha256(body) or outputs[name]["bytes"] != len(body):
            raise ValueError("Actual provider artifact identity differs")
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        members = archive.infolist()
        names = {member.filename for member in members}
        if len(names) != len(members) or sum(member.file_size for member in members) > 67108864:
            raise ValueError("Upstream archive inventory is duplicate or exceeds the expansion bound")
        for member in members:
            relative = PurePosixPath(member.filename)
            if (relative.is_absolute() or ".." in relative.parts or str(relative) != member.filename
                    or stat.S_IFMT(member.external_attr >> 16) not in (0, stat.S_IFREG)):
                raise ValueError("Unsafe upstream archive member")
        if archive.testzip() is not None:
            raise ValueError("Upstream ZIP CRC failure")
        inventory = json.loads(archive.read("FILES.json"))
        records = inventory["files"]
        if (inventory["self_excluded"] is not True
                or len({record["path"] for record in records}) != len(records)
                or names != {record["path"] for record in records} | {"FILES.json"}):
            raise ValueError("Upstream inventory coverage differs")
        for record in records:
            body = archive.read(record["path"])
            if len(body) != record["bytes"] or sha256(body) != record["sha256"]:
                raise ValueError("Upstream archive inventory byte identity differs")
        source_manifest = json.loads(archive.read("source_manifest.json"))
        if source_manifest != upstream_manifest["source_manifest"] or len(source_manifest) != 12:
            raise ValueError("Upstream twelve-source snapshot manifest differs")
        if {name for name in names if name.startswith("source_snapshot/")} != {
                "source_snapshot/" + record["path"] for record in source_manifest}:
            raise ValueError("Upstream source snapshot inventory differs")
        source_files = {record["path"]: {**record,
                        "base64": base64.b64encode(archive.read("source_snapshot/" + record["path"])).decode()}
                        for record in source_manifest}
        verify_git_sources({"source_commit": protocol["upstream_science_commit"],
                            "git_proof": json.loads(archive.read("git_object_proof.json")),
                            "files": source_files})
        if json.loads(archive.read("worker_receipt.json")) != worker:
            raise ValueError("Internal/external upstream worker receipt differs")
        member = "seed%d_level%d/observations.npz" % (seed, level)
        observations = archive.read(member)
        with zipfile.ZipFile(io.BytesIO(observations)) as arrays:
            if arrays.testzip() is not None or len(arrays.namelist()) != 16:
                raise ValueError("Original observation NPZ inventory differs")
    evidence = {
        "case_id": case_id, "upstream_provider": actual_provider,
        "upstream_science_commit": protocol["upstream_science_commit"],
        "upstream_request_id": request_id, "actual_upstream_route": actual_route,
        "upstream_environment": {key: worker[key] for key in ("python", "numpy", "scipy")},
        "upstream_capsule_sha256": upstream["sha256"],
        "upstream_payload_sha256": upstream["payload_sha256"],
        "archive_sha256": sha256(archive_bytes), "archive_bytes": len(archive_bytes),
        "observations_member": member, "observations_sha256": sha256(observations),
        "observations_bytes": len(observations),
        "observations_base64": base64.b64encode(observations).decode(),
        "external_receipt_sha256": sha256(external_bytes),
        "provider_receipt_sha256": sha256(provider_bytes),
        "main_admission_sha256": sha256(admission_bytes),
        "main_admission_base64": base64.b64encode(admission_bytes).decode(),
        "main_input_admission_sha256": sha256(binding_bytes),
        "main_input_admission_base64": base64.b64encode(binding_bytes).decode(),
        "upstream_source_and_inventory_verified": True,
        "selection_by_upstream_scientific_endpoint": False,
        "local_fallback": local_fallback,
    }
    verify_saved_input({"case": case, "input_evidence": evidence})
    if admission["files"] != len(members):
        raise ValueError("Main admission archive member count differs")
    return evidence


def build(args):
    started = time.monotonic()
    repo, output, input_path = args.repo.resolve(), args.output.resolve(), args.input_manifest.resolve()
    if output.exists():
        raise FileExistsError("Preparation output must be new")
    commit = args.source_commit
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("A real full --source-commit is required; draft placeholders are not accepted")
    if not args.published_ref.startswith("refs/remotes/"):
        raise ValueError("--published-ref must identify local remote-tracking publication evidence")
    git(repo, "check-ref-format", args.published_ref)
    tip = git(repo, "rev-parse", "--verify", args.published_ref).decode().strip()
    git(repo, "merge-base", "--is-ancestor", commit, tip)
    if git(repo, "rev-parse", "--show-object-format").decode().strip() != "sha1":
        raise ValueError("The repository Git object format is unsupported")
    adapter_bytes = git(repo, "show", commit + ":" + EXPERIMENT + "/qualify_saved.py")
    protocol_bytes = git(repo, "show", commit + ":" + EXPERIMENT + "/HOLDOUT_PROTOCOL.json")
    protocol = json.loads(protocol_bytes)
    if protocol["schema"] != SCHEMA:
        raise ValueError("Published saved-observation GN protocol required")
    paths = source_inventory(adapter_bytes, protocol, EXPERIMENT)
    sources = {name: git(repo, "show", commit + ":" + name) for name in paths}
    intent = json.loads(sources[EXPERIMENT + "/HOLDOUT_INTENT.json"])
    if (sha256(git(repo, "show", intent["method_source_commit"] + ":" + EXPERIMENT + "/fit_gn.py"))
            != protocol["fit_gn_sha256"]):
        raise ValueError("Frozen ac23 method identity differs")
    if git(repo, "show", protocol["intent_commit"] + ":" + EXPERIMENT + "/HOLDOUT_INTENT.json") != sources[EXPERIMENT + "/HOLDOUT_INTENT.json"]:
        raise ValueError("Prospective holdout intent bytes differ")
    if input_path.is_symlink() or input_path.stat().st_size > 1048576:
        raise ValueError("Input manifest must be a bounded regular file")
    input_bytes = input_path.read_bytes()
    inputs = json.loads(input_bytes)
    if inputs["schema"] != "hcsn.saved-observation-input-manifest.v1":
        raise ValueError("Explicit input-bound manifest schema required")
    expected_cases = {(seed, level) for seed in protocol["qualification_seeds"]
                      for level in range(len(protocol["noise_standard_deviations"]))}
    entries = inputs["cases"]
    if (len(expected_cases) != 9 or len(entries) != 9
            or {(entry["seed"], entry["level"]) for entry in entries} != expected_cases):
        raise ValueError("Every intended seed/level must remain in the nine-case input manifest")
    if any(entry["status"] not in ("admitted", "unavailable") for entry in entries):
        raise ValueError("Each input must be explicitly admitted or unavailable")
    incomplete = [entry for entry in entries if entry["status"] == "unavailable"]
    if any(not isinstance(entry.get("reason"), str) or not entry["reason"].strip() for entry in incomplete):
        raise ValueError("Unavailable cases require a concrete preserved reason")
    if incomplete and not args.preflight_only:
        raise ValueError("Executable capsule generation requires all nine exact Main-admitted inputs")
    upstream_path = inputs["upstream_capsule_manifest_path"]
    if not isinstance(upstream_path, str) or not upstream_path.startswith("research/") or ".." in PurePosixPath(upstream_path).parts:
        raise ValueError("Explicit repository-relative upstream manifest path required")
    upstream_manifest_bytes = git(repo, "show", intent["upstream_capsule_manifest_commit"] + ":" + upstream_path)
    upstream_manifest = json.loads(upstream_manifest_bytes)
    if (upstream_manifest["source_commit"] != protocol["upstream_science_commit"]
            or upstream_manifest["mode"] != "qualification" or upstream_manifest["case_count"] != 9):
        raise ValueError("Published upstream qualification matrix differs")
    if not 1 <= args.supervisor_budget_seconds <= 540:
        raise ValueError("Supervisor must leave at least sixty seconds below the provider cap")
    prefixes = {""}
    for name in paths:
        parts = PurePosixPath(name).parts
        prefixes.update("/".join(parts[:index]) for index in range(1, len(parts)))
    trees = {}
    for prefix in sorted(prefixes):
        oid = git(repo, "rev-parse", commit + (":" + prefix if prefix else "^{tree}")).decode().strip()
        trees[oid] = base64.b64encode(git(repo, "cat-file", "tree", oid)).decode()
    proof = {"commit_base64": base64.b64encode(git(repo, "cat-file", "commit", commit)).decode(),
             "trees_base64": trees, "scope": "Actual published Git object linkage; cloud Git reachability was not checked."}
    manifest = [{"path": name, "bytes": len(body), "sha256": sha256(body), "git_blob": git_oid("blob", body)}
                for name, body in sorted(sources.items())]
    for name, body in sources.items():
        if name.endswith(".py"):
            compile(body, name, "exec")
    own_bytes = Path(__file__).read_bytes()
    own_text = own_bytes.decode()
    own_tree = ast.parse(own_text)
    guard_names = ("sha256", "git_oid", "tree_entries", "source_inventory",
                   "verify_git_sources", "verify_saved_input", "verify_payload")
    guards = "\n\n".join(ast.get_source_segment(own_text, node) for node in own_tree.body
                        if isinstance(node, ast.FunctionDef) and node.name in guard_names) + "\n"
    worker_source = WORKER_IMPORTS + guards + WORKER_BODY
    compile(worker_source, "<saved-gn-isolated-worker>", "exec")
    publication = {"source_commit": commit, "local_remote_tracking_ref": args.published_ref,
                   "local_remote_tracking_tip": tip, "local_ancestry_check_passed": True,
                   "network_fetch_performed": False, "cloud_git_reachability_checked": False,
                   "scope": "Existing local remote-tracking evidence, not provider-side Git access."}
    common = {
        "schema": "hcsn.saved-gn.case-capsule.v1", "source_commit": commit, "mode": "qualification",
        "experiment_path": EXPERIMENT, "legacy_path": LEGACY, "training_path": TRAINING,
        "source_manifest": manifest,
        "files": {record["path"]: {**{field: record[field] for field in ("bytes", "sha256", "git_blob")},
                                  "base64": base64.b64encode(sources[record["path"]]).decode()}
                  for record in manifest},
        "git_proof": proof, "protocol_sha256": sha256(protocol_bytes),
        "generator_sha256": sha256(own_bytes), "publication_evidence": publication,
        "intent_commit": protocol["intent_commit"], "method_source_commit": intent["method_source_commit"],
        "input_manifest_sha256": sha256(input_bytes),
        "upstream_capsule_manifest_commit": intent["upstream_capsule_manifest_commit"],
        "upstream_capsule_manifest_sha256": sha256(upstream_manifest_bytes),
        "supervisor_budget_seconds": args.supervisor_budget_seconds, "collection_budget_bytes": 10485760,
    }
    imports = "import ast,base64,hashlib,json,os,re,subprocess,sys,tempfile,time,traceback,zipfile,zlib\nfrom pathlib import Path,PurePosixPath\n"
    cases, compiled = [], []
    for entry in sorted(entries, key=lambda item: (item["seed"], item["level"])):
        case = {"seed": entry["seed"], "level": entry["level"],
                "noise_std": protocol["noise_standard_deviations"][entry["level"]]}
        if entry["status"] == "unavailable":
            cases.append({**case, "input_status": "unavailable", "reason": entry["reason"],
                          "capsule": None, "execution_ready": False, "upstream_evidence": entry.get("upstream_evidence")})
            continue
        evidence = admit_input(entry, input_path.parent, upstream_manifest, protocol, repo, tip)
        payload = {**common, "case": case, "input_evidence": evidence}
        verified, verified_protocol = verify_payload(payload)
        if verified != sources or verified_protocol != protocol:
            raise ValueError("Preflight source or protocol bytes differ")
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        encoded = base64.b64encode(zlib.compress(raw, 9)).decode()
        script = (imports + "PAYLOAD_BASE64 = " + repr(encoded) + "\nPAYLOAD_SHA256 = " + repr(sha256(raw))
                  + "\nWORKER_SOURCE = " + repr(worker_source) + "\n" + guards + PARENT_BODY).encode()
        stem = "unknown_state_gn_qualification_seed%d_level%d" % (case["seed"], case["level"])
        compile(script, stem + ".py", "exec")
        within_limit = len(script) <= SOURCE_LIMIT
        if not within_limit and not args.preflight_only:
            raise ValueError("Capsule exceeds source limit: %s has %d bytes" % (stem, len(script)))
        compiled.append((stem + ".py", script))
        provenance = {key: value for key, value in evidence.items()
                      if key not in ("observations_base64", "main_admission_base64", "main_input_admission_base64")}
        cases.append({**case, "input_status": "admitted", "capsule": stem + ".py",
                      "bytes": len(script), "sha256": sha256(script), "payload_sha256": sha256(raw),
                      "within_source_limit": within_limit, "execution_ready": False,
                      "input_provenance": provenance, "declared_artifacts": [stem + ".zip", stem + "_receipt.json"]})
    available = [case for case in cases if case["input_status"] == "admitted"]
    report = {
        "schema": "hcsn.saved-gn.capsule-preparation-manifest.v1",
        "preflight_only": args.preflight_only, "capsules_written": not args.preflight_only,
        "scientific_execution_authorized": False,
        "publication_gate": "Main must publish the reviewed adapter, generator and all nine exact admitted input-bound capsule manifests before GN fitting.",
        "source_commit": commit, "protocol": protocol, "protocol_schema": protocol["schema"],
        "protocol_sha256": common["protocol_sha256"], "publication_evidence": publication,
        "generator_sha256": common["generator_sha256"], "worker_source_sha256": sha256(worker_source.encode()),
        "input_manifest_sha256": sha256(input_bytes), "upstream_capsule_manifest_sha256": sha256(upstream_manifest_bytes),
        "source_count": len(manifest), "source_manifest": manifest, "intended_case_count": 9,
        "available_input_count": len(available), "unavailable_input_count": len(incomplete),
        "complete_nine_input_matrix": not incomplete, "cases": cases,
        "preflight": {"git_object_linkage_verified": True, "all_source_bytes_verified": True,
                      "all_admitted_upstream_archives_and_receipts_verified": True,
                      "all_python_sources_compiled": True, "isolated_worker_compiled": True,
                      "every_available_capsule_compiled": True, "capsules_executed": 0,
                      "scientific_modules_imported": 0, "experimental_rng_calls": 0,
                      "maximum_capsule_bytes": max((case["bytes"] for case in available), default=None),
                      "all_available_capsules_within_source_limit": all(case["within_source_limit"] for case in available),
                      "source_limit_bytes": SOURCE_LIMIT},
        "runtime": {"provider_requested": "colab", "accelerator": "cpu", "provider_timeout_seconds": 600,
                    "supervisor_budget_seconds": args.supervisor_budget_seconds, "automatic_retries": 0,
                    "worker_python_flags": ["-I", "-B"], "fresh_source_and_input_admission": True,
                    "collection_max_bytes": 10485760, "complete_artifact_zip_required": True,
                    "partial_or_unknown_work_is_not_zero": True, "original_input_provider_is_retained": True,
                    "cross_provider_timing_is_not_a_causal_speed_comparison": True},
        "preparation_wall_seconds_before_writes": time.monotonic() - started,
    }
    output.mkdir(parents=True, exist_ok=False)
    if not args.preflight_only:
        for name, script in compiled:
            with (output / name).open("xb") as stream:
                stream.write(script)
    with (output / "manifest.json").open("x") as stream:
        stream.write(json.dumps(report, indent=2, allow_nan=False) + "\n")
    return {"manifest": str(output / "manifest.json"), "source_commit": commit,
            "preflight_only": args.preflight_only, "available_input_count": len(available),
            "complete_nine_input_matrix": not incomplete,
            "maximum_capsule_bytes": report["preflight"]["maximum_capsule_bytes"],
            "capsules_executed": 0, "experimental_rng_calls": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[4])
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--published-ref", required=True)
    parser.add_argument("--input-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--supervisor-budget-seconds", type=int, default=540)
    parser.add_argument("--preflight-only", action="store_true",
                        help="Compile and measure available admitted inputs; write a draft manifest only.")
    print(json.dumps(build(parser.parse_args()), indent=2))


if __name__ == "__main__":
    main()
