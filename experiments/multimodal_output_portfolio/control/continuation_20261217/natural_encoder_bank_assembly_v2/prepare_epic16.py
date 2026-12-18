"""Unexecuted candidate: complete assembly V2 MP4 bytes -> unchanged natural target/input media."""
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
REPORT = {"schema": "epic16-natural-media-preparation-v2", "complete": False,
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


def assembly_inputs(args, io, originals, candidates_raw):
    need = io.need
    task = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-extents-20261218-v1")
    need(originals == task/"assembly_epic16_02", "fixed new complete assembly directory")
    source_pin = {"bytes": 34666, "sha256": "f155d061a70a993ce2f3d045bb626ff611276671fe5659e3d101647d4e616e89",
                  "git_blob": "6f37bcaa341c9bfe331e215e1336d821410cb1b3"}
    plan_pin = {"bytes": 210097, "sha256": "652f73071d5ccbef7c25dfeb73d7b272796e3e37f4c48a56163f2c3fb1c59a92",
                "git_blob": "8e79b282d38ca272c06632b23b1fc5e020213cd4"}
    identity = lambda raw: {"bytes": len(raw), "sha256": io.sha(raw), "git_blob": io.git(raw)}
    metadata = {}
    def keep(path, raw):
        need(path.is_absolute() and path.resolve() == path, "canonical assembly input metadata")
        key = str(path)
        need(key not in metadata or metadata[key] == raw, "repeated metadata changed")
        metadata[key] = raw
        need(sum(len(v) for v in metadata.values()) <= 4*1024*1024, "assembly metadata read bound")
        return raw
    receipt_raw = keep(originals/"receipt.json", io.read(originals/"receipt.json", 262144))
    need(io.sha(receipt_raw) == args.assembly_receipt_sha256, "ROOT exact assembly receipt SHA")
    receipt = io.parse(receipt_raw)
    need(receipt["schema"] == "hepta.fixed-inputs.assembly.v2" and receipt["collection"] == "epic16"
         and receipt["complete"] is True and receipt["exit_code"] == 0
         and receipt["all_epic16_verified"] is True and receipt["full_model_verified"] is False
         and receipt["source_metadata_unchanged"] is True and receipt["network_requests"] == 0
         and receipt["automatic_next_stage"] is False and receipt["old_files_modified"] is False
         and receipt["complete_object_bytes"] == 1956384776 and receipt["extent_replacements"] == []
         and receipt["original_phase_failures_preserved"] is True and receipt["source"] == source_pin
         and receipt["plan"] == plan_pin, "complete fixed assembly source and collection")
    evidence = {x["path"]: x for x in receipt["evidence"]}
    need(len(evidence) == len(receipt["evidence"]), "unique assembly evidence")
    def read(name, pin=None, cap=262144):
        path = io.child(originals, name)
        raw = keep(path, io.read(path, cap))
        seen = identity(raw)
        need(all(seen[k] == evidence[name][k] for k in seen), "actual assembly evidence identity")
        need(pin is None or seen == pin, "independent original metadata identity")
        return raw
    def status(raw, job, success):
        s = io.parse(raw)
        need(s["job_id"] == job and s["state"] in ("succeeded", "failed", "cancelled", "timed_out")
             and type(s["exit_code"]) is int and s["terminal_publication_confirmed"] is True
             and s["output_complete"] is True and s["output_durable"] is True, "normal complete H terminal")
        if success:
            need(s["state"] == "succeeded" and s["exit_code"] == 0 and s["timed_out"] is False
                 and s["cancelled"] is False, "actual successful assembly terminal")
        return {"job_id": job, "state": s["state"], "exit_code": s["exit_code"],
                "timed_out": s.get("timed_out"), "cancelled": s.get("cancelled"),
                "raw_status_identity": identity(raw)}
    status_path = Path(args.assembly_status)
    need(status_path.is_absolute() and status_path.resolve() == status_path, "canonical ROOT H record")
    status_raw = keep(status_path, io.read(status_path, 4096))
    need(io.sha(status_raw) == args.assembly_status_sha256, "ROOT exact normal H status SHA")
    final_status = status(status_raw, args.assembly_job_id, True)
    observed = io.parse(status_raw)
    need(observed["log_bytes"]["stdout"]["seen"] == observed["log_bytes"]["stdout"]["stored"] == len(receipt_raw)
         and observed["log_bytes"]["stderr"]["seen"] == observed["log_bytes"]["stderr"]["stored"] == 0,
         "complete assembly stdout and empty stderr")
    read("source.original.py", source_pin, 65536)
    read("helper.original.py", receipt["helper"], 65536)
    need(receipt["helper"]["git_blob"] == "fab5d10da45bc458e50031f3ff1cdae2b91c3bee", "frozen verifier definitions")
    plan_ref = io.parse(read("plan.reference.json", cap=4096))
    need(plan_ref == dict(plan_pin, path=str(task/"verify_01/plan.original.json")), "exact original plan reference")
    plan_raw = keep(task/"verify_01/plan.original.json", io.read(task/"verify_01/plan.original.json", 262144))
    need(identity(plan_raw) == plan_pin, "full original frozen plan")
    plan = io.parse(plan_raw)
    prefix_raw = read("prefix_receipt.original.json", receipt["prefix_receipt"], 65536)
    need(io.git(prefix_raw) == "8ead1febf31be081c6c8c70e9135db23124bb455", "actual ten-prefix receipt")
    prefix_rows = {r["id"]: r for r in io.parse(prefix_raw)["prefixes"]}
    binding_raw = read("binding.original.json", receipt["binding"], 65536)
    binding = io.parse(binding_raw)
    need(binding["schema"] == "hepta.fixed-inputs.assembly-binding.v2" and binding["collection"] == "epic16"
         and binding["recovery"] is None, "EPIC binding has no model recovery")
    prefix_status = read("prefix.status.original.json", cap=4096)
    need(prefix_status.decode() == binding["prefix_status_original"] and
         status(prefix_status, "1a28a8c49fc-774e-6225", True) == receipt["prefix_terminal"], "original prefix H chain")
    expected_phases = [p for p in plan["phases"] if p["collection"] == "epic16"]
    need([x["phase_index"] for x in binding["phases"]] == list(range(10, 21)) and
         [x["phase_index"] for x in receipt["producer_phases"]] == list(range(10, 21)), "eleven full phase bindings")
    extents = {}
    for frozen, bound, producer in zip(expected_phases, binding["phases"], receipt["producer_phases"]):
        index = frozen["phase_index"]
        raw = read("phase_%02d.receipt.original.json" % index, bound["receipt"])
        sr = read("phase_%02d.status.original.json" % index, cap=4096)
        phase = io.parse(raw)
        need(sr.decode() == bound["terminal_status_original"] and status(sr, bound["job_id"], False) == producer["terminal"]
             and producer["receipt_identity"] == identity(raw), "separate original producer terminal")
        need(phase["schema"] == "hepta.fixed-inputs.extent-phase.v1" and phase["phase_index"] == index
             and phase["source"]["git_blob"] == "c34e5632a15202da95986d1bd7819b5e8caa1271"
             and phase["plan"] == plan_pin and phase["collection"] == "epic16"
             and [r["id"] for r in phase["transfers"]] == frozen["extent_ids"], "fixed complete phase originals")
        if producer["terminal"]["state"] == "succeeded":
            need(phase["complete"] is True and phase["exit_code"] == 0, "phase success consistency")
        for row in phase["transfers"]:
            need(row["id"] not in extents and row["complete"] is True and row["partial_identity_verified"] is True,
                 "every original EPIC extent is complete")
            extents[row["id"]] = (index, identity(raw), row)
    need(set(extents) == {e["id"] for e in plan["extents"] if e["collection"] == "epic16"},
         "all 173 canonical EPIC extents")
    selected = io.parse(candidates_raw)["selected"]
    objects = [o for o in plan["objects"] if o["collection"] == "epic16"]
    need(len(selected) == len(objects) == len(receipt["objects"]) == 16 and
         tuple(r["id"] for r in selected) == io.IDS, "fixed complete cohort")
    need({p.name for p in (originals/"media").iterdir()} == {v+".MP4" for v in io.IDS},
         "exact complete MP4 namespace")
    specifications = {e["id"]: e for e in plan["extents"]}
    prefixes = {p["id"]: p for p in plan["prefixes"]}
    paths, expected, records = [], [], []
    for i, (candidate, obj, summary) in enumerate(zip(selected, objects, receipt["objects"])):
        need(candidate["candidate_index"] == i and obj["object_index"] == i+15
             and obj["id"] == "epic16/"+candidate["id"] and obj["url"] == candidate["original_url"]
             and obj["publisher_md5"] == candidate["publisher"]["md5"]
             and summary["object_id"] == obj["id"] and summary["collection"] == "epic16"
             and summary["original_url"] == obj["url"] and summary["relative_path"] == obj["relative_path"]
             and summary["publisher_md5"] == obj["publisher_md5"]
             and summary["record_path"] == "objects/%02d.json" % (i+15),
             "frozen original ID URL and publisher")
        raw = read(summary["record_path"], summary["record_identity"])
        row = io.parse(raw)
        need(all(summary[k] == row[k] for k in ("object_id", "object_index", "collection", "original_url",
             "relative_path", "expected_bytes", "publisher_md5", "written_bytes", "complete", "retained_path"))
             and row["complete"] is True and row["full_original_identity_matched"] is True
             and row["independent_final_disk_hash_verified"] is True and row["partial_identity_verified"] is True
             and row["expected_full_identity"] == obj["full_identity"] and row["expected_bytes"] == row["written_bytes"] == obj["bytes"]
             and row["final_disk_identity"] == summary["final_disk_identity"], "complete original object record")
        disk, cursor = row["final_disk_identity"], 0
        wanted = ([obj["prefix_id"]] if obj["prefix_id"] else []) + obj["extent_ids"]
        need([part["id"] for part in row["ordered_provenance"]] == wanted, "all ordered original pieces")
        for part in row["ordered_provenance"]:
            need(part["first"] == cursor and part["replacement"] is None, "no overlap or hidden recovery")
            actual = part["independent_input_disk_identity"]
            need(actual["stat_before"] == actual["stat_after"], "assembly input snapshot was stable")
            if part["kind"] == "verified_existing_prefix":
                p = prefixes[part["id"]]
                need(part["id"] == obj["prefix_id"] and part["first"] == 0 and part["last"] == p["last"]
                     and part["source_path"] == p["source_path"] and actual["bytes"] == p["bytes"]
                     and actual["sha256"] == p["expected_sha256"]
                     and (p["expected_md5"] is None or actual["md5"] == p["expected_md5"])
                     and part["source_receipt_identity"] == plan["source_receipts"][p["source_receipt"]],
                     "original failed-GET prefix provenance retained")
                pi = next(k for k, v in enumerate(plan["prefixes"]) if v["id"] == p["id"])
                record_path = task/"verify_01"/("prefix_%02d.json" % pi)
                pr = keep(record_path, io.read(record_path, 16384))
                need(part["source_record_path"] == str(record_path) and identity(pr) == part["source_record_identity"]
                     and io.parse(pr) == prefix_rows[p["id"]], "actual independent prefix record")
                old = plan["source_receipts"][p["source_receipt"]]
                old_raw = keep(Path(old["path"]), io.read(Path(old["path"]), 262144))
                need(identity(old_raw) == {k: old[k] for k in ("bytes", "sha256", "git_blob")}, "unchanged original failed GET receipt")
            else:
                spec = specifications[part["id"]]
                index, phase_id, transferred = extents[part["id"]]
                need(part["kind"] == "completed_extent" and part["first"] == spec["first"] and part["last"] == spec["last"]
                     and part["phase_index"] == index and part["source_receipt_identity"] == phase_id
                     and part["source_record_identity"] == transferred["record_original_identity"]
                     and part["source_path"] == str(task/("phase_%02d" % index)/transferred["retained_path"])
                     and all(actual[k] == transferred["disk_identity"][k] for k in ("bytes", "sha256", "md5", "git_blob"))
                     and actual["stat_before"] == transferred["disk_identity"]["stat"], "complete actual extent provenance")
                record_path = task/("phase_%02d" % index)/"records"/(spec["id"]+".json")
                er = keep(record_path, io.read(record_path, 16384))
                original = dict(transferred)
                del original["record_original_identity"]
                need(part["source_record_path"] == str(record_path) and identity(er) == part["source_record_identity"]
                     and io.parse(er) == original, "actual independent completed extent record")
            cursor = part["last"]+1
        path = io.child(originals, "media/"+candidate["id"]+".MP4")
        need(cursor == obj["bytes"] and row["retained_path"] == str(path) and disk["bytes"] == obj["bytes"]
             and disk["md5"] == obj["publisher_md5"] and disk["stat_before"] == disk["stat_after"],
             "whole original file coverage and identity")
        target = {k: disk[k] for k in ("bytes", "sha256", "md5")}
        REPORT["pending_original_hash"] = candidate["id"]
        REPORT["originals_before"].append(io.hash_file(path, 341606802, OUT.check, target, True))
        paths.append(path)
        expected.append(target)
        records.append({"object_id": obj["id"], "record_identity": identity(raw), "final_disk_identity": disk})
    need(sum(v["bytes"] for v in expected) == 1956384776, "all sixteen complete bytes")
    REPORT["pending_original_hash"] = None
    index = {"schema": "epic16-assembly-v2-input-identities-v1", "assembly_receipt": identity(receipt_raw),
             "normal_terminal_from_ROOT_bound_original": final_status, "objects": records,
             "metadata": [{"path": path, **identity(raw)} for path, raw in sorted(metadata.items())],
             "old_GET_success_rewrite": False, "metadata_bodies_not_duplicated_here": True}
    return paths, expected, receipt_raw, status_raw, metadata, index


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
    need(io.sha(candidates_raw) == io.MANIFEST_SHA and io.git(candidates_raw) == io.MANIFEST_GIT,
         "unchanged candidate manifest")
    candidates = io.parse(candidates_raw)
    rows = candidates["selected"]
    REPORT.update(candidate_manifest_sha256=io.sha(candidates_raw),
                  runtime_lock_sha256=io.sha(lock_raw), source_manifest_sha256=io.sha(closure), originals_before=[])
    paths, expected, receipt_raw, status_raw, assembly_metadata, assembly_index = assembly_inputs(
        args, io, originals, candidates_raw)
    lock = io.environment(lock_raw)
    OUT.put("evidence/candidates.original.json", candidates_raw, 65536)
    OUT.put("evidence/assembly_receipt.original.json", receipt_raw, 262144)
    OUT.put("evidence/assembly_status.original.json", status_raw, 4096)
    OUT.json("evidence/assembly_input_identities.json", assembly_index, 131072)
    OUT.put("evidence/runtime_lock.original.json", lock_raw, 65536)
    OUT.put("evidence/source_manifest.original.json", closure, 65536)
    REPORT.update(assembly_receipt_sha256=io.sha(receipt_raw), assembly_status_sha256=io.sha(status_raw),
                  assembly_schema="hepta.fixed-inputs.assembly.v2", original_GET_success_rewrite=False,
                  normal_H_authentication_is_ROOT_precondition=True)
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
    need(all(io.read(Path(path), 262144) == raw for path, raw in assembly_metadata.items()), "assembly source metadata unchanged")
    need(io.read(originals/"receipt.json", 262144) == receipt_raw and
         io.read(Path(args.candidate_manifest), 65536) == candidates_raw and
         io.read(Path(args.runtime_lock), 65536) == lock_raw, "immutable metadata inputs")
    need(all(io.read(base/name, 65536) == body for name, body in sources.items()), "source unchanged")
    bank = {"schema": "epic16-canonical-damaged-media-v1", "complete": True,
            "candidate_manifest_git": io.MANIFEST_GIT, "candidate_manifest_sha256": io.MANIFEST_SHA,
            "assembly_receipt_sha256": io.sha(receipt_raw), "assembly_status_sha256": io.sha(status_raw),
            "original_transport_schema": "hepta.fixed-inputs.assembly.v2", "runtime_lock_sha256": io.sha(lock_raw),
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
        for key in ("original-root", "assembly-receipt-sha256", "assembly-status", "assembly-status-sha256",
                    "assembly-job-id", "candidate-manifest", "runtime-lock",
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
