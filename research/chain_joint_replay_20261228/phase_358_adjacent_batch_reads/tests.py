"""Only in-memory copies of the recorded fixture and evidence are used."""
from pathlib import Path
from copy import deepcopy
from runpy import run_path
v=run_path(str(Path(__file__).resolve().with_name('verify.py')))
d,code=v['load']()
v['review'](d,code)
def changed(edit,msg):
    a,b=deepcopy(d),deepcopy(code)
    edit(a,b)
    try:
        v['review'](a,b)
    except ValueError as exc:
        if msg not in str(exc): raise
    else:
        raise RuntimeError(msg)
changed(lambda a,b:a.update(candidate=a['tree']),'source identity')
changed(lambda a,b:b.update({v['API']:b[v['API']]+' '}),'blob')
changed(lambda a,b:a['commands'][0].update(rc=1),'return codes')
changed(lambda a,b:a.update(after_roster=a['before_roster']),'test counts')
log=v['commands'](d)['final-reg-1.log']['text']
for old,new,msg in [('revision=3','revision=1','journal'),('old=true','old=false','old reader'),('bits=3fa0','bits=3fa1','exact F32'),('payload=92cf','payload=93cf','fixture content')]:
    try:
        v['observations'](log.replace(old,new),d['fixtures'][v['FIXTURE']])
    except ValueError as exc:
        if msg not in str(exc): raise
    else:
        raise RuntimeError(msg)
text=v['commands'](d)['final-native.log']['text']
for before,after in [('combined=400080','combined=400079'), ('separate=1600320','separate=1600319'), ('capacity=262144','capacity=262143'), ('elements=16384','elements=16383')]:
    try:
        v['geometry'](d,code,text.replace(before,after))
    except ValueError as exc:
        if 'physical file' not in str(exc): raise
    else:
        raise RuntimeError(before)
print('OK 12 evidence checks.')
