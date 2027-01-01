"""Bounded, read-only audit of eight preselected speakers in the original JSON ZIP."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import zipfile
from collections import Counter, defaultdict
from itertools import combinations

ARCHIVE_SHA = "1de3299baaa6a13d8bcd458a688c94f2288a0ecca8b5a6817a055b393f5a98a6"
ARCHIVE_BYTES = 64938
SPLITS = {"train": ("s2", "s3", "s6", "s7"),
          "dev": ("s4", "s8"), "test": ("s5", "s10")}
SPEAKERS = tuple(s for values in SPLITS.values() for s in values)
FIELDS = ("SPKR", "BLOCK", "INDEX", "SUBINDEX", "COND",
          "UTTERANCE", "STATUS", "TRANSCRIPTION")
LIMITS = {"archive_bytes": 1048576, "entries": 128,
          "member_bytes": 65536, "selected_uncompressed_bytes": 524288,
          "records_per_speaker": 100, "output_bytes_per_file": 4194304}
MEMBER_NAMES = {s: "lombardgrid/json/" + s + ".json" for s in SPEAKERS}


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(path, value):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True,
                     indent=2, allow_nan=False).encode("utf-8") + b"\n"
    if len(raw) > LIMITS["output_bytes_per_file"]:
        raise ValueError("AUDIT_OUTPUT_CAP")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"name": path.name, "bytes": len(raw), "sha256": sha(raw)}


def unique_object(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("DUPLICATE_JSON_OBJECT_KEY:" + key)
        out[key] = value
    return out


def count_values(values):
    counts = Counter(canonical(v) for v in values)
    return [{"raw_value": json.loads(k), "count": counts[k]}
            for k in sorted(counts)]


def record_ref(item):
    return {"speaker_file": item["speaker_file"], "row_index_zero_based": item["row0"]}


def field_statistics(items):
    result = {}
    for field in FIELDS:
        vals = [item["raw"][field] for item in items]
        result[field] = {"present": len(vals),
                         "types": dict(sorted(Counter(type(v).__name__ for v in vals).items())),
                         "literal_frequencies": count_values(vals),
                         "empty_strings": sum(v == "" for v in vals),
                         "null_values": sum(v is None for v in vals)}
    return result


def grouped(items, fields):
    result = defaultdict(list)
    for item in items:
        result[tuple(item["raw"][k] for k in fields)].append(item)
    return result


def key_audit(items, fields):
    groups = grouped(items, fields)
    duplicates = [{"key": dict(zip(fields, key)),
                   "rows": [record_ref(x) for x in rows]}
                  for key, rows in sorted(groups.items()) if len(rows) > 1]
    return {"fields": list(fields), "rows": len(items), "distinct_keys": len(groups),
            "duplicate_groups": len(duplicates),
            "duplicate_extra_rows": sum(len(x["rows"]) - 1 for x in duplicates),
            "duplicates": duplicates}


def index_blocks(items):
    result = []
    for key, rows in sorted(grouped(items, ("SPKR", "BLOCK", "INDEX")).items()):
        result.append({"key": dict(zip(("SPKR", "BLOCK", "INDEX"), key)),
                       "rows": len(rows),
                       "condition_counts": count_values(x["raw"]["COND"] for x in rows),
                       "subindex_counts": count_values(x["raw"]["SUBINDEX"] for x in rows)})
    return result


def pair_index(items):
    pairs = []
    for key, rows in sorted(grouped(items, ("SPKR", "UTTERANCE")).items()):
        conditions = Counter(x["raw"]["COND"] for x in rows)
        exact = conditions == Counter({"p": 1, "l": 1})
        pair = {"key": {"SPKR": key[0], "UTTERANCE": key[1]},
                "condition_counts": dict(sorted(conditions.items())),
                "exact_one_plain_one_lombard": exact,
                "rows": [{**record_ref(x), "take_key":
                          {k: x["raw"][k] for k in ("SPKR", "BLOCK", "INDEX", "SUBINDEX")},
                          "COND": x["raw"]["COND"], "STATUS": x["raw"]["STATUS"],
                          "TRANSCRIPTION": x["raw"]["TRANSCRIPTION"]} for x in rows]}
        if exact:
            p = next(x["raw"] for x in rows if x["raw"]["COND"] == "p")
            l = next(x["raw"] for x in rows if x["raw"]["COND"] == "l")
            pair["both_CORRECT"] = p["STATUS"] == l["STATUS"] == "CORRECT"
            pair["raw_transcription_equal"] = p["TRANSCRIPTION"] == l["TRANSCRIPTION"]
            pair["both_transcriptions_literal_dash"] = p["TRANSCRIPTION"] == l["TRANSCRIPTION"] == "-"
        pairs.append(pair)
    return pairs


def pair_summary(pairs):
    exact = [p for p in pairs if p["exact_one_plain_one_lombard"]]
    return {"prompt_keys": len(pairs), "exact_p_l_pairs": len(exact),
            "nonpaired_groups": [p for p in pairs if not p["exact_one_plain_one_lombard"]],
            "both_CORRECT_pairs": sum(p["both_CORRECT"] for p in exact),
            "pairs_containing_nonCORRECT": sum(not p["both_CORRECT"] for p in exact),
            "raw_transcription_equal_pairs": sum(p["raw_transcription_equal"] for p in exact),
            "both_literal_dash_pairs": sum(p["both_transcriptions_literal_dash"] for p in exact)}


def literal_sets(items):
    prompts = {x["raw"]["UTTERANCE"] for x in items}
    trans = {x["raw"]["TRANSCRIPTION"] for x in items}
    non_dash = trans - {"-"}
    return {"UTTERANCE": prompts, "TRANSCRIPTION_raw": trans,
            "TRANSCRIPTION_literal_not_dash": non_dash,
            "all_annotated_literal_strings_without_dash": prompts | non_dash}


def intersections(left, right):
    a, b = literal_sets(left), literal_sets(right)
    same = {k: sorted(a[k] & b[k]) for k in a}
    cross = {
        "left_UTTERANCE_right_TRANSCRIPTION_literal_not_dash":
            sorted(a["UTTERANCE"] & b["TRANSCRIPTION_literal_not_dash"]),
        "left_TRANSCRIPTION_literal_not_dash_right_UTTERANCE":
            sorted(a["TRANSCRIPTION_literal_not_dash"] & b["UTTERANCE"])}
    return {"same_field_intersections": same, "cross_field_intersections": cross}


def analyze(items):
    speakers = {s: [x for x in items if x["raw"]["SPKR"] == s] for s in SPEAKERS}
    splits = {n: [x for x in items if x["raw"]["SPKR"] in ss] for n, ss in SPLITS.items()}
    pairs = pair_index(items)
    by_speaker = {}
    for s, rows in speakers.items():
        local_pairs = [p for p in pairs if p["key"]["SPKR"] == s]
        by_speaker[s] = {"split": next(k for k, ss in SPLITS.items() if s in ss),
                         "records": len(rows), "field_statistics": field_statistics(rows),
                         "pair_summary": pair_summary(local_pairs),
                         "block_index_condition": index_blocks(rows)}
    by_split = {}
    for name, rows in splits.items():
        lp = [p for p in pairs if p["key"]["SPKR"] in SPLITS[name]]
        sets = literal_sets(rows)
        by_split[name] = {"speakers": list(SPLITS[name]), "records": len(rows),
                          "field_statistics": field_statistics(rows),
                          "pair_summary": pair_summary(lp),
                          "distinct_literal_counts": {k: len(v) for k, v in sets.items()}}
    exceptional = [{**record_ref(x), "raw": x["raw"]} for x in items
                   if x["raw"]["STATUS"] != "CORRECT" or x["raw"]["TRANSCRIPTION"] != "-"]
    duplicate_rows = defaultdict(list)
    for x in items:
        duplicate_rows[canonical(x["raw"])].append(record_ref(x))
    result = {
        "schema": "hepta.b04.eight-speaker-literal-metadata-audit.v1",
        "scope": "Exact selected metadata only; no media or time/alignment inference",
        "fixed_splits": {k: list(v) for k, v in SPLITS.items()},
        "records": len(items), "field_names": list(FIELDS),
        "field_statistics": field_statistics(items),
        "by_speaker": by_speaker, "by_split": by_split,
        "status_transcription_cross_counts": [
            {"STATUS": a, "TRANSCRIPTION_is_literal_dash": b, "count": n}
            for (a, b), n in sorted(Counter((x["raw"]["STATUS"],
                x["raw"]["TRANSCRIPTION"] == "-") for x in items).items())],
        "exceptional_records_unchanged": exceptional,
        "WRONG_but_TRANSCRIPTION_equals_UTTERANCE": [
            x for x in exceptional if x["raw"]["STATUS"] == "WRONG"
            and x["raw"]["TRANSCRIPTION"] == x["raw"]["UTTERANCE"]],
        "non_dash_transcription_not_six_characters": [
            x for x in exceptional if x["raw"]["TRANSCRIPTION"] != "-"
            and len(x["raw"]["TRANSCRIPTION"]) != 6],
        "pair_summary": pair_summary(pairs),
        "key_audits": [key_audit(items, fields) for fields in
            (("SPKR", "BLOCK", "INDEX", "SUBINDEX"),
             ("SPKR", "INDEX", "SUBINDEX"),
             ("SPKR", "COND", "UTTERANCE"))],
        "identical_raw_record_duplicates": [v for v in duplicate_rows.values() if len(v) > 1],
        "split_intersections": [
            {"left": a, "right": b, **intersections(splits[a], splits[b])}
            for a, b in combinations(SPLITS, 2)],
        "speaker_intersections": [
            {"left": a, "right": b, **intersections(speakers[a], speakers[b])}
            for a, b in combinations(SPEAKERS, 2)],
        "no_normalization_or_transcription_substitution": True,
        "text_expansion_to_words_performed": False,
        "media_filenames_or_timestamps_verified": False}
    return result, pairs


def main():
    if len(sys.argv) != 3:
        raise ValueError("ARCHIVE_AND_FRESH_OUTPUT_REQUIRED")
    began = time.monotonic()
    archive, output = map(Path, sys.argv[1:])
    if not archive.is_file() or archive.stat().st_size != ARCHIVE_BYTES:
        raise ValueError("EXACT_ARCHIVE_SIZE_BEFORE_READ")
    raw = archive.read_bytes()
    if len(raw) != ARCHIVE_BYTES or sha(raw) != ARCHIVE_SHA:
        raise ValueError("EXACT_ARCHIVE_IDENTITY")
    if len(raw) > LIMITS["archive_bytes"]:
        raise ValueError("ARCHIVE_CAP")
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    items, member_pins, total, directory = [], [], 0, []
    with zipfile.ZipFile(archive) as z:
        infos = z.infolist()
        if len(infos) > LIMITS["entries"] or len({i.filename for i in infos}) != len(infos):
            raise ValueError("ZIP_ENTRY_COUNT_OR_DUPLICATE")
        for i in infos:
            directory.append({"name": i.filename, "bytes": i.file_size,
                              "compressed_bytes": i.compress_size, "crc32": format(i.CRC, "08x"),
                              "directory": i.is_dir()})
        for s in SPEAKERS:
            name = MEMBER_NAMES[s]
            i = z.getinfo(name)
            if i.is_dir() or i.flag_bits & 1 or i.file_size > LIMITS["member_bytes"]:
                raise ValueError("SELECTED_MEMBER_ADMISSION")
            total += i.file_size
            if total > LIMITS["selected_uncompressed_bytes"]:
                raise ValueError("SELECTED_EXPANSION_CAP")
            body = z.read(i)  # Full read verifies the ZIP member CRC.
            value = json.loads(body.decode("utf-8"), object_pairs_hook=unique_object)
            if type(value) is not list or len(value) != LIMITS["records_per_speaker"]:
                raise ValueError("SELECTED_RECORD_COUNT")
            for ordinal, row in enumerate(value):
                if type(row) is not dict or set(row) != set(FIELDS):
                    raise ValueError("EXACT_SELECTED_FIELDSET")
                if any(type(row[k]) is not str for k in FIELDS) or row["SPKR"] != s:
                    raise ValueError("EXACT_SELECTED_FIELD_TYPES_OR_SPEAKER")
                items.append({"speaker_file": name, "row0": ordinal, "raw": row})
            member_pins.append({"speaker": s, "name": name, "bytes": len(body),
                                "compressed_bytes": i.compress_size, "crc32": format(i.CRC, "08x"),
                                "sha256": sha(body), "full_read_crc_verified": True,
                                "duplicate_json_keys": False, "records": len(value)})
    stats, pairs = analyze(items)
    identities = {"schema": "hepta.b04.eight-speaker-source-identities.v1",
                  "archive": {"path": str(archive), "bytes": len(raw), "sha256": sha(raw),
                              "md5": hashlib.md5(raw).hexdigest()},
                  "central_directory_only": directory, "selected_members": member_pins,
                  "selected_uncompressed_bytes": total,
                  "nonselected_JSON_bodies_read_by_this_auditor": 0}
    outputs = [write_json(output / "SOURCE_IDENTITIES_V1.json", identities),
               write_json(output / "METADATA_STATISTICS_V1.json", stats),
               write_json(output / "PAIR_INDEX_V1.json",
                          {"schema": "hepta.b04.literal-p-l-pair-index.v1",
                           "scope": "Metadata row links; not timestamp or audiovisual sync proof",
                           "pairs": pairs})]
    if archive.read_bytes() != raw:
        raise ValueError("ARCHIVE_CHANGED")
    receipt = {"schema": "hepta.b04.metadata-audit-run.v1",
               "status": "COMPLETED_METADATA_ONLY", "auditor": {
                   "path": str(Path(__file__).resolve()), "bytes": Path(__file__).stat().st_size,
                   "sha256": sha(Path(__file__).read_bytes())},
               "archive_unchanged": True, "selected_members": len(member_pins),
               "records": len(items), "outputs": outputs, "limits": LIMITS,
               "elapsed_seconds": time.monotonic() - began,
               "network": 0, "media_reads": 0, "models": 0, "training": 0,
               "candidate_imports": 0, "scientific_reference_calls": 0,
               "normalization": 0, "ZIP_member_reads": len(member_pins)}
    write_json(output / "AUDIT_RUN_RECEIPT_V1.json", receipt)
    print(json.dumps({"status": receipt["status"], "records": len(items),
                      "selected_members": len(member_pins),
                      "selected_uncompressed_bytes": total, "outputs": outputs,
                      "pair_summary": stats["pair_summary"],
                      "split_intersections": stats["split_intersections"]},
                     ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
