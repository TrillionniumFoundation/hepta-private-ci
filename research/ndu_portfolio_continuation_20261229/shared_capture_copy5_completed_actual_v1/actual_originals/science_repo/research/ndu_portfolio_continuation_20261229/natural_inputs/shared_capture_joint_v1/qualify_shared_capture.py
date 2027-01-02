"""Source-bound three-process qualification of one derived image/video capture."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import sys
import time
import traceback

RAW_FILES = ("image.derived.u8", "video.context.u8")
INPUT_FILES = ("ORIGINAL_THREE_INPUT_MANIFEST.json", "VIDEO_INPUT_MANIFEST.json", "video.pt",
    "video.context.u8", "SEALED_SELECTION.json", "DATA_MANIFEST.json", "image.pt",
    "image.config.json", "image.derived.u8", "CONTEXT_MANIFEST.json")


def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("full", "crash", "resume"), required=True)
    for name in ("repo", "inputs", "output", "source-freeze"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("freeze-sha256", "input-manifest-sha256"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--shared-output", type=Path)
    parser.add_argument("--request", type=Path)
    parser.add_argument("--request-sha256")
    args = parser.parse_args()
    args.repo, args.inputs = args.repo.resolve(strict=True), args.inputs.resolve(strict=True)
    args.output = args.output.resolve()
    if Path(__file__).resolve().parents[4] != args.repo:
        raise ValueError("entry must come from its frozen repository layout")
    if args.mode != "full" and any(x is None for x in (args.shared_output, args.request, args.request_sha256)):
        raise ValueError("child mode requires its complete immutable request")
    return args


def exact_file(path, maximum):
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= maximum:
        raise ValueError("bounded regular exact input required: " + path.name)
    raw = path.read_bytes()
    return raw, dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def source_check(args):
    raw, row = exact_file(args.source_freeze, 131072)
    if row["sha256"] != args.freeze_sha256:
        raise ValueError("source freeze identity differs")
    frozen = json.loads(raw)
    if not isinstance(frozen.get("files"), dict) or not 1 <= len(frozen["files"]) <= 64:
        raise ValueError("bounded frozen source set required")
    observed = {}
    for name, expected in frozen["files"].items():
        relative = PurePosixPath(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("source path escapes the repository")
        actual = args.repo / str(relative)
        if args.repo not in actual.resolve().parents:
            raise ValueError("source resolution escapes the repository")
        content, row = exact_file(actual, 131072)
        if row != expected:
            raise ValueError("frozen source changed: " + name)
        observed[name] = row
    return observed


def input_check(args):
    raw, row = exact_file(args.inputs / "INPUT_MANIFEST.json", 32768)
    if row["sha256"] != args.input_manifest_sha256:
        raise ValueError("prepared input manifest identity")
    manifest = json.loads(raw)
    if set(manifest.get("files", {})) != set(INPUT_FILES):
        raise ValueError("exact ten prepared source-view artifacts required")
    observed = {"INPUT_MANIFEST.json": row}
    absent = []
    for name in INPUT_FILES:
        path = args.inputs / name
        if args.mode == "resume" and name in RAW_FILES:
            if path.exists() or path.is_symlink():
                raise ValueError("fresh process has an original raw view")
            absent.append(name)
        else:
            content, row = exact_file(path, 4 * 1024 * 1024)
            if row != manifest["files"][name]:
                raise ValueError("prepared input bytes differ: " + name)
            observed[name] = row
    return dict(files=observed, raw_views_absent=sorted(absent),
        file_hash_IO_is_not_counted_as_model_raw_loader_calls=True)


def bounded_json(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError("qualification JSON artifact cap")
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def resource_observation():
    result = dict(requested_H_memory_max_bytes=2147483648,
        per_process_AS_is_not_an_aggregate_limit=True, aggregate_enforcement_established=False)
    try:
        rows = [row.split("::", 1)[1] for row in Path("/proc/self/cgroup").read_text().splitlines() if row.startswith("0::")]
        if len(rows) == 1:
            path = Path("/sys/fs/cgroup") / rows[0].lstrip("/")
            result["observed_current_cgroup"] = dict(path=str(path),
                memory_max=(path / "memory.max").read_text().strip(),
                own_pid_present=str(os.getpid()) in (path / "cgroup.procs").read_text().split())
    except (OSError, ValueError) as error:
        result["observation_error"] = dict(type=type(error).__name__, error=str(error)[:512])
    return result


def main():
    started = time.monotonic()
    args = arguments()
    os.umask(0o077)
    if args.output.exists() and any(args.output.iterdir()):
        raise ValueError("qualification output must be new or empty")
    args.output.mkdir(parents=True, mode=0o700, exist_ok=True)
    evidence = None
    signal.signal(signal.SIGALRM, lambda signum, frame: (_ for _ in ()).throw(
        TimeoutError("fixed shared-capture internal deadline")))
    signal.alarm(180)
    try:
        before = source_check(args)
        inputs_before = input_check(args)
        bounded_json(args.output / "SOURCE_BEFORE.json", before)
        bounded_json(args.output / "INPUT_BEFORE.json", inputs_before)
        if resource.getrlimit(resource.RLIMIT_AS) != (16 * 1024**3, 16 * 1024**3):
            raise ValueError("inherit the fixed per-process AS16GiB before Torch")
        affinity = sorted(os.sched_getaffinity(0))
        if len(affinity) != 1:
            raise ValueError("the wrapper must bind exactly one observed CPU")
        natural = args.repo / "research/ndu_portfolio_continuation_20261229/natural_inputs"
        for folder in (args.repo, natural, natural / "forward_process_interface_v1", natural / "video_forward_owner_v1"):
            sys.path.insert(0, str(folder))
        import torch
        if str(torch.__version__) != "2.9.1+cpu" or torch.version.cuda is not None:
            raise ValueError("unchanged qualified Torch2.9.1+cpu environment")
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        args.rng_before = torch.get_rng_state().clone()
        args.deadline = started + 180.0
        from shared_capture_joint_v1.qualification_common import Evidence
        evidence = Evidence(args.mode)
        evidence.deadline = args.deadline
        if args.mode == "full":
            from shared_capture_joint_v1.qualification_full import full
            result = full(args, evidence)
        else:
            from shared_capture_joint_v1.qualification_child import crash, resume
            result = {"crash": crash, "resume": resume}[args.mode](args, evidence)
        if time.monotonic() > args.deadline:
            raise TimeoutError("the fixed complete qualification cap expired")
        if evidence.meter is not None:
            evidence.meter.close()
        after, inputs_after = source_check(args), input_check(args)
        if before != after or inputs_before != inputs_after:
            raise ValueError("source or prepared inputs changed during qualification")
        bounded_json(args.output / "SOURCE_AFTER.json", after)
        bounded_json(args.output / "INPUT_AFTER.json", inputs_after)
        receipt = dict(mode=args.mode, pid=os.getpid(), python=sys.version, torch=str(torch.__version__),
            torch_git=torch.version.git_version, torch_build=torch.__config__.show(),
            affinity=affinity, torch_threads=torch.get_num_threads(), interop_threads=torch.get_num_interop_threads(),
            per_process_rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
            resource_observation=resource_observation(), internal_seconds=180,
            scientific_tree_seconds=240, external_H_seconds=600,
            source_freeze_sha256=args.freeze_sha256, source_files=len(before), sources_unchanged=True,
            input_manifest_sha256=args.input_manifest_sha256, inputs_unchanged=True,
            elapsed_seconds=time.monotonic() - started, native_invocations=0, training_updates=0)
        bounded_json(args.output / "ENTRY_RECEIPT.json", receipt)
        if args.mode == "full":
            bounded_json(args.output / "QUALIFICATION.json", result)
        print(json.dumps(dict(mode=args.mode, passed=True, elapsed_seconds=receipt["elapsed_seconds"])))
        return 0
    except BaseException as error:
        failure = dict(mode=args.mode, pid=os.getpid(), error_type=type(error).__name__,
            error=str(error)[:512], traceback=traceback.format_exc()[-4096:], elapsed_seconds=time.monotonic() - started)
        if evidence is not None:
            try:
                failure["context"] = evidence.capture()
            except BaseException as capture_error:
                failure["context_error"] = type(capture_error).__name__ + ": " + str(capture_error)[:512]
            if evidence.owner is not None and evidence.run_ids:
                try:
                    from shared_capture_joint_v1.qualification_common import snapshot_payloads
                    from qualification_helpers import private_torch_save
                    payloads = snapshot_payloads(evidence.owner, evidence.run_ids[-1])
                    private_torch_save(args.output / "FAILED_LATEST_STATES.pt", payloads)
                    failure["latest_committed_tensor_evidence_preserved"] = True
                except BaseException as save_error:
                    failure["private_evidence_error"] = type(save_error).__name__ + ": " + str(save_error)[:512]
        try:
            bounded_json(args.output / "FAILED.json", failure)
        except BaseException as save_error:
            print("failure receipt write also failed: " + type(save_error).__name__, file=sys.stderr)
        traceback.print_exc()
        return 1
    finally:
        signal.alarm(0)
        if evidence is not None and evidence.meter is not None:
            try:
                evidence.meter.close()
            except BaseException as cleanup_error:
                print("meter cleanup also failed: " + type(cleanup_error).__name__, file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
