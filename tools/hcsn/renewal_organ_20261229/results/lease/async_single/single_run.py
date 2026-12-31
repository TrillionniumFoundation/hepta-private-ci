"""HIA replay, threshold witnesses and edit-count counterexample."""
import os,sys,tempfile,itertools,math,json
from pathlib import Path
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='')
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from single_proof import blanks,jobs,need,target,route,DOUBLE
from single_hia import build,sha

def admissible(tag,w):
    b=blanks(w)
    return ((not b or b[-1]>0 or tag.endswith('_all')) and
            sum(k!=1 for k in b)<=1 and
            (not tag.startswith('duplicate') or 0 not in b) and
            (not tag.startswith('omit') or 2 not in b))
def shorts():
    yield ''
    for l in range(1,6):
        for w in itertools.product('01',repeat=l):
            yield ''.join(c+'2'for c in w)
            for j in range(l):
                for alt in (0,2):yield ''.join(c+'2'*(alt if i==j else 1) for i,c in enumerate(w))
def main(src,deps,lease,loop,slot):
    sys.path.insert(0,str(Path(slot).resolve()))
    from slot_trace import bootstrap
    out=dict(protocol='hepta-hcsn-one-blank-edit-v1',noise='2^-28',
      scripts={n:sha((HERE/n).read_bytes())for n in ('single_proof.py','single_hia.py','single_run.py')})
    with tempfile.TemporaryDirectory(dir=HERE)as tmp:
        m,h,out['identity']=bootstrap(src,deps,lease,loop,tmp)
        out['rows']=[[v.hex()for v in x]for x in h.fixed]
        out['V2']=m.identity
        out['arms']={}
        cache={'':m.initial()}
        def slot63(w):
            if w not in cache:
                slot63(w[:-1])
                cache[w]=h.pulse(m,cache[w[:-1]],None if w[-1]=='2'else int(w[-1]),1.)[1]
            return float(cache[w].ready[0,63])
        pairs=[]
        for tag,v in jobs(h.fixed).items():
            p=v['upper'];q=p['bits'];Q=2**q
            call,stat=build(p,tmp,tag)
            need(stat['compiler']==out['identity']['compiler'],'compiler')
            for z in [float('inf'),float('nan'),-.5,.2499,1.,0.]:need(call(z)==-1,'domain')
            for low,high,y in p['segments']:
                for x in [low/Q,math.nextafter((high+1)/Q,0.)]:need(call(x)==y,'coverage')
                if low!=p['segments'][0][0]:
                    x=math.nextafter(low/Q,0.)
                    need(call(x)==route(math.floor(x*Q),p),'threshold')
            raw=[slot63(w)for w in p['increasing_witnesses']]
            for w,x,(_,_,y) in zip(p['increasing_witnesses'],raw,p['segments'],strict=True):
                need(admissible(tag,w) and target(w)==y==call(x),'achievable witness')
            need(all(a<b and s[2]!=t[2] for a,b,s,t in zip(raw,raw[1:],p['segments'],p['segments'][1:])),'alternation')
            lo=v['lower']
            for w in lo['ticks']:
                need(admissible(tag,w)and math.floor((Q//2)*slot63(w))==lo['code'] and
                     call(slot63(w))==target(w),'lower witness')
            need(len(set(lo['targets']))==2,'lower conflict')
            count=0
            for w in shorts():
                if not admissible(tag,w):continue
                x=slot63(w)
                need(call(x)==target(w)==route(math.floor(Q*x),p),'short')
                count+=1
            out['arms'][tag]=dict(HIA=stat,q=q,segments=len(raw),lower=lo,upper_depth=p['max_suffix_pulses'],
                  leaves=p['leaves'],native_alternating_points=len(raw),native_short=count,wrong=0)
            if tag=='either_all':pairs=[call(slot63(w))for w in DOUBLE]
        x,y=[slot63(w)for w in DOUBLE]
        need(x==y and list(map(target,DOUBLE))==[0,2] and pairs==[2,2] and
           [blanks(w).count(2)for w in DOUBLE]==[2,1] and all(set(blanks(w))=={1,2}for w in DOUBLE),'two repeats')
        out['two_repeats']=dict(histories=DOUBLE,targets=[0,2],common=x.hex(),answers=pairs)
        out['forward_full_ticks']=len(cache)-1+3
        out['forward_affines']=h.calls
        need(h.calls==376*out['forward_full_ticks'],'accounting')
    return out
if __name__=='__main__':print(json.dumps(main(*sys.argv[1:]),ensure_ascii=False,indent=2))
