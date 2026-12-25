"""Synthetic selection invariants checked before reading the real CSVs."""
import hashlib
import json
from pathlib import Path
import random
import tempfile

import select_cohort as selector

HERE = Path(__file__).resolve().parent


def main():
    plan = json.loads((HERE/"PLAN.json").read_text())
    rows = []
    for person in range(100, 114):
        for index in range(10):
            text = " ".join(f"{person:03}{index:03}")+" kitchen action"
            rows.append({"source_filename": "fixture.csv", "narration_id": f"r-{person}-{index}",
                         "participant_id": f"P{person}", "video_id": f"P{person}_01", "narration": text})
    def extra(identity, text, person="P999"):
        rows.append({"source_filename": "fixture.csv", "narration_id": identity,
                     "participant_id": person, "video_id": person+"_01", "narration": text})
    legacy = "legacy kitchen action"
    alter_missing = lambda text: text[:1]+"z"+text[2:]
    extra("canonical duplicate", rows[0]["narration"].upper())
    original = rows[1]["narration"]
    position = next(i for i, c in enumerate(original) if i % 2 == 1 and not c.isspace())
    extra("damaged duplicate", original[:position]+"z"+original[position+1:])
    extra("old participant", "independent old person", "P02")
    extra("old caption", legacy)
    extra("old damaged", alter_missing(legacy))
    extra("unicode", "invalid é caption")
    extra("underscore", "invalid _ caption")
    extra("too long", "x"*64)
    extra("outer whitespace", " visible caption")
    extra("no missing positions", "a b c d")
    exclusions = {"participants": ["P02"], "records": [{"canonical_caption_sha256": selector.digest(selector.canonical(legacy).encode()),
                   "damaged_input_sha256": selector.digest(selector.damage(legacy).encode())}]}
    selected, counts, people = selector.select(rows, plan, exclusions)
    assert {k: len(v) for k, v in selected.items()} == {"train": 32, "calibration": 32, "sealed_test": 32}
    assert len(set().union(*map(set, people.values()))) == 12 and all(len(p) == 4 for p in people.values())
    assert all(counts["excluded_"+name] > 0 for name in ("old_participant", "old_canonical_caption", "old_damaged_input",
               "non_printable_or_non_ascii", "literal_underscore", "character_length", "outer_whitespace", "too_few_missing_characters"))
    assert counts["excluded_global_canonical_duplicate"] > 0 and counts["excluded_global_damaged_duplicate"] > 0
    shuffled = list(rows)
    random.Random(137).shuffle(shuffled)
    assert selector.select(shuffled, plan, exclusions) == (selected, counts, people)
    try:
        selector.select([r for r in rows if r["participant_id"] in {f"P{p}" for p in range(100, 111)}], plan, exclusions)
    except ValueError as error:
        assert error.selection_counts["eligible_participants"] == 11
    else:
        raise AssertionError("silently reduced participant quota")
    with tempfile.TemporaryDirectory(prefix="ndu-cohort-selector-check-") as directory:
        out = Path(directory)
        manifest = selector.save_selection(out, selected, counts, people, [], plan, "0"*40)
        for artifact in manifest["artifacts"]:
            raw = (out/artifact["name"]).read_bytes()
            assert selector.digest(raw) == artifact["sha256"] and len(raw) == artifact["bytes"]
            if artifact["role"] == "actor_input":
                obj = json.loads(raw)
                assert obj["target_content_included"] is False
                assert all(set(p) == {"packet_index", "damaged_text", "input_bytes", "input_sha256"} for p in obj["packets"])
            else:
                assert (out/artifact["name"]).stat().st_mode & 0o777 == 0o600
        source = out/"fixture.csv"
        raw = b"a,b\n0,1\n"
        source.write_bytes(raw)
        expected = {"name": source.name, "bytes": len(raw), "git_blob_sha1": hashlib.sha1(b"blob 8\0"+raw).hexdigest()}
        assert selector.verify_source(source, expected)["sha256"] == selector.digest(raw)
        source.write_bytes(b"a,b\n0,2\n")
        try:
            selector.verify_source(source, expected)
        except ValueError:
            pass
        else:
            raise AssertionError("changed source accepted")
    result = {"passed": True, "schema": "hepta.ndu.cohort-selector-functional-check.v1", "synthetic_only": True,
              "real_annotation_rows_read": 0, "real_model_calls": 0, "synthetic_candidate_rows": len(rows),
              "selected_rows": 96, "selected_participants": 12, "row_permutation_invariant": True,
              "cross_split_duplicate_checks": True, "old_participant_caption_input_exclusions": True,
              "insufficient_quota_rejected": True, "source_blob_mismatch_rejected": True,
              "actor_fields_exclude_target_and_source_row_identifiers": True,
              "source_sha256": {p.name: selector.digest(p.read_bytes()) for p in (HERE/"select_cohort.py", Path(__file__))}}
    path = HERE/"selector_verification.json"
    if path.exists():
        raise FileExistsError("retain earlier verification; use a new result for semantic changes")
    selector.write(path, result)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
