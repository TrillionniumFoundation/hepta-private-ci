"""Local-only source map. Does not execute Rust or read a live repository."""
from pathlib import Path
import hashlib
import json
import runpy

P=Path(__file__).resolve().parent
R=P.parent
def ck(v,m):
    if not v:raise ValueError(m)
def pin(p,h):
    data=p.read_bytes()
    ck(hashlib.sha256(data).hexdigest()==h,p.name)
    return data

previous='4cd1c3f832f24364d8af04f0b105d8c1f1cd2ed34e1e42e4e5abcd015f56204f'
index='4dc0fbab12886a71d2721b46c186480baf484b7f9655ecae52777907175fd92c'
old=R/'work480'/'select480.py'
pin(old,previous)
q=runpy.run_path(str(old))
data=json.loads(pin(R/'local486'/'index.json',index))
inventory=dict(q['inventory'])
added={}
for item in data:
    p=R/'local486'/item['path']
    name=str(p.relative_to(R/'local486'/q['S']))
    ck(p.stat().st_size==item['size'] and q['rev'](p)==item['sha']==q['target'][name],name)
    added[name]=item['sha']
    inventory[name]=p
ck(len(added)==len(data)==16,'indexed files')
groups={
    'history':[31,34,37,45,127,173,187],
    'journal':[109,116,117,118,122,195,196,233,234],
    'cohort':[2,12,13,55,59,75,79,80,88],
    'timing':[83,85,136,143,158,189,198],
    'profiles':[147,148,149,150,159,191,192,193],
    'numeric':[209,211,213,214,217,218,229]}
cases={}
files={}
review={}
source={k:p.read_text() for k,p in inventory.items()}
for group,indices in groups.items():
    cases[group]=[]
    for i in indices:
        key=q['unrun'][i]
        ck(key not in q['review'] and key not in review,key)
        needle='fn '+key.split('::')[-1]+'('
        found=[k for k,t in source.items() if needle in t]
        ck(len(found)==1,key)
        name=found[0]
        t=source[name]
        line=t[:t.index(needle)].count('\n')+1
        files[name]=q['rev'](inventory[name])
        cases[group].append(key)
        review[key]=[name,line]
ck(set(added)<=set(files),'all sixteen files represented')
if __name__=='__main__':
    mod=runpy.run_path(str(P/'native486.py'))
    ck(mod['FILES']==files and mod['CASES']==cases and mod['NEW']==set(review),'launcher')
    ck(mod['PRIOR']==q['prior']|set(q['review']),'previous roster')
    mod['select'](''.join(k+': test\n' for k in sorted(q['labels'])).encode())
    print(json.dumps(dict(groups=groups,previous_selector_sha256=previous,source_index_sha256=index,
          lines=review,selected_from_new_sources=sum(name in added for name,line in review.values()),
          source_blobs=files,new_files=sorted(added),plan=mod['IDENTITY']),indent=2,sort_keys=True))
