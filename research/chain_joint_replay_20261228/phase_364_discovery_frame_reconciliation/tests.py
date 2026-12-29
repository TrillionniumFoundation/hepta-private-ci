"""Consistency checks on in-memory copies only."""
from pathlib import Path
from runpy import run_path
from copy import deepcopy
import json
v=run_path(str(Path(__file__).resolve().with_name('verify.py')))
data=v['load']()
v['review'](data)
def changed(modify,word):
    d=deepcopy(data)
    modify(d)
    try:
        v['review'](d)
    except ValueError as e:
        if word not in str(e):raise
    else:
        raise RuntimeError(word)
def first(d,**values):
    lines=d['reports']['runs.jsonl'].splitlines()
    lines[0]=json.dumps(dict(json.loads(lines[0]),**values))
    d['reports']['runs.jsonl']='\n'.join(lines)
def child(d,old,new):
    entry=d['logs']['forward3.log']
    entry['text']=entry['text'].replace(old,new,1)
    entry['normalized']=v['sha'](entry['text'])
changed(lambda d:d['archive'].update({'frames.csv':''}),'337 frames.csv')
changed(lambda d:d['old_cases'][0].update(rc=101),'337 rc')
changed(lambda d:d['old_cases'][0].update(log=''),'337 logs')
changed(lambda d:d['files'].update({'directory.rs':''}),'directory.rs source')
changed(lambda d:d['compile']['verified'].clear(),'physical objects')
changed(lambda d:d['compile']['execution']['command'].remove('--all-features'),'features')
changed(lambda d:first(d,mode='reverse'),'run order')
changed(lambda d:first(d,options=[]),'flags')
changed(lambda d:first(d,rc=101),'actual exit')
changed(lambda d:child(d,'received_bytes=41','received_bytes=42'),'complete byte schedule')
changed(lambda d:child(d,'pid=2 sequence=2','pid=1 sequence=2'),'consumer observations')
changed(lambda d:child(d,'accepted=true','accepted=false'),'queries')
changed(lambda d:child(d,'elapsed_ns=65814100','elapsed_ns=210000000'),'362 observed timing')
changed(lambda d:child(d,'1011 filtered out','999 filtered out'),'roster total')
print('OK 14 offline consistency checks.')
