"""End-to-end assay restricted to public numerical data and offline Chromium."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from . import organ as x

def run(speech,pen,source):
    freeze=x.HERE/"ORGAN_FROZEN.sha256"
    for line in freeze.read_text().splitlines():
        digest,name=line.split()
        x.require(sha256((x.HERE/name).read_bytes()).hexdigest()==digest,"source "+name)
    a,target=x.independent_speech(speech)
    b,aux=x.independent_pen(pen)
    aligned=x.pair(target,b,aux)
    rows=[x.trace(v) for v in a]
    with tempfile.TemporaryDirectory() as work:
        reader=x.pen_motion_reader.Reader(source,Path(work))
        response=iter(reader.read([r for r in rows if r is not None]))
        z=[next(response)[0] if v is not None else -1 for v in rows]
        x.require(next(response,None) is None,"readout tail")
    v,plans,observed=x.simulate(a,aligned,z)
    return dict(freeze=sha256(freeze.read_bytes()).hexdigest(),chromium=v,events=len(target),
                empirical_alignment=False,external_actions=0,independent_new_test=False,
                written=sum(v is not None for v in rows),
                faithful=sum(p==q and p>=0 for p,q in zip(a,z,strict=True)),
                paired=x.assess(target,plans,observed))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("speech","pen","source"):
        p.add_argument(k,type=Path)
    args=p.parse_args()
    print(json.dumps(run(args.speech,args.pen,args.source),indent=2,sort_keys=True,allow_nan=False))
