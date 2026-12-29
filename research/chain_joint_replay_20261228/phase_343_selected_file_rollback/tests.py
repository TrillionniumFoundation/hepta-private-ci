"""Check the offline verifier with independent in-memory evidence copies."""
from pathlib import Path
from runpy import run_path
from copy import deepcopy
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
changed(lambda a,b:b.update({v['TEST']:b[v['TEST']]+' '}),'candidate blob')
changed(lambda a,b:a['commands'][0].update(rc=1),'return codes')
changed(lambda a,b:a.update(after_roster=a['before_roster']),'test counts')
log=v['commands'](d)
for old,new,msg in [('revision=3','revision=1','journal'),('held=2','held=0','open handle order'),('runtime_generation=1','runtime_generation=2','frozen environment'),('payload=cfc2','payload=dfc2','fixture byte check')]:
    try:
        v['observations'](log.replace(old,new))
    except ValueError as exc:
        if msg not in str(exc): raise
    else:
        raise RuntimeError(msg)
print('OK 8 evidence checks.')
