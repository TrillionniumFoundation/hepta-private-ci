"""Native private-task composition; the published scientific core stays unchanged.

Qualification uses an explicit I/O-only Store factory adapter. It delegates all
record writes to the frozen Store, adds its supported journal argument, and
lowers its finite caps. No numerical function, data or gradient is substituted.
"""
import json
from pathlib import Path
import time
from execution_binding import admit_time, bootstrap, identity

RAW_CAP_BYTES = {"qualification": 40 << 20, "prepare": 40 << 20, "candidate": 16 << 20}


def qualification(engine, admission, args, journal):
    import memory_store
    import verify_memory
    from verify_execution_io import run_checks
    io_checks = run_checks()
    admission = {**admission, "execution_io_qualification": io_checks}
    original_factory, created = memory_store.Store, []

    def retained_store(output):
        if created or Path(output) != Path(args.output):
            raise ValueError("One declared qualification Store required")
        store = original_factory(output, total_cap=RAW_CAP_BYTES["qualification"]-(2 << 20),
                                 file_cap=5996, journal=journal)
        created.append(store)
        return store

    memory_store.Store = retained_store
    try:
        result = verify_memory.qualify(engine, admission, args.output)
        if len(created) != 1:
            raise ValueError("The qualification did not create its one retained Store")
        artifact = journal.finish(created[0])
        return result, artifact, created[0]
    except Exception as error:
        if created:
            preserve_failure(created[0], journal, "qualification", error)
        raise
    finally:
        memory_store.Store = original_factory


def preserve_failure(store, journal, role, error):
    """Never delete a failed prefix or declare it an admissible predecessor."""
    if "FILE_MANIFEST.json" not in store.files:
        store.total_cap = RAW_CAP_BYTES[role]
        store.file_cap = 6000
        if "FAILURE.json" not in store.files:
            store.json("FAILURE.json", {"role": role, "type": type(error).__name__,
                "message": str(error)[:2000], "automatic_retry": False})
        store.seal()
    # A hard termination can prevent this path. Only fsynced complete records
    # are then recoverable; without a complete index the task is not admitted.
    if not Path(str(journal.prefix)+".index.json").exists():
        journal.finish(store)


def run(args, native_admission, entry_started, *, input_config, input_root):
    if (args.role not in RAW_CAP_BYTES or native_admission.get("admitted") is not True
            or native_admission.get("request_id") != args.request_id):
        raise ValueError("Actual owned native private admission must precede the task")
    engine, admission = bootstrap(args)
    admission.update(phase=args.role, native_admission_sha256=native_admission["receipt_sha256"],
        io_profile="incremental-ustar-private-candidate-v1", native_wall_seconds=600,
        native_cpu_soft_seconds=550, native_cpu_hard_seconds=560,
        cooperative_work_seconds_from_entry=None if args.role == "qualification" else 520,
        qualification_work_limit="native CPU soft/hard 550/560 and wall 600 only")
    time_record = None
    if args.role != "qualification":
        name = input_config["input_roles"]["time_admission"]
        args.time_admission = str(input_root/name)
        args.time_admission_sha256 = input_config["inputs"][name]["sha256"]
        time_record = admit_time(args, admission, "prepare" if args.role == "prepare" else "candidate")
        from runtime_entry import input_view
        args.__dict__.update(input_view(input_config, input_root, Path.cwd(), admission))
    if time.perf_counter()-entry_started >= 60:
        raise TimeoutError("Bootstrap consumed the prospective task reserve")
    from memory_archive import OriginalJournal
    journal = OriginalJournal(args.archive_prefix)
    if args.role == "qualification":
        result, archive, store = qualification(engine, admission, args, journal)
    else:
        from memory_store import Store
        cap = RAW_CAP_BYTES[args.role]
        store = Store(args.output, total_cap=cap-(2 << 20), file_cap=5996, journal=journal)
        store.work_seconds = max(0., 520-(store.started-entry_started))
        store.json("ADMISSION.json", admission)
        store.json("TIME_ADMISSION.json", time_record)
        try:
            if args.role == "prepare":
                from memory_phases import prepare
                result = prepare(args, engine, admission, store)
            elif args.role == "candidate":
                from candidate_worker import run as candidate
                result = candidate(args, engine, admission, store)
            else:
                raise ValueError("Fixed qualification/prepare/candidate role required")
            import torch
            if torch.cuda.is_initialized():
                raise ValueError("Unexpected CUDA initialization in CPU-only scientific task")
            store.total_cap, store.file_cap = cap, 6000
            store.json("RUNTIME.json", {"entry_elapsed_seconds": time.perf_counter()-entry_started,
                "torch_cuda_build": torch.version.cuda, "cuda_initialized_after": False})
            store.json("COMPLETE.json", result)
            store.seal()
        except Exception as error:
            preserve_failure(store, journal, args.role, error)
            raise
        archive = journal.finish(store)
    return {"entry_reached_success": True, "role": args.role,
        "science_file_manifest": store.files["FILE_MANIFEST.json"],
        "archive": archive, "entry_elapsed_seconds": time.perf_counter()-entry_started,
        "new_gradients": result.get("new_gradients", 0),
        "native_process_exit_status_is_observed_by_the_operator": True}
