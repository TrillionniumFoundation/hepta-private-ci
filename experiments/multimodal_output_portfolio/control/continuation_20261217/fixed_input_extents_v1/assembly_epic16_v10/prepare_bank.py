"""Unexecuted candidate: complete typed assembly V10 MP4 bytes -> unchanged natural target/input media."""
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
REPORT = {"schema": "epic16-natural-media-preparation-v10", "complete": False,
          "decoded_contexts": 0, "encoder_forwards": 0, "accepted": False,
          "semantic_quality_established": False, "readonly_lease_established": False}
SOURCE_NAMES = {"epic_bank_support.py", "epic_media_windows.py", "prepare_epic16.py",
                "encode_epic64.py", "neural_media_codecs.py"}


METADATA = {}
METADATA_READ_CALLS = 0
METADATA_READ_BYTES = 0
METADATA_INPUT_BUDGET = {"previous_cap_bytes":4194304,"cap_bytes":8388608,
    "pre_execution_distinct_path_lower_bound":305,"pre_execution_unique_bytes_lower_bound":4265845,
    "pre_execution_additional_required_bytes_unknown":True,"output_cap_bytes_unchanged":4194304,
    "output_file_count_bound_unchanged":152}

def metadata_read(path, raw):
    global METADATA_READ_CALLS, METADATA_READ_BYTES
    if OUT is not None:
        OUT.check()
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError("canonical complete input metadata")
    key = str(path)
    if key in METADATA and METADATA[key] != raw:
        raise ValueError("input metadata changed")
    METADATA[key] = raw
    METADATA_READ_CALLS += 1
    METADATA_READ_BYTES += len(raw)
    total = sum(map(len, METADATA.values()))
    REPORT["metadata_input_receipt"] = dict(METADATA_INPUT_BUDGET,
        scope="explicit worker input metadata; runtime package/system reads and media bodies excluded",
        complete_read_calls_including_rechecks=METADATA_READ_CALLS,
        complete_bytes_including_duplicates_and_rechecks=METADATA_READ_BYTES,
        actual_distinct_paths=len(METADATA), actual_unique_complete_bytes=total,
        total_is_pre_execution_lower_bound=False)
    if total > METADATA_INPUT_BUDGET["cap_bytes"]:
        raise ValueError("complete unique input metadata exceeds explicit 8 MiB cap")
    return raw


def bootstrap(expected):
    base = Path(__file__).resolve().parent
    manifest = base/"SOURCE_MANIFEST.json"
    if manifest.is_symlink() or manifest.stat().st_size > 65536:
        raise ValueError("bounded source manifest")
    raw = metadata_read(manifest, manifest.read_bytes())
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("externally frozen source closure")
    spec = json.loads(raw)
    if spec["metadata_input_budget"] != METADATA_INPUT_BUDGET:
        raise ValueError("exact approved metadata input budget")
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
        data[name] = metadata_read(path, body)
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
    source_pin = {"bytes":19233,"sha256":"2331b47dcf6bcfe579f6e2f19fa7c3af55b68503a85dd986e004c5241a91921e","git_blob":"2768978936ee14e425d77380a8da92866c7c62ef"}
    graph_pin = {"bytes":64673,"sha256":"bc5384c5336db9467340eab0fbf42958a7f8a99046228a70f11c93e1c939ddcf","git_blob":"b52f6bf55ac10d7b5944a970f6bfd664b8da8a53"}
    definitions_pin = {"bytes":38638,"sha256":"a8992a5bd85d717ec23ef23c5e4b99cedf3eb4d5cd681935f7f7ce85d3f9e743","git_blob":"3b635188abb806bb553a347c40689cf29eec8c6a"}
    need = io.need
    task = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-extents-20261218-v1")
    need(originals == task/"assembly_epic16_10", "fixed new complete assembly directory")
    plan_pin = {"bytes":210097,"sha256":"652f73071d5ccbef7c25dfeb73d7b272796e3e37f4c48a56163f2c3fb1c59a92",
                "git_blob":"8e79b282d38ca272c06632b23b1fc5e020213cd4"}
    identity = lambda raw: {"bytes":len(raw),"sha256":io.sha(raw),"git_blob":io.git(raw)}
    metadata = METADATA
    keep = metadata_read
    receipt_raw = keep(originals/"receipt.json",io.read(originals/"receipt.json",262144))
    need(io.sha(receipt_raw) == args.assembly_receipt_sha256, "ROOT exact assembly receipt SHA")
    receipt = io.parse(receipt_raw)
    evidence = {x["path"]:x for x in receipt["evidence"]}
    need(len(evidence) == len(receipt["evidence"]), "unique assembly evidence")
    def read(name,pin=None,cap=262144):
        path = io.child(originals,name)
        raw = keep(path,io.read(path,cap))
        seen = identity(raw)
        need(all(seen[k] == evidence[name][k] for k in seen), "actual assembly evidence identity")
        need(pin is None or seen == pin, "independent original metadata identity")
        return raw
    for key, kind in (("fragmented_sources",list),("failed_attempts",dict)):
        ref = receipt[key]
        need(type(ref) is dict and set(ref) == {"schema","path","identity"} and
             ref["schema"] == "hepta.assembly-json-reference.v1" and ref["path"] == key+".json" and
             type(ref["identity"]) is dict and type(ref["identity"].get("bytes")) is int,
             "exact typed complete metadata reference")
        value = io.parse(read(ref["path"],ref["identity"]))
        need(type(value) is kind, "complete metadata reference payload type")
        receipt[key] = value
    need(receipt["schema"] == "hepta.fixed-inputs.assembly.v10" and receipt["collection"] == "epic16"
         and receipt["complete"] is True and receipt["exit_code"] == 0 and receipt["all_epic16_verified"] is True
         and receipt["full_model_verified"] is False and receipt["source_metadata_unchanged"] is True
         and receipt["network_requests"] == 0 and receipt["automatic_next_stage"] is False
         and receipt["old_files_modified"] is False and receipt["complete_object_bytes"] == 1956384776
         and len(receipt["extent_replacements"]) == 22 and len(receipt["fragmented_sources"]) == 18
         and receipt["selected_part_count"] == 708 and receipt["referenced_receipts_read_but_not_copied"] == 18
         and receipt["all_selected_part_record_bodies_and_payloads_independently_verified"] is True
         and [x["logical_phase_index"] for x in receipt["phase_successions"]] == [11,14]
         and receipt["original_phase_failures_preserved"] is True and receipt["source"] == source_pin
         and receipt["source_graph"] == graph_pin and receipt["plan"] == plan_pin, "complete fixed typed assembly")
    source_raw = read("source.original.py",source_pin,65536)
    graph_raw = read("source_graph.original.py",graph_pin,65536)
    manifest_path = Path(__file__).resolve().parent/"SOURCE_MANIFEST.json"
    closure_raw = keep(manifest_path,io.read(manifest_path,65536))
    need(io.sha(closure_raw) == args.source_manifest_sha256 and
         io.parse(closure_raw)["transport_definitions"] == {"assembly_entry":source_pin,
             "source_graph":graph_pin,"mib_metadata_definitions":definitions_pin,
              "phase14_successor_definitions":{"bytes":26373,"sha256":"6395f45ffe59da6d78162d20d04c41f62519e188224f5c7b8e5589790c9f0b44","git_blob":"43708f82f2a1efabc8c51e860ad08ed1dea3d0fe"},
              "subphase20_successor_definitions":{"bytes":28745,"sha256":"0693c2623fd5f8e521fa25a37059e0cc2c01d2eba5022822d68cbbc30f2bedd5","git_blob":"f0798063fa0a6439dbc2180097223ae6e1873f9e"},
              "phase18_restored_recovery_definitions":{"bytes":44002,"sha256":"de96db37948c0cc5b6c4242d5ab88fd412da6326e4a9d9a967af1f4040dd12c2","git_blob":"ea17c6ab333ad5bbd54d06cbef69e625c420842a"},
              "subphase20_canonical_recovery_definitions":{"bytes":30750,"sha256":"125bb08f44ae74762932bba6e0507b4b0bc2eea59c03ef7cef93f9f455b10eb1","git_blob":"fca4537ea6214f268c4fdffde77121d6cd301b2c"}}, "full loaded source closure")
    graph = {"__name__":"_fixed_epic_source_graph","__file__":str(originals/"source_graph.original.py")}
    exec(compile(graph_raw,graph["__file__"],"exec"),graph)
    def bounded_read(path,cap):
        return keep(path,io.read(path,cap)), None
    def check_saved(name,expected):
        need(read(name) == expected, "identical assembler and receiver metadata derivation")
    definitions = graph["configure"](bounded_read,identity,OUT.check,check_saved,START,OUT.deadline,None)
    need(definitions == receipt["metadata_definitions"] and definitions["identity"] == definitions_pin,
         "complete fixed metadata definitions")
    need(io.parse(read("metadata_definitions.reference.json",cap=4096)) == definitions, "exact definitions reference")
    status_path = Path(args.assembly_status)
    need(status_path.is_absolute() and status_path.resolve() == status_path, "canonical ROOT H record")
    status_raw = keep(status_path,io.read(status_path,4096))
    need(io.sha(status_raw) == args.assembly_status_sha256, "ROOT exact normal H status SHA")
    final_status = graph["terminal"](status_raw.decode(),args.assembly_job_id,True)
    observed = io.parse(status_raw)
    if "status" in observed:
        observed = observed["status"]
    need(observed["log_bytes"]["stdout"]["seen"] == observed["log_bytes"]["stdout"]["stored"] == len(receipt_raw)
         and observed["log_bytes"]["stderr"]["seen"] == observed["log_bytes"]["stderr"]["stored"] == 0,
         "complete assembly stdout and empty stderr")
    read("helper.original.py",receipt["helper"],65536)
    need(receipt["helper"]["git_blob"] == "fab5d10da45bc458e50031f3ff1cdae2b91c3bee", "frozen verifier definitions")
    plan_ref = io.parse(read("plan.reference.json",cap=4096))
    need(plan_ref == dict(plan_pin,path=str(task/"verify_01/plan.original.json")), "exact original plan reference")
    plan_raw = keep(task/"verify_01/plan.original.json",io.read(task/"verify_01/plan.original.json",262144))
    need(identity(plan_raw) == plan_pin, "full original frozen plan")
    plan = io.parse(plan_raw)
    prefix_raw,prefix_identity,_ = graph["load_prefix"](plan)
    need(read("prefix_receipt.original.json",receipt["prefix_receipt"],65536) == prefix_raw,
         "same actual prefix receipt")
    prefix_rows = {r["id"]:r for r in io.parse(prefix_raw)["prefixes"]}
    binding_raw = read("binding.original.json",receipt["binding"],65536)
    binding = io.parse(binding_raw)
    prefix_status = read("prefix.status.original.json",cap=4096)
    need(prefix_status.decode() == binding["prefix_status_original"] and graph["terminal"](
         prefix_status.decode(),"1a28a8c49fc-774e-6225",True) == receipt["prefix_terminal"], "original prefix H chain")
    extents,tags,derived = graph["collect"](plan,binding,prefix_raw)
    need(all(receipt[k] == v for k,v in derived.items()), "single shared typed metadata derivation")
    need(len(extents) == 173 and set(extents) == {x["id"] for x in plan["extents"] if x["collection"] == "epic16"},
         "complete canonical video coverage")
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
            need(part["first"] == cursor, "exact contiguous original-file provenance")
            actual = part["independent_input_disk_identity"]
            need(actual["stat_before"] == actual["stat_after"], "assembly input snapshot was stable")
            if part["kind"] == "verified_existing_prefix":
                p = prefixes[part["id"]]
                need(part["replacement"] is None and part["supersession"] is None and part["fragmentation"] is None
                     and part["id"] == obj["prefix_id"] and part["first"] == 0 and part["last"] == p["last"]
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
                spec, chosen = specifications[part["id"]], extents[part["id"]]
                kind = ("recovered_extent" if chosen.get("replacement") else
                        "fragmented_extent" if chosen.get("fragmentation") else
                        "superseding_extent" if chosen.get("supersession") else "completed_extent")
                need(part["kind"] == kind and part["first"] == spec["first"] and part["last"] == spec["last"]
                     and part["phase_index"] == chosen["phase_index"]
                     and part["source_receipt_identity"] == chosen["receipt_identity"]
                     and part["source_record_identity"] == chosen["record_identity"]
                     and part["source_path"] == str(chosen["path"]) and part["source_record_path"] == chosen["record_path"]
                     and part["replacement"] == chosen.get("replacement")
                     and part["supersession"] == chosen.get("supersession")
                     and part["fragmentation"] == chosen.get("fragmentation")
                     and all(actual[k] == chosen["disk"][k] for k in ("bytes","sha256","md5","git_blob"))
                     and actual["stat_before"] == chosen["disk"]["stat"], "exact typed actual extent provenance")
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
    roots = sorted({str(Path(path).parent) for path in metadata})
    root_numbers = {path: i for i, path in enumerate(roots)}
    index = {"schema": "epic16-assembly-v10-input-identities-v1", "assembly_receipt": identity(receipt_raw),
             "normal_terminal_from_ROOT_bound_original": final_status, "objects": records,
             "metadata_roots": roots, "metadata_identity_fields": ["root_index", "name", "bytes", "sha256"],
             "metadata": [[root_numbers[str(Path(path).parent)], Path(path).name, len(raw), io.sha(raw)]
                          for path, raw in sorted(metadata.items())],
             "all_listed_metadata_bodies_actually_read": True, "all_canonical_record_bodies_actually_read": True,
             "part_record_rows_read_inside_actual_receipts": True, "selected_part_record_bodies_independently_read_by_P": False,
             "selected_part_record_bodies_and_payloads_verified_by_fixed_assembler": True,
              "all_fixed_failed_parent_record_bodies_actually_read_by_P": True,
              "unused_parent_part_payloads_read_by_assembler_or_P": False,
             "unread_duplicate_source_and_selected_part_references": len(graph["REFERENCED_DUPLICATE_BODIES"]),
             "shared_source_graph": graph_pin, "metadata_definition_source": definitions_pin,
             "metadata_unique_complete_bytes_read": sum(map(len,metadata.values())),
             "metadata_input_receipt_at_assembly_validation": dict(REPORT["metadata_input_receipt"]),
             "old_GET_success_rewrite": False, "metadata_bodies_not_duplicated_here": True,
             "compact_index_does_not_reconstruct_original_bodies": True}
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
    candidates_raw = metadata_read(Path(args.candidate_manifest), io.read(Path(args.candidate_manifest), 65536))
    lock_raw = metadata_read(Path(args.runtime_lock), io.read(Path(args.runtime_lock), 65536))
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
                  assembly_schema="hepta.fixed-inputs.assembly.v10", original_GET_success_rewrite=False,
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
    need(all(metadata_read(Path(path), io.read(Path(path), 262144)) == raw
             for path, raw in assembly_metadata.items()), "assembly source metadata unchanged")
    need(metadata_read(originals/"receipt.json", io.read(originals/"receipt.json", 262144)) == receipt_raw and
         metadata_read(Path(args.candidate_manifest), io.read(Path(args.candidate_manifest), 65536)) == candidates_raw and
         metadata_read(Path(args.runtime_lock), io.read(Path(args.runtime_lock), 65536)) == lock_raw, "immutable metadata inputs")
    need(all(metadata_read(base/name, io.read(base/name, 65536)) == body for name, body in sources.items()), "source unchanged")
    bank = {"schema": "epic16-canonical-damaged-media-v1", "complete": True,
            "candidate_manifest_git": io.MANIFEST_GIT, "candidate_manifest_sha256": io.MANIFEST_SHA,
            "assembly_receipt_sha256": io.sha(receipt_raw), "assembly_status_sha256": io.sha(status_raw),
            "original_transport_schema": "hepta.fixed-inputs.assembly.v10", "runtime_lock_sha256": io.sha(lock_raw),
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
