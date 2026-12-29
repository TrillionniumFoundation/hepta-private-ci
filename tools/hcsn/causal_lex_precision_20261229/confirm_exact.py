"""Independent run of the native HIA 112-bit integer mass program on both fixed cohorts."""
from predict import *
import numpy as np
sys.path.insert(0,str(HERE.parent/'causal_lag2_20261229'))
from select2 import offsets
from confirm import METHODS
from selection import BOOKS,WIDTH
from vocabulary import digest


def run(models,folder,which):
    third=which=='authors'
    roster=BOOKS if not third else json.loads((HERE.parent/'causal_newbooks_20261229/SOURCES.json').read_bytes())['books']
    p=HERE.parent/'causal_lag2_20261229'/which
    rep=json.loads((p/'report.json').read_bytes())
    check(rep['third']==third and rep['sizes']==list(SIZES) and rep['methods']==list(METHODS)
          and rep['shape']==[21,3,128 if third else 48,5,10] and rep['parts']==7
          and [b['id'] for b in roster]==[b['id'] for b in rep['records']],'design')
    blocks=[]
    for j in range(rep['parts']):
        with np.load(p/f'loss-{j:02}.npz',allow_pickle=False) as f:
            blocks.append(f['loss'])
    ref=np.concatenate(blocks)
    check(list(ref.shape)==rep["shape"] and len(roster)==len(ref)==21 and digest(ref)==rep['loss'] and rep['methods'][0]=='edited','archive')
    loss=np.empty_like(ref[...,0])
    op=exact.Kernel()
    peak=0
    restore=0
    sizes=[]
    for i,b in enumerate(roster):
        raw=(folder/b['file']).read_bytes()
        check(sha(raw)==b['sha256'],'book')
        starts=offsets(b,third)
        check(len(starts)==loss.shape[2] and starts==rep['records'][i]['positions'],'windows')
        for j,start in enumerate(starts):
            window=raw[start:start+WIDTH]
            h=Head()
            h.support(window[:64])
            seq=window[64:]
            keys=[f.encode(seq[:-1]) for f,t in models]
            nll=np.empty((3,320))
            for step in range(320):
                if step in (0,256):
                    wire=h.pack()
                    h=Head.unpack(wire,sha(wire))
                    restore+=1
                ctx=seq[max(0,step-4):step+1]
                rows=context(h,ctx)
                dists=[Dist(t[keys[k][step]],rows) for k,(_,t) in enumerate(models)]
                y=seq[step+1]
                for k,dist in enumerate(dists):
                    a,d=dist.target(y,op)
                    peak=max(peak,d.bit_length())
                    nll[k,step]=exact.nll(a,d)
                h.learned(ctx,y)
            for k,lag in enumerate((0,32,128,256)):
                loss[i,:,j,k]=nll[:,lag:lag+64].mean(1)
            loss[i,:,j,4]=nll.mean(1)
        err=float(abs(loss[i]-ref[i,...,0]).max())
        sizes.append(err)
        print(which,i+1,op.calls,err,flush=True,file=sys.stderr)
    deltas=abs(loss-ref[...,0])
    check(op.calls==len(roster)*loss.shape[2]*320*3 and np.isfinite(deltas).all(),'calls')
    return dict(group=which,hcsn_reference=rep['loss'],kernel=op.identity,
                native_checks=op.calls,maximum_denominator_bits=peak,restores=restore,
                max_absolute_nll_error=float(deltas.max()),worst_by_book=sizes,
                cases=int(deltas.size),failures=int((deltas>=2e-7).sum()),threshold=2e-7,
                means=loss.mean((0,2)).tolist(),actions=0)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('tables',type=Path)
    parser.add_argument('books',type=Path)
    parser.add_argument('group',choices=['slots','authors'])
    arg=parser.parse_args()
    print(json.dumps(run([base(arg.tables,size) for size in SIZES],arg.books,arg.group),indent=2))
