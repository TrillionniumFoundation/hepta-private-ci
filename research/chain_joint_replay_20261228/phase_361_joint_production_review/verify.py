from pathlib import Path
import json,hashlib,re
p=Path(__file__).resolve().parent
def ck(x):
    if not x:raise ValueError('record mismatch')
def raw(n):return (p/n).read_bytes()
def read(n):return json.loads(raw(n))
for line in raw('SHA256SUMS').decode().splitlines():
    h,n=line.split(maxsplit=1)
    ck(n==Path(n).name and hashlib.sha256(raw(n)).hexdigest()==h)
refs=read('revisions.json')
rows=read('register.json')
text=raw('README.md').decode()
ck(len(rows['groups'])==12 and rows['p0_open']==8 and rows['production_enabled'] is False and rows['passed']==0)
ck([r[0]for r in rows['groups']]==['B%02d'%i for i in range(1,13)])
for k,v in refs.items():
    ck(v['branch'].startswith('feature/') and v['files']>0)
    ck(all(re.fullmatch('[0-9a-f]{40}',v[a]) for a in ('commit','tree','parent')))
for n,area,done,todo,keys in rows['groups']:
    ck(text.count('| '+n+' |')==1 and area in text and done in text and todo in text)
    ck(all(refs[k]['commit']in text for k in keys.split()))
for a,b in [('pair360','pair358'),('pair358','pair353'),('pair353','pair348'),('pair348','pair343')]:
    ck(refs[a]['parent']==refs[b]['commit'])
ck(refs['forwardcode359']['parent']==refs['joint357']['parent'])
traces={r['tag']:r for r in read('joint-attempts.json')}
for k,rc in [('s357material',0),('s357test',0),('s357six',100),('s357cli',0),('s357repeat',0),('s357fail',0)]:
    ck(traces[k]['exit']==rc and refs['joint357']['tree'] in traces[k]['output'] if k!='s357fail'else traces[k]['exit']==rc)
ck('1310 passed, 8 failed, 43 skipped'in traces['s357fail']['output'])
b=traces['s357repeat']['output']
ck('1318 passed, 43 skipped'in b and 'test_ids 1318 1318 1294 0'in b and '3 passed; 0 failed'in b)
print('Verified',len(refs),'fixed revisions and 12 open groups. HOLD_NO_GO / NO_UPDATE')