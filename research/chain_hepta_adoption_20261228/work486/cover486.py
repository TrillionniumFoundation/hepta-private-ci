"""Reconcile registered target identities, source lookup and exact replay keys."""
from collections import Counter
from pathlib import Path
import json
import runpy
import sys

P=Path(__file__).resolve().parent
m=runpy.run_path(str(P/'native486.py'))
check=m['check']
T=m['T']
sha=m['sha']
def read(filename):return json.loads(filename.read_bytes())
def counts(rows):return dict(sorted(Counter(t for t,h in rows).items()))
def hashed(names,target='library'):return {(target,sha(k.encode())) for k in names}
def library(path):return hashed([k for g in read(T/path)['groups'].values() for k in g['test']['passed']])
def summary(keys):return dict(size=len(keys),sha256=sha(m['n']['canonical'](sorted(keys))))

plan=read(P/'plan486.json')
check(plan==m['schedule'](),'preregistered names')
ref=read(T.parent/'work431/source431.json')
all_keys={(kind,h) for _,kind,h,_ in ref['passed']}
batches={'421':library('native421.json'),'448':library('native448.json'),
         '424':set().union(*(hashed(defn[3],kind) for kind,defn in m['e']['REG'].items())),
         '480':hashed([k for g in m['previous']()['groups'].values() for k in g['test']['passed']])}
prior=set().union(*batches.values())
check(len(prior)==sum(map(len,batches.values()))==206,'unique previous keys')
check(prior==hashed(m['PRIOR'])|batches['424'],'prior per target')
review=read(P/'review486.json')
check(review['plan']==plan['plan'] and review['source_blobs']==plan['reviewed'],'matched source records')
loc=review['lines']
check(len(loc)==47 and set(loc)==m['NEW'] and len(set(map(tuple,loc.values())))==47,'unique declarations')
check(all(type(line)==int and line>0 for name,line in loc.values()),'one-based lines')
check({name for name,line in loc.values()}==set(plan['reviewed']),'referenced files')
added=set(review['new_files'])
by_source=Counter(name for name,line in loc.values() if name in added)
check(len(added)==len(by_source)==16 and sum(by_source.values())==review['selected_from_new_sources']==31,
      'new file counts')
selected=hashed(loc)
check(not prior&selected and prior|selected<=all_keys and len(all_keys)==366,'disjoint and registered')
check(len(sys.argv) in (1,2),'optional receipt')
passed=set()
if len(sys.argv)==2:
    receipt=m['verify'](Path(sys.argv[1]))
    passed=hashed(receipt['passed'])
    check(passed==selected,'verified passes')
done=prior|passed
print(json.dumps(dict(mode='observed' if passed else 'before_run',plan=plan['plan'],
     prior_by_round={k:summary(v) for k,v in batches.items()},registration=counts(all_keys),
     selected=summary(selected),intersection_previous=len(prior&selected),new_by_source=by_source,
     new_verified=len(passed),combined_verified=len(done),verified_by_target=counts(done),
     remaining=counts(all_keys-done),if_complete_remaining=counts(all_keys-prior-selected)),
     sort_keys=True,indent=2))
