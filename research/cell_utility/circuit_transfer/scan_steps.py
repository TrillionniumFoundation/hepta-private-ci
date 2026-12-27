"""Rebuild a sequence of GitHub head snapshots from anchored additions and moves."""
import json
from pathlib import Path
import sys

from scan88 import source,scan,read,check,HERE,fold
from review88 import by_name


def run(base,*steps):
    heads = [source(base/("recheck82"),i) for i in (0,1)]
    observed = []
    for step in steps:
        check(step.isdecimal() and 1<=len(step)<=4)
        directory = base/("recheck"+step)
        pins = json.loads((HERE/("snap"+step+".json")).read_bytes())
        check(len(pins)==2)
        audits = []
        for i,pin in enumerate(pins):
            report = scan(heads[i],pin,directory)
            if (directory/("list"+str(i))).exists():
                pages = by_name((directory/("list"+str(i))).read_bytes())
                check(heads[i]==pages and report["end"]==fold(pages))
            audits.append(report)
        observed.append(audits)
    return observed[-1]


def material(base,step):
    index = json.loads((HERE/("source"+step+".json")).read_bytes())
    result = {}
    for item in index:
        check(len(item) in (3,4))
        rev,name,h = item[:3]
        short = item[3] if len(item)==4 else Path(name).name
        check(short==Path(name).name or short=="/".join(Path(name).parts[-2:]))
        check(short not in result and not Path(name).is_absolute() and ".." not in Path(name).parts)
        check(len(rev)==40 and int(rev,16)>=0)
        result[short] = json.loads(read(base/("recheck"+step)/"delta"/rev/name,h))
    return result


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]),*sys.argv[2:]),sort_keys=True,separators=(",",":")))
