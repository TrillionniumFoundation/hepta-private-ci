"""Compare only the first five weeks of each old AB record to this registered A."""
from datetime import datetime
import json
from pathlib import Path
import sys

from lineage_source import GEN,check,digest,wire
from nyc_source import parse
import reg47_source as older
import reg50_source as previous
import reg56_source as now


def run(u,v):
    here=Path(__file__).resolve().parent
    current=json.loads((here/"reg56_a.json").read_bytes())
    check(digest(current)=="ba52cd41840adb9dea02bea15f6c8121ff9c48bc26c018ac46a6751167a1a0ff")
    key=current["registry"]
    snapshots={}
    pairs=[]
    for version,module,folder,h in (
            (47,older,u,"02dc2bb7191d335ea8964a18d656a99465627fee64825f92aa74f4aa2e5d12ff"),
            (50,previous,v,"33fcc9dc7bd9e1ed2e8838d8a36116adffa6e28de95701376d63f3f6be8b0ff5")):
        lock=json.loads((here/f"reg{version}_lock.json").read_bytes())
        check(digest(lock)==h)
        for s in module.SITES:
            for g in GEN:
                file=module.name(s,g,"AB")
                p=folder/file
                check(module.read(p,s,g,"AB")[1]==lock["registry"][file])
                first,stop=now.dates(g,"A")
                check(first==module.dates(g,"AB")[0])
                rows=[]
                for page in json.loads(p.read_bytes()):
                    end=datetime.fromisoformat(page["end"])
                    rows.extend((t.isoformat(),n) for t,n in parse(page["body"].encode(),first,end) if t<stop)
                    first=end
                    if end>=stop:
                        break
                x=digest(sorted(rows))
                snapshots[file]=x
                for site in now.SITES:
                    tag=now.name(site,g,"A")
                    if key[tag]["normalized"]==x:
                        pairs.append([file,tag])
    return dict(old=len(snapshots),candidates=len(key),checks=len(snapshots)*len(now.SITES),
                digest=digest(snapshots),matches=pairs)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
