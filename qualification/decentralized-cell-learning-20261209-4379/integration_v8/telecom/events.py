"""Filter the original interaction to the assistant-visible stream."""
import json,sys,hashlib,subprocess,os,math,re,gc
from pathlib import Path
from collections import Counter,defaultdict
HERE=Path(__file__).resolve().parent
def sha(x):return hashlib.sha256(x if isinstance(x,bytes)else x.encode()).hexdigest()
def read(k):return json.loads((HERE/(k+'.json')).read_bytes())
def write(k,o):(HERE/(k+'.json')).write_text(json.dumps(o,indent=1,sort_keys=True,allow_nan=False)+'\n')
assert sha((HERE/'plan.json').read_bytes())=='66c5351d8a7fcd59ce4f63f9cbc298d725047d414f7718a7acca827e0db388e1'
PLAN=read('plan')
KNOWN=['c','f','o'];SHIFT=['fw','ow','m'];ALL=KNOWN+SHIFT
def get(t):
    file=PLAN['files'][t]
    b=subprocess.check_output(['git','-C',os.environ['TAU2_DATA_GIT'],'show',PLAN['commit']+':'+file['path']])
    h=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0');h.update(b);assert h.hexdigest()==file['oid']
    return json.loads(b)
def group(tasks):
    purpose={t['id']:sha(t['description']['purpose']) for t in tasks}
    scenario={t['id']:sha(json.dumps(t['user_scenario'],sort_keys=True,separators=(',',':'),ensure_ascii=False))for t in tasks}
    assert len(set(scenario.values()))==15 and len(set(purpose.values()))==3
    labels={};owners={}
    for key in ('template','task'):
        for p in sorted(set(purpose.values())):
            ids=[k for k,v in purpose.items()if v==p]
            items=sorted({scenario[k] if key=='template'else sha(k)for k in ids})
            n=1 if key=='template'else math.ceil(len(items)/5)
            assert len(items)>2*n
            for k in ids:
                j=items.index(scenario[k]if key=='template'else sha(k))
                labels.setdefault(k,{})[key]=('test'if j<n else 'dev'if j<2*n else'train')
                assert owners.setdefault(scenario[k],p)==p
    return {k:(sha(k),scenario[k],purpose[k],a['template'],a['task'])for k,a in labels.items()}
def visible(x,a):
    users=[];seen=[];num=0;back='start';result='';head=True;waiting=Counter()
    for m in x['messages']:
        role=m['role']
        if role=='user':
            if m.get('tool_calls'):
                a['hidden_user_calls']+=len(m['tool_calls'])
                continue
            if m.get('content'):
                users.append(m['content']);back='user';result=''
        elif role=='tool':
            if m['requestor']=='user':a['hidden_user_results']+=1;continue
            assert m['requestor']=='assistant'
            if not waiting[m['id']]:a['unmatched_tool']+=1;continue
            waiting[m['id']]-=1
            z=m.get('content')or''
            back='tool'
            result=('error'if re.search('error|not found|invalid',str(z)[:300],re.I)else
                'empty'if z in ('[]','{}','null','')else 'struct'if str(z)[0]in '[{'else'str')
        elif role=='assistant':
            calls=m.get('tool_calls')or[]
            if head:
                assert not users and not calls and m.get('content')
                head=False;a['greetings']+=1;continue
            if calls:
                action=tuple(r['name']for r in calls)
                assert 'think' not in action
                a['calls']+=len(action);a['bundles']+=int(len(action)>1)
            elif m.get('content'):action=('reply',)
            else:a['empty_assistant']+=1;continue
            px=(back,seen[-1]if seen else 'start',result,tuple(seen),tuple(users),num)
            yield px,action
            for r in calls:waiting[r['id']]+=1
            seen.extend(action);num=num+len(calls)if calls else 0;back='agent'
        else:raise ValueError(role)
    a['no_result']+=sum(waiting.values())
def data():
    tasks=None;rows=[];out={}
    for t in ALL:
        z=get(t);G=group(z['tasks'])
        if tasks is None:tasks=G
        assert tasks==G
        n=Counter();episodes=set()
        for x in z['simulations']:
            k,sc,p,s,u=G[x['task_id']];e=(k,t,x['trial'])
            assert e not in episodes;episodes.add(e)
            old=len(rows)
            for j,(px,action)in enumerate(visible(x,n)):
                rows.append((s,u,e,sc,px,action,j,p));n['decisions']+=1
            if len(rows)==old:n['zero_decisions']+=1
        assert len(episodes)==456 and len({e[0]for e in episodes})==114
        out[t]=dict(n)
        del z;gc.collect()
    summary={}
    for j,key in enumerate(('template','task')):
        stats={}
        for s in ['train','dev','test']:
            r=[v for v in tasks.values()if v[3+j]==s]
            stats[s]=dict(tasks=len(r),templates=len(set(x[1]for x in r)),purposes=len(set(x[2]for x in r)))
        summary[key]=stats
    return rows,dict(sources=out,split=summary,plan_sha=sha((HERE/'plan.json').read_bytes()),rows=len(rows))
if __name__=='__main__':
    rows,d=data();write('audit',d)
    print(len(rows),d['split'])
    for k,v in d['sources'].items():print(k,v)

