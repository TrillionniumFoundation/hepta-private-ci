import json,hashlib,pathlib
p=pathlib.Path(__file__).resolve().parent
def record(f,z):
 f.write_text(json.dumps(z,sort_keys=True,indent=1)+'\n')
out={};diff={}
for f in sorted(p.glob('*-?.json')):
 h,t=f.stem.split('-')
 r=json.load(open(p.parent/'logs'/(h+'-s191'+t+'quad-succeeded.json')))
 old=(p/'rejected'/f.name)
 if not old.exists():old.write_bytes(f.read_bytes())
 a=json.loads(old.read_bytes());d=json.loads(r['output'])
 assert r['exit']==0 and r['host']==h and r['job_id']==a['job_id']
 errors=[x[2]-y[2]for x,y in zip(a['data']['points'],d['points'],strict=True)]
 assert all(x[:2]+x[3:]==y[:2]+y[3:]for x,y in zip(a['data']['points'],d['points'],strict=True))
 assert all(float(x[2])==float(y[2])for x,y in zip(a['data']['points'],d['points'],strict=True))
 diff[f.name]=[sum(e!=0 for e in errors),max(map(abs,errors)),sum(u[2]==v[2]for u,v in zip(d['points'],d['points'][1:]))]
 a['data']=d;record(f,a)
 out[f.name]=dict(sha256=hashlib.sha256(r['output'].encode()).hexdigest(),job=r['job_id'])
record(p/'logs.json',out);record(p/'loss.json',diff)
print(sum(x[0]for x in diff.values()),max(x[1]for x in diff.values()),sum(x[2]for x in diff.values()))
