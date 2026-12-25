"""Fixed three-phase CPU600 entry; failed prefixes are retained without retry."""
import argparse
import json
import time
from memory_bootstrap import bootstrap, checked_json

PROCESS_STARTED = time.perf_counter()


def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=("prepare", "train", "eval"), required=True)
    for name in ("upstream-root", "environment-lock", "environment-lock-sha256", "source-manifest-sha256",
                 "freeze-commit", "bank-root", "output", "archive-prefix", "time-admission", "time-admission-sha256"):
        parser.add_argument("--"+name, required=True)
    for name in ("head8", "head8-layout", "preparation-root", "preparation-manifest-sha256",
                 "training-root", "training-manifest-sha256", "selection-sha256"):
        parser.add_argument("--"+name)
    args = parser.parse_args()
    required = (("head8", "head8_layout") if args.phase == "prepare" else
                ("preparation_root", "preparation_manifest_sha256"))
    if args.phase == "eval":
        required += ("training_root", "training_manifest_sha256", "selection_sha256")
    if any(getattr(args, name) is None for name in required):
        parser.error("Missing exact predecessor identities for this phase")
    return args


def run(args):
    engine, admission = bootstrap(args)
    time_admission = checked_json(args.time_admission, args.time_admission_sha256)
    for key in ("freeze_commit", "source_manifest_sha256", "environment_lock_sha256"):
        if time_admission[key] != admission[key]:
            raise ValueError("Qualification timing belongs to a different source/environment")
    if (time_admission["schema"] != "natural-memory-prospective-time-admission-v1"
            or time_admission["all_phases_admitted"] is not True
            or time_admission["estimated_seconds"][args.phase] > 500):
        raise ValueError("Phase lacks the fixed prospective CPU600 time admission")
    import torch
    from memory_store import Store
    from memory_archive import OriginalJournal
    from memory_phases import prepare, evaluate
    elapsed_before_stage = time.perf_counter()-PROCESS_STARTED
    if elapsed_before_stage >= 60:
        raise TimeoutError("Environment admission consumed the prospective stage reserve")
    cap = 40 << 20 if args.phase == "prepare" else 72 << 20
    journal = OriginalJournal(args.archive_prefix)
    # Reserve 2 MiB and four names for completion/failure and the full manifest.
    store = Store(args.output, total_cap=cap-(2 << 20), file_cap=5996,
                  journal=journal)
    store.work_seconds = max(0.0, 570-(store.started-PROCESS_STARTED))
    admission = {**admission, "phase": args.phase, "native_profile_seconds": 600,
                 "cooperative_work_deadline_seconds_from_entry": 570,
                 "raw_cap_bytes": cap, "archive_cap_bytes": 80 << 20}
    store.json("ADMISSION.json", admission)
    store.json("TIME_ADMISSION.json", time_admission)
    try:
        result = (prepare(args, engine, admission, store) if args.phase == "prepare"
                  else evaluate(args, engine, admission, store, split=args.phase))
        if torch.cuda.is_initialized():
            raise ValueError("Unexpected CUDA initialization in CPU phase")
        store.total_cap, store.file_cap = cap, 6000
        store.json("RUNTIME.json", {"entry_elapsed_seconds": time.perf_counter()-PROCESS_STARTED,
            "torch_cuda_build": torch.version.cuda, "cuda_initialized_after": False,
            "private_media_kept_private": True, "stage": args.phase})
        store.json("COMPLETE.json", result)
        store.seal()
    except Exception as error:
        # No generated data or completed prefix is deleted. A failure prefix is
        # sealed and archived, but cannot satisfy admit_stage's COMPLETE gate.
        store.total_cap, store.file_cap = cap, 6000
        store.json("FAILURE.json", {"phase": args.phase, "type": type(error).__name__,
            "message": str(error)[:2000], "elapsed_seconds": time.perf_counter()-PROCESS_STARTED,
            "automatic_retry": False})
        if "FILE_MANIFEST.json" not in store.files:
            store.seal()
        journal.finish(store)
        raise
    artifact = journal.finish(store)
    return {"completed": True, "phase": args.phase, "archive": artifact,
            "entry_elapsed_seconds": time.perf_counter()-PROCESS_STARTED}


if __name__ == "__main__":
    print(json.dumps(run(arguments()), sort_keys=True))
