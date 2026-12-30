"""Separate analysis after the one-calendar-dialogue result. Original decision rule stays intact."""
from collections import Counter,defaultdict
from hashlib import sha256
import json,argparse,sys,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_transfer import probe as P,split as S,score as Q,transfer as T,run as R
from context_transfer.model import need,key
from context_transfer.run import encoded

PRIOR={
    "LOCK": "d87b0d4bc33bc329ad431cdff78c279ebb28522e07037cfe6ed5394eb1dc5fbc",
    "TEST": "34a2b10ee5b37e42b5b54f1e222622d9e5f73c2709e15467fc31334fa1fdd27f",
    "DECISIONS": "9d96e9fef030df006945ee1bca0069e58663ef2310ae65a3c2fa20f6ae1f9de1",
    "RESULTS": "0722bee6e8176977fc4ab7870782e8b1780d60dc27a1549e9e6b294a91c597a4",
    "SPLIT": "1ab14abef8b536f2e1d7d10f04ba23f6c642bcfb04fc1a8dfb9cdcc5a9be67e6"
}
PROBE='9a402d4dfe73d6b23361a82bf72b568cf4c483af607c3d989e0e5f3b23423503'
DOMAIN='restaurant'
SPEC=S.SPEC[DOMAIN]


def verify(pin):
    P.check(PROBE)
    for name,h in PRIOR.items():
        need(sha256((ROOT/(name+'.json')).read_bytes()).hexdigest()==h)
    files=('restaurant.py','RESTAURANT_ZH.md')
    d=R.save('FOOD_LOCK',pin is None,prior=PRIOR,probe=PROBE,
             sha256={k:sha256((ROOT/k).read_bytes()).hexdigest() for k in files})
    need(pin is None or pin==d)
    return d


def every(bank,ids):
    """One occurrence per target frame. Multi-frame utterances remain a separate diagnostic."""
    result=defaultdict(list)
    totals=Counter()
    for ident in ids:
        turns=json.loads(zlib.decompress(bank[ident][2]))
        seen=False
        for j,(speaker,x,frames) in enumerate(turns):
            if speaker!='USER':
                continue
            for svc,task,refs in frames:
                if task not in SPEC:
                    continue
                seen=True
                tag='all_single' if len(frames)==1 else 'multi'
                hist=tuple((r,s) for r,s,_ in turns[:j])
                meta=tuple(tuple(v[0] for v in fs) for r,s,fs in turns[:j+1])
                result[tag].append((hist,x,(ident[0],svc,task,refs,meta)))
                totals[tag]+=1
                totals[tag+'_full']+=int(all(z for z in refs if z is not None))
        totals['with_target']+=int(seen)
    return dict(result),totals


def run(folder,pin,collect):
    verify(pin)
    bank,old,tokens=S.restore(folder)
    inv,grid,blocks=S.candidates(bank,old)
    panel=json.loads((ROOT/'SPLIT.json').read_bytes())
    need(panel['inventory']==dict(inv) and panel['grid']==dict(grid))
    need(panel['domains']==['calendar'] and panel['support']['strict.calendar.complete']==1)
    data={}
    counts={}
    for group in ('strict','opening_only'):
        selected,skip=S.cases(bank,blocks[group],SPEC,True)
        occurrences,total=every(bank,blocks[group])
        counts[group]=dict(unique=len(blocks[group]),events=total,omitted=skip)
        initial=[z for k,z in grid.items() if k.endswith('.'+group+'.restaurant')]
        need(total['with_target']==sum(v['target_any'] for v in initial))
        need(total['all_single']+total['multi']==sum(v['target_turns'] for v in initial))
        need(total['all_single_full']==sum(v['complete_turns'] for v in initial))
        for view,rows in sorted({**selected,**occurrences}.items()):
            data[group+'.'+view]=rows
    del bank,old
    roster=R.save('FOOD_SPLIT',collect,lock=pin,old=PRIOR['SPLIT'],counts=counts,
                  support={k:len(v) for k,v in data.items()})
    seals={}
    stored={}
    for name,rows in sorted(data.items()):
        h=sha256()
        outputs=[]
        references=[]
        seen=0
        for j,(hist,x,_) in enumerate(rows):
            verify_row=(j%97==0 or name=='strict.complete')
            out=T.predict(hist,x,DOMAIN,verify_row)
            seen+=int(verify_row and out is not None)
            trial=T.trial(hist,x,DOMAIN) if name.endswith(('.entry','.complete')) else None
            interventions=P.paired(hist,x,DOMAIN,out) if name.endswith(('.entry','.complete')) else []
            h.update(encoded((out,trial,interventions)))
            outputs.append((out,trial))
            references.append((out,interventions))
        stored[name]=(outputs,references)
        seals[name]=dict(n=len(rows),checks=seen,digest=h.hexdigest())
        print('restaurant',name,len(rows),flush=True)
    verify(pin)
    receipt=R.save('FOOD_DECISIONS',collect,lock=pin,roster=roster,panels=seals)
    results={}
    direct={}
    for name,rows in data.items():
        estimates,links=stored[name]
        results[name]=Q.summarize(rows,estimates,DOMAIN,tokens)
        if name.endswith(('.entry','.complete')):
            direct[name]=P.score(rows,links,DOMAIN)
    verify(pin)
    R.save('FOOD_RESULTS',collect,lock=pin,decisions=receipt,panels=results,paired=direct)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('data',type=Path)
    p.add_argument('--lock',required=True)
    p.add_argument('--collect',action='store_true')
    args=p.parse_args()
    run(args.data,args.lock,args.collect)
