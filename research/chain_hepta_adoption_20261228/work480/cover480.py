"""Reconcile exact target + name identities. Default reports a plan, never a new pass."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import runpy
import sys
P=Path(__file__).resolve().parent
mod=runpy.run_path(str(P/'native480.py'))
T=mod['S']
sha=mod['sha'];check=mod['check']
projection=(T.parent/'work431/source431.json').read_bytes()
check(sha(projection)=='154f58573e46103503573787ca6ee8499d8903f424bac1d8319e43931924683c','registered test labels')
old=json.loads(projection)
check(old['lib_listing']=={'bytes':mod['ROSTER']['listing_bytes'],'sha256':mod['ROSTER']['listing_sha']},'library listing')
all_keys={(target,h) for _,target,h,_ in old['passed']}
check(len(all_keys)==len(old['passed'])==366,'distinct target keys')
def keys(target,names):return {(target,sha(k.encode())) for k in names}
a=keys('library',mod['PRIOR'])
b=set().union(*(keys(target,spec[3]) for target,spec in mod['e']['REG'].items()))
planned=mod['schedule']()
c=keys('library',mod['NEW'])
check(len(a|b|c)==len(a)+len(b)+len(c)==206 and a|b|c<=all_keys,'disjoint subsets')
check(len(sys.argv) in (1,2),'optional argument is the captured P480 envelope')
passed=set()
if len(sys.argv)==2:
    result=mod['verify'](Path(sys.argv[1]))
    passed=keys('library',result['passed'])
    check(passed==c,'actual keys')
def by_target(xs):return dict(sorted(Counter(t for t,h in xs).items()))
print(json.dumps(dict(plan=planned['plan'],source=planned['source'],mode='verified' if passed else 'before_run',
  archive=by_target(all_keys),previous=by_target(a|b),selected=len(c),new_passes_evidenced_here=len(passed),
  prior_or_verified=len(a|b|passed),remaining_now=by_target(all_keys-(a|b|passed)),
  remaining_if_complete=by_target(all_keys-(a|b|c))),sort_keys=True,indent=2))
