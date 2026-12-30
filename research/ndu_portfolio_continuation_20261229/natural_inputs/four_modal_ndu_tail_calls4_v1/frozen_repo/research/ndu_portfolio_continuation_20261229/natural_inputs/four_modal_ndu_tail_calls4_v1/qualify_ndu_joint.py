"""Bounded source-verified entry for three-launch Calls4 TAIL qualification."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import resource
import sys
import time
import traceback


def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("full", "crash", "resume"), required=True)
    for name in ("repo", "three-inputs", "video-inputs", "output", "source-freeze", "dependency-inputs"):
        parser.add_argument("--"+name, type=Path, required=True)
    for name in ("freeze-sha256", "dependency-inputs-sha256"):
        parser.add_argument("--"+name, required=True)
    parser.add_argument("--shared-output", type=Path)
    parser.add_argument("--request", type=Path)
    parser.add_argument("--request-sha256")
    parser.add_argument("--boundary-sha256")
    args = parser.parse_args()
    args.repo = args.repo.resolve(strict=True); args.output = args.output.resolve()
    if Path(__file__).resolve().parents[4] != args.repo:
        raise ValueError("entry must belong to the exact frozen repository layout")
    if args.mode != "full" and any(v is None for v in (args.shared_output, args.request, args.request_sha256)):
        raise ValueError("child mode requires an immutable original request")
    if args.mode == "resume" and args.boundary_sha256 is None:
        raise ValueError("resume requires the parent's exact committed-boundary digest")
    return args


def source_check(args):
    path = args.source_freeze
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= 131072:
        raise ValueError("bounded regular source freeze required")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.freeze_sha256:
        raise ValueError("source freeze identity differs")
    frozen = json.loads(raw)
    if not isinstance(frozen.get("files"), dict) or not 1 <= len(frozen["files"]) <= 64:
        raise ValueError("bounded complete frozen source set required")
    result = {}
    for name, expected in frozen["files"].items():
        relative = PurePosixPath(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("source path escapes the repository")
        actual = args.repo / str(relative)
        if actual.is_symlink() or args.repo not in actual.resolve().parents or not 0 < actual.stat().st_size <= 131072:
            raise ValueError("bounded regular frozen source required")
        content = actual.read_bytes()
        row = dict(bytes=len(content), sha256=hashlib.sha256(content).hexdigest())
        if row != expected:
            raise ValueError("frozen source changed: "+name)
        result[name] = row
    return result


def save_json(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()
    if len(raw) > 4*1024**2:
        raise ValueError("qualification JSON artifact bound")
    with os.fdopen(os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600), "wb") as handle:
        handle.write(raw); handle.flush(); os.fsync(handle.fileno())


def main():
    began = time.monotonic()
    args = arguments()
    if args.output.exists() and any(args.output.iterdir()):
        raise ValueError("qualification output must be new or empty")
    args.output.mkdir(parents=True, exist_ok=True, mode=0o700)
    evidence = None
    try:
        args.source_before = source_check(args)
        args.verify_sources = lambda:source_check(args)
        save_json(args.output/"SOURCE_BEFORE.json", args.source_before)
        if resource.getrlimit(resource.RLIMIT_AS) != (2*1024**3, 2*1024**3):
            raise ValueError("inherit the declared per-process 2 GiB AS hard limit")
        affinity = sorted(os.sched_getaffinity(0))
        if not 1 <= len(affinity) <= 2:
            raise ValueError("wrapper must bind one or two actual CPUs")
        natural = args.repo/"research/ndu_portfolio_continuation_20261229/natural_inputs"
        for folder in (args.repo, natural, natural/"forward_process_interface_v1", natural/"video_forward_owner_v1"):
            sys.path.insert(0, str(folder))
        import torch
        torch.set_num_threads(2); torch.set_num_interop_threads(1)
        args.rng_before = torch.get_rng_state().clone()
        args.deadline = began + 180.0
        args.resource_observation = dict(affinity=affinity, per_process_rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
            torch_threads=torch.get_num_threads(), interop_threads=torch.get_num_interop_threads())
        from four_modal_ndu_tail_calls4_v1.qualification_common import Evidence
        from four_modal_ndu_tail_calls4_v1.qualification_inputs import prerequisite_inputs
        evidence = Evidence(args.mode); evidence.deadline = args.deadline
        prerequisites = prerequisite_inputs(args)[2]
        save_json(args.output/"PREREQUISITES_BEFORE.json", prerequisites)
        if args.mode == "full":
            from four_modal_ndu_tail_calls4_v1.qualification_full import full
            result = full(args, evidence)
        else:
            from four_modal_ndu_tail_calls4_v1.qualification_child import crash, resume
            result = {"crash":crash, "resume":resume}[args.mode](args, evidence)
        if time.monotonic() >= args.deadline:
            raise TimeoutError("unchanged internal 180-second qualification deadline")
        after = source_check(args)
        if after != args.source_before or prerequisite_inputs(args)[2] != prerequisites:
            raise ValueError("source or original prerequisite changed during execution")
        save_json(args.output/"SOURCE_AFTER.json", after)
        receipt = dict(mode=args.mode, pid=os.getpid(), python=sys.version, torch=torch.__version__,
            **args.resource_observation, source_freeze_sha256=args.freeze_sha256,
            dependency_inputs_sha256=args.dependency_inputs_sha256, source_files=len(after),
            sources_unchanged=True, prerequisites_unchanged=True, training_updates=0,
            whole_tree_cgroup_limit_requires_external_runtime_receipt=True,
            elapsed_seconds=time.monotonic()-began,
            native_launches=result["native_launches"])
        save_json(args.output/"ENTRY_RECEIPT.json", receipt)
        if args.mode == "full":
            save_json(args.output/"QUALIFICATION.json", result)
        print(json.dumps(dict(mode=args.mode, execution_complete=True,
            core_functional_passed=result.get("core_functional_passed", result.get("passed")),
            tail_recovery_observed=result.get("tail_recovery_observed"),
            elapsed_seconds=receipt["elapsed_seconds"])))
        return 0
    except BaseException as error:
        failure = dict(mode=args.mode, pid=os.getpid(), error_type=type(error).__name__,
            error=str(error)[:512], traceback=traceback.format_exc()[-4096:],
            elapsed_seconds=time.monotonic()-began, execution_complete=False,
            core_functional_passed=False, whole_tree_quiescence_requires_outer_receipt=True)
        if evidence is not None:
            try:
                failure["context"] = evidence.capture()
            except BaseException as other:
                failure["context_error"] = type(other).__name__+": "+str(other)[:512]
            if evidence.owner is not None and evidence.run_ids:
                try:
                    from four_modal_ndu_tail_calls4_v1.qualification_common import snapshot_payloads
                    from qualification_helpers import private_torch_save
                    private_torch_save(args.output/"FAILED_LATEST_STATES.pt",
                        snapshot_payloads(evidence.owner, evidence.run_ids[-1]))
                    failure["latest_committed_tensor_evidence_preserved"] = True
                except BaseException as other:
                    failure["private_evidence_error"] = type(other).__name__+": "+str(other)[:512]
        try:
            save_json(args.output/"FAILED.json", failure)
        except BaseException as other:
            print("failure receipt write also failed: "+type(other).__name__, file=sys.stderr)
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
