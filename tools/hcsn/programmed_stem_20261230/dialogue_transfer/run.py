"""One commitment, one partition rule. Nothing selects a split based on accuracy."""
from pathlib import Path
from hashlib import sha256
import argparse,json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_transfer import split as S,score as Q,transfer as T
from context_transfer.run import encoded
from context_transfer.model import need


def save(name,collect,**items):
    raw=encoded(dict(items,authority='DENY_ALL',executed=False))
    p=ROOT/(name+'.json')
    if collect and not p.exists():
        with p.open('xb') as z:
            z.write(raw)
    need(p.read_bytes()==raw)
    pin=sha256(raw).hexdigest()
    print(name,len(raw),pin,flush=True)
    return pin


def verify(pin):
    S.Review.check(S.LOCK)
    need(sha256((ROOT.parent/'dialogue_state/inspect_history.py').read_bytes()).hexdigest()=='5ef23dc57806e186c7dcf6553b57099a978006a4dcda10188c666cce97dc6f5c')
    files=('split.py','transfer.py','score.py','run.py','test.py','PROTOCOL_ZH.md')
    digest=save('LOCK',pin is None,ancestor=S.LOCK,old=S.OLD,first=S.FIRST,spec=S.SPEC,
                sha256={k:sha256((ROOT/k).read_bytes()).hexdigest() for k in files})
    need(pin is None or pin==digest)
    return digest


def run(folder,pin,collect):
    verify(pin)
    from dialogue_transfer import test
    save('TEST',collect,lock=pin,**test.run())
    bank,old,tokens=S.restore(folder)
    counts,grid,blocks=S.candidates(bank,old)
    # Coverage is determined by annotations only. The safety fallback is not an accuracy test.
    no_calendar=sum(v['target_complete'] for k,v in grid.items() if k.endswith('.strict.calendar'))==0
    domains=['calendar']+(['restaurant'] if no_calendar else [])
    chosen={}
    omitted={}
    for domain in domains:
        for block in ('strict','opening_only'):
            wanted=S.SPEC[domain]
            tag=block+'.'+domain
            groups,skip=S.cases(bank,blocks[block],wanted,block=='strict')
            omitted[tag]=skip
            for view,rows in sorted(groups.items()):
                chosen[tag+'.'+view]=(domain,rows)
    del bank,old
    split=save('SPLIT',collect,lock=pin,inventory=counts,grid=grid,domains=domains,
               support={k:len(g) for k,(_,g) in chosen.items()},omitted=omitted)
    summaries={}
    all_predictions={}
    for name,(domain,rows) in chosen.items():
        h=sha256()
        answers=[]
        checks=0
        for j,(hist,x,_) in enumerate(rows):
            verify_row=(j%73==0 or name.startswith('strict.calendar') and name.endswith('complete'))
            out=T.predict(hist,x,domain,verify_row)
            trial=T.trial(hist,x,domain) if name.endswith(('.entry','.complete')) else None
            checks+=int(verify_row and out is not None)
            pair=(out,trial)
            h.update(encoded(pair))
            answers.append(pair)
        all_predictions[name]=answers
        summaries[name]=dict(n=len(answers),checks=checks,digest=h.hexdigest())
        print('sealed',name,len(answers),flush=True)
    verify(pin)
    stamp=save('DECISIONS',collect,lock=pin,split=split,panels=summaries)
    result={k:Q.summarize(rows,all_predictions[k],domain,tokens)
            for k,(domain,rows) in chosen.items()}
    verify(pin)
    save('RESULTS',collect,lock=pin,decisions=stamp,panels=result)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('data',type=Path)
    p.add_argument('--lock',required=True)
    p.add_argument('--collect',action='store_true')
    a=p.parse_args()
    run(a.data,a.lock,a.collect)
