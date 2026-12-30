"""Write a compact English input and weight packet. No predictions or event opcodes per story."""
import sys,json,struct,io,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from story_blind import TEST
from story_self import tests
from story_organ import digest,weights,disable,seal,require
from lexical_projection import load
from core_small import CALL_A,CALL_U,CALL_W
import mq_synapse
def build(src,dst):
    base=weights(HERE/'story_field.json')
    disable(base,'past','follow','relation','inherit')
    data=io.BytesIO()
    def put(x):data.write(struct.pack('>H',x))
    def text(s):
        b=s.encode('ascii')
        require(0 not in b)
        put(len(b));data.write(b)
    def strs(v):
        put(len(v))
        for word in v:text(word)
    def matrix(a):
        put(len(a));put(len(a[0]))
        for row in a:
            require(len(row)==len(a[0]))
            data.write(bytes(x & 255 for x in row))
    def pairs(a):strs(a.keys());strs(map_str(a.values()))
    def map_str(values):return list(map(str,values))
    text("HCSN-SCENE-1")
    for k in ('features','actions','events','lexemes','axes','count'):strs(base[k])
    for k in ('time','plural','directions'):pairs(base[k])
    for k in ('weights','affine','motive','vector'):matrix(base[k])
    data.write(bytes(base['opposite']))
    data.write(struct.pack('>3d',CALL_A,CALL_U,CALL_W))
    param=load(HERE/'lexical_head.json','0.1B')
    data.write(struct.pack('>41f',*param))
    # Model-owned probes go BEFORE external data and carry no gold answers.
    cues=list(tests());put(len(cues))
    for _,anchor,extra,q in cues:strs(anchor);strs(extra);text(q)
    prefix=data.tell()
    raw=src.read_bytes()
    require(digest(raw)==TEST)
    rows=list(map(json.loads,raw.splitlines()))
    require(len(rows)==20000 and all(set(x)=={'story','question'}for x in rows))
    words=sorted(set(s for r in rows for s in [*r['story'],r['question']]))
    idx={v:i for i,v in enumerate(words)}
    strs(words);put(len(rows))
    for row in rows:
        put(len(row['story']))
        for s in row['story']:put(idx[s])
        put(idx[row['question']])
    buf=data.getvalue()
    with dst.open('xb')as out:out.write(buf)
    return dict(input=digest(buf),bytes=len(buf),prefix=prefix,source=TEST,strings=len(words),n=len(rows),
            probes=len(cues),seed=seal(base),layers=24,coefficients=digest(param.tobytes()),
            program=digest(Path(__file__).read_bytes()))
if __name__=='__main__':print(json.dumps(build(*map(Path,sys.argv[1:])),indent=1,sort_keys=True))
