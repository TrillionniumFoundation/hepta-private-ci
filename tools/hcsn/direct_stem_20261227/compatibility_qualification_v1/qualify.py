"""Fresh-process entry for the fixed direct-stem compatibility qualification."""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

PACKAGE = "tools.hcsn.direct_stem_20261227.compatibility_qualification_v1"
AS_LIMIT = 16 << 30


def bounded_bytes(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 4 << 20:
        raise ValueError("bounded source file")
    with path.open("rb") as stream:
        raw = stream.read((4 << 20) + 1)
    if len(raw) > 4 << 20:
        raise ValueError("source exceeds size bound")
    return raw


def sources(args):
    root = Path(args.repo).resolve()
    path = Path(args.source_freeze)
    data = bounded_bytes(path)
    if hashlib.sha256(data).hexdigest() != args.freeze_sha:
        raise ValueError("source freeze SHA")
    rows = json.loads(data)["sources"]
    if not 1 <= len(rows) <= 64:
        raise ValueError("source count")
    result, seen = [], set()
    for row in rows:
        rel = Path(row["canonical_path"])
        if rel.is_absolute() or ".." in rel.parts or str(rel) in seen:
            raise ValueError("source path")
        seen.add(str(rel))
        target = root / rel
        if target.is_symlink() or not target.resolve().is_relative_to(root):
            raise ValueError("source link/path")
        raw = bounded_bytes(target)
        if len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError("source byte mismatch: " + str(rel))
        result.append(dict(path=str(rel), bytes=len(raw), sha256=row["sha256"]))
    expected = root / Path(*PACKAGE.split(".")) / "qualify.py"
    if Path(__file__).resolve() != expected:
        raise ValueError("entry is outside admitted source repository")
    return result


def resources():
    own = resource.getrusage(resource.RUSAGE_SELF)
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    return dict(affinity=sorted(os.sched_getaffinity(0)),
                rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
                self_peak_rss_bytes=own.ru_maxrss*1024,
                children_peak_rss_bytes=children.ru_maxrss*1024,
                self_cpu_seconds=own.ru_utime+own.ru_stime,
                children_cpu_seconds=children.ru_utime+children.ru_stime,
                aggregate_cgroup_enforcement=None, outer_memory_request=None,
                scope="Per-process observations; aggregate enforcement requires external receipt.")


def admitted_module_paths(repo):
    root = Path(repo).resolve()
    rows = []
    for name, module in sorted(sys.modules.items()):
        if name.startswith(("tools.hcsn.direct_stem_20261227", "tools.hcsn.foundation_20261227")):
            filename = getattr(module, "__file__", None)
            if filename is not None:
                path = Path(filename).resolve()
                if not path.is_relative_to(root):
                    raise ValueError("imported module outside source repository: " + name)
                rows.append(dict(module=name, path=str(path.relative_to(root))))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", required=True, choices=("full", "resume"))
    parser.add_argument("--repo", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--source-freeze", required=True)
    parser.add_argument("--freeze-sha", required=True)
    parser.add_argument("--request")
    parser.add_argument("--request-sha")
    parser.add_argument("--legacy-manifest")
    parser.add_argument("--legacy-manifest-sha")
    args = parser.parse_args()
    started = time.monotonic()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    evidence, original = None, None
    report = dict(schema="hepta.direct-stem.compatibility-entry.v1", mode=args.mode,
                  pid=os.getpid(), passed=False, status="started")
    try:
        if sys.flags.optimize != 0:
            raise ValueError("qualification requires optimization disabled")
        if (args.request is None) != (args.request_sha is None):
            raise ValueError("request identity pair")
        if (args.legacy_manifest is None) != (args.legacy_manifest_sha is None):
            raise ValueError("historical manifest identity pair")
        if args.mode == "resume" and (args.request is None or args.legacy_manifest is not None):
            raise ValueError("resume input contract")
        if args.mode == "full" and args.request is not None:
            raise ValueError("full input contract")
        available = sorted(os.sched_getaffinity(0))
        os.sched_setaffinity(0, {available[0]})
        soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        if (soft != resource.RLIM_INFINITY and soft < AS_LIMIT or
                hard != resource.RLIM_INFINITY and hard < AS_LIMIT):
            raise ValueError("inherited AS budget is below the declared profile")
        resource.setrlimit(resource.RLIMIT_AS, (AS_LIMIT, AS_LIMIT))
        for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
            os.environ[name] = "1"
        os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
        report["sources_before"] = sources(args)
        sys.path.insert(0, str(Path(args.repo).resolve()))
        io_module = importlib.import_module(PACKAGE + ".evidence")
        evidence = io_module.Evidence(output, started)
        checks = importlib.import_module(PACKAGE + ".model_checks")
        report["environment"] = checks.configure()
        stage = importlib.import_module(PACKAGE + (".full" if args.mode == "full" else ".resume"))
        report["module_paths_before"] = admitted_module_paths(args.repo)
        evidence.remaining()
        report["result"] = stage.run(args, evidence)
        report["sources_after"] = sources(args)
        if report["sources_before"] != report["sources_after"]:
            raise ValueError("source bytes changed")
        report["module_paths_after"] = admitted_module_paths(args.repo)
        evidence.remaining()
        report.update(passed=True, status="completed")
    except BaseException as error:
        original = error
        report.update(status="failed", error=dict(type=type(error).__name__,
                      message=str(error)[:1024], traceback=traceback.format_exc()[-8192:]))
        try:
            report["sources_after_failure"] = sources(args)
        except BaseException as secondary:
            report["source_readback_error"] = repr(secondary)[:1024]
    finally:
        report["elapsed_seconds"] = time.monotonic()-started
        try:
            report["resources"] = resources()
            report["evidence"] = evidence.state() if evidence is not None else None
        except BaseException as metadata_error:
            report["final_metadata_error"] = repr(metadata_error)[:1024]
            if original is None:
                original = metadata_error
                report.update(passed=False, status="failed")
        try:
            data = (json.dumps(report, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
            with (output/"QUALIFICATION.json").open("xb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
        except BaseException as saving_error:
            print("Final evidence save failed: "+repr(saving_error), file=sys.stderr)
            if original is None:
                raise
    if original is not None:
        raise original
    print(json.dumps(dict(passed=True, mode=args.mode, output=str(output))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
