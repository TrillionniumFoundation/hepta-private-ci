"""Local inventory. Read only registered names and source revision metadata."""
from pathlib import Path
import gzip, re, json, hashlib, runpy
R=Path(__file__).resolve().parents[1]
T=R/'bundle431/typed_trace'
S='codex-rs/hepta-neuron/src'
old=runpy.run_path(str(T/'native448.py'))
n=old['n']
d=old['d']
prior=old['PRIOR']|old['NEW']
def check(v,m):
    if not v:raise ValueError(m)
def rev(path):
    return d['gitid']('blob',path.read_bytes())
raw=next((R/'local431').rglob('typed_update_test_stderr.log.gz')).read_bytes()
check(hashlib.sha256(raw).hexdigest()==old['NAMES_LOG'],'log')
labels=set(re.findall(r'\(\s*\d+/366\) codex-hepta-neuron (\S+)',gzip.decompress(raw).decode()))
old['select'](''.join(key+': test\n' for key in sorted(labels)).encode())
target={name:ident for name,mode,ident in json.loads((R/'recap196/gitproof.json').read_bytes())['directories'][S]}
for name,record in old['u']['plan']['files'].items():target[name]=record['blob']
for name,record in n['plan']['files'].items():target[name]=record['blob']
for name in ('local359','local366'):
    index=json.loads((R/name/('index.json' if name=='local359' else 'manifest.json')).read_bytes())
    for item in (index['files'] if name=='local359' else index):
        if item['path'].startswith(S+'/') and item['path'].split('/')[-1] not in old['u']['plan']['files']|n['plan']['files']:
            target[item['path'][len(S)+1:]]=item['sha']

new_meta={'index':'b1e6d20ca56515c7c5d0d4aca8d26c6492bea7fb6d0adf67240ca758daa8ff5d',
          'added':'5f233f862db9d4313d90b1c69c5923726125163d815dc3e092bc6c4e17cfeb51',
          'credit':'b15bf9fb062b16ce7048faab9cf9ea97442301871416118581f8290da761dd2f'}
for f,pin in new_meta.items():
    raw=(R/'local480'/(f+'.json')).read_bytes()
    check(hashlib.sha256(raw).hexdigest()==pin,'new source metadata')
    for item in json.loads(raw):
        k=item['path'][len(S)+1:]
        path=R/'local480'/item['path']
        check(item['size']==path.stat().st_size and item['sha']==rev(path),'new object')
        if '/' not in k:check(target[k]==item['sha'],'original tree')
        else:target[k]=item['sha']
inventory={}
for folder in ('local359','local366','local388','local420','local448','local480'):
    for p in sorted((R/folder/S).rglob('*.rs')):
        k=str(p.relative_to(R/folder/S))
        if rev(p)==target.get(k):inventory[k]=p
unrun=sorted(labels-prior)
check(len(unrun)==236,'complement')
groups={
    'decisions':[1,17,18,138,139,142,169],
    'reopen':[27,46,47,48,49,56,57,58,60,63,65,77,107,108,123,128,166],
    'dispatch':[5,6,7,8,20,21,22,24,26,29,40,43,52,76,78,130,162,170,176,178,182],
    'numeric':[14,15,89,90,91,92,93,131,132,133,227,228,230,231,232],
    'time':[62,64,84,86,135,137,140,141,144,145,146,222],
    'schema':[152,153,154,155,156,199,201,203,204,205,206,208,210,212,224,225,226]}
files={};mapping={};review={}
for group,ids in groups.items():
    mapping[group]=[]
    for i in ids:
        key=unrun[i]
        needle='fn '+key.split('::')[-1]+'('
        found=[k for k,p in inventory.items() if needle in p.read_text()]
        check(len(found)==1,key)
        k=found[0];text=inventory[k].read_text()
        lineno=text[:text.index(needle)].count('\n')+1
        mapping[group].append(key)
        review[key]=[k,lineno]
        files[k]=rev(inventory[k])
check(len(review)==sum(map(len,groups.values()))==89,'distinct keys')
if __name__=='__main__':
    mod=runpy.run_path(str(Path(__file__).with_name('native480.py')))
    check(mod['FILES']==files and mod['CASES']==mapping,'reviewed revision')
    print(json.dumps(dict(groups=groups,source_blobs=files,lines=review,
          source_hashes=new_meta,plan=mod['IDENTITY']),sort_keys=True,indent=2))
