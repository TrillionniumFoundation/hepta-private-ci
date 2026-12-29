"""Execute only the unchanged conditional comparison against frozen actual inputs."""
import base64
import datetime
import hashlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback
import zipfile


def identity(path):
    data = path.read_bytes()
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n")


def write_exact(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def unchanged(entries):
    failures = []
    for path, expected in entries.items():
        try:
            if identity(Path(path)) != expected:
                failures.append(dict(path=path, reason="identity changed"))
        except OSError as error:
            failures.append(dict(path=path, reason=str(error)))
    return not failures, failures


def main():
    root = Path(__file__).resolve().parent
    payload = json.loads((root / "work" / "TRANSPORT_INPUT.json").read_text())
    science = root / "work" / "science_repo"
    inputs = root / "work" / "inputs"
    run = root / "run1"
    run.mkdir(exist_ok=False)
    originals = {}
    staged = {}
    receipt = dict(
        schema="hepta.conditional-comparison-execution.v1",
        started_at=utc(),
        provider="ROG isolated CPU",
        scientific_command_started=False,
        execution_complete=False,
        source_ref=payload["source_ref"],
        published_replay_ref=payload["published_replay_ref"],
        training_steps=0,
        actor_parameters_updated=0,
        new_replay_calls=0,
        new_qualification_runs=0,
        new_dp_searches=0,
    )
    started = time.perf_counter()
    try:
        verified_replay_artifacts = []
        for item in payload["published_replay_artifacts"]:
            data = (base64.b64decode(item["content"], validate=True)
                    if item["encoding"] == "base64" else item["content"].encode("utf-8"))
            actual = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
            if actual != item["expected"]:
                raise ValueError("published replay artifact mismatch: " + item["path"])
            git_blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
            if git_blob != item["git_blob_sha"]:
                raise ValueError("published replay Git object mismatch: " + item["path"])
            verified_replay_artifacts.append(dict(path=item["path"], git_blob_sha=git_blob, **actual))
        for path, expected in payload["original_replay_files"].items():
            actual = identity(Path(path))
            if actual != expected:
                raise ValueError("original ROG replay artifact mismatch: " + path)
            originals[path] = actual
        save_json(root / "REPLAY_INPUT_VERIFICATION.json", dict(
            fixed_commit=payload["published_replay_ref"],
            entries=verified_replay_artifacts,
            original_rog_replay_files=payload["original_replay_files"],
            scientific_reruns=0,
        ))
        for item in payload["source_files"]:
            data = item["text"].encode("utf-8")
            actual_git = hashlib.sha1(
                b"blob " + str(len(data)).encode() + b"\0" + data
            ).hexdigest()
            if actual_git != item["git_blob_sha"]:
                raise ValueError("source Git object mismatch: " + item["path"])
            path = science / item["path"]
            write_exact(path, data)
            staged[str(path)] = identity(path)
        package = "experiments/multimodal_output_portfolio/"
        conditional = science / package / "conditional_ndu_control_20261229"
        freeze_path = conditional / "SOURCE_FREEZE.json"
        freeze = json.loads(freeze_path.read_text())
        freeze_sha = identity(freeze_path)["sha256"]
        if freeze_sha != "09b7548a4f91ec9cb556973c24aaa4bee686862799bf2f4ee0f49c43a75f3ed7":
            raise ValueError("conditional freeze identity changed")
        for name, expected in freeze["scientific_sources"].items():
            if identity(science / name)["sha256"] != expected:
                raise ValueError("frozen scientific source mismatch: " + name)
        protocol = json.loads((conditional / "PRE_RUN_PROTOCOL.json").read_text())
        artifact_root = inputs / "actor"
        for name, expected in protocol["actor_artifacts"].items():
            original = Path(payload["actor_root"]) / name
            data = original.read_bytes()
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError("original actor artifact mismatch: " + name)
            originals[str(original)] = dict(bytes=len(data), sha256=expected)
            copied = artifact_root / name
            write_exact(copied, data)
            staged[str(copied)] = identity(copied)
        for name in ("QUALIFICATION.json", "REPLAY_QUALIFICATION.json"):
            item = payload["reports"][name]
            data = item["text"].encode("utf-8")
            if hashlib.sha256(data).hexdigest() != item["sha256"]:
                raise ValueError("published report identity mismatch: " + name)
            copied = inputs / name
            write_exact(copied, data)
            staged[str(copied)] = identity(copied)
        qualification = json.loads((inputs / "QUALIFICATION.json").read_text())
        replay = json.loads((inputs / "REPLAY_QUALIFICATION.json").read_text())
        if not qualification["all_passed"] or qualification["source_freeze_sha256"] != freeze_sha:
            raise ValueError("exact prior conditional qualification required")
        expected_replay_inputs = {
            Path(name).name: digest
            for name, digest in protocol["actor_artifacts"].items()
            if Path(name).name not in ("ASSESSMENT.json", "SCORED_POLICIES.npz")
        }
        if (
            not replay["all_passed"]
            or replay["replayed_policies"] != 296
            or replay["training_steps"] != 0
            or replay["actor_parameters_updated"] != 0
            or replay["source_sha256"] != protocol["replay_sources"]
            or replay["upstream_sha256"] != protocol["replay_upstream"]
            or replay["input_sha256"] != expected_replay_inputs
        ):
            raise ValueError("published actual replay does not satisfy frozen admission")
        versions = {name: importlib.metadata.version(name) for name in ("numpy", "scipy")}
        origins = {name: importlib.util.find_spec(name).origin for name in versions}
        dependency_records = {}
        for name in versions:
            distribution = importlib.metadata.distribution(name)
            for filename in distribution.files or ():
                if str(filename).endswith(".dist-info/RECORD"):
                    path = Path(distribution.locate_file(filename))
                    dependency_records[str(path)] = identity(path)
        available_cpus = sorted(os.sched_getaffinity(0))
        cpu = available_cpus[0]
        budget = protocol["resources"]["comparison"]
        if budget != dict(cpu_threads=1, memory_bytes=536870912, timeout_seconds=60):
            raise ValueError("comparison resource contract changed")
        command = [
            sys.executable, "-B", "-m",
            "experiments.multimodal_output_portfolio.conditional_ndu_control_20261229.compare",
            "--artifact-root", str(artifact_root),
            "--replay-report", str(inputs / "REPLAY_QUALIFICATION.json"),
            "--qualification-report", str(inputs / "QUALIFICATION.json"),
            "--output-dir", str(run / "comparison"),
        ]
        save_json(root / "RESOURCE_OBSERVATION.json", payload["resource_observation"])
        save_json(root / "PRIOR_PREFLIGHT_FAILURE.json", payload["prior_preflight_failure"])
        pre_run = dict(
            schema="hepta.conditional-comparison-pre-run-freeze.v1",
            frozen_at=utc(),
            scientific_command_started=False,
            source_ref=payload["source_ref"],
            published_replay_ref=payload["published_replay_ref"],
            conditional_source_freeze_sha256=freeze_sha,
            frozen_scientific_source_count=len(freeze["scientific_sources"]),
            staged_source_and_input_identities=staged,
            original_actor_artifacts=originals,
            runner=identity(Path(__file__)),
            command=command,
            cwd=str(science),
            resource_budget=budget,
            selected_cpu=cpu,
            thread_environment={key: os.environ[key] for key in payload["thread_keys"]},
            python=sys.version,
            executable=sys.executable,
            package_versions=versions,
            package_origins=origins,
            distribution_record_identities=dependency_records,
            dependency_scope="Versions/origins and RECORD identities; not a full installed-tree verification.",
            published_replay_reused=True,
            prior_qualification_reused=True,
            old_integer_oracle_values_decoded=False,
            statement="Original NPZ files copied byte-for-byte; no checkpoint reconstructed.",
        )
        save_json(root / "PRE_RUN.json", pre_run)
        receipt["pre_run_sha256"] = identity(root / "PRE_RUN.json")["sha256"]
        receipt["command"] = command
        receipt["cwd"] = str(science)
        receipt["package_versions"] = versions
        receipt["package_origins"] = origins
        receipt["resource_budget"] = budget
        os.sched_setaffinity(0, {cpu})
        resource.setrlimit(resource.RLIMIT_AS, (budget["memory_bytes"], budget["memory_bytes"]))
        receipt["enforced_cpu_affinity"] = sorted(os.sched_getaffinity(0))
        receipt["enforced_address_space_bytes"] = list(resource.getrlimit(resource.RLIMIT_AS))
        before = time.perf_counter()
        receipt["scientific_command_started"] = True
        with (run / "compare.stdout.log").open("xb") as stdout:
            with (run / "compare.stderr.log").open("xb") as stderr:
                try:
                    completed = subprocess.run(
                        command, cwd=science, env=os.environ.copy(),
                        stdout=stdout, stderr=stderr,
                        timeout=budget["timeout_seconds"], check=False,
                    )
                    receipt["exit_code"] = completed.returncode
                    receipt["timed_out"] = False
                except subprocess.TimeoutExpired:
                    receipt["exit_code"] = 124
                    receipt["timed_out"] = True
        receipt["scientific_process_seconds"] = time.perf_counter() - before
        receipt["peak_child_rss_kib"] = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        report_path = run / "comparison" / "COMPARISON.json"
        if report_path.is_file():
            report = json.loads(report_path.read_text())
            receipt["comparison_report"] = identity(report_path)
            receipt["comparison_flags"] = {
                key: report.get(key) for key in (
                    "execution_complete", "conditional_target_passed",
                    "slsqp_target_passed", "diagnostic_identities_passed",
                    "train_value_replay_passed", "grid_bounds_passed",
                )
            }
            receipt["execution_complete"] = bool(report.get("execution_complete"))
        receipt["process_passed"] = receipt["exit_code"] == 0 and not receipt["timed_out"]
    except Exception:
        receipt["failure"] = traceback.format_exc()
    finally:
        receipt["elapsed_seconds"] = time.perf_counter() - started
        receipt["finished_at"] = utc()
        receipt["originals_unchanged"], receipt["original_identity_failures"] = unchanged(originals)
        receipt["staged_sources_and_inputs_unchanged"], receipt["staged_identity_failures"] = unchanged(staged)
        save_json(run / "RUN_RECEIPT.json", receipt)
        public_paths = [Path(__file__), root / "BOOTSTRAP.py"]
        public_paths += [root / name for name in (
            "PRE_RUN.json", "RESOURCE_OBSERVATION.json", "PRIOR_PREFLIGHT_FAILURE.json",
            "REPLAY_INPUT_VERIFICATION.json",
        ) if (root / name).is_file()]
        public_paths += sorted(path for path in run.rglob("*") if path.is_file())
        manifest = dict(
            schema="hepta.conditional-comparison-output-manifest.v1",
            entries=[dict(path=str(p.relative_to(root)), **identity(p)) for p in public_paths],
            source_or_old_evidence_modified=not (
                receipt["originals_unchanged"] and receipt["staged_sources_and_inputs_unchanged"]
            ),
            fresh_training=False,
            fresh_replay=False,
            fresh_qualification=False,
            only_new_scientific_entry="conditional_ndu_control_20261229.compare",
            private_staging_and_original_checkpoints_excluded_from_archive=True,
        )
        save_json(root / "OUTPUT_MANIFEST.json", manifest)
        archive = root / "conditional_comparison_results_v1.zip"
        with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED) as bundle:
            for path in public_paths + [root / "OUTPUT_MANIFEST.json"]:
                bundle.write(path, str(path.relative_to(root)))
        summary = dict(receipt=receipt, manifest=identity(root / "OUTPUT_MANIFEST.json"),
                       archive=dict(path=str(archive), **identity(archive)))
        save_json(root / "SUMMARY.json", summary)
        print(json.dumps(summary, ensure_ascii=False), flush=True)
    if not receipt.get("process_passed", False):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
