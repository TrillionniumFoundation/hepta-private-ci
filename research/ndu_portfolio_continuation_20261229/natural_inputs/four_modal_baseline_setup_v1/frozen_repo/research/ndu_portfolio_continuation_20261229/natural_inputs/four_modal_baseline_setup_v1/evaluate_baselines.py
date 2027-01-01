"""Source-verified bounded entry for a separate fixed-baseline comparison."""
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
    parser.add_argument("--mode",choices=("full","baseline"),required=True)
    for name in ("repo","three-inputs","video-inputs","output","source-freeze","actual-inputs"):
        parser.add_argument("--"+name,type=Path,required=True)
    for name in ("freeze-sha256","actual-inputs-sha256"):
        parser.add_argument("--"+name,required=True)
    parser.add_argument("--policy"); parser.add_argument("--problem-digest")
    args = parser.parse_args()
    args.repo,args.output = args.repo.resolve(strict=True),args.output.resolve()
    if Path(__file__).resolve().parents[4] != args.repo:
        raise ValueError("entry must be in the frozen canonical repository layout")
    if args.mode == "baseline" and (args.policy is None or args.problem_digest is None):
        raise ValueError("independent baseline needs its predeclared policy and common problem")
    if args.mode == "full" and (args.policy is not None or args.problem_digest is not None):
        raise ValueError("full stage cannot select a favorable policy subset")
    return args


def source_check(args):
    path = args.source_freeze
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= 131072:
        raise ValueError("bounded exact source freeze")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.freeze_sha256:
        raise ValueError("source freeze changed")
    frozen = json.loads(raw)
    if type(frozen.get("files")) is not dict or not 58 <= len(frozen["files"]) <= 128:
        raise ValueError("complete original sources and separate comparison implementation")
    result = {}
    for name,expected in frozen["files"].items():
        relative = PurePosixPath(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("frozen relative source path")
        file = args.repo/str(relative)
        if file.is_symlink() or args.repo not in file.resolve().parents or not 0 < file.stat().st_size <= 131072:
            raise ValueError("bounded regular source inside this repository")
        content = file.read_bytes()
        row = dict(bytes=len(content),sha256=hashlib.sha256(content).hexdigest())
        if row != expected:
            raise ValueError("frozen source differs: "+name)
        result[name] = row
    return result


def save(path, value):
    raw = (json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
    if len(raw) > 16*1024**2:
        raise ValueError("bounded actual report; original private evidence is separate")
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb") as handle:
        handle.write(raw); handle.flush(); os.fsync(handle.fileno())


def main():
    began = time.monotonic()
    args = arguments()
    if args.output.exists() and any(args.output.iterdir()):
        raise ValueError("comparison output must be new or empty; no overwrite/retry")
    args.output.mkdir(parents=True,exist_ok=True,mode=0o700)
    evidence = None
    try:
        mark = time.monotonic()
        before = source_check(args)
        host_times = dict(source_check_before_seconds=time.monotonic()-mark)
        save(args.output/"SOURCE_BEFORE.json",before)
        if resource.getrlimit(resource.RLIMIT_AS) != (2147483648,2147483648):
            raise ValueError("inherit declared per-process 2 GiB AS hard limit")
        affinity = sorted(os.sched_getaffinity(0))
        if not 1 <= len(affinity) <= 2:
            raise ValueError("inherit at most two actual CPUs")
        natural = args.repo/"research/ndu_portfolio_continuation_20261229/natural_inputs"
        for folder in (args.repo,natural,natural/"forward_process_interface_v1",natural/"video_forward_owner_v1"):
            sys.path.insert(0,str(folder))
        import torch
        torch.set_num_threads(2); torch.set_num_interop_threads(1)
        args.rng_before = torch.get_rng_state().clone()
        args.deadline = began+(540 if args.mode == "full" else 40)
        from four_modal_baseline_setup_v1.inputs import verify, environment_match
        from four_modal_baseline_setup_v1.physical_checks import Evidence
        mark = time.monotonic()
        paths,identities,parsed = verify(args.actual_inputs,args.actual_inputs_sha256)
        host_times["actual_input_verification_before_seconds"] = time.monotonic()-mark
        environment = environment_match(parsed["a_entry"],parsed["a_environment"],torch,sys.version)
        save(args.output/"ACTUAL_INPUTS_BEFORE.json",identities)
        save(args.output/"ENVIRONMENT_MATCH.json",environment)
        evidence = Evidence(args.mode)
        if args.mode == "full":
            from four_modal_baseline_setup_v1.evaluation_full import full
            result = full(args,paths,identities,parsed,evidence)
        else:
            from four_modal_baseline_setup_v1.baseline_worker import run_one
            result = run_one(args,parsed,identities,evidence)
        if time.monotonic() >= args.deadline:
            raise TimeoutError("predeclared complete stage deadline")
        mark = time.monotonic()
        after = source_check(args)
        host_times["source_check_after_seconds"] = time.monotonic()-mark
        mark = time.monotonic()
        inputs_after = verify(args.actual_inputs,args.actual_inputs_sha256)[1]
        host_times["actual_input_verification_after_seconds"] = time.monotonic()-mark
        if after != before or inputs_after != identities:
            raise ValueError("scientific source or actual input artifacts changed")
        if not torch.equal(args.rng_before,torch.get_rng_state()):
            raise ValueError("model-local generator must not alter the global RNG")
        save(args.output/"SOURCE_AFTER.json",before)
        save(args.output/"ENTRY_RECEIPT.json",dict(mode=args.mode,pid=os.getpid(),python=sys.version,
            torch=str(torch.__version__),environment_match=environment,affinity=affinity,
            per_process_rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),torch_threads=torch.get_num_threads(),
            interop_threads=torch.get_num_interop_threads(),source_freeze_sha256=args.freeze_sha256,
            actual_inputs_sha256=args.actual_inputs_sha256,sources_unchanged=True,inputs_unchanged=True,
            elapsed_seconds=time.monotonic()-began,host_observed_times=host_times,training_updates=0,
            aggregate_2gib_and_whole_tree_quiescence_require_outer_receipt=True))
        save(args.output/("QUALIFICATION.json" if args.mode == "full" else "RESULT.json"),result)
        print(json.dumps(dict(mode=args.mode,passed=True,elapsed_seconds=time.monotonic()-began)))
        return 0
    except BaseException as error:
        failure = dict(schema="hepta.four-baseline-execution-failure.v1",mode=args.mode,
            pid=os.getpid(),passed=False,error_type=type(error).__name__,error=str(error)[:1024],
            traceback=traceback.format_exc()[-8192:],elapsed_seconds=time.monotonic()-began,
            whole_tree_quiescence_requires_outer_receipt=True,unknown_full_value=None)
        if evidence is not None:
            try:
                failure["context"] = evidence.capture()
            except BaseException as other:
                failure["context_error"] = type(other).__name__+": "+str(other)[:512]
            if evidence.controller is not None:
                try:
                    from four_modal_joint_v1.qualification_common import snapshot_payloads
                    from qualification_helpers import private_torch_save
                    controller = evidence.controller
                    private_torch_save(args.output/"FAILED_LATEST_STATES.pt",
                        snapshot_payloads(controller.joint.owner,controller.joint.frontier.run_id))
                    failure["latest_committed_states_preserved"] = True
                except BaseException as other:
                    failure["private_evidence_error"] = type(other).__name__+": "+str(other)[:512]
        try:
            save(args.output/"FAILED.json",failure)
        except BaseException as other:
            print("failure evidence also failed: "+type(other).__name__,file=sys.stderr)
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
