"""Cardinality corollary from the fixed action bound and retained staged counts."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path


def run(args):
    raw_bound=args.bound.read_bytes()
    raw_staged=(args.telecom/'evidence/staged.json').read_bytes()
    bound=json.loads(raw_bound)
    staged=json.loads(raw_staged)
    assert bound['passed'] and bound['proof_scope']=='fixed-14-action-profile-and-fixed-task-reward-projection'
    out={}
    for split,c in bound['split_counts'].items():
        r=staged[split]
        covered=c['reference_projected']
        assert c['structural_success_upper_bound']==covered
        assert r['total']==c['total'] and r['exact']==r['success']==covered
        out[split]=dict(total=r['total'],covered=covered,success=r['success'],exact=r['exact'],
            successful_reference_external_writes=0,reference_external_writes_on_failures=r['extra'],
            all_failed_writes=r['problem_writes'],failed_tasks=r['total']-covered,
            success_fraction=str(Fraction(covered,r['total'])))
    return dict(schema='r20-staged-cardinality-corollary-v1',passed=True,panels=out,
        premises=['same fixed task universe and profile','success subset covered by invariant proof',
                  'exact subset covered by stage.measure definition','retained exact count equals covered'],
        sources={'bound_result':hashlib.sha256(raw_bound).hexdigest(),
                 'staged_result':hashlib.sha256(raw_staged).hexdigest(),
                 'stage.py':hashlib.sha256((args.telecom/'stage.py').read_bytes()).hexdigest(),
                 'reviewer.py':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},
        new_rollouts=0,new_training=0,all_physical_side_effects_proven_safe=False)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('telecom','bound','output'):
        p.add_argument('--'+name,type=lambda s:Path(s).resolve(),required=True)
    a=p.parse_args()
    result=run(a)
    with a.output.open('x')as stream:
        json.dump(result,stream,sort_keys=True,separators=(',',':'))
        stream.write('\n')
    print(json.dumps(result,sort_keys=True))
