"""Read-only independent restore and complete content delivery of a finished epoch."""
from pathlib import Path
from dataclasses import asdict
import hashlib
import json
import os
import resource
import shutil
import sys
import tarfile
import time
import zlib
from checkpoint_codec import canonical, encode, decode, load_params, pin

START, CPU = time.monotonic(), time.process_time()
resource.setrlimit(resource.RLIMIT_CPU, (240, 241))
resource.setrlimit(resource.RLIMIT_AS, (1536*1024**2, 1536*1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE, (128*1024**2, 128*1024**2))


def dump(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())


def main(epoch, delivery):
    epoch, delivery = Path(epoch), Path(delivery)
    completed = json.loads((epoch / "EPOCH_RESULT.json").read_text())
    assert completed["completed"] and completed["optimizer_updates"] == 600
    if delivery.exists():
        raise ValueError("delivery directory must be absent")
    delivery.mkdir(parents=True)
    first = epoch / "runs/rulegen_grad_full_lr0/scan_r2_cpu_work"
    source = first / "source"
    sys.path.insert(0, str(source))
    from weightcode.common.identity import params_sha256
    from weightcode.evalkit.metrics import Candidate, choose_final
    import numpy as np
    parent_file = first / "downloads/hf/weights/instances/ncc5c260f/model.npz"
    base = load_params(parent_file)
    assert canonical(base) == params_sha256(base) == "9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc"
    shutil.copytree(first / "downloads", delivery / "inputs/downloads")
    for p in sorted((source / "weightcode").rglob("*.py")):
        target = delivery / "inputs/source" / p.relative_to(source)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, target)
    for name in ("LICENSE", "pyproject.toml"):
        shutil.copyfile(source / name, delivery / "inputs/source" / name)
    originals = {}
    restorations = []
    families = {}
    for run in sorted((epoch / "runs").iterdir()):
        result = json.loads((run / "result.json").read_text())
        assert result["status"] == "completed" and result["counts"]["optimizer_completed"] == 300
        raw = (run / "evidence.tar.gz").read_bytes()
        assert pin(raw) == result["archive"]
        evidence = run / "scan_r2_cpu_work/evidence"
        manifest = json.loads((evidence / "ARTIFACT_MANIFEST.json").read_text())
        for name, expected in manifest.items():
            assert pin((evidence / name).read_bytes()) == expected, (run.name, name)
        with tarfile.open(run / "evidence.tar.gz", "r:gz") as archive:
            files = {m.name: m for m in archive.getmembers() if m.isfile()}
            for p in sorted(evidence.rglob("*")):
                if not p.is_file():
                    continue
                name = str(p.relative_to(evidence))
                data = p.read_bytes()
                assert archive.extractfile(files["evidence/" + name]).read() == data
                original_path = "runs/" + run.name + "/evidence/" + name
                originals[original_path] = pin(data)
                if name.startswith("candidates/") and p.suffix == ".npz":
                    side = json.loads(p.with_suffix(".json").read_text())
                    folder = delivery / (original_path + ".words")
                    check = encode(p, side, base, folder)
                    check.update(run=run.name, name=p.name)
                    restored_npz, child = decode(folder, base)
                    assert params_sha256(child) == side["child_sha256"]
                    assert restored_npz == data
                    restorations.append(check)
                else:
                    target = delivery / original_path
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(data)
        checks = result["selection"]["checks"]
        local_candidates = [Candidate(x["patch_id"], x["score"], x["n_changed"], x["query_index"]) for x in checks]
        chosen = asdict(choose_final(local_candidates))
        assert chosen == result["selection"]["selected"]
        for x in checks:
            y = dict(x)
            y["patch_id"] = run.name + "/" + x["patch_id"]
            y["query_index"] = result["selection"]["lr_index"] * 4 + x["query_index"]
            families.setdefault(result["method"], []).append(y)
        for name in ("result.json", "START.json", "OWNER_RESULT.json", "stdout.txt", "stderr.txt"):
            shutil.copyfile(run / name, delivery / "runs" / run.name / name)
    for p in sorted(epoch.iterdir()):
        if p.is_file() and p.suffix in (".py", ".json"):
            shutil.copyfile(p, delivery / p.name)
    shutil.copytree(epoch / "drivers", delivery / "drivers")
    selections = {}
    for family, checks in sorted(families.items()):
        assert len(checks) == 8
        candidates = [Candidate(x["patch_id"], x["score"], x["n_changed"], x["query_index"]) for x in checks]
        official = asdict(choose_final(candidates))
        independent = min([dict(patch_id=None, score=0, n_changed=0, query_index=-1)] +
                          [asdict(x) for x in candidates],
                          key=lambda x: (-x["score"], x["n_changed"], x["query_index"]))
        assert official == independent
        selections[family] = {"selected": official, "all_eight_checks": checks}
    assert len(restorations) == 8 and len(selections) == 1
    dump(delivery / "ORIGINAL_EVIDENCE_CONTENTS.json", originals)
    dump(delivery / "GLOBAL_FAMILY_SELECTION.json", selections)
    result = {"completed": True, "original_epoch": completed,
              "source_protocol": pin((epoch / "PROTOCOL.json").read_bytes()),
              "checkpoints": restorations, "restored_checkpoints": 8,
              "full_model_restores": 16, "official_selector_and_independent_order": True,
              "family_count": 1, "all_selected_parent": all(v["selected"]["patch_id"] is None for v in selections.values()),
              "raw_evidence_content_files": len(originals), "no_new_fit_forward_or_test_queries": True,
              "numpy": np.__version__, "zlib": zlib.ZLIB_RUNTIME_VERSION,
              "python": sys.version, "parent_file": pin(parent_file.read_bytes()),
              "checkpoint_transport": "full original parameter bits and original NPZ bytes; word XOR plus byte-plane layout, no rounded subtraction",
              "raw_gzip_containers": "retained unchanged on ROG; package reconstructs all original contents, not original gzip timestamp wrappers"}
    dump(delivery / "RESTORE_VERIFICATION.json", result)
    for name in ("checkpoint_codec.py", "restore.py"):
        shutil.copyfile(Path(__file__).parent / name, delivery / name)
    manifest = {str(p.relative_to(delivery)): pin(p.read_bytes()) for p in sorted(delivery.rglob("*")) if p.is_file()}
    dump(delivery / "DELIVERY_MANIFEST.json", manifest)
    archive_path = delivery.with_suffix(".tar.xz")
    with tarfile.open(archive_path, "w:xz", preset=6) as archive:
        archive.add(delivery, arcname="delivery")
    with tarfile.open(archive_path, "r:xz") as archive:
        restored_count = 0
        for member in archive.getmembers():
            if not member.isfile():
                continue
            relative = str(Path(member.name).relative_to("delivery"))
            assert archive.extractfile(member).read() == (delivery / relative).read_bytes()
            restored_count += 1
    receipt = {"completed": True, "archive": pin(archive_path.read_bytes()), "path": str(archive_path),
               "logical_bytes": sum(x["bytes"] for x in manifest.values()),
               "verified_archive_files": restored_count, "restored_checkpoints": 8,
               "CPU_seconds": time.process_time()-CPU, "wall_seconds": time.monotonic()-START,
               "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    dump(delivery.parent / "DELIVERY_RESULT.json", receipt)
    print(json.dumps(receipt), flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
