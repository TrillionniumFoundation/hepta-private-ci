"""Independent reconstruction of tail adaptive Q32 readouts and signed calibration bins."""
from pathlib import Path
import json,hashlib,math
HERE=Path(__file__).resolve().parent
Q=1<<32
def load(name):
    return json.loads((HERE/name).read_bytes())
def need(v,why='check'):
    if not v:
        raise ValueError(why)
def pack(d):
    return (json.dumps(d,sort_keys=True,separators=(',',':'))+'\n').encode()

def panel(data):
    return [data['initial'],data['feedback']]+[v['all'] for v in data['windows']]
def total(v):
    return sum(r[0] for r in v)

def metrics(t,y):
    bins=[[0,0,0] for _ in range(10)]
    miss=bs=0
    terms=[]
    for v,(n,x) in zip(t,y,strict=True):
        need(type(v) is int and 0<v<Q)
        k=10*v//Q
        bins[k][0]+=n
        bins[k][1]+=x
        bins[k][2]+=n*v-x*Q
        bs+=x*(Q-v)**2+(n-x)*v**2
        miss+=n-x if 2*v>=Q else x
        terms.append(-x*math.log(v/Q)-(n-x)*math.log((Q-v)/Q))
    return dict(totals=[math.fsum(terms),bs/Q**2,sum(abs(z) for _,_,z in bins)/Q,miss],bins=bins)

def compare(tag,counts):
    res=load('star_'+tag+'_results.json')
    z=res[-1]
    parts=panel(counts)
    observed=parts[-1]
    n=total(observed)
    need(n==z['positions'])
    # JS exposes Q32 vectors only. Recompute calibration and proper scores in Python.
    ref=load('star_vectors.json')[tag]
    audits={}
    for name,t in ref.items():
        got=[metrics([p[h] for p in t],[(r[0],r[h+1]) for r in observed]) for h in range(2)]
        for h,v in enumerate(got):
            expected=z['main'][name][h]
            need(all(abs(a-b)<2e-8 for a,b in zip(v['totals'],expected,strict=True)),'metric')
        audits[name]=got
    diff={}
    for name in ('carry','fixed24','fixed8','hold'):
        diff[name]=[]
        for ad,ref in zip(audits['adaptive'],audits[name],strict=True):
            parts=[(abs(v[2])-abs(w[2]))/Q for v,w in zip(ad['bins'],ref['bins'],strict=True)]
            need(abs(sum(parts)-ad['totals'][2]+ref['totals'][2])<1e-10)
            diff[name].append(dict(excess=parts,mean=sum(parts)/n))
    return dict(n=n,audits=audits,diff=diff,passed=sum(z['gates'].values()),sizes=list(map(total,panel(counts))))

def run():
    merged=load('star_totals.json')
    audit={}
    for name in ['full','finished']:
        d=load('star_'+name+'.json')
        merged[name]=d
        audit[name]=compare(name,d)
    info=load('star_receipt.json')
    need(hashlib.sha256(pack(merged)).hexdigest()==info['digest'],'aggregate receipt')
    need(info['archive']==load('star_archive.json')['archive'],'archive')
    need(sum(r['Complete'] for r in merged['levels'])==5820)
    for i,e in enumerate(merged['events']):
        need(e['Wizard.utter']+e['Wizard.pick_suggestion']==audit['full']['sizes'][i])
    return audit
if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,separators=(',',':')))
