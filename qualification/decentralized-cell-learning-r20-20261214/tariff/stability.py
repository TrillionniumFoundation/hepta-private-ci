"""Exact local intervals where all 160 training-derived decisions stay unchanged."""
from prices import *

CHARGE=(318,959,1471,959,1471,1276,1788)
MENUS={'route':tuple(range(7)),'independent':tuple(range(5)),'no_history':(0,1,3,5)}

def intervals(calibration,kset,p):
    left=Q(0);right=None;coeff=[]
    for record in calibration:
        cells=record['cells']
        n=sum(r['n']for r in cells)
        means=[Q(sum(r['sums'][i]for r in cells),n)for i in range(7)]
        for r in cells:
            u={k:(r['sums'][k]+64*means[k])/(r['n']+64)for k in kset}
            def selected(x):
                return max(kset,key=lambda k:(U*u[k]-x*CHARGE[k],-CHARGE[k],-k))
            j=selected(p)
            coeff.append((j,u))
            for k in kset:
                if CHARGE[k]==CHARGE[j]:continue
                cut=U*(u[j]-u[k])/(CHARGE[j]-CHARGE[k])
                if CHARGE[j]<CHARGE[k]:left=max(left,cut)
                elif right is None or cut<right:right=cut
    assert len(coeff)==160 and left<=p and (right is None or p<right)
    def match(x):
        return all(j==max(kset,key=lambda k:(U*u[k]-x*CHARGE[k],-CHARGE[k],-k))for j,u in coeff)
    assert match(left)
    if left>0:assert not match(left-Q(1,10**12))
    if right is not None:assert not match(right)and match((left+right)/2)
    return left,right

def run_stability():
    table=json.loads((D/'training.json').read_bytes())['calibration']
    rows={(int(r['price']),r['method']):r for r in load('totals.csv')if r['domain']=='all'}
    fixed=pool(rows,True)
    out={}
    for name,arms in MENUS.items():
        out[name]={}
        for p in PRICES:
            lo,hi=intervals(table,arms,p)
            pair=lines(rows,name)[name+'_'+str(p)]
            win=advantage(pair,fixed)
            record=dict(train_stable_left=str(lo),train_stable_right=str(hi)if hi is not None else None)
            intersection=None
            if not win['empty']:
                a=max(lo,Q(win['lower']))
                b=min((v for v in (hi,Q(win['upper'])if win['upper']else None)if v is not None),default=None)
                if b is None or a<b:
                    include=all(value(pair,a)>value(v,a)for v in fixed.values())
                    intersection=dict(left=str(a),include_left=include,right=str(b)if b is not None else None)
                    x=(a+b)/2 if b is not None else a+1
                    assert all(value(pair,x)>value(v,x)for v in fixed.values())
            record['strict_gain_over_all_fixed_central']=intersection
            out[name][p]=record
    return (json.dumps(out,indent=2,sort_keys=True)+'\n').encode()

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    raw=run_stability();path=D/'stability.json'
    if sys.argv[1:]==['--write']:path.write_bytes(raw)
    assert path.read_bytes()==raw
    print('Verified exact training stability and strict gain intervals.')
