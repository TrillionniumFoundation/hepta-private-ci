"""Ex post bound by verb, including actual finite readout arithmetic."""
import tempfile,hashlib,sys,json
from pathlib import Path
from fractions import Fraction as F
from frontier import data,best,HERE,HELD,hashes,LOCK
from editor import Q


def allowed(row,mode):
    p=row['p']
    target=row['target']
    start=p.winner((0,)*4,mode)
    end=p.winner((Q,)*4,mode)
    if start==end:return (0,Q) if target==start else None
    positives=[j for j,z in enumerate(p.strength) if z]
    assert positives==[end]
    def vals(j,k):
        b,z=p.base[j],p.strength[j]
        if mode=='float':return b+z*(k/Q)
        if mode=='real':return F(b)+F(z)*k/Q
        m=round(F(b)*Q)*Q+round(F(z)*Q)*k
        return m if mode=='q32' else round(F(m,Q))
    fixed=vals(start,0)
    lo,hi=0,Q
    while hi-lo>1:
        mid=(hi+lo)//2
        val=vals(end,mid)
        if val>fixed or (val==fixed and end<start):hi=mid
        else:lo=mid
    assert p.winner((hi,)*4,mode)==end and p.winner((lo,)*4,mode)==start
    if target==start:return 0,lo
    if target==end:return hi,Q
    return None


def main():
    assert hashes()==json.loads(LOCK.read_bytes())
    tempfile.tempdir=str(HERE)
    rows=data()
    result={}
    for mode in ('real','float','q32','q16'):
        for r in rows:
            r[mode]=allowed(r,mode)
            if mode=='real':assert r[mode]==r['required']
        channels=(0,1,2,3)
        single=best(rows,channels,mode)
        verb={}
        for stem,past in HELD:
            block=[r for r in rows if past in r['text'].split() or past+'.' in r['text'].split()]
            assert len(block)==96
            largest=best(block,channels,mode)
            conflict=[]
            for i in (1,2,3):
                slots=[r for r in block if r['channel']==i and r[mode]]
                l=max(slots,key=lambda r:r[mode][0])
                h=min(slots,key=lambda r:r[mode][1])
                if l[mode][0]>h[mode][1]:
                    conflict.append(dict(channel=i,required_lower=l[mode][0],required_upper=h[mode][1],
                        lower_text=l['text'],upper_text=h['text'],lower_q=l['q'],upper_q=h['q']))
            verb[stem]=dict(ceiling=largest,conflicts=conflict)
        separate=sum(v['ceiling']['hit'] for v in verb.values())
        hard=sum(r['p'].winner((Q,0,0,0),mode)==r['target'] for r in rows)
        assert hard<=single['hit']<=separate
        result[mode]=dict(global_ceiling=single['hit'],individual_ceiling=separate,
            hard_mask=hard,different_endpoints=sum(r[mode]!=r['real'] for r in rows),verbs=verb)
    report=dict(lock=hashlib.sha256(LOCK.read_bytes()).hexdigest(),modes=result)
    with Path(sys.argv[1]).open('x') as f:f.write(json.dumps(report,sort_keys=True,indent=1)+'\n')


if __name__=='__main__':
    assert __debug__
    main()
