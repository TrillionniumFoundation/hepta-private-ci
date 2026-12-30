"""Verify sharp group endpoints with integer witnesses. No optimization package required."""
from pathlib import Path
from collections import Counter
import sys,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from aggregate_core import check,frozen,emit
def upper_bound(row,k):
    plus,minus,worst=row['groups']
    diff=[a-b for a,b in zip(row['new'],row['old'])]
    extra=row['losses']-sum(max(0,-d) for d in diff)
    # For each of k actual winners, per-class wins <= 50. Outside
    # the winner group, each raw positive nets <= 5 and each raw
    # negative costs at least twice its raw deficit.
    inside=min(k*500,extra+sum(min(50*k,max(0,v)) for v in diff))
    outside=(plus-k)*5+2*worst-2*(minus-1)
    return inside+outside
def verify(cells,row,count):
    check(len(cells)==60 and all(len(t)==10 for t in cells),'dimensions')
    cur=Counter()
    raw=[]
    positive=[]
    altered=row['changed']-row['wins']-row['losses']
    check(altered>=0,'extra changes')
    for sp in cells:
        ww=ll=0
        for digit,(w,l,both) in enumerate(sp):
            check(all(type(u)is int and 0<=u<=50 for u in (w,l,both)) and w+l+both<=50,'cell')
            # Fill as many of the remaining wrong/wrong items as still need changed responses.
            n=min(altered,50-w-l-both)
            altered-=n
            ww+=w
            ll+=l
            cur[('new',digit)]+=w+both
            cur[('old',digit)]+=l+both
            cur['changed']+=w+l+n
        raw.append(ww-ll)
        positive.append(ww-2*ll-5)
        cur['wins']+=ww;cur['losses']+=ll
    check(altered==0 and all(row[k]==cur[k] for k in ('changed','wins','losses')),'pair totals')
    check(all(row[k][j]==cur[k,j] for k in ('old','new') for j in range(10)),'classes')
    check([sum(t>0 for t in raw),sum(t<0 for t in raw),min(raw)]==row['groups'],'raw groups')
    if count is None:count=sum(t>0 for t in positive)
    check(sum(t>0 for t in positive)==count,'paid winners')
    return dict(winners=count,net=positive,worst=min(positive),best=max(positive),mean_sum=sum(positive))
def main():
    data=frozen()
    witness=json.loads((ROOT/'aggregate_witness.json').read_bytes())
    cert={}
    for arm in ('negative1','negative4'):
        row=data['audio/'+arm+'/parent']
        raw=row['wins']-2*row['losses']
        high=row['groups'][0]
        limits=[upper_bound(row,k) for k in range(high+1)]
        low=next(k for k in range(high+1) if limits[k]>=raw)
        check(set(map(int,witness[arm]))=={low,high},'endpoints')
        proof=[verify(witness[arm][str(k)],row,k) for k in (low,high)]
        cert[arm]=dict(gross=raw,net=raw-300,limits_below=limits[:low],
                    minimum=low,maximum=high,sharp_for_pair_summaries=proof)
    other=json.loads((ROOT/'aggregate_shift_witness.json').read_bytes())
    log=json.loads((ROOT/'aggregate_classes.json').read_bytes())['audio/negative1/parent']
    shifted=[]
    for z,alt in zip(other,log['example_fixed_shift']['1/20'],strict=True):
        truth=verify(z,data['audio/negative1/parent'],None)
        totals=[sum(x[j][1] for x in z) for j in range(10)]
        check(totals==alt['losses'],'class loss totals')
        shifted.append(truth)
    cert['negative1']['class_counterexamples']=shifted
    return cert
if __name__=='__main__':emit(main())
