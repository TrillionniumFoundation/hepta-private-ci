"""Local-only audit of source declarations for a fixed additional native test set."""
import runpy, json, hashlib
from pathlib import Path
P=Path(__file__).resolve().parent
R=P.parent
before=R/'work486'/'select486.py'
def check(cond,field):
    if not cond:
        raise ValueError(field)
def sha(b):return hashlib.sha256(b).hexdigest()
check(sha(before.read_bytes())=='e1fb944420c3b4b6e564dd7665b57ce1757243e946446f8d389cd41b04b909a5','source selector')
x=runpy.run_path(str(before))
q=x['q']
seen=set(x['review'])|set(q['review'])
cases={}
files={}
declarations={}
remaining={i:key for i,key in enumerate(q['unrun']) if key not in seen}
check(len(remaining)==100,'remaining')
lookups={}
for i,key in remaining.items():
    symbol='fn '+key.split('::')[-1]+'('
    lookups[i]=[(k,t[:t.index(symbol)].count('\n')+1) for k,t in x['source'].items() if symbol in t]
check(sum(len(v)==1 for v in lookups.values())==86,'lookup')
groups={'retained':[50,54,61,175],
        'alignment':[0,10,190,194],
        'journal_fields':[66,67,68,69,70,71,72],
        'model_fields':[82,134,151,215,223]}
for group,numbers in groups.items():
    cases[group]=[]
    for i in numbers:
        key=remaining[i]
        [(name,line)]=lookups[i]
        path=x['inventory'][name]
        check(q['rev'](path)==q['target'][name],'object '+name)
        check(key not in declarations,'unique key')
        files[name]=q['rev'](path)
        declarations[key]=[name,line]
        cases[group].append(key)
check(len(declarations)==20,'records')
if __name__=='__main__':
    model=runpy.run_path(str(P/'native495.py'))
    check(model['CASES']==cases and model['FILES']==files,'launcher')
    check(model['PRIOR']==q['prior']|seen,'previous')
    model['select'](''.join(k+': test\n' for k in sorted(q['labels'])).encode())
    print(json.dumps(dict(scheme='P495-v1',source_selector=sha(before.read_bytes()),source_blobs=files,
          groups=groups,indices_in_remaining_236=True,remaining_before=100,
          found=86,not_in_local_index=14,lines=declarations,plan=model['IDENTITY']),sort_keys=True,indent=2))
