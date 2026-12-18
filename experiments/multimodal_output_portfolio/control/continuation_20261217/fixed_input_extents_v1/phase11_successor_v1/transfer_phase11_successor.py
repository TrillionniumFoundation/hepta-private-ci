"""Explicit successor of one retired-unobserved phase; original history and cost remain unknown."""
import concurrent.futures as cf
import hashlib, json, os, re, resource, sys, threading, time, stat
from pathlib import Path

START = time.monotonic()
DEADLINE = START + 840
TASK = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-extents-20261218-v1")
SOURCE = TASK.parent / "ndu-fixed-input-phase11-successor-20261218-v1.py"
PRODUCER = TASK / "phase_01/source.original.py"
OUT = TASK / "phase_11_successor_01"
PRODUCER_SHA = "ab33cbccf1e908490afb08ef9d9ecf2b65c9ab50a39bf13a777bfbbaf8768bec"
PRODUCER_GIT = "c34e5632a15202da95986d1bd7819b5e8caa1271"
PLAN_SHA = "652f73071d5ccbef7c25dfeb73d7b272796e3e37f4c48a56163f2c3fb1c59a92"
PREFIX_SHA = "985d09aa489dcc983d0dffb9381b0a10300efd736878f00bd3e78fe91d0d6fe9"
OLD_JOB = "1a28ae04622-774e-650c"
OLD_DIGEST = "98d4bdf041a2cd7a74e08640ed9aa59df13addc903c0ab36e2a7462877441f31"
PINS = {"original_start":{"bytes":1635,"sha256":"78bf6a6183878d4d91a4525278890a0101e9b8f8ba0faf178e47417fc8a0d901","git_blob":"c59059a6d82a71e7c510870b7f2c913ee67bd157"},"retirement":{"bytes":1157,"sha256":"fd9e968b7ab3ab6e463ac6cb55761d356ccbe39bbea8011f59a90912a652a247","git_blob":"263d3b51b42f652b5aeb23443cea6b740faec85a"},"service_status":{"bytes":1516,"sha256":"8b4f5a551d795334638f6d01aaa26087cd82f0a884918bcb6992c016875478e0","git_blob":"fd26a7c0c6b575a761826f8a949f7eb0f3a287b0"},"old_output_observation":{"bytes":209,"sha256":"abdb163645402a754f43c3959d01938b9b1ea338308ecb9e42a4666d69437b53","git_blob":"8f5428cf92ff2800c0a7e7c6a5922d027e4fd452"},"original_request":{"bytes":235072,"sha256":"260a95029d760b586368c4d483e83c489c9fec2263ee81803fd6b4f9ae9b35e9","git_blob":"fc64926249346c8f2ef0e8aa666a4f66c2e9c79d"}}
N, C, CREATED = {}, {}, False
R = {"schema": "hepta.fixed-inputs.extent-phase-successor.v1", "superseding_attempt_id": "phase11_successor_01",
     "phase_index": 11, "collection": "epic16", "complete": False, "transfers": [], "heads": {},
     "network_retries": 0, "automatic_next_stage": False, "old_files_modified": False,
     "old_payload_read": False, "old_payload_reused": False, "original_request_replayed": False,
     "original_historical_execution_outcome": "unknown", "original_cost": None,
     "unknown_original_cost_not_counted_as_zero": True, "current_process_quiescence_verified": False,
     "full_model_verified": False, "all_epic16_verified": False,
     "model_loaded": False, "encoder_accepted": False, "science_executed": False}

def need(ok, code):
    if not ok:
        raise RuntimeError(code)

def encode(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=True, allow_nan=False)+"\n").encode()

def failure(exc):
    code = str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__
    return {"type": type(exc).__name__, "code": code if re.fullmatch("[A-Z0-9_]+", code) else "OPERATION_FAILED",
            "errno": getattr(exc, "errno", None)}

def frozen_producer():
    need(PRODUCER.resolve() == PRODUCER, "CANONICAL_PRODUCER")
    fd = os.open(PRODUCER, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == 19194, "PRODUCER_FILE")
        raw = os.read(fd, 32769)
        after = os.fstat(fd)
        fp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_mode, s.st_nlink)
        need(len(raw) == 19194 and hashlib.sha256(raw).hexdigest() == PRODUCER_SHA
             and fp(before) == fp(after) == fp(os.stat(PRODUCER, follow_symlinks=False)), "PRODUCER_ORIGINAL")
    finally:
        os.close(fd)
    namespace = {"__name__": "_frozen_extent_transport", "__file__": str(PRODUCER)}
    exec(compile(raw, str(PRODUCER), "exec"), namespace)
    namespace.update(START=START, DEADLINE=DEADLINE, TASK=TASK, OUT=OUT, R=R, CREATED=False,
                     META_BYTES=0, META_FILES={}, META_LOCK=threading.Lock())
    return namespace, raw


def main():
    global N, C, CREATED
    code = 1
    try:
        need(len(sys.argv) == 3 and all(re.fullmatch("[0-9a-f]{64}", x) for x in sys.argv[1:]), "BOUND_ARGUMENTS")
        need(sys.platform == "linux" and sys.version_info[:3] == (3, 12, 3)
             and sys.executable == "/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python",
             "FROZEN_PYTHON")
        need(TASK.resolve() == TASK and Path(__file__).absolute() == SOURCE, "CANONICAL_SOURCE")
        N, producer_raw = frozen_producer()
        C, helper_raw = N["frozen_helper"]()
        source_raw, _ = C["read_small"](SOURCE, 65536)
        need(hashlib.sha256(source_raw).hexdigest() == sys.argv[1], "SOURCE_SHA")
        raw = sys.stdin.buffer.read(65537)
        need(len(raw) <= 65536 and hashlib.sha256(raw).hexdigest() == sys.argv[2], "BINDING_SHA")
        b = json.loads(raw)
        names = ("original_start", "retirement", "service_status", "old_output_observation")
        need(set(b) == {"schema", "original_request_reference", "observations"}
             and b["schema"] == "hepta.fixed-inputs.phase-successor-binding.v1"
             and b["original_request_reference"] == PINS["original_request"]
             and set(b["observations"]) == set(names), "EXACT_SUCCESSOR_BINDING")
        originals = {}
        for name in names:
            body = b["observations"][name]
            need(type(body) is str and C["identity"](body.encode()) == PINS[name], "ORIGINAL_OBSERVATION_IDENTITY")
            originals[name+".original.json" if name != "old_output_observation" else name+".original.txt"] = body.encode()
        old = json.loads(b["observations"]["original_start"])["job"]
        fence = json.loads(b["observations"]["retirement"])
        service = json.loads(b["observations"]["service_status"])["services"]
        need(old["id"] == OLD_JOB and old["request_digest"] == OLD_DIGEST and old["launch_state"] == "launch_unknown"
             and old["args"][-3:] == [PLAN_SHA, "11", PREFIX_SHA] and old["args"][5] == PRODUCER_SHA,
             "EXACT_UNKNOWN_ORIGINAL_REQUEST")
        need(fence["job_id"] == OLD_JOB and fence["request_digest"] == OLD_DIGEST
             and fence["state"] == "retired_unobserved" and fence["future_original_launch_fenced"] is True
             and fence["original_request_must_not_be_replayed"] is True and fence["retirement_publication_confirmed"] is True
             and fence["historical_execution_outcome"] == "unknown"
             and fence["current_process_quiescence_verified"] is False, "FROZEN_FUTURE_LAUNCH_FENCE")
        need(len(service) == 1 and service[0]["name"] == "hepta-runtime-job-"+OLD_JOB
             and service[0]["resolution"] == "not_found" and service[0]["resolution_complete"] is True
             and len(service[0]["observations"]) == 2
             and {v["scope"] for v in service[0]["observations"]} == {"system", "user"}
             and all(v["observation_complete"] is True and v["properties"]["LoadState"] == "not-found"
                     and v["properties"]["ActiveState"] == "inactive" and v["properties"]["MainPID"] == "0"
                     for v in service[0]["observations"]), "LIMITED_ORIGINAL_UNIT_OBSERVATION")
        need(not os.path.lexists(TASK/"phase_11"), "ORIGINAL_OUTPUT_PRESENT_NO_SUCCESSOR")
        plan_path, prefix_path = TASK/"verify_01/plan.original.json", TASK/"verify_01/receipt.json"
        plan_raw, _ = C["read_small"](plan_path, 262144)
        prefix_raw, prefix_stat = C["read_small"](prefix_path, 65536)
        need(hashlib.sha256(plan_raw).hexdigest() == PLAN_SHA
             and hashlib.sha256(prefix_raw).hexdigest() == PREFIX_SHA, "EXACT_PLAN_AND_ACTUAL_PREFIX")
        plan, verification = json.loads(plan_raw), json.loads(prefix_raw)
        C["check_plan"](plan)
        phase = plan["phases"][10]
        by_id = {x["id"]: x for x in plan["extents"]}
        chosen = [by_id[k] for k in phase["extent_ids"]]
        need(phase["phase_index"] == 11 and phase["collection"] == "epic16"
             and phase["extent_ids"] == ["e%03d" % n for n in range(149, 165)]
             and len(chosen) == 16 and phase["conditional_head_objects"] == []
             and sum(x["bytes"] for x in chosen) == phase["body_bytes"] == 122711454,
             "STRICT_ORIGINAL_PHASE11_EXTENTS")
        need(verification["schema"] == "hepta.fixed-inputs.prefix-verification.v1"
             and verification["exit_code"] == 0 and verification["prefixes_verified"] is True
             and verification["source_unchanged"] is True and verification["source"]["sha256"] == N["HELPER_SHA"]
             and verification["source"]["git_blob"] == N["HELPER_GIT"]
             and verification["plan"]["sha256"] == PLAN_SHA, "PREFIX_VERIFICATION_BINDING")
        observed = {x["id"]: x for x in verification["prefixes"]}
        need(len(observed) == len(verification["prefixes"]) == 10, "TEN_PREFIX_OBSERVATIONS")
        for p in plan["prefixes"]:
            row = observed[p["id"]]
            need(row["verified"] is True and row["source_path"] == p["source_path"]
                 and row["read_bytes"] == row["expected_bytes"] == p["bytes"]
                 and row["observed_read_sha256"] == p["expected_sha256"]
                 and (p["expected_md5"] is None or row["observed_read_md5"] == p["expected_md5"]),
                 "EXACT_PREFIX_OBSERVATIONS")

        R.update(source=C["identity"](source_raw), producer=C["identity"](producer_raw),
            helper=C["identity"](helper_raw), plan=C["identity"](plan_raw),
            prefix_receipt=dict(C["identity"](prefix_raw), stat=prefix_stat), binding=C["identity"](raw),
            original_job_id=OLD_JOB, original_request_digest=OLD_DIGEST,
            original_request_reference=PINS["original_request"], original_observations={k: PINS[k] for k in names},
            original_request_reference_body_embedded=False, future_original_launch_fenced=True,
            old_output_absent_before_network=True, old_output_absence_is_not_historical_nonexecution=True,
            resources=C["resource_state"](plan), max_network_threads=2,
            requested_extent_ids=phase["extent_ids"], requested_body_bytes=phase["body_bytes"],
            additional_planned_body_bytes=phase["body_bytes"], normal_H_authentication_is_ROOT_precondition=True)
        os.umask(0o077)
        OUT.mkdir(mode=0o700)
        CREATED = N["CREATED"] = True
        for name in ("extents", "records"):
            (OUT/name).mkdir()
        originals.update({"source.original.py": source_raw, "producer.original.py": producer_raw,
            "helper.original.py": helper_raw, "plan.original.json": plan_raw,
            "prefix_receipt.original.json": prefix_raw, "binding.original.json": raw,
            "selected_phase.json": encode(phase), "original_request.reference.json": encode(PINS["original_request"])})
        for name, body in originals.items():
            N["save"](name, body)
        objects = {x["id"]: x for x in plan["objects"]}
        R["transfers"] = [dict(x, complete=False, attempted=False, written_bytes=0,
                              error={"code": "NOT_RETURNED"}) for x in chosen]
        positions = {x["id"]: i for i, x in enumerate(chosen)}
        with cf.ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(N["transfer"], spec, objects[spec["object_id"]], {}, C) for spec in chosen]
            for future in cf.as_completed(jobs):
                row = future.result()
                R["transfers"][positions[row["id"]]] = row
        R["successful_extent_ids"] = [x["id"] for x in R["transfers"] if x["complete"]]
        R["written_payload_bytes"] = sum(x["written_bytes"] for x in R["transfers"])
        for path, before in ((SOURCE, source_raw), (PRODUCER, producer_raw), (N["HELPER"], helper_raw),
                             (plan_path, plan_raw), (prefix_path, prefix_raw)):
            after, _ = C["read_small"](path, 262144)
            need(after == before, "FROZEN_INPUT_CHANGED")
        R["source_helper_prefix_receipt_unchanged"] = True
        R["old_output_absent_after_network"] = not os.path.lexists(TASK/"phase_11")
        need(R["old_output_absent_after_network"], "ORIGINAL_OUTPUT_APPEARED")
        R["resources_after"] = C["resource_state"](plan)
        need(R["resources_after"]["cgroup_membership"] == R["resources"]["cgroup_membership"], "CGROUP_CHANGED")
        N["checkpoint"]()
        R["complete"] = len(R["transfers"]) == 16 and all(x["complete"] for x in R["transfers"])
        code = 0 if R["complete"] else 2
    except BaseException as exc:
        R["complete"], R["error"], code = False, failure(exc), 1
    finally:
        usage = resource.getrusage(resource.RUSAGE_SELF)
        R.update(exit_code=code, elapsed_seconds=time.monotonic()-START,
            cpu_seconds=usage.ru_utime+usage.ru_stime, maxrss_bytes=usage.ru_maxrss*1024,
            metadata_reserved_bytes_before_receipt=N.get("META_BYTES", 0), outer_seconds_requested=900,
            shared_checkpoint_seconds=840, evidence=[dict(path=k, **v) for k, v in sorted(N.get("META_FILES", {}).items())])
        final = encode(R)
        need(len(final) <= 262144, "FINAL_RECEIPT_BOUND")
        if CREATED:
            try:
                N["save"]("receipt.json", final)
            except BaseException as exc:
                R.update(complete=False, exit_code=1, publication_error=failure(exc))
                final, code = encode(R), 1
                need(len(final) <= 262144, "FAILED_RECEIPT_BOUND")
        sys.stdout.buffer.write(final)
        sys.stdout.buffer.flush()
    return code

if __name__ == "__main__":
    raise SystemExit(main())
