"""Replay the fixed online protocol first. Full evaluation feedback is loaded last."""
import argparse
from hashlib import sha256
import importlib
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from quota import Quota

if not __debug__:
    raise RuntimeError('assertions required')

for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS',
            'VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'

HERE = Path(__file__).resolve().parent
PROTOCOL = 'd521b54441fc3e15512efb7f7f5653f2e63fdc9360b0423e44dac590092f6bd9'
HIA = 'research/hcsn_rolehia_20261229/'
FIELD = 'research/hcsn_intent_check_20261228/'
CASES = 'research/hcsn_retrycases_20261229/'
BANK = 'research/hcsn_individual_20261229/'
SOURCES = {
    BANK+'bank.py':'68f43a87c6d3c80bdf57ca9d0aa28e89873e420be611cb5b0bbc0c52816c0838',
    BANK+'sequential.py':'6ed123711d7056bfba942306f2a8c717de5a9e3cfb1069a35ac50e2f450049f5',
    BANK+'increment.hepta':'3a6154c3040e3279c67e316abb3a32d4aa83a28b9a64d1f6c0eef5f5aa83248d',
    HIA+'native.py':'25f5e7cdf6f51635ccfb0a3c4d7a2f2af6549fa0739273117405947d915fac07',
    HIA+'conditional_retry.hepta':'19472be9eda00190f6f5d185da041e5134bfdf3784ee96e66d6a08c3d2ed93ca',
    HIA+'ordered_counts.hepta':'0f25366e3bb474df2e206700b9bec8cbed1e6867b1a0b8b4327340fbb40f0587',
    HIA+'role_vectors.hepta':'4419d04633a49d5e451e145c8e4b051af04dc29ecb11dfaf34e25ac51e49f162',
    FIELD+'field_check.py':'50999aec22ad086723275895ae0031b59f6fa39b8a22f68c2be499caf32afb9f',
    CASES+'workers.py':'a1c56a76c61a0dbfa2e4d70f5a16aab954b5686b0c145790e7e5dcc55de63a9b',
    CASES+'ledger.py':'faefbe9ed828e50e9acd33aeb186d7188e5fd4808304bc6153da055cca45db4b',
}



def assess(repo,src,patch,tmp):
    assert sha256((HERE/'PROTOCOL_ZH.md').read_bytes()).hexdigest()==PROTOCOL
    for name,pin in SOURCES.items():
        assert sha256((repo/name).read_bytes()).hexdigest()==pin
    sys.path[1:1] = [str(repo/x) for x in (HIA,FIELD,CASES,BANK)]
    import native,field_check,workers,ledger,bank,sequential
    for mod,name in ((bank,BANK),(sequential,BANK),(native,HIA),(field_check,FIELD),(workers,CASES),(ledger,CASES)):
        assert Path(mod.__file__).resolve()==repo/name/(mod.__name__+'.py')
    from sequential import Run,aggregate,prefix,contrast
    from policy import cohorts,Policy,POLICIES,MAIN,diagnostic,shift,digest
    inc = bank.Increment(tmp,native.WEIGHTS)
    h = native.Offline(tmp)
    quota = Quota(tmp)
    methods = workers.Workers(field_check,repo,patch)
    catalog,streams,judge = ledger.data(src,field_check.tokens)
    (history,adapt,final),split = cohorts(methods,streams)
    source = dict(protocol=PROTOCOL,files=SOURCES,data=ledger.PINS,weights=methods.pins,
                  assembly=inc.info,control=h.info,split=split,quota=quota.info)
    scope = digest(ledger.canonical(source))
    args = inc,h,methods,catalog,streams,judge
    collected = Run('history',bank.EMPTY,scope).execute(*args,history)
    start = collected.state
    adapt_runs,final_runs = {},{}
    query = inc,h,quota,methods,catalog,streams,judge
    for name in POLICIES:
        adapt_runs[name] = Policy(name,'adapt',scope,start,len(adapt)).run(*query,adapt)
    report_a = {name:value.describe() for name,value in adapt_runs.items()}
    seal_a = digest(ledger.canonical(report_a))
    for name in POLICIES:
        frozen = adapt_runs[name].decision_bank()
        final_runs[name] = Policy(name,'held',seal_a,frozen,0).run(*query,final)
    report_f = {name:value.describe() for name,value in final_runs.items()}
    seal_f = digest(ledger.canonical([seal_a,report_f]))
    assert all(not v.used and v.start==v.decision_bank() for v in final_runs.values())
    assert final_runs['fixed'].describe()['steps']==final_runs['fixed_probe'].describe()['steps']
    # Diagnostic executions can start only now. No decision state is subsequently updated.
    observed = {}
    fixed = {}
    comparison = {}
    selection = {}
    for phase,items,current in [('adapt',adapt,adapt_runs),('held',final,final_runs)]:
        all_run = Run('full',start,seal_f+phase).execute(*args,items)
        observed[phase] = all_run.describe()
        fixed[phase] = {'ABCD'[:j]:prefix(all_run.rows,j) for j in range(1,5)}
        others = {k:v.rows for k,v in current.items() if k!=MAIN}
        comparison[phase] = {k:contrast(current[MAIN].rows,rows)
                             for k,rows in {**others,**fixed[phase]}.items()}
        selection[phase] = {k:diagnostic(v,all_run) for k,v in current.items()}
    assert report_a=={k:v.describe() for k,v in adapt_runs.items()}
    assert report_f=={k:v.describe() for k,v in final_runs.items()}
    costs = {k:aggregate(collected.rows+adapt_runs[k].rows+final_runs[k].rows) for k in POLICIES}
    for j in range(1,5):
        k = 'ABCD'[:j]
        costs[k] = aggregate(prefix(collected.rows,j)+fixed['adapt'][k]+fixed['held'][k])
    states = {k:dict(executed=bank.table(v.receipts),eligible=bank.table(v.exposure))
              for k,v in adapt_runs.items() if v.learn}
    return dict(source=source,quota_tests=quota.test(),shift_case=shift(inc,quota),
                history=collected.describe(),initial=bank.table(start),
                adaptive=report_a,freeze_adapt=seal_a,held=report_f,freeze_held=seal_f,
                final_states=states,comparison=comparison,full_diagnostic=observed,selection=selection,
                fixed={phase:{k:aggregate(rows) for k,rows in by.items()} for phase,by in fixed.items()},
                total_including_history=costs,physical=methods.stats)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('repo',type=Path)
    p.add_argument('banking_data',type=Path)
    p.add_argument('patch',type=Path)
    p.add_argument('--emit',type=Path)
    a = p.parse_args()
    with TemporaryDirectory(dir=HERE) as tmp:
        result = assess(a.repo.resolve(),a.banking_data,a.patch,tmp)
    data = (json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    if a.emit:
        a.emit.write_bytes(data)
    else:
        assert data==(HERE/'evidence.json').read_bytes()
    print(sha256(data).hexdigest())


if __name__=='__main__':
    main()
