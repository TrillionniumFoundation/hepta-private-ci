"""Verify recorded evidence and all candidate round trips. No service, network or Cargo invocation."""
from pathlib import Path
from hashlib import sha256
import argparse
import json
import os
import subprocess
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'g'))
import combined
import integrate
import units
import turns
import candidate
import assemble
import catalog
import upgrade
import checktests
import port


def digest(data):
    return sha256(data).hexdigest()


def verify(roots):
    if not __debug__:raise ValueError('assertions required')
    paths=[str(roots[k].resolve()) for k in [*port.REVISIONS,'latest']]
    for code,n in [
            ('verify.py',4),('b/verify_b.py',4),('c/verify_c.py',4),
            ('d/verify_update.py',4),('e/verify_units.py',3),
            ('g/verify_fg.py',4),('g/trace.py',3)]:
        subprocess.run([sys.executable,'-B',str(ROOT/code),*paths[:n]],check=True,
                       cwd=ROOT,env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1"))
    book=json.loads((ROOT/'receipts.json').read_bytes())
    assert book['status']=='open'
    assert not any(book[k] for k in ('upstream_modified','actual_objective_submitted','real_grants',
                                      'model_run','separate_observer_outcome'))
    src=candidate.load(roots)
    data={'restore.py':assemble.pack(roots),'upgrade.py':upgrade.build(roots),
          'catalog.py':catalog.build(roots['latest']),'checkctests.py':checktests.build(roots['latest']),
          'checkf.py':integrate.runner.build(roots),'checkg.py':integrate.build(roots),
          'c.diff':port.render(src['main'],candidate.patch(src)).encode(),
          'f.diff':port.render(src['main'],turns.change(src)).encode(),
          'g.diff':combined.delta(roots,'main'),'units.diff':units.change(roots)}
    assert book['digests']=={k:digest(v) for k,v in data.items()}
    pins={k:json.loads((ROOT/k/(k.upper()+'.json')).read_bytes()) for k in 'cfg'}
    trees={k:v['candidate_tree'] for k,v in pins.items()}
    trees['a']=json.loads((ROOT/'overlay.json').read_bytes())['candidate']
    assert book['reconstruction']['candidate']==trees['a']
    assert book['reconstruction']['public']=='943bbe1ad909bef56b2cd645e038f1c41473aeae'
    for name,result in book['applications'].items():
        orig=result.get('previous',result.get('prior'))
        prev=next(k for k,t in trees.items() if t==orig)
        assert trees[name]==result['source']
        assert pins[name]['after_'+prev]==result.get('patch',result.get('patch_sha256'))
        assert not result['qualified']
    for tag,path in [('C','c/binding.log'),('F','f/queue.log'),('G','g/combined.log'),
                     ('token_counterexample','e/units.log'),('token_only','e/linked.log')]:
        text=(ROOT/path).read_text()
        item=book['component_tests'][tag]
        assert item['source']==text.splitlines()[0].split()[-1]
        assert item['result']==text.split('test result: ')[1].split('; finished')[0]
    results={}
    for check in book['checks']:
        assert check['source'] in trees.values()
        assert check.get('qualified',False) is False
        if check.get('exact_match'):
            assert check['passed']==pins['g']['test_cases']
            assert check['source']==trees['g'] and check['actual_exit']==check['exit']==0
        results[check['attempt']]=check['exit']
    assert results['checka']==101 and results['checkc']==0
    print(json.dumps(dict(replayed_source_checks=True,recorded_exits=results,
                         live_run=False,qualified=False),sort_keys=True))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for k in [*port.REVISIONS,'latest']:parser.add_argument(k,type=Path)
    args=parser.parse_args()
    verify({k:getattr(args,k) for k in [*port.REVISIONS,'latest']})
