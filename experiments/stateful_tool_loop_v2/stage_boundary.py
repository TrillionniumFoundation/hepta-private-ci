"""Three cold public-state handoffs over already archived tool observations."""

import argparse
import importlib
import io
import json
from pathlib import Path
import resource
import sys
import tarfile
import time
import traceback
import zipfile

from .child import ARTIFACT, read_entries
from .common import canonical, sha
from .public_process import copy_public, run_public, save_raw, validate_copy, write
from .stage_belief import WINDOW
from .stage_child import REQUEST, RESPONSE
from .stage_identity import FILES, ROOT, SCHEMA, identity


REPO = ROOT.parents[1]
ORIGINALS = REPO / "qualification/cell-continuation-20261208/stateful-tool-loop-v2"
PROTOCOL = "qualification/cell-continuation-20261208/stage-state-cold-v1/PROTOCOL.zh-CN.md"
CAPSULE_SHA = "3441e4771820f3eb1174d2ae0e3c1631840f28d870566f64783a08996e084e88"
ARCHIVE_SHA = "9d9396249211f43a241eacab91981c88fd71a5e3517268a638bb78fafb69b01e"
PRIOR_SHA = "1a8f51349d7171ba23ef486eee302dadb4e74734c5505de6a83a549c21c05361"
HOST_MODULES = ("argparse", "importlib", "io", "json", "os", "resource", "subprocess", "selectors",
    "signal", "threading", "fcntl", "select", "_posixsubprocess", "tarfile", "gzip", "zipfile",
    "zlib", "bz2", "_bz2", "lzma", "_lzma", "traceback", "time")


def implementation():
    paths = ["experiments/stateful_tool_loop_v2/"+name for name in FILES+("public_process.py", "stage_boundary.py")]+[PROTOCOL]
    sources, runtime = {}, {}
    for name in paths:
        path = REPO / name
        if path.is_symlink() or not path.resolve().is_relative_to(REPO):
            raise ValueError("source or protocol link/escape")
        sources[name] = sha(path.read_bytes())
    for name in HOST_MODULES:
        module = importlib.import_module(name)
        origin = module.__spec__.origin
        runtime[name] = dict(kind=origin) if origin in ("built-in", "frozen") else dict(kind="file", sha256=sha(Path(module.__file__).read_bytes()))
    return dict(schema="hepta.stage-state-boundary-implementation.v1", source_sha256=sources,
        public_identity=identity(), declared_host_modules=runtime,
        scope="declared source/interpreter/modules; not a complete OS or native custody identity")


def run(root):
    root.mkdir()
    wall, before = time.perf_counter(), resource.getrusage(resource.RUSAGE_CHILDREN)
    outcomes, gates, failure, plan_sha, frozen = [], {}, None, None, None
    try:
        (root / "inputs").mkdir()
        (root / "artifacts").mkdir()
        frozen = implementation()
        capsule = (ORIGINALS / "PUBLIC-ORIGINALS-v2.json").read_bytes()
        archive = (ORIGINALS / "execution-v1-full.tar.gz").read_bytes()
        if sha(capsule) != CAPSULE_SHA or sha(archive) != ARCHIVE_SHA:
            raise ValueError("old complete originals changed")
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as source:
            prior_raw = source.extractfile("artifacts/ARTIFACT-09.json").read()
        if sha(prior_raw) != PRIOR_SHA:
            raise ValueError("actual old nine-source Artifact changed")
        entries, prior = json.loads(capsule)["entries"], json.loads(prior_raw)
        bodies, manifest = read_entries(entries, 14)
        if len(bodies) != 14 or set(prior["checkpoint"]["sources"]) != {b.decode("ascii") for b in bodies[:9]}:
            raise ValueError("complete historical public inputs do not match the old Artifact")
        windows = [dict(schema=WINDOW, public_body_sha256=[sha(bodies[i]) for i in indices])
            for indices in ((4, 5, 6), (9, 10, 11))]
        save_raw(root / "inputs/PUBLIC-ORIGINALS.json", capsule)
        save_raw(root / "inputs/ARTIFACT-09.json", prior_raw)
        public_identity = copy_public(root / "public-code", SCHEMA)
        source_zip = io.BytesIO()
        with zipfile.ZipFile(source_zip, "w", compression=zipfile.ZIP_DEFLATED) as saved:
            for name, digest in sorted(frozen["source_sha256"].items()):
                content = (REPO / name).read_bytes()
                if sha(content) != digest:
                    raise ValueError("frozen pipeline source changed before launch")
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                saved.writestr(info, content)
        source_zip_sha = save_raw(root / "FROZEN-SOURCES.zip", source_zip.getvalue())
        if public_identity != frozen["public_identity"] or implementation() != frozen:
            raise ValueError("implementation changed before original allocation")
        plan = dict(schema="hepta.stage-state-cold-plan.v1", implementation=frozen,
            public_capsule_sha256=CAPSULE_SHA, original_archive_sha256=ARCHIVE_SHA,
            original_artifact_sha256=PRIOR_SHA, public_source_manifest=manifest, stage_windows=windows,
            frozen_source_archive_sha256=source_zip_sha,
            allocation=[dict(worker=1, mode="migrate", source_count=9, window_count=1, prior="original-Artifact09"),
                dict(worker=2, mode="continue", source_count=14, window_count=2, prior="worker-1-complete-Artifact"),
                dict(worker=3, mode="restore", source_count=14, window_count=2, prior="worker-2-complete-Artifact")],
            expected_functional_facts=[5, 6, 6], expected_mappings=[24, 24, 24], expected_arithmetic=[104, 152, 80],
            maximum_new_child_processes=3, timeout_seconds_per_child=30, retry_on_failure=False,
            actual_tool_dispatch_budget=0, neural_forward_budget=0, independent_science_n=0,
            provenance="historical externally audited public sources; no new native custody or fresh observations")
        plan_sha = write(root / "PLAN.json", plan)
        prior_path = root / "inputs/ARTIFACT-09.json"
        prior_sha = PRIOR_SHA
        for slot in plan["allocation"]:
            original_prior = prior_path.read_bytes()
            if sha(original_prior) != prior_sha:
                raise ValueError("persisted complete Artifact handoff changed")
            prior = json.loads(original_prior)
            request_windows = windows[:slot["window_count"]] if slot["mode"] != "restore" else prior["checkpoint"]["stage_windows"]
            payload = dict(schema=REQUEST, operation_id=f"stage_cold_v1_worker_{slot['worker']}", mode=slot["mode"],
                expected_identity=public_identity, prior_artifact=prior, prior_artifact_sha256=prior_sha,
                sources=entries[:slot["source_count"]], stage_windows=request_windows)
            folder = root / f"worker-{slot['worker']:02}"
            value, record = run_public(folder, root / "public-code", payload)
            artifact = value["artifact"]
            encoded = (canonical(artifact)+"\n").encode()
            if (value["schema"] != RESPONSE or value["mode"] != slot["mode"] or value["prior_artifact_sha256"] != prior_sha
                    or artifact["schema"] != ARTIFACT or artifact["identity"] != public_identity
                    or value["artifact_sha256"] != sha(encoded) or value["artifact_bytes"] != len(encoded)
                    or value["actual_source_read_manifest"] != manifest[:slot["source_count"]]
                    or value["actual_window_read_manifest"] != [dict(descriptor=w, descriptor_sha256=sha(canonical(w).encode())) for w in request_windows]):
                raise ValueError("complete response, source reads or Artifact bytes failed exact handoff join")
            prior_path = root / f"artifacts/ARTIFACT-worker-{slot['worker']:02}.json"
            prior_sha = save_raw(prior_path, encoded)
            handoff = dict(worker=slot["worker"], child_pid=record["pid"], request_sha256=value["request_sha256"],
                prior_artifact_sha256=value["prior_artifact_sha256"], artifact_sha256=prior_sha, artifact_bytes=len(encoded),
                native_authority=False, adoption_status="NO_ADOPTION")
            write(root / f"artifacts/HANDOFF-worker-{slot['worker']:02}.json", handoff)
            outcomes.append(value)
        states = [o["artifact"]["checkpoint"] for o in outcomes]
        processes = [json.loads(p.read_bytes()) for p in sorted(root.glob("worker-*/PROCESS.json"))]
        gates = dict(exactly_three_fresh_completed_children=len(processes) == 3
                and len({p["pid"] for p in processes}) == 3
                and all(p["response_status"] == "COMPLETED" for p in processes),
            complete_source_counts=[len(s["sources"]) for s in states] == [9, 14, 14],
            complete_window_counts=[len(s["stage_windows"]) for s in states] == [1, 2, 2],
            complete_source_sets=[set(s["sources"]) for s in states]
                == [{b.decode("ascii") for b in bodies[:n]} for n in (9, 14, 14)],
            exact_support_counts=[s["derived"]["functional_facts"] for s in states] == [5, 6, 6],
            same_four_identified_token_mappings=all(s["derived"]["contexts"][0]["identified_token_mappings"] == 4 for s in states),
            same_twenty_four_mappings=[s["derived"]["contexts"][0]["compatible_bijections"] for s in states] == [24, 24, 24],
            full_source_handoff=[o["prior_source_copies"] for o in outcomes] == [9, 9, 14],
            exact_restored_artifact=outcomes[1]["artifact_sha256"] == outcomes[2]["artifact_sha256"]
                and outcomes[1]["artifact"] == outcomes[2]["artifact"],
            full_derivation_counts=[o["checkpoint_recomputations"] for o in outcomes] == [2, 2, 1],
            full_arithmetic_costs=[o["arithmetic_function_evaluations"] for o in outcomes] == [104, 152, 80],
            no_rejected_windows=all(not s["derived"]["rejected_stage_windows"] for s in states),
            no_native_authority=all(o["native_authority"] is False and o["qualified_risk"] is None
                and o["adoption_status"] == "NO_ADOPTION" for o in outcomes),
            original_sources_unchanged=sha((ORIGINALS / "PUBLIC-ORIGINALS-v2.json").read_bytes()) == CAPSULE_SHA
                and sha((ORIGINALS / "execution-v1-full.tar.gz").read_bytes()) == ARCHIVE_SHA,
            source_runtime_unchanged=implementation() == frozen)
        validate_copy(root / "public-code", public_identity)
    except Exception as error:
        failure = dict(error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    records = [json.loads(p.read_bytes()) for p in sorted(root.glob("worker-*/PROCESS.json"))]
    child_cpu = after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime
    root_cpu = time.process_time()
    result = dict(schema="hepta.stage-state-cold-result.v1", status="BOUNDARY_PASS" if failure is None and gates and all(gates.values()) else "FAILED",
        plan_sha256=plan_sha, failure=failure, gates=gates, child_processes=records,
        actual_stdin_attempts=len(list(root.glob("worker-*/STDIN.bin"))), actual_child_processes=sum(p["pid"] is not None for p in records),
        actual_completed_children=sum(p["response_status"] == "COMPLETED" for p in records),
        actual_unknown_or_failed_children=sum(p["response_status"] != "COMPLETED" for p in records),
        public_source_body_copies=sum(len(o["actual_source_read_manifest"]) for o in outcomes),
        prior_source_body_copies=sum(o["prior_source_copies"] for o in outcomes),
        arithmetic_function_evaluations=sum(o["arithmetic_function_evaluations"] for o in outcomes),
        enumeration_nodes=sum(o["enumeration_nodes"] for o in outcomes),
        child_internal_cpu_seconds=sum(o["process_cpu_seconds"] for o in outcomes),
        root_cpu_seconds_at_accounting_point=root_cpu, complete_reaped_child_cpu_seconds=child_cpu,
        total_observed_cpu_seconds=root_cpu+child_cpu, wall_seconds=time.perf_counter()-wall,
        cost_scope="root CPU includes imports through this accounting point; child CPU covers all three complete processes, not just internal timers; final report write excluded",
        actual_tool_dispatches=0, neural_forwards=0, new_heldout_allocations=0, independent_science_n=0,
        new_mapping_information=0, goal_labels_created=0, native_authority=False, qualified_risk=None,
        adoption_status="NO_ADOPTION", same_update_algorithm_available_to_strong_ordinary=True)
    write(root / "RESULT.json", result)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.root)
    sys.stdout.write(canonical(result)+"\n")
    return 0 if result["status"] == "BOUNDARY_PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
