"""Source-verified bounded entry; scalar qualification only, no model or native call."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent


def source_check(path, expected_sha):
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= 65536:
        raise ValueError("bounded regular source freeze")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha:
        raise ValueError("source freeze identity")
    frozen = json.loads(raw)
    if len(frozen["files"]) != 6:
        raise ValueError("six frozen science source files required")
    observed = {}
    for name, expected in frozen["files"].items():
        if Path(name).name != name:
            raise ValueError("source basename")
        source = ROOT/name
        if source.is_symlink() or not source.is_file() or not 0 < source.stat().st_size <= 65536:
            raise ValueError("bounded source file")
        data = source.read_bytes()
        actual = dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
        if actual != expected:
            raise ValueError("source changed: "+name)
        observed[name] = actual
    return observed


def write_json(path, value):
    raw = (json.dumps(value,ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
    if len(raw) > 4*1024*1024:
        raise ValueError("bounded public JSON result")
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--source-freeze",type=Path,required=True)
    parser.add_argument("--freeze-sha256",required=True)
    parser.add_argument("--expected-torch-version",required=True)
    parser.add_argument("--expected-as-bytes",type=int,required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        raise ValueError("new output directory required")
    output.mkdir(parents=True,mode=0o700)
    began = time.monotonic()
    trace = ref_trace = None
    report = dict(schema="hepta.ndu-implicit-autograd-qualification.v2",stage="source_check",passed=False)
    try:
        before = source_check(args.source_freeze,args.freeze_sha256)
        write_json(output/"SOURCE_BEFORE.json",before)
        actual_as = resource.getrlimit(resource.RLIMIT_AS)
        if not 512*1024**2 <= args.expected_as_bytes <= 16*1024**3 or actual_as != (args.expected_as_bytes,args.expected_as_bytes):
            raise ValueError("inherit exact predeclared AS-only process limit")
        affinity = sorted(os.sched_getaffinity(0))
        if len(affinity) != 1:
            raise ValueError("one predeclared actual affinity CPU")
        sys.path.insert(0,str(ROOT))
        import torch
        if torch.__version__ != args.expected_torch_version:
            raise ValueError("runtime Torch version differs from frozen invocation")
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.manual_seed(2991)
        from implicit_ndu import Trace
        from decimal_reference import ReferenceTrace
        from qualification_checks import run_all
        from qualification_cases import GATES
        trace,ref_trace = Trace(),ReferenceTrace()
        environment = dict(python=sys.version,torch=str(torch.__version__),
            torch_git_version=torch.version.git_version,torch_build_config=torch.__config__.show(),
            affinity=affinity,process_rlimit_as=list(actual_as),
            torch_threads=torch.get_num_threads(),interop_threads=torch.get_num_interop_threads(),
            seed=2991,whole_tree_memory_limit_claim=False,
            external_timeout_requires_runtime_receipt=True,
            internal_acceptance_seconds=180.0)
        write_json(output/"ENVIRONMENT.json",environment)
        write_json(output/"GATES.json",GATES)
        def checkpoint(name,value):
            write_json(output/(name+".json"),value)
            if time.monotonic()-began > 180.0:
                raise TimeoutError("internal qualification acceptance deadline")
        run_all(report,trace,ref_trace,checkpoint)
        after = source_check(args.source_freeze,args.freeze_sha256)
        if after != before or time.monotonic()-began > 180.0:
            raise RuntimeError("source changed or internal acceptance deadline")
        write_json(output/"SOURCE_AFTER.json",after)
        report.update(elapsed_seconds=time.monotonic()-began,
            source_freeze_sha256=args.freeze_sha256,sources_unchanged=True,
            core_trace=list(trace.records),reference_trace=list(ref_trace.roots),
            environment=environment)
        write_json(output/"QUALIFICATION.json",report)
        print(json.dumps(dict(passed=True,elapsed_seconds=report["elapsed_seconds"],
            independent_reference_roots=len(ref_trace.roots),core_trace_records=len(trace.records),
            model_calls=0,native_calls=0,parameter_updates=0)))
        return 0
    except BaseException as error:
        report.update(passed=False,error_type=type(error).__name__,error=str(error)[:512],
            traceback=traceback.format_exc()[-4096:],elapsed_seconds=time.monotonic()-began,
            core_trace=[] if trace is None else list(trace.records),
            reference_trace=[] if ref_trace is None else list(ref_trace.roots),
            model_calls=0,native_calls=0,parameter_updates=0)
        try:
            report["sources_after_failure"] = source_check(args.source_freeze,args.freeze_sha256)
        except BaseException as source_error:
            report["source_after_error"] = type(source_error).__name__+": "+str(source_error)[:256]
        try:
            write_json(output/"FAILED.json",report)
        except BaseException as save_error:
            print("failure receipt error: "+type(save_error).__name__,file=sys.stderr)
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
