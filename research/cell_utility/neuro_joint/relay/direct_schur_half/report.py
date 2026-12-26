from collections import Counter
import json
import sys

from ..direct_schur.report import quality,summary,times
from .lock import HERE,PREVIOUS


if __name__=="__main__":
    diagonal = json.loads((PREVIOUS/"results.json").read_text())["panels"]
    data = json.loads((HERE/"results.json").read_text())["panels"]
    summary(data,diagonal)
    for kind in ("shared","edited"):
        hits = quality(data.values(),"natural",subset="all",kind=kind,field="hit")
        print(kind,"all hit",{k:round(v["average"],6) for k,v in hits.items()})
    for path in sys.argv[1:] or ("timing.json","timing_repeat.json"):
        clock = json.loads((HERE/path).read_text())
        extra = Counter()
        for panel in clock["panels"].values():
            extra.update(panel["natural"]["shared"])
        print(path,clock["total"]/1.e9,times(clock,"natural","guard"),times(clock,"original","previous"))
        print({k:round(v/1.e9,6) for k,v in extra.items()})
