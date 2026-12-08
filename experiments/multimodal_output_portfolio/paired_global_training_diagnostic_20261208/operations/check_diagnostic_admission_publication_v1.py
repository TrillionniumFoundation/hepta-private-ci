"""Three targeted, synthetic file-only checks for final admission publication."""
import argparse
import json
import os
from pathlib import Path
from types import SimpleNamespace
import sys

import paired_diagnostic_retention_common_v1 as c
import admit_paired_diagnostic_original_v1 as a


def main():
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument("--output", required=True)
    args = parser.parse_args(); root = Path(args.output).resolve(); root.mkdir(parents=True, exist_ok=False)
    t = c.load_module(Path(__file__).with_name("retain_paired_global_kaggle_v2.py"), c.TRANSPORT, "publication_transport")
    results = []
    for mode in ("success", "partial_copy_failure", "post_rename_directory_fsync_failure"):
        case = root / mode; case.mkdir(); retained = case / "retained"; retained.mkdir()
        output = case / "controller"; output.mkdir()
        (retained / "original.bin").write_bytes(b"original unchanged file-only fixture")
        before = c.sha(retained / "original.bin")
        receipt = {"synthetic_file_fixture": True, "actual_provider_or_scientific_admission": False,
                   "purpose": "atomic publication I/O only", "fixture_case": mode}
        proxy = SimpleNamespace(**{k: getattr(t, k) for k in ("save_json", "copy_file", "sync_dir", "regular")})
        injected = []
        if mode == "partial_copy_failure":
            def partial_copy(source, destination):
                data = source.read_bytes()
                with destination.open("xb") as stream:
                    stream.write(data[:len(data)//2]); stream.flush(); os.fsync(stream.fileno())
                t.sync_dir(destination.parent); injected.append("partial_copy_failure")
                raise OSError("synthetic copy failure after a durable partial pending file")
            proxy.copy_file = partial_copy
        if mode == "post_rename_directory_fsync_failure":
            def directory_failure(path):
                if Path(path) == retained and (retained / "ADMITTED_TASK.json").exists() and not injected:
                    injected.append("post_rename_directory_fsync_failure")
                    raise OSError("synthetic final directory fsync failure")
                t.sync_dir(path)
            proxy.sync_dir = directory_failure
        caught = None
        try:
            a.publish_admission(output, retained, receipt, proxy)
        except OSError as error:
            caught = str(error)
            t.save_json(output / "ADMISSION_FAILED.json", {"synthetic_file_fixture": True,
                "expected_injected_io_failure": caught, "source": "actual publish_admission exception"})
        final, pending = retained / "ADMITTED_TASK.json", retained / "ADMITTED_TASK.pending.json"
        c.require(c.sha(retained / "original.bin") == before, "Publication changed original retained bytes")
        if mode == "success":
            c.require(caught is None and final.is_file() and not pending.exists()
                and final.read_bytes() == (output / "ADMISSION_CANDIDATE.json").read_bytes(), "Successful publication differs")
        else:
            c.require(caught is not None and injected == [mode] and not final.exists() and pending.is_file()
                and (output / "ADMISSION_FAILED.json").is_file(), "Failed publication left a consumable success or lost its prefix")
            if mode == "post_rename_directory_fsync_failure":
                c.require(pending.read_bytes() == (output / "ADMISSION_CANDIDATE.json").read_bytes(),
                    "Rollback did not preserve the complete pending receipt")
        results.append({"case": mode, "expected_io_failure": caught, "passed": True,
            "unique_consumable_entry_exists": final.exists(), "pending_prefix_preserved": pending.exists(),
            "original_bytes_unchanged": True})
    c.require("torch" not in sys.modules, "File-only publication checks imported Torch")
    t.save_json(root / "RESULT.json", {"status": "passed", "checks": results,
        "admitter_source_sha256": c.sha(a.__file__), "test_source_sha256": c.sha(__file__),
        "common_source_sha256": c.sha(c.__file__), "new_neural_calls": 0, "new_optimizer_updates": 0,
        "new_provider_calls": 0, "new_Torch_imports": 0, "actual_original_task_admitted": False})
    print(json.dumps({"status": "passed", "checks": 3, "result_sha256": c.sha(root / "RESULT.json"),
                     "admitter_source_sha256": c.sha(a.__file__)}, sort_keys=True))


if __name__ == "__main__":
    main()
