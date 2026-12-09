"""Describe how paired tour lengths changed when both arms retained the initial solver."""
import gzip
import json
import sys
from pathlib import Path


def main(path):
    records = []
    for row in json.loads(gzip.decompress(Path(path).read_bytes()))["rows"]:
        if row["family"] != "chorded":
            continue
        narrow, wide = row["live"][3:5]
        records.append([
            row["i"],
            sum(event[3] for event in narrow["events"]),
            sum(event[3] for event in wide["events"]),
            narrow["L"] - wide["L"],
            narrow["tour"] == wide["tour"],
        ])
    return {
        "posthoc": True,
        "chorded_e4_both_zero_adoptions_rows": [r for r in records if not (r[1] or r[2])],
        "chorded_e4_any_adoption_rows": [r for r in records if r[1] or r[2]],
        "columns": ["graph", "narrow_strict_adoptions", "wide_strict_adoptions", "narrow_minus_wide_length", "same_tour"],
    }


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1]), indent=2, sort_keys=True))
