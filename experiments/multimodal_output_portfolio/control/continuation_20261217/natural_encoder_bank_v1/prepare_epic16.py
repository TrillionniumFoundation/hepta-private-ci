"""Unexecuted candidate: verified original MP4 bytes -> fixed natural target/input media."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import sys
import time
import traceback
import types

START = time.monotonic()
OUT = None
REPORT = {"schema": "epic16-natural-media-preparation-v1", "complete": False,
          "decoded_contexts": 0, "encoder_forwards": 0, "accepted": False,
          "semantic_quality_established": False, "readonly_lease_established": False}
SOURCE_NAMES = {"epic_bank_support.py", "epic_media_windows.py", "prepare_epic16.py",
                "encode_epic64.py", "neural_media_codecs.py"}


def bootstrap(expected):
    base = Path(__file__).resolve().parent
    manifest = base/"SOURCE_MANIFEST.json"
    if manifest.is_symlink() or manifest.stat().st_size > 65536:
        raise ValueError("bounded source manifest")
    raw = manifest.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("externally frozen source closure")
    spec = json.loads(raw)
    if set(spec["sources"]) != SOURCE_NAMES:
        raise ValueError("exact source names")
    data = {}
    for name, item in spec["sources"].items():
        path = base/name
        if path.is_symlink() or path.stat().st_size > 65536:
            raise ValueError("bounded source")
        body = path.read_bytes()
        if len(body) != item["bytes"] or hashlib.sha256(body).hexdigest() != item["sha256"]:
            raise ValueError("source identity")
        data[name] = body
    modules = {}
    for name in ("epic_bank_support", "neural_media_codecs", "epic_media_windows"):
        module = types.ModuleType(name)
        module.__file__ = str(base/(name+".py"))
        sys.modules[name] = module
        exec(compile(data[name+".py"], module.__file__, "exec"), module.__dict__)
        modules[name] = module
    return base, raw, data, modules


def stop(_signum, _frame):
    raise TimeoutError("ROOT remaining-duration alarm")


def run(args):
    global OUT
    base, closure, sources, modules = bootstrap(args.source_manifest_sha256)
    io, codec, media = [modules[n] for n in ("epic_bank_support", "neural_media_codecs", "epic_media_windows")]
    need = io.need
    remaining = args.remaining_seconds-(time.monotonic()-START)
    OUT = io.Output(args.output_dir, remaining, 4*1024*1024)
    signal.signal(signal.SIGALRM, stop)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, OUT.deadline-time.monotonic()))
    originals = io.root_path(args.original_root)
    candidates_raw = io.read(Path(args.candidate_manifest), 65536)
    lock_raw = io.read(Path(args.runtime_lock), 65536)
    receipt_raw = io.read(originals/"receipt.json", 131072)
    need(io.sha(candidates_raw) == io.MANIFEST_SHA and io.git(candidates_raw) == io.MANIFEST_GIT,
         "unchanged candidate manifest")
    need(io.sha(receipt_raw) == args.get_receipt_sha256, "ROOT fixed complete GET receipt")
    candidates, receipt = io.parse(candidates_raw), io.parse(receipt_raw)
    rows = candidates["selected"]
    need(len(rows) == 16 and tuple(r["id"] for r in rows) == io.IDS,
         "unchanged sixteen source videos")
    need(receipt["schema"] == "hepta.epic16.fixed-original-full-get.v1" and
         receipt["download_verified_all"] is True and receipt["exit_code"] == 0 and
         receipt["source_unchanged"] is True and len(receipt["responses"]) == 16 and
         receipt["source_before"]["sha256"] == receipt["source_after"]["sha256"] == io.GET_SOURCE_SHA,
         "successful frozen GET source / complete receipt")
    need({p.name for p in (originals/"media").iterdir()} == {v+".MP4" for v in io.IDS},
         "exact complete MP4 namespace; no partial substitution")
    lock = io.environment(lock_raw)
    OUT.put("evidence/candidates.original.json", candidates_raw, 65536)
    OUT.put("evidence/get_receipt.original.json", receipt_raw, 131072)
    OUT.put("evidence/runtime_lock.original.json", lock_raw, 65536)
    OUT.put("evidence/source_manifest.original.json", closure, 65536)
    REPORT.update(candidate_manifest_sha256=io.sha(candidates_raw),
                  get_receipt_sha256=io.sha(receipt_raw), runtime_lock_sha256=io.sha(lock_raw),
                  source_manifest_sha256=io.sha(closure), originals_before=[])
    paths, expected = [], []
    for i, (row, got) in enumerate(zip(rows, receipt["responses"])):
        need(row["candidate_index"] == got["candidate_index"] == i and row["id"] == got["id"] and
             row["original_url"] == got["original_url"] == got["final_url"] and got["status"] == 200 and
             got["complete_verified"] is True and got["disk_hash_verified"] is True and
             got["open_attempts"] == 1 and got["file"] == "media/"+row["id"]+".MP4" and
             got["observed_full_md5"] == row["publisher"]["md5"], "exact original GET row")
        target = {"bytes": got["expected_bytes"], "sha256": got["observed_full_sha256"],
                  "md5": row["publisher"]["md5"]}
        need(type(target["bytes"]) is int and got["file_bytes"] == got["written_bytes"] == target["bytes"],
             "original body byte count")
        path = io.child(originals, got["file"])
        REPORT["pending_original_hash"] = row["id"]
        REPORT["originals_before"].append(io.hash_file(path, 341606802, OUT.check, target, True))
        paths.append(path)
        expected.append(target)
    need(sum(v["bytes"] for v in expected) == 1956384776, "full frozen video body budget")
    REPORT["pending_original_hash"] = None
    import av
    import numpy as np
    import PIL
    need(av.__version__ == lock["packages"]["av"] == "19.1.0" and
         np.__version__ == "2.4.6" and PIL.__version__ == "13.0.0", "actual decoding ABI")
    REPORT["decoder_runtime"] = {"av": av.__version__, "numpy": np.__version__,
                                 "pillow": PIL.__version__, "ffmpeg_libraries": av.library_versions}
    packets = []
    for i, (row, path) in enumerate(zip(rows, paths)):
        OUT.check()
        REPORT["pending_context"] = {"index": i, "video_id": row["id"]}
        inputs, targets, trace = media.extract(path, row, av, np, codec, OUT.check)
        packet = {"video_id": row["id"], "participant_id": row["participant_id"],
                  "split": row["experimental_split"], "mask": [1, 1, 1, 1],
                  "inputs": [], "targets": [], "original": expected[i]}
        for role, bodies in (("inputs", inputs), ("targets", targets)):
            for mode, body in enumerate(bodies):
                packet[role].append(OUT.put("packets/%02d/%s.%s.%s" % (
                    i, role, io.MODES[mode], io.EXTS[mode]), body, 32768))
        trace.update(candidate_index=i, video_id=row["id"], original=expected[i],
                     targets=packet["targets"], inputs=packet["inputs"])
        packet["provenance"] = OUT.json("provenance/%02d.json" % i, trace, 65536)
        packets.append(packet)
        REPORT["decoded_contexts"] = i+1
        REPORT["pending_context"] = None
    REPORT["originals_after"] = [io.hash_file(p, 341606802, OUT.check, e, True)
                                 for p, e in zip(paths, expected)]
    need(REPORT["originals_before"] == REPORT["originals_after"], "all original video bytes unchanged")
    need(io.read(originals/"receipt.json", 131072) == receipt_raw and
         io.read(Path(args.candidate_manifest), 65536) == candidates_raw and
         io.read(Path(args.runtime_lock), 65536) == lock_raw, "immutable metadata inputs")
    need(all(io.read(base/name, 65536) == body for name, body in sources.items()), "source unchanged")
    bank = {"schema": "epic16-canonical-damaged-media-v1", "complete": True,
            "candidate_manifest_git": io.MANIFEST_GIT, "candidate_manifest_sha256": io.MANIFEST_SHA,
            "get_receipt_sha256": io.sha(receipt_raw), "runtime_lock_sha256": io.sha(lock_raw),
            "preparation_source_manifest_sha256": io.sha(closure), "packets": packets,
            "encoder_forwards": 0, "semantic_caption_truth_validated": False,
            "readonly_lease_established": False, "model_parameters_changed": False}
    REPORT["media_manifest"] = OUT.json("MEDIA_MANIFEST.json", bank, 262144)
    OUT.check()
    REPORT.update(complete=True, source_unchanged=True, originals_unchanged=True)


if __name__ == "__main__":
    code = 1
    try:
        ap = argparse.ArgumentParser()
        for key in ("original-root", "get-receipt-sha256", "candidate-manifest", "runtime-lock",
                    "output-dir", "source-manifest-sha256"):
            ap.add_argument("--"+key, required=True)
        ap.add_argument("--remaining-seconds", type=float, required=True)
        run(ap.parse_args())
        code = 0
    except BaseException as exc:
        REPORT.update(complete=False, error_type=type(exc).__name__, error=str(exc)[:2048],
                      traceback=traceback.format_exc()[-16384:])
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        REPORT.update(exit_code=code, whole_process_wall_seconds=time.monotonic()-START)
        if OUT is not None:
            try:
                OUT.finish(REPORT)
            except BaseException as exc:
                code = 2
                print(json.dumps({"publication_error": str(exc)[:1024], "raw_prefix_preserved": True}))
        print(json.dumps({"exit_code": code, "decoded_contexts": REPORT["decoded_contexts"],
                          "complete": code == 0 and REPORT["complete"], "accepted": False}))
    raise SystemExit(code)
