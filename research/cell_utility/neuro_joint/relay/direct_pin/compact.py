"""Keep the sum of all four measured waves per trajectory and stage."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from .lock import HERE
from .replay import STAGES


def summarize(raw):
    data = json.loads(raw)
    if "raw_sha256" in data:
        return data
    for panel in data["panels"].values():
        for entry in panel["roots"]:
            for mode in entry.values():
                for loss in mode.values():
                    for key,waves in loss.items():
                        if len(waves)!=4 or any(len(w)!=len(STAGES) for w in waves):
                            raise ValueError("trajectory shape")
                        loss[key] = [[sum(v) for v in zip(*steps,strict=True)]
                                     for steps in zip(*waves,strict=True)]
    data["raw_sha256"] = sha256(raw).hexdigest()
    data["aggregation"] = "stage_sum_over_four_waves"
    return data


if __name__=="__main__":
    print(json.dumps(summarize(Path(sys.argv[1]).read_bytes()),sort_keys=True,separators=(",",":")))
