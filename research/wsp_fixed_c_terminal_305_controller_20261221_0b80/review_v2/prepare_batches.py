"""Prepare opaque private input packages and plan argv; never runs a provider or graph."""
import argparse
import ast
import io
import json
import os
from pathlib import Path
import time
import zipfile

import controller_common as c
import colab_private_protocol as official


def main(args):
    start, cpu = time.monotonic(), time.process_time()
    source = Path(__file__).resolve().parent
    c.need(c.pin(c.read(source / "colab_private_protocol.py", 65536))["sha256"] ==
           c.OFFICIAL_SHA, "unchanged official private-input contract")
    frozen_raw = c.read(source / "SOURCE_MANIFEST_FROZEN.json", 1 << 20)
    frozen = c.unique(frozen_raw)
    c.need(frozen["schema"] == "fixed-c-source-manifest-v2" and frozen["event"] == c.EVENT,
           "reviewed source manifest")
    for row in frozen["files"]:
        c.read(source / row["name"], 1 << 20, row)
    entry = c.read(source / "stage_entry.py", 1 << 20)
    code = c.read(source / "CODE.zip", 1 << 20)
    c.need(c.pin(entry) == frozen["entry"] and c.pin(code) == frozen["code_zip"],
           "frozen runnable source identities")
    c.open_zip(code, 1 << 20, c.CODE_NAMES)
    _meta, cases = c.load_master(Path(args.master))
    phase = args.phase
    phase_key = "candidate_files" if phase == "construct" else "evaluation_files"
    seal, seal_raw = None, None
    candidate_map = {}
    if phase == "audit":
        c.need(args.seal and args.candidate_index, "global release required before audit packaging")
        seal_raw = c.read(Path(args.seal), 4 << 20)
        seal = c.unique(seal_raw)
        c.need(seal["schema"] == "fixed-c-global-candidate-seal-v2" and
               seal["event"] == c.EVENT and seal["all_305_cases_sealed"] is True and
               seal["unknown_jobs"] == [] and len(seal["batches"]) == 20 and
               [r["index"] for r in seal["cases"]] == list(range(305)),
               "complete candidate release")
        candidate_index = c.unique(c.read(Path(args.candidate_index), 1 << 20))
        c.need(candidate_index["schema"] == "fixed-c-candidate-artifact-paths-v2" and
               candidate_index["global_seal"] == c.pin(seal_raw), "sealed artifact path index")
        candidate_map = {r["batch_index"]: r for r in candidate_index["files"]}
        c.need(set(candidate_map) == set(range(20)), "all candidate artifact paths")
    else:
        c.need(args.seal is None and args.candidate_index is None,
               "construction cannot receive a prior candidate/audit release")
    paths = {"fixed241": Path(args.fixed241_archive),
             "confirmation64": Path(args.confirm64_archive)}
    archives = {}
    archive_cost = {}
    for label, path in paths.items():
        body = c.read(path, 100 << 20, c.ARCHIVES[label])
        archive_cost[label] = c.pin(body)
        z = zipfile.ZipFile(io.BytesIO(body))
        c.need(len(z.namelist()) == len(set(z.namelist())), "original archive member uniqueness")
        archives[label] = z
    root = Path(args.output)
    c.need(root.is_absolute() and not root.exists(), "new private preparation directory")
    root.mkdir(mode=0o700, parents=False, exist_ok=False)
    c.create(root / "stage_entry.py", entry)
    c.create(root / "CODE.zip", code)
    if seal_raw is not None:
        c.create(root / "GLOBAL_SEAL.json", seal_raw)
    records, output_bytes, opaque_reads = [], len(entry) + len(code) + (len(seal_raw) if seal_raw else 0), 0
    for batch_index in range(20):
        if time.monotonic() - start > 90 or time.process_time() - cpu > 45:
            raise RuntimeError("metadata packaging budget exhausted; no dispatch has occurred")
        batch_cases = cases[batch_index * 16:min(305, (batch_index + 1) * 16)]
        directory = root / f"{phase}_{batch_index:02d}"
        directory.mkdir(mode=0o700)
        request_id = c.task_id(phase, batch_index)
        objects = {}
        for case in batch_cases:
            z = archives[case["source_stage"]]
            for ref in case[phase_key].values():
                old = objects.get(ref["object"])
                if old is not None:
                    c.need(c.pin(old) == {k: ref[k] for k in ("bytes", "sha256")}, "dedup identity")
                    continue
                info = z.getinfo(ref["object"])
                c.need(info.file_size == ref["bytes"] <= 4 << 20, "opaque member bound")
                body = z.read(info)  # Outer archival container only; no inner scientific decode.
                c.need(c.pin(body) == {k: ref[k] for k in ("bytes", "sha256")}, "opaque input pin")
                objects[ref["object"]] = body
                opaque_reads += 1
        payload = c.archive_bytes(list(objects.items()), 4 << 20)
        c.create(directory / "PAYLOAD.zip", payload)
        batch = dict(schema="fixed-c-batch-v2", event=c.EVENT, phase=phase,
                     batch_index=batch_index, request_id=request_id,
                     master_metadata_sha256=c.MASTER_SHA, cases=batch_cases,
                     entry_sha256=c.pin(entry)["sha256"],
                     code_zip_sha256=c.pin(code)["sha256"],
                     global_seal=None if seal_raw is None else c.pin(seal_raw))
        batch_raw = c.jb(batch)
        c.need(len(batch_raw) <= 4 << 20, "private batch metadata size")
        c.create(directory / "BATCH.json", batch_raw)
        inputs = [("BATCH.json", directory / "BATCH.json", batch_raw),
                  ("CODE.zip", root / "CODE.zip", code),
                  ("PAYLOAD.zip", directory / "PAYLOAD.zip", payload)]
        if phase == "audit":
            candidate_ref = candidate_map[batch_index]
            candidate = c.read(Path(candidate_ref["path"]), c.OUTPUT_CAP, candidate_ref)
            c.need(c.pin(candidate) == seal["batches"][batch_index]["artifact"],
                   "same sealed candidate artifact")
            c.create(directory / "CANDIDATES.zip", candidate)
            inputs += [("GLOBAL_SEAL.json", root / "GLOBAL_SEAL.json", seal_raw),
                       ("CANDIDATES.zip", directory / "CANDIDATES.zip", candidate)]
        rows = [dict(name=name, path=str(path), **c.pin(raw)) for name, path, raw in inputs]
        declaration = dict(schema="hepta-private-input-manifest-v1", owning_task=request_id,
                           is_private=True, license_name=args.license,
                           total_bytes=sum(r["bytes"] for r in rows), files=rows)
        declaration_raw = c.jb(declaration)
        # Normal official validation/pack; no allocation, plan, execute, SDK, or authentication.
        official.declaration(declaration_raw, request_id)
        c.need(len(declaration_raw) <= 128 << 10, "formal declaration size")
        protocol = official.plan_contract(declaration_raw, request_id)
        declaration_path = directory / "PRIVATE_INPUT_MANIFEST.json"
        c.create(declaration_path, declaration_raw)
        argv = ["hepta-compute", "plan", "--provider", "colab", "--account", args.account,
                "--accelerator", "cpu", "--timeout", "60", "--request-id", request_id,
                "--source", str(root / "stage_entry.py"), "--private-input-manifest",
                str(declaration_path), "--colab-private-inputs-v1",
                "--artifact", "FIXED_C_RESULT.zip", "--json"]
        records.append(dict(batch_index=batch_index, request_id=request_id,
                            cases=[x["index"] for x in batch_cases],
                            batch_path=str(directory / "BATCH.json"), batch=c.pin(batch_raw),
                            declaration_path=str(declaration_path), declaration=c.pin(declaration_raw),
                            private_inventory=[{k: r[k] for k in ("name", "bytes", "sha256")} for r in rows],
                            private_protocol=protocol, plan_argv=argv,
                            dispatch_attempts=0, account_binding_verified=False))
        output_bytes += sum(len(raw) for name, _path, raw in inputs
                            if name not in ("CODE.zip", "GLOBAL_SEAL.json")) + len(declaration_raw)
        c.need(output_bytes <= 128 << 20, "metadata preparation output cap")
    index = dict(schema="fixed-c-prepared-batches-v2", event=c.EVENT, phase=phase,
                 master_metadata_sha256=c.MASTER_SHA, source_manifest=c.pin(frozen_raw),
                 entry=c.pin(entry), code_zip=c.pin(code), archives=archive_cost,
                 batches=records, exact_case_count=305, input_role=phase_key,
                 account=args.account, allocation_or_dispatch_performed=False,
                 old_unknown_job_untouched=True,
                 original_archival_objects_read=opaque_reads,
                 inner_gzip_inflations=0, scientific_JSON_decodes=0,
                 actual_graph_forwards=0, Actor=0, LP=0, Bellman_max_DP=0,
                 own_output_bytes_before_index=output_bytes,
                 cpu_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-start,
                 global_seal=None if seal_raw is None else c.pin(seal_raw))
    index_raw = c.jb(index)
    c.need(output_bytes + len(index_raw) <= 128 << 20, "complete metadata output cap")
    c.create(root / "PREPARED_INDEX.json", index_raw)
    print(json.dumps({"prepared_index": c.pin(index_raw), "phase": phase,
                      "cases": 305, "batches": 20, "plan_or_dispatch": False,
                      "account_binding_verified": False}))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--master", required=True)
    p.add_argument("--fixed241-archive", required=True)
    p.add_argument("--confirm64-archive", required=True)
    p.add_argument("--phase", required=True, choices=("construct", "audit"))
    p.add_argument("--account", required=True,
                   help="Explicit reviewed provider account; this script does not establish ownership.")
    p.add_argument("--license", default="LicenseRef-Hepta-Private")
    p.add_argument("--output", required=True)
    p.add_argument("--seal")
    p.add_argument("--candidate-index")
    main(p.parse_args())
