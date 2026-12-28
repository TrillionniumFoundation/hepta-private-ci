"""Explicit isolated direct borrowed-byte build, then one collected child."""
from pathlib import Path
import argparse
import hashlib
import json
import resource
import sys
import time
from collector import Collector, write_bytes, write_json


def sha(data):
    return hashlib.sha256(data).hexdigest()


def child_limits():
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,(10,10))
    resource.setrlimit(resource.RLIMIT_AS,(1 << 30,1 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE,(32 << 20,32 << 20))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root",required=True)
    parser.add_argument("--output",required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    source_root = Path(args.source_root).resolve()
    run = Path(args.output)
    run.mkdir(parents=True,exist_ok=False)
    freeze = json.loads((root/"freeze_v2.json").read_text())
    for name,spec in freeze["files"].items():
        raw = (root/name).read_bytes()
        if sha(raw)!=spec["sha256"] or len(raw)!=spec["bytes"]:
            raise ValueError("Frozen input changed: "+name)
    identity = json.loads((root/"compiler_identity.json").read_text())
    for name,spec in identity["modules"].items():
        if sha((source_root/"hepta"/name).read_bytes()) != spec["sha256"]:
            raise ValueError("Compiler module differs: "+name)
    sys.path.insert(0,str(source_root))
    from hepta.hia_program import verify_program
    from hepta import hia_program_native as native
    if Path(native.__file__).resolve() != source_root/"hepta/hia_program_native.py":
        raise ValueError("Imported different compiler location")
    before = native._implementation_hash()
    if before != identity["implementation_sha256"]:
        raise ValueError("Compiler implementation differs from preflight")
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    started = time.perf_counter_ns()
    raw_core = (root/"core.json").read_bytes()
    program = verify_program(json.loads(raw_core))
    write_bytes(run/"canonical_core.json",program.canonical_bytes)
    manifest = json.loads((root/"borrowed_exports.json").read_text())
    exports = tuple((name,extent) for name,extent in manifest["exports"])
    image = native.emit_program_machine(program,foreign_buffer_exports=exports)
    if set(image.exports) != {"q24_dot_partial","finalize_bounded_wide"}:
        raise ValueError("Unexpected public entries")
    write_bytes(run/"q24_dot.o",image.object_bytes)
    commands = []
    receipt = native.compile_program_machine(image,program=program,output=run/"q24_dot.so",
                    linker="ld",command_log=commands,timeout_seconds=30)
    receipt["commands"] = commands
    receipt["raw_core_sha256"] = sha(raw_core)
    receipt["freeze_sha256"] = sha((root/"freeze_v2.json").read_bytes())
    receipt["prepare_verify_emit_link_ns"] = time.perf_counter_ns()-started
    write_json(run/"build.json",receipt)
    print(json.dumps({"phase":"native_emitted_not_executed","artifact_sha256":receipt["artifact_sha256"],
                      "implementation_sha256":receipt["implementation_sha256"]}),flush=True)
    c = Collector(run/"collected")
    def validate(stdout,stderr):
        rows = [json.loads(line) for line in stdout.read_bytes().splitlines()]
        if not rows or rows[-1].get("kind")!="summary":
            raise ValueError("Missing terminal native summary")
        summary = rows[-1]
        if len(rows)-1 != summary["case_count"] or summary["case_count"]!=1039:
            raise ValueError("Wrong full execution denominator")
        return {"passed":summary["all_passed"] is True,"summary":summary,
                "raw_stderr_bytes":stderr.stat().st_size}
    result = c.run("native",[sys.executable,"-B",str(root/"verify_native_v2.py"),
                            "--root",str(root),"--run",str(run)],
                   timeout=30,preexec_fn=child_limits,validate=validate)
    campaign = c.finish("One actual isolated native borrowed-byte kernel qualification; unchanged production configuration")
    after = native._implementation_hash()
    for name,spec in freeze["files"].items():
        if sha((root/name).read_bytes())!=spec["sha256"]:
            raise ValueError("Frozen input changed during execution: "+name)
    observed_rows = []
    malformed_lines = 0
    for line in (run/"collected/native/stdout.bin").read_bytes().splitlines():
        try:
            row = json.loads(line)
        except (ValueError, UnicodeDecodeError):
            malformed_lines += 1
            continue
        if isinstance(row,dict) and row.get("kind") in ("dot","finalize"):
            observed_rows.append(row)
    observed_count = len(observed_rows) if observed_rows else None
    observation_complete = bool(result["passed"] and observed_count==1039 and malformed_lines==0)
    final = {"schema":"pft-hia-dot-build-and-run-v2","all_passed":observation_complete and before==after,
             "implementation_before":before,"implementation_after":after,
             "artifact_sha256":receipt["artifact_sha256"],"core_sha256":receipt["core_sha256"],
             "expected_native_case_count":1039,"observed_native_case_count":observed_count,
             "native_observation_complete":observation_complete,"malformed_output_lines":malformed_lines,
             "collector_case_count":campaign["case_count"],
             "post_import_wall_ns":time.perf_counter_ns()-started,
             "wall_scope":"after compiler import and source identity check; includes verify, emit, link, native child and evidence handling",
             "source_commit":identity["source_commit"],
             "service_scalar_profile_used_for_borrowed_emission":False}
    write_json(run/"summary.json",final)
    print(json.dumps(final,sort_keys=True),flush=True)
    return 0 if final["all_passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
