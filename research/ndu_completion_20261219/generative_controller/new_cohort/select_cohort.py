"""Frozen participant selection and isolated text inputs; no model execution."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
import os
from pathlib import Path
import time
import unicodedata
import urllib.request

PLAN_SHA = "1ac0f80cd9c0935742d18f3eb1b93eb060e1c023fdaf8dd8286de687f762886e"
EXCLUSIONS_SHA = "1d3db481697fa923197c7f2c5e274335788e0d93301e637b855701b5d90d895b"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def need(condition, message):
    if not condition:
        raise ValueError(message)


def write(path, value, mode=0o644):
    raw = (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)+"\n").encode()
    with Path(path).open("xb") as handle:
        os.fchmod(handle.fileno(), mode)
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    return {"bytes": len(raw), "sha256": digest(raw)}


def canonical(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def damage(text):
    return "".join(char if i % 2 == 0 or char.isspace() else "_" for i, char in enumerate(text))


def rank(seed, domain, *values):
    raw = json.dumps([seed, domain, *values], ensure_ascii=False, separators=(",", ":")).encode()
    return digest(raw), tuple(values)


def verify_source(path, expected):
    raw = Path(path).read_bytes()
    need(len(raw) == expected["bytes"], "source length mismatch: "+expected["name"])
    blob = hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    need(blob == expected["git_blob_sha1"], "source Git blob mismatch: "+expected["name"])
    return {"name": expected["name"], "bytes": len(raw), "git_blob_sha1": blob, "sha256": digest(raw)}


def fetch_sources(plan, directory):
    directory.mkdir(parents=True, exist_ok=True)
    identities = []
    for expected in plan["source"]["files"]:
        path = directory/expected["name"]
        if not path.exists():
            url = ("https://raw.githubusercontent.com/"+plan["source"]["repository"]+"/"+
                   plan["source"]["revision"]+"/"+expected["name"])
            partial = path.with_name(path.name+".partial")
            total = 0
            with urllib.request.urlopen(url, timeout=45) as response, partial.open("xb") as handle:
                while True:
                    block = response.read(65536)
                    if not block:
                        break
                    total += len(block)
                    need(total <= expected["bytes"], "source exceeds frozen byte limit")
                    handle.write(block)
                handle.flush()
                os.fsync(handle.fileno())
            verify_source(partial, expected)
            os.replace(partial, path)
        identities.append(verify_source(path, expected))
    return identities


def load_rows(plan, directory):
    rows = []
    seen = set()
    for source in plan["source"]["files"]:
        with (directory/source["name"]).open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            need(set(plan["eligibility"]["required_columns"]) <= set(reader.fieldnames or []), "required annotation columns")
            for row in reader:
                key = tuple(row[field] for field in ("narration_id", "participant_id", "video_id"))
                need(all(type(x) is str and x for x in key), "empty source row identity")
                need(row["video_id"].split("_")[0] == row["participant_id"], "participant/video identity mismatch")
                identity = source["name"], key[0]
                need(identity not in seen, "duplicate source row identity")
                seen.add(identity)
                rows.append({"source_filename": source["name"], "narration_id": key[0], "participant_id": key[1],
                             "video_id": key[2], "narration": row["narration"]})
    return rows


def select(rows, plan, exclusions):
    old_participants = set(exclusions["participants"])
    old_captions = {r["canonical_caption_sha256"] for r in exclusions["records"]}
    old_inputs = {r["damaged_input_sha256"] for r in exclusions["records"]}
    counts = Counter(source_rows=len(rows))
    candidates = []
    for row in rows:
        text = row["narration"]
        reason = None
        if row["participant_id"] in old_participants:
            reason = "old_participant"
        elif not isinstance(text, str) or not 4 <= len(text) <= 63:
            reason = "character_length"
        elif not all(32 <= ord(c) <= 126 for c in text):
            reason = "non_printable_or_non_ascii"
        elif text != text.strip():
            reason = "outer_whitespace"
        elif "_" in text:
            reason = "literal_underscore"
        elif sum(i % 2 == 1 and not c.isspace() for i, c in enumerate(text)) < 2:
            reason = "too_few_missing_characters"
        elif digest(canonical(text).encode()) in old_captions:
            reason = "old_canonical_caption"
        elif digest(damage(text).encode()) in old_inputs:
            reason = "old_damaged_input"
        if reason:
            counts["excluded_"+reason] += 1
            continue
        values = tuple(row[field] for field in plan["row_rank_fields"])
        candidates.append(dict(row, canonical=canonical(text), damaged=damage(text), rank=rank(plan["seed"], "row", *values)))
    counts["eligible_before_deduplication"] = len(candidates)
    kept, captions, damaged_inputs = [], set(), set()
    for row in sorted(candidates, key=lambda x: x["rank"]):
        if row["canonical"] in captions:
            counts["excluded_global_canonical_duplicate"] += 1
        elif row["damaged"] in damaged_inputs:
            counts["excluded_global_damaged_duplicate"] += 1
        else:
            kept.append(row)
            captions.add(row["canonical"])
            damaged_inputs.add(row["damaged"])
    by_participant = defaultdict(list)
    for row in kept:
        by_participant[row["participant_id"]].append(row)
    per_person = plan["rows_per_participant"]
    eligible = [p for p, values in by_participant.items() if len(values) >= per_person]
    counts["rows_after_global_deduplication"] = len(kept)
    counts["participants_after_global_deduplication"] = len(by_participant)
    counts["eligible_participants"] = len(eligible)
    ranked = sorted(eligible, key=lambda p: rank(plan["seed"], "participant", p))
    if len(ranked) < plan["expected_participants"]:
        error = ValueError("insufficient eligible participants; frozen quota unchanged")
        error.selection_counts = dict(counts)
        raise error
    selected_participants = ranked[:plan["expected_participants"]]
    selected = {}
    pps = plan["participants_per_split"]
    for index, split in enumerate(plan["split_order"]):
        participants = selected_participants[index*pps:(index+1)*pps]
        selected[split] = [row for participant in participants for row in by_participant[participant][:per_person]]
    all_rows = [row for split in plan["split_order"] for row in selected[split]]
    need(len(all_rows) == plan["expected_rows"], "selection quota")
    need(len({r["canonical"] for r in all_rows}) == len(all_rows)
         and len({r["damaged"] for r in all_rows}) == len(all_rows), "cross-split duplicate")
    return selected, dict(counts), {split: sorted({r["participant_id"] for r in values}) for split, values in selected.items()}


def save_selection(out, selected, counts, participants, source_ids, plan, freeze_commit):
    (out/"actor_inputs").mkdir()
    (out/"scoring_only").mkdir(mode=0o700)
    artifacts = []
    index = 0
    for split in plan["split_order"]:
        inputs, targets = [], []
        for row in selected[split]:
            inputs.append({"packet_index": index, "damaged_text": row["damaged"],
                           "input_bytes": len(row["damaged"].encode()), "input_sha256": digest(row["damaged"].encode())})
            targets.append({"packet_index": index, "target_text": row["narration"], "participant_id": row["participant_id"],
                            "narration_id": row["narration_id"], "video_id": row["video_id"], "source_filename": row["source_filename"]})
            index += 1
        input_name = "actor_inputs/INPUTS_"+split+".json"
        target_name = "scoring_only/TARGETS_"+split+".json"
        a = write(out/input_name, {"schema": "hepta.ndu.independent-text-inputs.v1", "experimental_split": split,
                  "target_content_included": False, "source_license": "CC BY-NC 4.0", "packets": inputs})
        b = write(out/target_name, {"schema": "hepta.ndu.independent-text-scoring-targets.v1", "experimental_split": split,
                  "actor_visible": False, "source_license": "CC BY-NC 4.0", "packets": targets}, mode=0o600)
        artifacts.extend([dict(a, name=input_name, role="actor_input"), dict(b, name=target_name, role="scoring_only")])
    result = {"schema": "hepta.ndu.independent-text-cohort-selection.v1", "passed": True, "model_calls": 0,
              "plan_sha256": PLAN_SHA, "exclusions_sha256": EXCLUSIONS_SHA, "plan_freeze_commit": freeze_commit,
              "selector_source_sha256": digest(Path(__file__).read_bytes()), "source_files": source_ids,
              "selection_counts": counts, "participants": participants, "rows_per_split": {k: len(v) for k, v in selected.items()},
              "all_split_participants_disjoint": sum(len(v) for v in participants.values()) == len(set().union(*map(set, participants.values()))),
              "source_license": "CC BY-NC 4.0", "artifacts": artifacts, "actor_launched": False,
              "target_files_isolated_from_actor_inputs": True, "semantic_video_alignment_validated": False,
              "sealed_test_scores_computed": False, "public_pretraining_contamination_known": False}
    write(out/"SELECTION_MANIFEST.json", result)
    return result


def main():
    parser = argparse.ArgumentParser()
    for name in ("plan", "exclusions", "source-dir", "out"):
        parser.add_argument("--"+name, required=True, type=Path)
    parser.add_argument("--plan-freeze-commit", required=True)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    try:
        plan_raw, exclusions_raw = args.plan.read_bytes(), args.exclusions.read_bytes()
        need(digest(plan_raw) == PLAN_SHA and digest(exclusions_raw) == EXCLUSIONS_SHA, "frozen selection inputs changed")
        need(len(args.plan_freeze_commit) == 40 and all(c in "0123456789abcdef" for c in args.plan_freeze_commit), "freeze commit required")
        plan, exclusions = json.loads(plan_raw), json.loads(exclusions_raw)
        if args.download:
            source_ids = fetch_sources(plan, args.source_dir)
        else:
            source_ids = [verify_source(args.source_dir/item["name"], item) for item in plan["source"]["files"]]
        selected, counts, participants = select(load_rows(plan, args.source_dir), plan, exclusions)
        result = save_selection(args.out, selected, counts, participants, source_ids, plan, args.plan_freeze_commit)
        print(json.dumps({"passed": True, "source_files": source_ids, "selection_counts": counts, "participants": participants,
                          "rows_per_split": result["rows_per_split"], "model_calls": 0, "wall_seconds": time.perf_counter()-started}), flush=True)
    except Exception as error:
        failure = {"passed": False, "type": type(error).__name__, "message": str(error),
                   "selection_counts": getattr(error, "selection_counts", None), "model_calls": 0,
                   "plan_sha256": PLAN_SHA, "wall_seconds": time.perf_counter()-started}
        write(args.out/"SELECTION_FAILURE.json", failure)
        print(json.dumps(failure), flush=True)
        raise


if __name__ == "__main__":
    main()
