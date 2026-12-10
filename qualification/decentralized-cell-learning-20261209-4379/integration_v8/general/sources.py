from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'teacher'))
from smallio import *
assert sha((ROOT/'plan.json').read_bytes())=='309cff0dcb556072ca68767e2d43283b0c5c27a97cd567913c999828ef46db45'
PLAN=json.loads((ROOT/'plan.json').read_bytes())
TAU2=Path(os.environ['TAU2_DATA_GIT'])
def loadfile(name):
    body=subprocess.check_output(['git','-C',str(TAU2),'show',PLAN['commit']+':'+name])
    h=hashlib.sha1(b'blob '+str(len(body)).encode()+b'\0');h.update(body)
    assert h.hexdigest()==PLAN['files'][name]
    return json.loads(body)
def groups():
    manifest=json.loads((D/'manifest.json').read_bytes())['ids']
    return {uid:s for dm,g in manifest.items()for s,v in g.items()for uid in v}
def identity(dm):
    db=json.loads(source(f'tau_bench/envs/{dm}/data/users.json'))
    reservations='orders'if dm=='retail'else'reservations'
    aliases=defaultdict(set)
    for uid,item in db.items():
        full=item['name']['first_name']+' '+item['name']['last_name']
        for k,v in [('id',uid),('name',full),('email',item['email'])]+[('record',i)for i in item[reservations]]:
            aliases[str(v).lower()].add((k,sha('hepta4379tauV1|'+dm+'|'+uid)))
    exp=re.compile(r'(?<![a-z0-9_])(?:'+'|'.join(re.escape(y)for y in sorted(aliases,key=lambda z:-len(z)))+r')(?![a-z0-9_])')
    def link(t):
        # No agent messages, scores, response labels or tool outcomes used for identity or prediction.
        text=json.dumps(t,ensure_ascii=False).lower()
        matches=[aliases[y]for y in exp.findall(text)]
        strong={p for aset in matches for k,p in aset if k!='name'}
        weak={p for aset in matches for k,p in aset if k=='name'and len(aset)==1}
        union=strong|weak
        if len(union)!=1:return None,'conflict'if union else'no_match'
        return next(iter(union)),('id_or_record' if strong else 'unique_name')
    return link
def iterate(dm):
    index=None
    link=identity(dm)
    for file in PLAN['files']:
        if f'_{dm}_' not in file:continue
        z=loadfile(file)
        teacher=Path(file).name.split('_')[0]
        mapping={t['id']:link(t)for t in z['tasks']}
        if index is None:index=mapping
        assert mapping==index
        seen=set()
        for row in z['simulations']:
            task=row['task_id'];trial=row['trial']
            assert(task,trial)not in seen;seen.add((task,trial))
            p,why=mapping[task]
            yield teacher,p,why,row
        assert len(seen)==4*len(index)
def audit():
    lookup=groups();allmeta={}
    for dm in ['airline','retail']:
        matches=Counter();tasks=defaultdict(set);owners=defaultdict(set)
        n=Counter()
        for t,p,why,row in iterate(dm):
            split=lookup.get(p,'unlinked')
            tasks[split].add(row['task_id'])
            if p:owners[split].add(p)
            matches[(split,why)]+=1
            n[t]+=1
        assert all(x%12==0 for x in matches.values())
        allmeta[dm]=dict(trajectories=n,link_evidence={f'{s}/{k}':n//12 for (s,k),n in matches.items()},
                     group_counts={s:len(v)for s,v in owners.items()},task_counts={s:len(v)for s,v in tasks.items()})
    print(allmeta)
    (ROOT/'mapping.json').write_text(json.dumps(allmeta,sort_keys=True,indent=1)+'\n')
if __name__=='__main__':audit()
