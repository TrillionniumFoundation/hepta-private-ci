"""Reissue the two frozen fixed readouts on new tasks. Reject any uncertified whole panel."""
from core import (np,g,LAWS,S,WIDTH,targets,worlds,FIT,FIT_SEED,LAM,TEST_SEED,TEST,
                  compiled,edit,plan,meta,json,sys,build,generation,distinct,HERE,digest,
                  hash_trees,KEY,Counter)
from benchmark import ordinary,metrics,METHODS,guarantee,fixed_margin


def inspect(rows,trees,proposed,baseline):
    changed=set()
    chronology=set()
    forbidden=set()
    stopped=set()
    flips=[]
    for i,(tree,new) in enumerate(zip(trees,proposed,strict=True)):
        if tree!=new:
            changed.add(i)
        if tree.keys()!=new.keys():
            chronology.add(i)
        if 0 in new.values():
            stopped.add(i)
    for r in rows:
        actual=proposed[r.world].get(r.key)
        if actual!=r.original:
            if r.original<=3 or actual not in (4,5):
                chronology.add(r.world)
            elif not r.allowed(WIDTH):
                forbidden.add(r.world)
            else:
                flips.append(r)
    approved=not (chronology or forbidden or stopped) and bool(flips) and baseline
    return dict(approved=approved,changed_worlds=len(changed),timing_worlds=len(chronology),
                forbidden_flip_worlds=len(forbidden),stop_worlds=len(stopped),
                valid_flips_on_common_histories=len(flips))


def arms(d):
    for name,record in (('primary',d['panels']['1.0']['fit']),('shared',d['joint'])):
        for method in METHODS:
            candidate=record[method]
            model,receipt=edit(np.array(candidate['delta']))
            assert receipt==candidate['receipt']
            yield name+'_'+method,model,candidate['accepted']


def test():
    d=json.loads((HERE/'benchmark.json').read_bytes())
    assert all(digest(HERE/name)==sig for name,sig in d['source'].items())
    candidates=list(arms(d))
    bank=generation((WIDTH,99))
    cache={}
    records={}
    frozen=[]
    with compiled() as lib:
        for level in LAM:
            panel=worlds(TEST_SEED,TEST,level)
            assert len(distinct(panel))==TEST
            assert not distinct(worlds(FIT_SEED,FIT,level))&distinct(panel)
            # Generate all actual reread policies before checking their agreement.
            proposed={key:[plan(p,model) for p in panel] for key,model,_ in candidates}
            rows,clean=build(lib,panel,bank,cache)
            plans=ordinary(panel,rows,clean)
            report={}
            for key,model,approved in candidates:
                observed=proposed[key]
                plans[key]=observed
                gate=inspect(rows,clean,observed,approved)
                if gate['approved']:
                    gate['proof']=fixed_margin(lib,panel,model,observed)
                    gate['approved']=gate['proof'] is not None
                plans[key+'_gate']=observed if gate['approved'] else clean
                report[key]=gate
            frozen.append((panel,plans))
            print('locked',level,report,file=sys.stderr,flush=True)
            records[str(level)]=dict(rows=len(rows),transfer=report,
                robust=guarantee(rows,targets(rows),WIDTH,TEST),
                both_exact=guarantee(rows,targets(rows,99),99,TEST))
    g.eval_init()
    for level,(panel,plans) in zip(LAM,frozen,strict=True):
        result=metrics(panel,plans)
        for law in LAWS:
            for name in ('robust','both_exact'):
                x=result['laws'][law][name]
                assert x['delta']['J']>=0 and x['delta']['calls']==0 and x['FOSD_fail']==0
        records[str(level)]['score']=result
        print('scored',level,file=sys.stderr,flush=True)
    return dict(**meta('optimize.py','benchmark.py','benchmark.json','holdout.py'),
                panels=records,worlds=TEST,seed=TEST_SEED,signals=len(cache))


if __name__=='__main__':
    print(json.dumps(test(),sort_keys=True,indent=2,allow_nan=False))
