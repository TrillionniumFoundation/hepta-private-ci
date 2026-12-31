"""Recount signed-test app aggregates. Does not run a device or access any APK."""
import json
from pathlib import Path
here=Path(__file__).resolve().parent
def need(x):
    if not x:raise ValueError('inconsistent receipt')
def read(p):return json.loads(p.read_bytes())
old=read(here.parent/'window_attempt.json')
new=read(here/'receipt.json')
need(old['uninstalled'] and old['signed_digest_verified']and not old['success']and old['phases']=={})
need(new['success'] and new['uninstalled'] and new['signed_digest_verified'] and new['permissions']==0)
need(new['api']==37 and new['abi']=='x86_64'and new['hardware']=='Droidloom')
phases=new['phases']
expected={'ingest':(14*10+sum(1+i%3 for i in range(14)),14*6),
      'interrupt':(28,14),'undo':(42,28),'read':(14,0)}
need(set(phases)==set(expected))
for k,v in phases.items():
    need(v['frames']==v['pixel_frames']and v['view_frames']==v['fallback_reason']==0)
    need(v['private_presentation']==1 and (v['frames'],v['touches'])==expected[k])
a=phases['ingest']
need(a['blocked']==a['retried']==a['saves']==a['recall']==14)
need(a['fixed']==0 and a['stale']==2)
need(phases['interrupt']['rolled']==phases['undo']['undo']==phases['undo']['stale']==14)
print(json.dumps(dict(cases=14,private_window_frames=sum(v['pixel_frames']for v in phases.values()),
     view_draw_frames=sum(v['view_frames']for v in phases.values()),inside_touches=sum(v['touches']for v in phases.values()),
     paired_correct=a['recall'],fixed_correct=a['fixed'],uninstalls_confirmed=2),sort_keys=True))
