"""One explicit full re-acquisition of failed e052; original phase and partial stay unchanged."""
import hashlib, json, os, re, resource, stat, sys, threading, time
from pathlib import Path

START = time.monotonic()
DEADLINE = START + 840
TASK = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-extents-20261218-v1")
SOURCE = TASK.parent / "ndu-fixed-input-e052-recovery-20261218-v1.py"
PRODUCER = TASK / "phase_01/source.original.py"
OUT = TASK / "recovery_e052_01"
PRODUCER_SHA = "ab33cbccf1e908490afb08ef9d9ecf2b65c9ab50a39bf13a777bfbbaf8768bec"
PRODUCER_GIT = "c34e5632a15202da95986d1bd7819b5e8caa1271"
PLAN_SHA = "652f73071d5ccbef7c25dfeb73d7b272796e3e37f4c48a56163f2c3fb1c59a92"
PREFIX_SHA = "985d09aa489dcc983d0dffb9381b0a10300efd736878f00bd3e78fe91d0d6fe9"
FAILED_SHA = "3669d01d4da5388c1c2bd4defbbaa6ea336a3652e8d151f60e88df9deab8b00c"
CREATED = False
N, C = {}, {}
R = {"schema": "hepta.fixed-inputs.extent-recovery.v1", "recovery_id": "e052_01", "complete": False,
     "original_phase_index": 4, "recovery_extent_id": "e052", "heads": {}, "transfers": [],
     "additional_planned_body_bytes": 8388608, "network_retries": 0, "automatic_next_stage": False,
     "old_partial_read": False, "old_partial_reused": False, "old_files_modified": False,
     "original_plan_unchanged": True, "full_model_verified": False, "all_epic16_verified": False,
     "model_loaded": False, "encoder_accepted": False, "science_executed": False}

def need(ok, code):
    if not ok:
        raise RuntimeError(code)

def failure(exc):
    code = str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__
    return {"type": type(exc).__name__, "code": code if re.fullmatch("[A-Z0-9_]+", code) else "OPERATION_FAILED",
            "errno": getattr(exc, "errno", None)}

def encode(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=True, allow_nan=False)+"\n").encode()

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
        source_raw, _ = C["read_small"](SOURCE, 32768)
        need(hashlib.sha256(source_raw).hexdigest() == sys.argv[1], "SOURCE_SHA")
        raw = sys.stdin.buffer.read(16385)
        need(len(raw) <= 16384 and hashlib.sha256(raw).hexdigest() == sys.argv[2], "BINDING_SHA")
        b = json.loads(raw)
        need(set(b) == {"schema", "failed_status_original", "failed_receipt"}
             and b["schema"] == "hepta.fixed-inputs.e052-recovery-binding.v1", "BINDING_SCHEMA")
        status_raw = b["failed_status_original"].encode()
        need(C["identity"](status_raw)["git_blob"] == "4cc2d15961151aea4ff1517a108fbb1873466d6b", "ACTUAL_FAILED_H_RAW")
        status = json.loads(status_raw)
        need(status["job_id"] == "1a28aa50ba7-774e-6349" and status["state"] == "failed"
             and status["exit_code"] == 2 and status["timed_out"] is False and status["cancelled"] is False
             and status["output_complete"] is True and status["output_durable"] is True
             and status["terminal_publication_confirmed"] is True, "NORMAL_FAILED_TERMINAL")
        plan_raw, _ = C["read_small"](TASK/"verify_01/plan.original.json", 262144)
        need(hashlib.sha256(plan_raw).hexdigest() == PLAN_SHA, "FROZEN_PLAN")
        plan = json.loads(plan_raw)
        C["check_plan"](plan)
        prefix_raw, _ = C["read_small"](TASK/"verify_01/receipt.json", 65536)
        need(hashlib.sha256(prefix_raw).hexdigest() == PREFIX_SHA, "ACTUAL_PREFIX_RECEIPT")
        failed_path = TASK/"phase_04/receipt.json"
        failed_raw, _ = C["read_small"](failed_path, 65536)
        failed_id = C["identity"](failed_raw)
        need(failed_id == b["failed_receipt"] and failed_id == {"bytes": 40425, "sha256": FAILED_SHA,
             "git_blob": "422616efeeeaadcdf25929e670e2baa51a190b0d"}, "EXACT_FAILED_RECEIPT")
        old = json.loads(failed_raw)
        spec = next(x for x in plan["extents"] if x["id"] == "e052")
        row = next(x for x in old["transfers"] if x["id"] == "e052")
        need(old["schema"] == "hepta.fixed-inputs.extent-phase.v1" and old["phase_index"] == 4
             and old["complete"] is False and old["exit_code"] == 2
             and old["source"]["sha256"] == PRODUCER_SHA and old["source"]["git_blob"] == PRODUCER_GIT
             and old["plan"]["sha256"] == PLAN_SHA and old["prefix_receipt"]["sha256"] == PREFIX_SHA
             and row["complete"] is False and all(row[k] == spec[k] for k in spec)
             and (spec["first"], spec["last"], spec["bytes"]) == (901666127, 910054734, 8388608)
             and row["written_bytes"] == 7340032 and row["partial_identity_verified"] is False,
             "ONLY_FROZEN_FAILED_E052")
        record_path = TASK/"phase_04/records/e052.json"
        record_raw, _ = C["read_small"](record_path, 16384)
        expected = dict(row)
        del expected["record_original_identity"]
        need(C["identity"](record_raw) == row["record_original_identity"] and json.loads(record_raw) == expected,
             "FAILED_RECORD_ORIGINAL")
        resources = C["resource_state"](plan)
        need(resources["free_disk_bytes"] >= plan["new_resources"]["new_payload_storage_bytes"]+1073741824+8388608,
             "EXTRA_RECOVERY_DISK")
        R.update(source=C["identity"](source_raw), producer=C["identity"](producer_raw), helper=C["identity"](helper_raw),
                 plan=C["identity"](plan_raw), prefix_receipt=C["identity"](prefix_raw), binding=C["identity"](raw),
                 original_failed_receipt=failed_id, original_failed_record=C["identity"](record_raw),
                 original_failed_status=C["identity"](status_raw), original_failed_job_id=status["job_id"],
                 resources=resources, max_network_threads=1, original_failed_partial_bytes_not_reused=7340032,
                 normal_H_authentication="ROOT independently authenticated the fixed failed status before dispatch")
        os.umask(0o077)
        OUT.mkdir(mode=0o700)
        CREATED = N["CREATED"] = True
        (OUT/"extents").mkdir()
        (OUT/"records").mkdir()
        originals = [("source.original.py", source_raw), ("producer.original.py", producer_raw),
            ("helper.original.py", helper_raw), ("plan.original.json", plan_raw),
            ("prefix_receipt.original.json", prefix_raw), ("binding.original.json", raw),
            ("original_failed_receipt.json", failed_raw), ("original_failed_status.json", status_raw),
            ("original_failed_record.json", record_raw), ("selected_extent.json", encode(spec))]
        for name, data in originals:
            N["save"](name, data)
        obj = plan["objects"][spec["object_index"]]
        need(obj["id"] == spec["object_id"] == "model/model.safetensors", "ORIGINAL_MODEL_OBJECT")
        head_state = {obj["id"]: N["probe"](obj)}
        result = N["transfer"](spec, obj, head_state, C)
        R["transfers"] = [result]
        R["successful_extent_ids"] = ["e052"] if result["complete"] else []
        R["written_payload_bytes"] = result["written_bytes"]
        for path, before in ((SOURCE, source_raw), (PRODUCER, producer_raw), (N["HELPER"], helper_raw),
                             (TASK/"verify_01/plan.original.json", plan_raw),
                             (TASK/"verify_01/receipt.json", prefix_raw), (failed_path, failed_raw),
                             (record_path, record_raw)):
            after, _ = C["read_small"](path, 262144)
            need(after == before, "FROZEN_INPUT_CHANGED")
        R["source_and_original_metadata_unchanged"] = True
        R["resources_after"] = C["resource_state"](plan)
        need(R["resources_after"]["cgroup_membership"] == resources["cgroup_membership"], "CGROUP_CHANGED")
        N["checkpoint"]()
        R["complete"] = result["complete"] is True
        code = 0 if R["complete"] else 2
    except BaseException as exc:
        R["complete"], R["error"], code = False, failure(exc), 1
    finally:
        usage = resource.getrusage(resource.RUSAGE_SELF)
        R.update(exit_code=code, elapsed_seconds=time.monotonic()-START,
                 cpu_seconds=usage.ru_utime+usage.ru_stime, maxrss_bytes=usage.ru_maxrss*1024,
                 metadata_reserved_bytes_before_receipt=N.get("META_BYTES", 0), outer_seconds_requested=900,
                 shared_checkpoint_seconds=840,
                 evidence=[dict(path=k, **v) for k, v in sorted(N.get("META_FILES", {}).items())])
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
