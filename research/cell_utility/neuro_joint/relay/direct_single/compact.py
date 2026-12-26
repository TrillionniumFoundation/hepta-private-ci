"""Calculate per-trajectory medians over trials, summed across the four waves."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_absolute.report import profile
from .replay import METHODS,MODES


def summarize(raw):
    data = json.loads(raw)
    if "raw_sha256" in data:
        return data
    names = sorted(profile(data,"fixed","raw",0)[0])
    metrics = {}
    for mode in MODES:
        metrics[mode] = {}
        for method in METHODS:
            metrics[mode][method] = [[[row[k] for k in names] for row in profile(data,mode,method,axis)]
                                    for axis in (0,1)]
    data["raw_sha256"] = sha256(raw).hexdigest()
    data["aggregation"] = "sum_of_four_wave_medians"
    data["fields"] = names
    data["metrics"] = metrics
    data["keys"] = list(data.pop("panels"))
    return data


if __name__=="__main__":
    print(json.dumps(summarize(Path(sys.argv[1]).read_bytes()),sort_keys=True,separators=(",",":")))
