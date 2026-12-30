"""Test harness injected into an isolated copy, no corpus or prior program accessible by relative import."""
from pathlib import Path
import sys,json
from collections import Counter
sys.path.insert(0,str(Path('engine/fact_port').resolve()))
from kernel import open_image,parse,pack,sha
def main():
    q=parse(sys.stdin.buffer.read(1<<23))
    data=Path('model.json').read_bytes()
    assert sha(data)==sys.argv[1]
    with open_image(Path('deps').resolve(),data) as c:
        reasons=Counter()
        out=[]
        for s in q:
            a,why,t=c.image.consult(s,False)
            b,why2,u=c.image.consult(s)
            assert not b or (b==a and t==u)
            out.append([a,t,b,why2])
            reasons[why2]+=1
        meta=dict(model=sha(data),input=sha(pack(q)),predicted=sha(pack(out)),counts=reasons,
                  seen=len(q),head_cases=len(c.image.gate.cache),mask_calls=c.image.cell.seg.count,
                  ops=c.image.cell.op.calls)
        sys.stdout.buffer.write(pack(dict(meta=meta,rows=out)))
if __name__=='__main__':main()
