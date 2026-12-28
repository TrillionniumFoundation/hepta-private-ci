"""Read Sierra historical trajectories at a fixed commit and expose only action names and preceding observations."""
from pathlib import Path
import hashlib,json,os,re,math,subprocess
from collections import Counter,defaultdict
D=Path(__file__).resolve().parent
TAU=Path(os.environ.get("TAU_DATA_GIT",D/"../../tau_base")).resolve()
def sha(z):
    return hashlib.sha256(z if isinstance(z,bytes) else z.encode()).hexdigest()
assert sha((D/'plan.json').read_bytes())=='1c7a2febb37544845c8764f603e2c5edd973ce3f4d0a0a1d8a2b890f95427f37'
P=json.loads((D/'plan.json').read_text())
def source(path):
    return subprocess.check_output(['git','-C',str(TAU),'show',P['commit']+':'+path])
def raw():
    for file,oid in P['blobs'].items():
        body=source('historical_trajectories/'+file)
        assert hashlib.sha1(b'blob '+str(len(body)).encode()+b'\0'+body).hexdigest()==oid
        dom=file[:-5].split('-')[-1]
        teacher='g' if file.startswith('gpt') else 's'
        for t in json.loads(body):
            profile=sha('hepta4379tauV1|'+dom+'|'+t['info']['task']['user_id'])
            yield (dom,teacher,profile,t)
def roster(dom):
    names=re.findall('from \\.(\\w+) import ',source('tau_bench/envs/'+dom+'/tools/__init__.py').decode())
    return sorted({'reply',*names}-{'think'})
def manifest():
    groups=defaultdict(set); owners={};n=0;tr=set()
    for dm,te,p,t in raw():
        groups[dm].add(p)
        k=(dm,t['task_id'])
        assert owners.setdefault(k,p)==p
        assert (k,te,t['trial']) not in tr
        tr.add((k,te,t['trial']));n+=1
    ids={};stats={}
    for dm,S in groups.items():
        z=sorted(S);m=math.ceil(len(z)/5)
        keys=dict(train=z[:-2*m],dev=z[-2*m:-m],test=z[-m:])
        stats[dm]={k:dict(groups=len(g),tasks=sum(x in g for x in owners.values())) for k,g in keys.items()}
        ids[dm]=keys
    assert len(owners)==165 and n==1980 and sum(map(len,groups.values()))==87
    return dict(ids=ids,stats=stats,episodes=n)
if __name__=='__main__':
    m=manifest();print(m['stats'])
    (D/'manifest.json').write_text(json.dumps(m,sort_keys=True,indent=1)+'\n')

def parse(row,dm,audit):
    seen=[];users=[];back='start';last='';prev='start';tsteps=0
    actions=roster_cache[dm]
    for z in row['traj']:
        role=z['role']
        if role=='system':continue
        if role=='user':
            users.append(z.get('content') or '')
            back='user';last=''
            continue
        if role=='tool':
            name=z.get('name','')
            if name=='think':continue
            back='tool'
            resp=str(z.get('content') or '')
            last=('error' if re.search(r'error|not found|invalid',resp[:300],re.I) else
                'empty' if resp in ('[]','{}','null','') else
                ('struct' if resp[0] in '[{' else 'str'))
            continue
        assert role=='assistant',role
        calls=z.get('tool_calls') or []
        if calls:
            audit['multi']+=int(len(calls)>1)
            action=calls[0]['function']['name']
            if action=='think':audit['excluded_think']+=1;continue
        elif z.get('content'):action='reply'
        else:audit['missing']+=1;continue
        if action not in actions:
            audit['unknown_'+str(action)]+=1;continue
        # No assistant text or arguments. Current action is not part of the snapshot.
        prefix=(back,prev,last,tuple(seen),tuple(users),tsteps)
        yield prefix,action
        seen.append(action);prev=action
        tsteps=tsteps+1 if action!='reply' else 0
        back='agent'
roster_cache={dm:roster(dm) for dm in ['airline','retail']}
def records(splits):
    m=json.loads((D/'manifest.json').read_text())['ids']
    membership={p:path for dm in m.values() for path,ids in dm.items() for p in ids}
    audit=Counter();records=[]
    for dm,te,p,t in raw():
        split=membership[p]
        if split not in splits:continue
        ep=(p,te,t['task_id'],t['trial'])
        cnt=0
        for step,(prefix,act) in enumerate(parse(t,dm,audit)):
            records.append((split,dm,ep,step,prefix,act))
            cnt+=1
        audit['episodes']+=1
        audit['empty']+=int(not cnt)
        audit[dm+'_decisions']+=cnt
    return records,dict(audit)
