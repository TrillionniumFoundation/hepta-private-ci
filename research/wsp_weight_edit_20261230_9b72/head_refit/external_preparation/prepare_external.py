"""Prepare and freeze external inputs. Never imports or evaluates a model."""
import argparse
import json
import os
from pathlib import Path
import re
import resource
import signal
import struct
import sys
import time

from preparation_io import encode, load_core, publish, read_bound, require, sha, verify_package
from exposure_match import scan
from selection import select


def alarm_handler(*_):
    raise TimeoutError("bounded preparation time exhausted")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True); parser.add_argument("--protocol-sha256", required=True)
    args = parser.parse_args()
    os.umask(0o077)
    here = Path(__file__).resolve().parent
    protocol, plan, sources = verify_package(here, args.protocol, args.protocol_sha256)
    output = here / "prepared_private"
    output.mkdir(mode=0o700, exist_ok=False)
    require(output.resolve() == output, "new fixed preparation directory")
    started, cpu = time.monotonic(), time.process_time()
    child0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = {"schema": "hepta.speech-stage-e.preparation-result.v1", "status": "FAILED",
        "protocol_sha256": args.protocol_sha256, "source_rows": 0, "candidate_audio_decodes": 0,
        "resampled_rows": 0, "selected_rows": 0, "checkpoint_loads": 0, "model_calls": 0,
        "scientific_quality_evaluations": 0, "selection_uses_model_quality": False,
        "global_historical_nonexposure_proven": False, "original_environment_changed": False}
    signal.signal(signal.SIGALRM, alarm_handler); signal.alarm(600)
    try:
        source_pin = {"bytes": plan["source"]["expected_bytes"], "sha256": plan["source"]["expected_sha256"]}
        source_raw = read_bound(here / "source_private/source.parquet", source_pin)
        import pyarrow as pa
        import pyarrow.parquet as pq
        table = pq.read_table(pa.BufferReader(source_raw), columns=["id", "speaker_id", "chapter_id", "audio"], use_threads=False)
        rows = table.to_pylist()
        require(len(rows) == plan["source"]["expected_rows"] == 73, "complete pinned source pool")
        inventory = []
        for i, row in enumerate(rows):
            id = row["id"]
            require(type(id) is str and re.fullmatch(r"1272-[0-9]+-[0-9]{4}", id) is not None
                    and row["speaker_id"] == 1272 and str(row["chapter_id"]) == id.split("-")[1], "source row identity")
            raw = row["audio"]["bytes"]
            require(type(raw) is bytes and len(raw) <= plan["source"]["maximum_encoded_bytes_per_row"]
                    and Path(row["audio"]["path"]).name == id + ".flac", "bounded encoded source identity")
            inventory.append({"id": id, "speaker_id": 1272, "chapter_id": row["chapter_id"], "source_row": i,
                              "encoded_bytes": len(raw), "encoded_FLAC_sha256": sha(raw)})
        require(len({r["id"] for r in inventory}) == 73, "73 distinct source IDs")
        result["source_rows"] = len(inventory)
        pool = {"schema": "hepta.speech-stage-e.encoded-pool.v1", "source": source_pin,
                "plan_sha256": sha(sources["SCIENTIFIC_PLAN.declared.public.json"]),
                "frozen_before_candidate_audio_decode": True, "model_calls": 0, "records": inventory}
        result["encoded_pool"] = publish(output / "POOL_ENCODED.frozen.private.json", encode(pool))
        core = load_core(here, sources)
        coefficient_bytes = sources["RESAMPLE_COEFFICIENTS.f64le"]
        records, prefixes = [], []
        for i, row in enumerate(rows):
            pcm16, decoder_meta = core.decode_flac(row["audio"]["bytes"])
            result["candidate_audio_decodes"] += 1
            prefix, processed_meta = core.resample_pcm(pcm16, coefficient_bytes)
            result["resampled_rows"] += 1
            records.append({**inventory[i], **decoder_meta, **processed_meta})
            prefixes.append(prefix)
            if (i + 1) % 16 == 0:
                print(json.dumps({"phase": "deterministic_preparation", "rows": i + 1}), flush=True)
        audit_pin = protocol["known_FSDD_exposure"]
        audit = json.loads(read_bound(audit_pin["path"], audit_pin))
        require(len(audit["records"]) == 3000 and audit["cross_research_exposure_union_count"] == 3000
                and audit["cross_research_unexposed_count"] == 0, "complete known exposed FSDD pool")
        known = {row[key] for row in audit["records"] for key in ("source_sha256", "pcm_prefix_sha256", "length_and_pcm_sha256")}
        historical_ids, query_pin = scan(records, here, output)
        result["candidate_exposure_query"] = query_pin
        selection = plan["selection"]
        chosen, summary = select(records, known, historical_ids, selection["namespace"], plan["source"]["revision"], selection["count"])
        members = {"schema": "hepta.speech-stage-e.frozen-members.v1", "source": source_pin,
            "encoded_pool": result["encoded_pool"], "candidate_exposure_query": query_pin,
            "selection": summary, "records": [records[i] for i in chosen],
            "frozen_before_prepared_PCM_publication_and_model_evaluation": True,
            "global_historical_nonexposure_proven": False,
            "exposure": protocol["exposure_label"], "model_calls_before_freeze": 0}
        result["members"] = publish(output / "MEMBERS.frozen.private.json", encode(members))
        pcm = b"".join(prefixes[i] for i in chosen)
        valid_lengths = [records[i]["valid_samples"] for i in chosen]
        lengths = struct.pack("<64I", *valid_lengths)
        pcm_pin = publish(output / "speech.external.s16le", pcm)
        length_pin = publish(output / "speech.external.valid.u32le", lengths)
        samples = struct.unpack("<262144h", pcm)
        normalized = struct.pack("<262144d", *(v / 32768 for v in samples))
        identity_source = {"shape": [64, 4096], "dtype": "torch.float64", "device": "cpu", "sha256": sha(normalized)}
        normalized_lengths = struct.pack("<64q", *valid_lengths)
        manifest = {"schema": "hepta.speech-stage-e.inputs.v1", "protocol_sha256": args.protocol_sha256,
            "plan_sha256": sha(sources["SCIENTIFIC_PLAN.declared.public.json"]), "source": source_pin,
            "members": result["members"], "candidate_exposure_query": query_pin,
            "preprocess_qualification": protocol["preprocess_qualification"],
            "records": members["records"], "selected_count": 64, "speaker_ids": [1272],
            "files": {pcm_pin["file"]: {k: pcm_pin[k] for k in ("bytes", "sha256")},
                      length_pin["file"]: {k: length_pin[k] for k in ("bytes", "sha256")}},
            "normalized": {"speech.source": identity_source, "speech.target": identity_source,
                "speech.lengths": {"shape": [64], "dtype": "torch.int64", "device": "cpu", "sha256": sha(normalized_lengths)}},
            "exposure": protocol["exposure_label"], "global_historical_nonexposure_proven": False,
            "known_FSDD_audit": audit_pin, "historical_matching_ids_excluded": sorted(historical_ids),
            "selection_uses_model_quality": False, "model_calls_before_input_freeze": 0,
            "attribution": {"authors": plan["source"]["upstream_authors"], "source": plan["source"]["provenance"],
                "license": plan["source"]["upstream_license"],
                "conversion": "lossless FLAC decode, frozen 41-tap 16k to 8k FIR, ties-even PCM16 quantization, first 4096 sample prefix and zero padding"}}
        result["input_manifest"] = publish(output / "INPUT_MANIFEST.private.json", encode(manifest))
        require("torch" not in sys.modules, "no model framework imported during data preparation")
        read_bound(here / "source_private/source.parquet", source_pin)
        verify_package(here, args.protocol, args.protocol_sha256)
        result.update(status="COMPLETED_FROZEN_64_INPUTS_NO_MODEL_EVALUATION", selected_rows=64,
                      all_source_identities_after_pass=True, selection_summary={k: v for k, v in summary.items() if k != "groups"})
    except Exception as error:
        result["error"] = {"type": type(error).__name__, "message": str(error)[:400]}
    finally:
        signal.alarm(0)
    child1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    result.update(wall_seconds=time.monotonic() - started, CPU_seconds=time.process_time() - cpu,
        children_CPU_seconds=child1.ru_utime + child1.ru_stime - child0.ru_utime - child0.ru_stime,
        peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024)
    receipt = publish(here / "PREPARATION_RESULT.public.json", encode(result))
    print(json.dumps({"status": result["status"], "receipt": receipt, "selected_rows": result["selected_rows"], "error": result.get("error")}))
    return 0 if result["status"] == "COMPLETED_FROZEN_64_INPUTS_NO_MODEL_EVALUATION" else 1


if __name__ == "__main__":
    raise SystemExit(main())
