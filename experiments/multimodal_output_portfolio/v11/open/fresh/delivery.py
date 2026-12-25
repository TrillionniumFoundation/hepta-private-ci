"""Post-hoc file integrity and same-audio diagnostics, separate from frozen endpoints."""
import hashlib
import json
from pathlib import Path
import sys

from check import ARMS, PANEL, records, slots


def audit(root):
    # Re-read all artifacts before dropping the local render cache.
    unique = {}
    result = {}
    for arm in ARMS:
        original = records(arm + "_asr.jsonl")[1:]
        raw = records(arm + "_media.jsonl")
        checked = 0
        changes = []
        for row, item, spoken in zip(PANEL, raw, original, strict=True):
            assert row["id"] == item["row"] == spoken[1]
            assert spoken[3] == item["hashes"]["speech.wav"]
            for key, sha in item["hashes"].items():
                path = root / arm / ("%03d" % row["id"]) / key
                data = path.read_bytes()
                if hashlib.sha256(data).hexdigest() != sha:
                    raise ValueError(f"bad receipt {key} on {arm} row {item['row']}")
                unique[sha] = len(data)
                checked += 1
            if all(slots.parse(row, item["same_wav"])) != all(slots.parse(row, item["aac"])):
                changes.append(item["row"])
        assert checked == 240
        result[arm] = dict(checked_files=checked, geometry_pass=sum(x["geometry"] for x in raw),
                           synchronization_pass=sum(x["sync"] for x in raw),
                           still_pass=sum(x["read"][0] for x in raw), movie_pass=sum(x["read"][1] for x in raw),
                           aac_pass_flips=changes, maximum_bar_error_px=max(x["error_px"] for x in raw))
    return dict(distinct_files=len(unique), distinct_bytes=sum(unique.values()), per_arm=result)


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1])), separators=(",", ":")))
