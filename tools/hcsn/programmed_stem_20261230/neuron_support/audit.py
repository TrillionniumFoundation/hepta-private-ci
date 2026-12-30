"""Additional finite controls. These fixtures have no semantic labels."""
from pathlib import Path
import json,itertools,tempfile,argparse
import guard as G
import guard_check as C
import observe as O
import compile_guard as B
from calendar_form.contract import require,canonical,envelope
ROOT=G.ROOT
S=G.S


def generate():
    return {
        'single': [bytes(v if i==j else 0 for i in range(64)) for j in range(64) for v in range(17)],
        'flat': [bytes([v]*64) for v in range(17)],
        'row': [bytes(v if i//8==j else 0 for i in range(64)) for j in range(8) for v in range(17)],
        'column': [bytes(v if i%8==j else 0 for i in range(64)) for j in range(8) for v in range(17)],
        'quadrant': [bytes(p[(i//32)*2+(i%8)//4] for i in range(64)) for p in itertools.product((0,8,16),repeat=4)],
    }


def verify(here=None,binary=None,write=False):
    lock=G.lock()
    records={}
    for name,rows in generate().items():
        payload=O.observations(rows)
        pairs=list(zip(C.scores(rows,7),C.scores(rows,8),strict=True))
        bulk=[q for pair in pairs for q in pair]
        if binary:
            out=O.native(binary,here,1,0,payload)
            require(out['data']==bulk and out['bundle']==S.h(G.weights()[0]))
        if name in ('single','row'):
            require(all(not v[3] for v in bulk))
        for j,r in enumerate(rows):
            for phase,b in zip((7,8),pairs[j],strict=True):
                visible=G.P.observation(r,phase,False)[:64]
                require(b[5]==[sum(z*z for z in visible),sum(visible),sum(visible[:24]),sum(visible[40:])])
        summary=C.summarize(pairs)
        records[name]=dict(cases=len(rows),distinct=len(set(rows)),inputs=S.h(payload),
            observations=S.h(canonical(bulk)),support=summary['support'],
            prior=summary['methods']['old'],guarded=summary['methods']['new'])
        print(name,records[name]['prior'],records[name]['guarded'],flush=True)
    result=envelope(lock=lock,program=S.h(Path(__file__).read_bytes()),formal_ticks=0,external_actions=0,
                    records=records)
    G.E.prior.save('EXTRA',result,write,ROOT)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--source',type=Path)
    args=p.parse_args()
    if args.source:
        with tempfile.TemporaryDirectory(dir=ROOT) as temp:
            here=Path(temp)
            B.prepare(here,args.source)
            verify(here,B.compile_native(here))
    else:
        verify()
