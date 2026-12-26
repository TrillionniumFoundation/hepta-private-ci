"""Prepare immutable one-case Colab capsules; never import or execute science."""

import argparse
import ast
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import time
import zlib


EXPERIMENT = "research/hcsn_boundary_only_20261219/qvi_unknown_state_v1"
TRAINING = "research/hcsn_boundary_only_20261219/qvi_dynamic_v1/run_training.py"
SCHEMA = "hcsn.unknown-state.prefix-forecast.v2"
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


def source_inventory(training_bytes, runner_bytes, protocol, experiment):
    """Read frozen literal inventories without importing either runner."""
    training = ast.parse(training_bytes.decode())
    declarations = [ast.literal_eval(node.value) for node in training.body
                    if isinstance(node, ast.Assign)
                    and any(isinstance(target, ast.Name) and target.id == "SOURCE_PATHS"
                            for target in node.targets)]
    if len(declarations) != 1 or not isinstance(declarations[0], list):
        raise ValueError("Expected one literal training SOURCE_PATHS inventory")
    paths = set(declarations[0]) | {experiment + "/" + name for name in
            ("run_forecast.py", "latent_fit.py", "test_latent_fit.py", "PROTOCOL.json")}
    runner = ast.parse(runner_bytes.decode())
    extras = []
    for node in runner.body:
        if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id in
                ("SOURCE_PATHS", "EXTRA_SOURCE_PATHS", "EXECUTED_SOURCE_PATHS") for target in node.targets):
            extras.extend(ast.literal_eval(node.value))
    for name in ("source_paths", "extra_source_paths"):
        if name in protocol:
            if not isinstance(protocol[name], list):
                raise ValueError("Protocol source inventory must be a literal list")
            extras.extend(protocol[name])
    for function in runner.body:
        if not isinstance(function, ast.FunctionDef) or function.name not in (
                "load_sources", "source_paths", "source_inventory", "frozen_source_paths"):
            continue
        for node in ast.walk(function):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "update" and len(node.args) == 1
                    and isinstance(node.args[0], ast.GeneratorExp)):
                expression = node.args[0]
                if (isinstance(expression.elt, ast.BinOp) and isinstance(expression.elt.op, ast.Div)
                        and isinstance(expression.elt.left, ast.Name)
                        and expression.elt.left.id == "HERE" and len(expression.generators) == 1):
                    extras.extend(ast.literal_eval(expression.generators[0].iter))
    for name in extras:
        if not isinstance(name, str):
            raise ValueError("Frozen source declaration must contain paths")
        paths.add(name if name.startswith("research/") else experiment + "/" + name)
    if not 12 <= len(paths) <= 32:
        raise ValueError("Expected the twelve core scientific files plus bounded explicitly declared extras")
    return sorted(paths)


def verify_payload(payload, require_v2=True):
    """Check actual Git object linkage and all declared bytes before science imports."""
    commit = payload["source_commit"]
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("A full SHA1 Git commit identity is required")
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
            raise ValueError("Source is not in the actual frozen Git commit: " + name)
        sources[name] = body
    experiment = payload["experiment_path"]
    protocol_bytes = sources[experiment + "/PROTOCOL.json"]
    protocol = json.loads(protocol_bytes)
    expected = source_inventory(sources[payload["training_path"]],
                                sources[experiment + "/run_forecast.py"], protocol, experiment)
    if sorted(sources) != expected:
        raise ValueError("The exact frozen scientific source guard differs")
    expected_manifest = [{"path": name, "bytes": len(body), "sha256": sha256(body),
                          "git_blob": git_oid("blob", body)} for name, body in sorted(sources.items())]
    if payload["source_manifest"] != expected_manifest:
        raise ValueError("Source manifest differs from verified source bytes")
    if sha256(protocol_bytes) != payload["protocol_sha256"]:
        raise ValueError("Frozen protocol identity differs")
    if require_v2 and protocol["schema"] != "hcsn.unknown-state.prefix-forecast.v2":
        raise ValueError("New source capsules require reviewed protocol schema v2")
    arms = protocol["arms"]
    if (not isinstance(arms, list) or not {"nominal", "latent", "oracle"}.issubset(arms)
            or len(set(arms)) != len(arms) or len(protocol["initial_parameters"]) != 2):
        raise ValueError("All frozen arms and both starts must remain unchanged")
    mode = payload["mode"]
    if mode not in ("development", "qualification"):
        raise ValueError("Explicit development/qualification mode required")
    case = payload["case"]
    if (type(case["seed"]) is not int or case["seed"] not in protocol[mode + "_seeds"]
            or type(case["level"]) is not int
            or not 0 <= case["level"] < len(protocol["noise_standard_deviations"])
            or case["noise_std"] != protocol["noise_standard_deviations"][case["level"]]):
        raise ValueError("Case is not in the selected frozen mode's Cartesian product")
    runner = ast.parse(sources[experiment + "/run_forecast.py"].decode())
    functions = [node for node in runner.body
                 if isinstance(node, ast.FunctionDef) and node.name == "run_case"]
    if len(functions) != 1 or len(functions[0].args.args) != 7:
        raise ValueError("Expected the unchanged seven-argument run_case contract")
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
    receipt = {"schema": "hcsn.unknown-state.case-worker.v2",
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
        forbidden = ("run_forecast", "run_training", "latent_fit", "qvi_dynamic", "test_qvi_dynamic")
        if any(name in sys.modules for name in forbidden):
            raise ValueError("Research module was preloaded before fresh snapshot admission")
        sys.path[:0] = [str(root / payload["experiment_path"]),
                       str((root / payload["training_path"]).parent)]
        runner = importlib.import_module("run_forecast")
        training = importlib.import_module("run_training")
        fitting = importlib.import_module("latent_fit")
        layer, core = training.model.modules()
        reference = layer.reference()
        modules = (runner, training, fitting, training.model, sys.modules["test_qvi_dynamic"],
                   layer, core, reference, reference.positive_reference)
        check_modules(root, sources, modules)
        check_snapshot(root, sources)
        receipt.update(source_guard_validated=True, source_commit=payload["source_commit"],
            protocol_schema=protocol["schema"], case=payload["case"], mode=payload["mode"], protocol=protocol,
            python=sys.version, numpy=runner.np.__version__, scipy=runner.scipy.__version__,
            platform=platform.platform(), cpu_count=os.cpu_count(),
            admitted_research_modules=[str(Path(module.__file__).resolve().relative_to(root)) for module in modules],
            thread_environment={key: os.environ.get(key) for key in
                                ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")},
            cloud_git_reachability_checked=False,
            publication_evidence=payload["publication_evidence"])
        write_json(record / "environment_and_admission.json", receipt)
        signal.signal(signal.SIGTERM, interrupt)
        signal.signal(signal.SIGINT, interrupt)
        case = payload["case"]
        directory = record / ("seed%d_level%d" % (case["seed"], case["level"]))
        directory.mkdir(exist_ok=False)
        startup = time.monotonic() - parent_started
        receipt.update(startup_seconds_charged_per_arm=startup, science_call_started=True)
        write_json(record / "science_started.json",
                   {"case": case, "source_commit": payload["source_commit"],
                    "startup_seconds": startup, "automatic_retries": 0})
        before = time.monotonic()
        try:
            result = runner.run_case(training, fitting, protocol, case["seed"],
                                     case["level"], directory, startup)
        finally:
            receipt["run_case_elapsed_seconds"] = time.monotonic() - before
        receipt.update(run_case_returned=True, status="case_returned",
                       endpoint_pass_by_arm={name: result["methods"][name]["endpoint_pass"]
                                             for name in protocol["arms"]})
        runner.save_json(record / "summary.json",
                         {"cases": [result], "process_wall_seconds": time.monotonic() - parent_started,
                          "boundary": "through worker summary preparation; collection excluded"})
        check_snapshot(root, sources)
        check_modules(root, sources, modules)
        receipt["sources_unchanged_after_case"] = True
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
    stem = "unknown_state_%s_seed%d_level%d" % (payload["mode"], case["seed"], case["level"])
    archive, external_receipt = Path.cwd() / (stem + ".zip"), Path.cwd() / (stem + "_receipt.json")
    if archive.exists() or external_receipt.exists():
        raise FileExistsError("Declared create-only outputs already exist")
    owned = Path(tempfile.mkdtemp(prefix=stem + "_", dir=Path.cwd()))
    record = owned / "record"
    record.mkdir()
    receipt = {"schema": "hcsn.unknown-state.case-capsule-receipt.v2", "case": case,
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


def build(args):
    started = time.monotonic()
    repo, output = args.repo.resolve(), args.output.resolve()
    if output.exists():
        raise FileExistsError("Preparation output must be new")
    commit = args.source_commit
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("--source-commit must be a complete SHA")
    if not args.published_ref.startswith("refs/remotes/"):
        raise ValueError("--published-ref must identify a local remote-tracking ref")
    git(repo, "check-ref-format", args.published_ref)
    tip = git(repo, "rev-parse", "--verify", args.published_ref).decode().strip()
    git(repo, "merge-base", "--is-ancestor", commit, tip)
    if git(repo, "rev-parse", "--show-object-format").decode().strip() != "sha1":
        raise ValueError("Only the repository's 40-character Git object format is supported")
    training_bytes = git(repo, "show", commit + ":" + TRAINING)
    runner_bytes = git(repo, "show", commit + ":" + EXPERIMENT + "/run_forecast.py")
    protocol = json.loads(git(repo, "show", commit + ":" + EXPERIMENT + "/PROTOCOL.json"))
    if protocol["schema"] != SCHEMA and not args.preflight_only:
        raise ValueError("Protocol v1 is superseded: only --preflight-only is permitted; require final published v2 SHA")
    paths = source_inventory(training_bytes, runner_bytes, protocol, EXPERIMENT)
    sources = {name: git(repo, "show", commit + ":" + name) for name in paths}
    allowed_seeds, levels = protocol[args.mode + "_seeds"], protocol["noise_standard_deviations"]
    seeds = args.seed if args.seed is not None else allowed_seeds
    selected_levels = args.level if args.level is not None else list(range(len(levels)))
    if (not seeds or len(set(seeds)) != len(seeds) or any(seed not in allowed_seeds for seed in seeds)
            or not selected_levels or len(set(selected_levels)) != len(selected_levels)
            or any(not 0 <= level < len(levels) for level in selected_levels)):
        raise ValueError("Selected cases must be unique members of the chosen frozen mode")
    if not 1 <= args.supervisor_budget_seconds <= 540:
        raise ValueError("Supervisor budget must leave at least 60 seconds below the 600-second provider cap")
    prefixes = {""}
    for name in paths:
        parts = PurePosixPath(name).parts
        prefixes.update("/".join(parts[:index]) for index in range(1, len(parts)))
    trees = {}
    for prefix in sorted(prefixes):
        oid = git(repo, "rev-parse", commit + (":" + prefix if prefix else "^{tree}")).decode().strip()
        trees[oid] = base64.b64encode(git(repo, "cat-file", "tree", oid)).decode()
    proof = {"commit_base64": base64.b64encode(git(repo, "cat-file", "commit", commit)).decode(),
             "trees_base64": trees, "scope": "Actual commit and ancestor trees bind the complete frozen inventory; no cloud Git query."}
    manifest = [{"path": name, "bytes": len(body), "sha256": sha256(body), "git_blob": git_oid("blob", body)}
                for name, body in sorted(sources.items())]
    own_bytes = Path(__file__).read_bytes()
    own_tree = ast.parse(own_bytes.decode())
    guards = "\n\n".join(ast.get_source_segment(own_bytes.decode(), node) for node in own_tree.body
                        if isinstance(node, ast.FunctionDef)
                        and node.name in ("sha256", "git_oid", "tree_entries", "source_inventory", "verify_payload")) + "\n"
    worker_source = WORKER_IMPORTS + guards + WORKER_BODY
    compile(worker_source, "<isolated-worker>", "exec")
    publication = {"source_commit": commit, "local_remote_tracking_ref": args.published_ref,
                   "local_remote_tracking_tip": tip, "local_ancestry_check_passed": True,
                   "network_fetch_performed": False, "cloud_git_reachability_checked": False,
                   "scope": "Existing local remote-tracking evidence, not a fresh remote/provider reachability claim."}
    common = {"schema": "hcsn.unknown-state.case-capsule.v2", "source_commit": commit, "mode": args.mode,
        "experiment_path": EXPERIMENT, "training_path": TRAINING, "source_manifest": manifest,
        "files": {row["path"]: {**{field: row[field] for field in ("bytes", "sha256", "git_blob")},
                              "base64": base64.b64encode(sources[row["path"]]).decode()} for row in manifest},
        "git_proof": proof, "protocol_sha256": sha256(sources[EXPERIMENT + "/PROTOCOL.json"]),
        "generator_sha256": sha256(own_bytes), "publication_evidence": publication,
        "supervisor_budget_seconds": args.supervisor_budget_seconds, "collection_budget_bytes": 10485760}
    compiled, cases = [], []
    imports = "import ast,base64,hashlib,json,os,re,subprocess,sys,tempfile,time,traceback,zipfile,zlib\nfrom pathlib import Path,PurePosixPath\n"
    for seed in seeds:
        for level in selected_levels:
            noise = levels[level]
            payload = {**common, "case": {"seed": seed, "level": level, "noise_std": noise}}
            verified, verified_protocol = verify_payload(payload, require_v2=not args.preflight_only)
            if verified != sources:
                raise ValueError("Preflight source bytes differ")
            if verified_protocol != protocol:
                raise ValueError("Preflight protocol differs")
            raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
            encoded = base64.b64encode(zlib.compress(raw, 9)).decode()
            script = (imports
                      + "PAYLOAD_BASE64 = " + repr(encoded) + "\nPAYLOAD_SHA256 = " + repr(sha256(raw))
                      + "\nWORKER_SOURCE = " + repr(worker_source) + "\n" + guards + PARENT_BODY).encode()
            stem = "unknown_state_%s_seed%d_level%d" % (args.mode, seed, level)
            compile(script, stem + ".py", "exec")
            if len(script) > SOURCE_LIMIT:
                raise ValueError("Capsule exceeds the observed Colab source limit")
            compiled.append((stem + ".py", script))
            cases.append({"seed": seed, "level": level, "noise_std": noise,
                "capsule": stem + ".py", "bytes": len(script), "sha256": sha256(script),
                "payload_sha256": sha256(raw), "declared_artifacts": [stem + ".zip", stem + "_receipt.json"]})
    report = {"schema": "hcsn.unknown-state.capsule-preparation-manifest.v2",
        "preflight_only": args.preflight_only, "capsules_written": not args.preflight_only,
        "scientific_execution_authorized": False,
        "publication_gate": "Main agent must review and publish the final v2 source, generator and capsule manifest before any new scientific RNG.",
        "mode": args.mode, "selected_seeds": seeds, "selected_levels": selected_levels,
        "full_protocol_case_count": len(allowed_seeds) * len(levels),
        "case_selection_explicit": args.seed is not None or args.level is not None,
        "source_commit": commit, "protocol_schema": protocol["schema"], "protocol": protocol,
        "protocol_sha256": common["protocol_sha256"], "publication_evidence": publication,
        "generator_sha256": common["generator_sha256"], "worker_source_sha256": sha256(worker_source.encode()),
        "source_count": len(manifest), "source_manifest": manifest, "case_count": len(cases), "cases": cases,
        "preflight": {"git_object_linkage_verified": True, "all_declared_source_bytes_verified": True,
            "every_capsule_compiled": True, "isolated_worker_compiled": True,
            "capsules_executed": 0, "scientific_modules_imported": 0, "experimental_rng_calls": 0,
            "maximum_capsule_bytes": max(row["bytes"] for row in cases), "source_limit_bytes": SOURCE_LIMIT},
        "runtime": {"provider": "colab", "accelerator": "cpu", "provider_timeout_seconds": 600,
            "supervisor_budget_seconds": args.supervisor_budget_seconds, "automatic_retries": 0,
            "worker_python_flags": ["-I", "-B"], "fresh_source_tree_under_task_workspace": True,
            "source_inventory_unchanged": True, "complete_result_matrix_required_by_collector": True,
            "collection_max_bytes": common["collection_budget_bytes"],
            "archive_size_estimate": "Likely under 2 MiB per case; unmeasured because no capsule was executed.",
            "endpoint_failures_are_scientific_results": True, "missing_partial_counts_are_unknown": True,
            "provider_receipt_join_required": True},
        "prior_identity_policy": "No resume or automatic rerun. Interrupted d115 development completion remains unknown; this manifest does not resolve or replay it.",
        "preparation_wall_seconds_before_writes": time.monotonic() - started}
    output.mkdir(parents=True, exist_ok=False)
    if not args.preflight_only:
        for name, script in compiled:
            with (output / name).open("xb") as stream:
                stream.write(script)
    with (output / "manifest.json").open("x") as stream:
        stream.write(json.dumps(report, indent=2, allow_nan=False) + "\n")
    return {"manifest": str(output / "manifest.json"), "source_commit": commit,
            "preflight_only": args.preflight_only, "case_count": len(cases),
            "maximum_capsule_bytes": report["preflight"]["maximum_capsule_bytes"],
            "capsules_executed": 0, "experimental_rng_calls": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[4])
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--mode", choices=("development", "qualification"), required=True)
    parser.add_argument("--seed", type=int, action="append", help="Optional explicit subset of the frozen mode's seeds.")
    parser.add_argument("--level", type=int, action="append", help="Optional explicit subset of frozen level indices.")
    parser.add_argument("--published-ref", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--supervisor-budget-seconds", type=int, default=540)
    parser.add_argument("--preflight-only", action="store_true",
                        help="Validate and compile in memory; write only a draft manifest, never capsules.")
    args = parser.parse_args()
    print(json.dumps(build(args), indent=2))


if __name__ == "__main__":
    main()
