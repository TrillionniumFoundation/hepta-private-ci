"""One arm child. Root's paired supervisor is the only planned caller."""
from pathlib import Path
import argparse
import json
import resource
import signal
import sys
import time
import traceback
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hl_contract as C
from hl_io import Writer, read, load_pin, copy_sources, source_map, durable_directory
from hl_admission import admit_source, environment, configure, loaded_files


def main(a):
    started = time.monotonic(); output = Path(a.output)
    durable_directory(output); writer = Writer(output)
    resource.setrlimit(resource.RLIMIT_CPU, C.MATH_CPU)
    resource.setrlimit(resource.RLIMIT_AS, (C.CHILD_AS, C.CHILD_AS))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (C.ARM_ARCHIVE_CAP, C.ARM_ARCHIVE_CAP))
    def alarm(_s, _f): raise TimeoutError("Fixed1100s arm math, no retry or adaptive step")
    signal.signal(signal.SIGALRM, alarm); signal.alarm(C.MATH_WALL)
    store = None; clients = []; result = None; primary = None; cleanup = []; final_retention = None
    source_before = None
    try:
        admitted = admit_source(a.root, a.source_sha, a.binding, a.binding_sha)
        env = environment(a.root)
        source_before = copy_sources(a.root, a.source_sha, writer)
        writer.save("ADMISSION.json", admitted); writer.save("ENVIRONMENT_BEFORE.json", env)
        writer.save("SOURCE_BEFORE.json", source_before)
        joint_export = None
        if a.arm == "direct":
            raw, export_pin = read(a.joint_export, C.FILE_CAP)
            if export_pin["sha256"] != a.joint_export_sha: raise ValueError("Exact same Joint frozen definition")
            proof_raw, proof_pin = read(a.joint_readback, C.FILE_CAP)
            if proof_pin["sha256"] != a.joint_readback_sha: raise ValueError("Exact Joint all-return readback")
            proof = json.loads(proof_raw)
            if (proof.get("passed") is not True or proof["arm"] != "joint"
                    or proof["source_manifest_sha256"] != a.source_sha
                    or proof["run_identity"] != a.binding_sha
                    or proof["math_passed"] is not True or proof["all_typed_graphs_validated"] is not True
                    or proof["files"]["FROZEN_LOWER_EXPORT.json"] != export_pin):
                raise ValueError("Complete actual successful Joint return, independent all-graph readback and immutable definition")
            joint_export = json.loads(raw)
            writer.raw("JOINT_DEFINITION_RECEIVED.original.json", raw)
            writer.raw("JOINT_READBACK_RECEIVED.original.json", proof_raw)
        configure(a.root)
        from hl_retention import Retention
        import hl_arm
        store = Retention(output / "evidence", run_identity=a.binding_sha, arm=a.arm)
        writer.save("LOADED_FILES_BEFORE.json", loaded_files())
        result = hl_arm.run(a.root, a.source_sha, a.arm, store, writer, env,
                           joint_export=joint_export, client_slot=clients)
    except BaseException as exc:
        primary = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
        for client in clients:
            if not client.closed:
                try: client.abort()
                except BaseException as abort_error: cleanup.append({"stage": "native_abort", "error": repr(abort_error)})
        if store is not None:
            try: store.snapshot("paired.outer.failed_prefix", {"primary": primary, "counts": store.counts()})
            except BaseException as keep_error: cleanup.append({"stage": "prefix_retention", "error": repr(keep_error)})
    signal.alarm(30)
    try:
        if store is not None: final_retention = store.finish()
    except BaseException as exc: cleanup.append({"stage": "retention_finish", "error": repr(exc)})
    try:
        after = source_map(a.root, a.source_sha)
        writer.save("SOURCE_AFTER.json", after)
        if source_before is not None and source_before != after: raise ValueError("Original source changed")
        writer.save("LOADED_FILES_AFTER.json", loaded_files())
    except BaseException as exc: cleanup.append({"stage": "source_after", "error": repr(exc)})
    passed = primary is None and not cleanup and result is not None and result.get("passed") is True
    process = {"schema": "ndu.mm4.hard-lower.arm-process.v1", "arm": a.arm, "math_passed": passed,
        "primary_error": primary, "cleanup_errors": cleanup, "retention": final_retention,
        "source_manifest_sha256": a.source_sha, "run_identity": a.binding_sha,
        "wall_seconds": time.monotonic() - started,
        "resource_self": list(resource.getrusage(resource.RUSAGE_SELF)),
        "resource_native_children": list(resource.getrusage(resource.RUSAGE_CHILDREN)),
        "archive_and_whole_graph_readback_are_still_separate": True, "no_retry": True}
    writer.save("PROCESS.json", process)
    signal.alarm(0)
    print(json.dumps({"arm": a.arm, "math_passed": passed, "output": str(output),
                      "primary_error": primary, "cleanup_errors": cleanup}, sort_keys=True), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("root", "source-sha", "binding", "binding-sha", "output", "arm"):
        p.add_argument("--" + name, required=True)
    for name in ("joint-export", "joint-export-sha", "joint-readback", "joint-readback-sha"):
        p.add_argument("--" + name)
    args = p.parse_args()
    if args.arm not in C.ARMS: raise ValueError("Fixed two arms")
    raise SystemExit(main(args))
