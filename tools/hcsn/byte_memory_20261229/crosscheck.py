"""Independent hitting-time sums and reverse substring search. No recurrent state."""
from collections import Counter, defaultdict
import sys,json,math
from pathlib import Path
import numpy as np
from .read import source,windows,NAMES,LAGS,need,sha256,DOC


def count_table(texts):
    d={}
    for size in range(1,8):
        hist=Counter()
        for text in texts:
            hist.update(text[i:i+size] for i in range(len(text)-size+1))
        for seq,n in hist.items():
            ctx=seq[:-1]
            if ctx not in d:d[ctx]=[0,{}]
            total,row=d[ctx]
            row[seq[-1]]=n
            d[ctx][0]=total+n
    return d


def static(tab,past,y):
    n,row=tab[b'']
    value=(10*row.get(y,0)+1)/(10*n+256)
    for j in range(1,7):
        if j>len(past):break
        if past[-j:] not in tab:continue
        total,row=tab[past[-j:]]
        value=(row.get(y,0)+len(row)*value)/(total+len(row))
    return value


def independent(tab,past,y):
    z=static(tab,past,y)
    for length in range(min(len(past),6),1,-1):
        c=past[-length:]
        start=past.rfind(c,0,len(past)-1)
        if start<0:continue
        # Include overlapping matches such as the three occurrences before the
        # fourth 'aa' in 'aaaaa'. Ages run from the latest arrival to the oldest.
        hits=defaultdict(list)
        while start>=0:
            hits[past[start+length]].append(len(past)-start-length-1)
            start=past.rfind(c,0,start+length-1)
        terms=[[],[],[]]
        answer=[[],[],[]]
        for out,ages in hits.items():
            for j,age in enumerate(ages):
                # Each past hit injects 1/2 into the unavailable fraction,
                # survives s-1 intervening events with a factor 2**(1-s).
                unavailable=math.fsum(2.**(-s-(older-age)/32) for s,older in enumerate(ages[j+1:],1))
                a=2.**(-age/256)
                for i,w in enumerate([a*(1-unavailable),a,1.]):
                    terms[i].append(w)
                    if out==y:answer[i].append(w)
        prior=2**(6-length)
        return [z]+[(prior*z+math.fsum(x))/(prior+math.fsum(t)) for x,t in zip(answer,terms)]
    return [z]*4


def series(tab,seq,skip=0):
    return -np.log(np.array([independent(tab,seq[:j],seq[j]) for j in range(skip+1,len(seq))]))


def gains(x):
    order=np.sort(x)
    return dict(mean=float(x.mean()),median=float(np.median(x)),wins=int((x>0).sum()),
        losses=int((x<0).sum()),ties=int((x==0).sum()),removed_top_5=float(order[:-5].mean()),
        removed_top_13=float(order[:-13].mean()),trim_13_each=float(order[13:-13].mean()),
        maximum=float(order[-1]),minimum=float(order[0]))


def verify(folder,out):
    raw=json.loads((out/'RESULT.json').read_bytes())
    tab=count_table(source(folder,11)[:8])
    book=source(folder,12)
    expected=raw['chapters']
    diffs=[]
    for s,r in zip(book,expected,strict=True):
        v=np.vstack([series(tab,s[i:i+257]) for i in range(0,len(s)-1,256)])
        diffs.extend(abs(v.mean(0)-[r[k] for k in NAMES]))
    vals=[]
    for fn,h in raw['files'].items():
        need(sha256((out/fn).read_bytes()).hexdigest()==h,'CSV')
    for j,k in enumerate(NAMES):
        table=np.loadtxt(out/(k+'.csv'),skiprows=1,delimiter=',')
        need(table.shape==(512,8) and np.all(table[:,4]==j),'arm')
        vals.append(table.reshape(128,4,8))
    vals=np.stack(vals,axis=-1)
    test=windows(book)
    count=0
    for i,(_,ch,offset,seq) in enumerate(test):
        prefixes=(seq[:64],test[i-1][-1][:64],b'')
        for mode,pref in enumerate(prefixes):
            view=series(tab,pref+seq[64:],len(pref))
            count+=len(view)
            for j,t in enumerate(LAGS):
                need(np.all(vals[i,j,:4,:]==np.array([i,ch,offset,t])[:,None]),'window')
                diffs.extend(abs(view[t:t+64].mean(0)-vals[i,j,5+mode,:]))
    need(max(diffs)<2.e-12,'closed form')
    detail={}
    for j,t in enumerate(LAGS):
        v=vals[:,j,5:,1]
        detail[t]=dict(wrong=gains(v[:,1]-v[:,0]),absent=gains(v[:,2]-v[:,0]),
                       single=gains(vals[:,j,5,2]-v[:,0]))
    return dict(checks=len(diffs),maximum=float(max(diffs)),targets=173278+count,
       event_vs_single_chapter_wins=sum(v['event']<v['single'] for v in expected),detail=detail)

if __name__=='__main__':
    print(json.dumps(verify(*map(Path,sys.argv[1:])),indent=2))
