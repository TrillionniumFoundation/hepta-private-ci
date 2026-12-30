"""First replay the locked comparator. Commit all outputs before reading answer keys in the scorer."""
from hashlib import sha256
from pathlib import Path
import argparse,json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_ground import model as M, old as O, probes as P, score as Q, test
from context_transfer.model import need
from context_transfer.run import encoded

FILES=('old.py','extract.py','model.py','WEIGHTS.json','PROTOCOL_ZH.md','run.py','score.py','test.py','probes.py')


def dig(name):
    return sha256((ROOT/name).read_bytes()).hexdigest()


def verify(pin):
    O.F.verify(O.PIN)
    need(sha256((O.F.ROOT/'FOOD_RESULTS.json').read_bytes()).hexdigest()==O.OLD)
    h=O.save('LOCK',pin is None,baseline=O.OLD,food=O.PIN,profile=dig('PROFILE.json'),
             sha256={k:dig(k) for k in FILES})
    need(pin is None or h==pin)
    return h


def compare(panel,result):
    frozen=json.loads((O.F.ROOT/'FOOD_RESULTS.json').read_bytes())['panels'][panel]
    prior=frozen['by']['alias']
    seen=result['counts']['alias']
    for new,old in [('exact','task_exact'),('wrong','task_wrong'),('missing','full_missing'),
                    ('outside_routed','outside_routed'),('outside_ready','outside_ready'),
                    ('slot_right','slot_right'),('slot_wrong','slot_wrong')]:
        need(seen.get(new,0)==prior.get(old,0))
    for field,v in result['fields']['alias'].items():
        comp=frozen['fields'].get('alias',{}).get(field,{})
        for k in ('right','wrong','missing'):
            need(v.get(k,0)==comp.get(k,0))


def measure(data,pin,collect,prefix,check,roster):
    state={}
    seals={}
    for name,rows in sorted(data.items()):
        before=sha256()
        outputs=[]
        probes=[]
        probing=name.endswith('.complete')
        for history,x,_ in rows:
            out=M.predict(history,x)
            pair=P.paired(history,x) if probing else None
            before.update(encoded((out,pair)))
            outputs.append(out)
            if probing:
                probes.append(pair)
        seals[name]=dict(n=len(rows),digest=before.hexdigest(),pairs=len(probes))
        state[name]=(outputs,probes)
    check(pin)
    receipt=O.save(prefix+'DECISIONS',collect,lock=pin,roster=roster,panels=seals)
    reports={}
    for name,rows in sorted(data.items()):
        outcomes,probes=state[name]
        result=Q.summarize(rows,outcomes)
        if probes:
            result['paired']=P.paired_metrics(probes)
        if not prefix:
            compare(name,result)
        reports[name]=result
    check(pin)
    return O.save(prefix+'RESULTS',collect,lock=pin,decisions=receipt,panels=reports)


def replay(data,pin,collect=False):
    verify(pin)
    O.profile(data,False)
    O.save('TEST',collect,lock=pin,tests=test.run())
    roster=sha256((O.F.ROOT/'FOOD_SPLIT.json').read_bytes()).hexdigest()
    return measure(data,pin,collect,'',verify,roster)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('data',type=Path)
    p.add_argument('--lock',required=True)
    args=p.parse_args()
    verify(args.lock)
    records,_=O.load(args.data)
    replay(records,args.lock)
