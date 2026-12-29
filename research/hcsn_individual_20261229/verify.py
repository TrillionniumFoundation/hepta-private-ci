"""Replay the fixed online protocol first. Full evaluation feedback is loaded last."""
import argparse
from hashlib import sha256
import importlib
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from bank import EMPTY,Increment,table

if not __debug__:
    raise RuntimeError('assertions required')

for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS',
            'VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'

HERE = Path(__file__).resolve().parent
PROTOCOL = 'e426fa25eed742622b296f785712ecb089275176dae39c5577caf42213b2a457'
HIA = 'research/hcsn_rolehia_20261229/'
FIELD = 'research/hcsn_intent_check_20261228/'
CASES = 'research/hcsn_retrycases_20261229/'
SOURCES = {
    HIA+'native.py':'25f5e7cdf6f51635ccfb0a3c4d7a2f2af6549fa0739273117405947d915fac07',
    HIA+'conditional_retry.hepta':'19472be9eda00190f6f5d185da041e5134bfdf3784ee96e66d6a08c3d2ed93ca',
    HIA+'ordered_counts.hepta':'0f25366e3bb474df2e206700b9bec8cbed1e6867b1a0b8b4327340fbb40f0587',
    HIA+'role_vectors.hepta':'4419d04633a49d5e451e145c8e4b051af04dc29ecb11dfaf34e25ac51e49f162',
    FIELD+'field_check.py':'50999aec22ad086723275895ae0031b59f6fa39b8a22f68c2be499caf32afb9f',
    CASES+'workers.py':'a1c56a76c61a0dbfa2e4d70f5a16aab954b5686b0c145790e7e5dcc55de63a9b',
    CASES+'ledger.py':'faefbe9ed828e50e9acd33aeb186d7188e5fd4808304bc6153da055cca45db4b',
}
PREVIOUS = 'a7821019ad45670c4ca15dbe144c3de998c6da7b539181446fa575e6592c4447'


def assess(repo,src,patch,tmp):
    assert sha256((HERE/'PROTOCOL_ZH.md').read_bytes()).hexdigest()==PROTOCOL
    for name,pin in SOURCES.items():
        assert sha256((repo/name).read_bytes()).hexdigest()==pin
    sys.path[1:1] = [str(repo/x) for x in (HIA,FIELD,CASES)]
    import native,field_check,workers,ledger
    for mod,name in ((native,HIA),(field_check,FIELD),(workers,CASES),(ledger,CASES)):
        assert Path(mod.__file__).resolve()==repo/name/(mod.__name__+'.py')
    from sequential import Run,aggregate,prefix,contrast,collapse
    from diagnostics import diagnostics
    inc = Increment(tmp,native.WEIGHTS)
    guard = native.Offline(tmp)
    tests = inc.tests()
    methods = workers.Workers(field_check,repo,patch)
    catalog,streams,judge = ledger.data(src,field_check.tokens)
    history,evaluation,split = ledger.cohorts(methods,streams)
    source = dict(protocol=PROTOCOL,sources=SOURCES,data=ledger.PINS,weights=methods.pins,
                  assembly=inc.info,role_and_counts=guard.info,split=split)
    scope = sha256(ledger.canonical(source)).hexdigest()
    args = inc,guard,methods,catalog,streams,judge
    collected = Run('history',EMPTY,scope).execute(*args,history)
    frozen_bank = collected.state
    assert collapse(frozen_bank)==((528,289,239,0),(239,49,190,0),(190,24,166,0))
    active = Run('dynamic',frozen_bank,scope).execute(*args,evaluation)
    frozen = Run('frozen',frozen_bank,scope).execute(*args,evaluation)
    pooled = Run('aggregate',frozen_bank,scope).execute(*args,evaluation)
    decisions = {r.policy:r.describe() for r in (collected,active,frozen,pooled)}
    seal = sha256(ledger.canonical(decisions)).hexdigest()
    # Only after all decision runs and their digests have been sealed, expose full attempts.
    full = Run('full',frozen_bank,seal).execute(*args,evaluation)
    report = diagnostics(inc,active,frozen,full)
    prior = (repo/CASES/'evidence.json').read_bytes()
    assert sha256(prior).hexdigest()==PREVIOUS
    old = json.loads(prior)
    assert old['meta']['split']==split
    for r,key in ((collected,'history'),(pooled,'ordered_13'),(full,'always_13')):
        result = r.describe()
        for k in ('tasks','calls','ticks','completed','max_ticks','mean_net','certainty_equivalent'):
            assert result[k]==old['reports'][key][k]
    fixed = {'ABCD'[:i]:prefix(full.rows,i) for i in range(1,5)}
    alternatives = {**fixed,'frozen':frozen.rows,'aggregate':pooled.rows}
    comparisons = {name:contrast(active.rows,items) for name,items in alternatives.items()}
    assert contrast(fixed['AB'],pooled.rows)['changed_paths']==0
    assert sha256(ledger.canonical({r.policy:r.describe() for r in (collected,active,frozen,pooled)})).hexdigest()==seal
    combined = {r.policy:aggregate(collected.rows+r.rows) for r in (active,frozen,pooled)}
    for i,(k,items) in enumerate(fixed.items(),1):
        combined[k] = aggregate(prefix(collected.rows,i)+items)
    return dict(source=source,tests=tests,weights=dict(initial=table(frozen_bank),final=table(active.state)),
                before_complete_feedback_sha256=seal,decisions=decisions,full=full.describe(),
                fixed={k:aggregate(v) for k,v in fixed.items()},dynamic_vs=comparisons,
                including_history=combined,diagnostics=report,physical=methods.stats,previous=PREVIOUS)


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
