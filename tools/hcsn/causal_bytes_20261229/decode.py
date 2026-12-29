"""Free continuation under the actual recurrent readout, with no post-filter."""
from pathlib import Path
import argparse
import tempfile
import numpy as np
from scipy.special import softmax
from byte_model import SIZES,Native,load,events,check,save,digest

PROMPTS=('The little girl went ', 'When we opened the door, ', 'I think that ', 'A good model should ')


def decode(size,prompts,steps,op=None):
    check(1<=steps<=256 and 1<=len(prompts)<=16 and
          all(isinstance(p,str) and 1<=len(p.encode())<=256 for p in prompts),'input')
    m,f,w=load(size)
    rows=[s.encode() for s in prompts for _ in range(2)]
    initial=[len(r) for r in rows]
    start=[]
    # Prime each sequence for all prompt bytes except the final one.
    for seq in rows[::2]:
        if len(seq)>1:
            state=m.run(events(f.encode(seq[:-1])[None]),native=op)[1]
        else:
            from stem import rest,Q
            state=np.stack([np.full((m.layers,1,m.d),int(v*Q),dtype='i8') for v in rest()],axis=1)
        start.extend([state,state])
    state=np.concatenate(start,axis=2)
    rng=np.random.default_rng(291229)
    for i in range(steps):
        x=np.array([[f.encode(seq)[-1]] for seq in rows])
        h,state=m.run(events(x),state=state,native=op)
        z=(h[:,0]@w.T).astype('d')
        for j,logits in enumerate(z):
            nxt=int(np.argmax(logits) if j%2==0 else rng.choice(256,p=softmax(logits)))
            rows[j]+=bytes([nxt])
    out=[]
    for j,raw in enumerate(rows):
        seq=raw[initial[j]:]
        try:
            text=seq.decode()
            valid=True
        except UnicodeError:
            text=seq.decode(errors='replace')
            valid=False
        grams=[seq[i:i+4] for i in range(len(seq)-3)]
        out.append(dict(prompt=prompts[j//2],mode=('sample' if j%2 else 'greedy'),
                        valid_utf8=valid,continuation=text,raw_hex=seq.hex(),
                        distinct4=len(set(grams))/len(grams) if grams else None))
    return dict(size=size,steps=steps,sampling_seed=291229,weight=digest(w),state=digest(state),
                streams=out,hia=op.report if op else None)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('size',choices=SIZES)
    p.add_argument('--steps',type=int,default=64)
    p.add_argument('--prompt',action='append')
    p.add_argument('--out',type=Path)
    p.add_argument('--native',action='store_true')
    args=p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        out=decode(args.size,args.prompt or PROMPTS,args.steps,Native(tmp) if args.native else None)
    if args.out:
        check(not args.out.exists(),'existing output')
        save(args.out,out)
    else:
        import json
        print(json.dumps(out,indent=2,ensure_ascii=True))
