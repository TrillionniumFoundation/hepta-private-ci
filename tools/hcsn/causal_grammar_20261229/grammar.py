"""Authored grammar residuals. No book is used to calculate either factor."""
import argparse
from pathlib import Path
import sys
import tempfile
import json
import numpy as np
from scipy.special import softmax

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'causal_bytes_20261229'),str(HERE.parent/'causal_text_controls_20261229')]
from byte_model import load,events,check,digest,Native,SIZES,save,sha
from english import SPACE
from manual import TABLE,VOCAB,group_of,LETTERS
from decode import PROMPTS

TAGS=tuple(TABLE)
# Same prefix list for every width. 64 coordinates include the word boundary.
COUNT=64


def role(data):
    spans=LETTERS.findall(data)
    if data and data[-1:].isalpha():
        spans=spans[:-1]
    return TAGS.index(group_of(spans[-1].lower().decode('ascii'))) if spans else 0


def target(field):
    common=sorted((i,w) for (k,w),i in field.index.items()
                  if k=='p' and w in TABLE[''] and len(TABLE[''][w].nonzero()[0])>=2)
    rows=[(32,'')]+common[:COUNT-1]
    check(len(rows)==COUNT,'prefix support')
    change=np.zeros((len(TAGS),COUNT,256))
    for j,(index,prefix) in enumerate(rows):
        # Input and output alphabet are bytes. Integrate terminal mass over
        # punctuation rather than making a word-end token visible to the model.
        def expand(tag):
            v=TABLE[tag][prefix]
            z=v[-1]*SPACE
            z[97:123]+=v[:26]
            return z
        base=expand('')
        for k,tag in enumerate(TAGS):
            # Bounded log likelihood ratio. Unknown continuations retain support.
            z=np.log((expand(tag)+.003)/(base+.003))
            change[k,j]=.82*np.clip(z,-2,2)
    return np.array([i for i,_ in rows]),change.astype('<f4')


def build(size,op,out):
    m,f,w=load(size)
    idx,u=target(f)
    h=np.concatenate([m.run(events(np.arange(j,min(m.d,j+128))[:,None]),native=op)[0][:,0,:]
                      for j in range(-1,m.d,128)])
    expected=np.zeros((m.d+1,COUNT))
    expected[idx+1,np.arange(COUNT)]=1.
    a=np.linalg.solve(h.astype('d'),expected).astype('<f4')
    r=(h@a).astype('d')-expected
    leak=max(float(np.abs(r@v).max()) for v in u)
    check(leak<.0001,'dual protection')
    out.mkdir(parents=True,exist_ok=False)
    for j in (0,32):
        with (out/f'dual{j}.npy').open('xb') as dst: np.save(dst,a[:,j:j+32],allow_pickle=False)
    with (out/'language.npz').open('xb') as dst: np.savez_compressed(dst,delta=u,ids=idx)
    save(out/'build.json',dict(size=size,state=digest(h),base=digest(w),ids=idx.tolist(),
                              source=sha(HERE.parent/'causal_text_controls_20261229'/'manual.py'),
                              factor=digest(a),delta=digest(u),hia=op.report,
                              extra=a.size+u.size,dual_error=float(np.max(abs(r))),error=leak))


def reader(size):
    m,f,w=load(size)
    path=HERE/'results'/size
    pin=json.loads((path/'build.json').read_bytes())
    a=np.hstack([np.load(path/f'dual{j}.npy',allow_pickle=False) for j in (0,32)])
    idx,u=target(f)
    with np.load(path/'language.npz',allow_pickle=False) as data:
        check(np.array_equal(u,data['delta']) and np.array_equal(idx,data['ids']),'grammar')
    check(pin['factor']==digest(a) and pin['delta']==digest(u) and pin['base']==digest(w)
          and pin['ids']==idx.tolist() and pin['size']==size and
          pin['source']==sha(HERE.parent/'causal_text_controls_20261229'/'manual.py'),'identity')
    return m,f,w,a,u


def residual(h,ids,a,u):
    mid=h@a
    z=np.zeros((*h.shape[:-1],256),dtype='<f4')
    for k in range(1,len(TAGS)):
        use=ids==k
        if np.any(use): z[use]=mid[use]@u[k]
    return z


def generate(size,prompts,n,op):
    m,f,w,a,u=reader(size)
    check(1<=len(prompts)<=8 and all(2<=len(p.encode())<=256 for p in prompts)
          and 1<=n<=256,'limits')
    seqs=[s.encode() for s in prompts for _ in range(3)]
    state=[]
    for j in range(0,len(seqs),3):
        h=m.run(events(f.encode(seqs[j][:-1])[None]),native=op)[1]
        state.extend([h]*3)
    state=np.concatenate(state,axis=2)
    for _ in range(n):
        x=np.array([[f.encode(s)[-1]] for s in seqs])
        h,state=m.run(events(x),state=state,native=op)
        tags=np.array([role(s) for s in seqs])
        tags[::3]=0
        z=h[:,0]@w.T+residual(h[:,0],tags,a,u)
        for j,s in enumerate(seqs):
            if j%3==2:
                # Decoding-only repetition cost. No such cost in the NLL experiment.
                for k,cost in ((3,1.),(5,2.),(8,5.)):
                    if len(s)<k: continue
                    p=s[-k+1:]
                    for pos in range(max(0,len(s)-128),len(s)-k+1):
                        if s[pos:pos+k-1]==p:
                            z[j,s[pos+k-1]]-=cost
            seqs[j]+=bytes([int(np.argmax(z[j]))])
    out=[]
    for i,s in enumerate(seqs):
        b=s[-n:]
        out.append(dict(prompt=prompts[i//3],mode=['base','edit','edit_and_penalty'][i%3],
                  raw_hex=b.hex(),text=b.decode(errors='replace'),
                  distinct4=len(set(b[j:j+4] for j in range(n-3)))/max(1,n-3)))
    return dict(size=size,steps=n,streams=out,hia=op.report if op else None)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=('build','decode'))
    p.add_argument('size',choices=SIZES)
    p.add_argument('--native',action='store_true')
    p.add_argument('--prompt',action='append')
    p.add_argument('--steps',type=int,default=64)
    p.add_argument('--out',type=Path)
    args=p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        op=Native(tmp) if args.native or args.action=='build' else None
        if args.action=='build':
            build(args.size,op,args.out or HERE/'results'/args.size)
        else:
            r=generate(args.size,args.prompt or PROMPTS,args.steps,op)
            if args.out:
                check(not args.out.exists(),'output')
                save(args.out,r)
            else: print(json.dumps(r,indent=2))
