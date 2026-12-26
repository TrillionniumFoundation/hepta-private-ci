"""A local no-op handoff in the pinned tau simulator. No external services."""
import sys,tempfile,json,hashlib,collections
from datetime import date
from itertools import combinations,product
from pathlib import Path
if not __debug__:raise RuntimeError('assertions required')
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'telecom'))
from world import Suite,M,fetch,ACTIONS,LINE,act,observe
from stage import device
from lower import compiler
from run import reference

TRANS='transfer_to_human_agents'
TODAY=date(2025,2,25)
ALL=list(product([0,1],repeat=3))
def observations(w,interactive):
    line=w.tools.get_details_by_id(LINE['line_id']).model_copy(deep=True)
    w.sync_tools()
    def sim():
        reply=w.user_tools.check_sim_status()
        w.sync_tools()
        return reply
    current=sim()
    expired=bool(line.contract_end_date and line.contract_end_date<TODAY)
    missing='No SIM card' in current
    applied=bool(missing and interactive and not expired)
    if applied:
        act(w,'reseat_sim_card')
        current=sim()
    active=str(line.status)=='LineStatus.ACTIVE'
    return (int(expired),int('locked' in current),int(active)),applied,missing

def sim_only(read_status,reseat,sync):
    # No line object, contract date, task ID, ground truth or reference probe bit.
    current=read_status()
    sync()
    applied='No SIM card' in current
    if applied:
        reseat()
        sync()
        current=read_status()
        sync()
        assert 'No SIM card' not in current
    return int('locked' in current),applied

def transferred(s,k):
    return int('ACTION' in s.tasks[k]['evaluation_criteria']['reward_basis'])

def samples(s):
    out=[]
    raw=s.groups['train']
    for j,file in enumerate(sorted(p for p in M if '/results/' in p)):
        parts=[]
        for a in json.loads(fetch(s.repo,file))['simulations']:
            if a['task_id'] not in raw or a['reward_info']['reward']!=1:continue
            seen=any(call['name']==TRANS for m in a['messages'] for call in (m.get('tool_calls') or []))
            parts.append((raw.index(a['task_id']),int(seen)))
        out.append(parts)
    assert list(map(len,out))==[146,93,117,106]
    return out

def bit(t,x):return (t>>sum(a<<i for i,a in enumerate(x)))&1
def mask(fn):return sum(int(fn(x))<<sum(a<<i for i,a in enumerate(x)) for x in ALL)
def rules():
    items=[]
    def add(name,fn):
        t=mask(fn)
        if t not in [q[1] for q in items]:items.append((name,t))
    for k in (0,1):add('constant '+str(k),lambda x:k)
    choices=[(j,b)for j in range(3)for b in (0,1)]
    for j,b in choices:add(f'x{j}={b}',lambda x:x[j]==b)
    for (j,b),(h,c) in combinations(choices,2):
        if j==h:continue
        add(f'x{j}={b} and x{h}={c}',lambda x:x[j]==b and x[h]==c)
        add(f'x{j}={b} or x{h}={c}',lambda x:x[j]==b or x[h]==c)
    return items

def train(inputs,data):
    costs=[sum(bit(t,inputs[k])!=v for k,v in data) for name,t in rules()]
    best=[(n,t) for z,(n,t) in zip(costs,rules()) if z==min(costs)]
    return dict(support=len(data),tasks=len(set(k for k,v in data)),positive=sum(v for k,v in data),
        errors=min(costs),ties=len(best),rules=best,disagreement=sum(len({bit(t,x) for n,t in best})>1 for x in ALL))

def emit(t):
    lines=['hia-asm.v1 hepta.hia.program.v6 route','exports(propose)',
           'fn propose(x:u32) -> (u32) effects() entry(entry)','block entry(x:u32)']
    def op(expr,ty='u32'):
        key='v'+str(len(lines))
        lines.append('  '+key+':'+ty+' = '+expr)
        return key
    def val(v):return op('const() {"value":'+str(v)+'}')
    answer=val(2)
    for x in range(8):
        pred=op('compare.eq(x,'+val(x)+')','bool')
        answer=op('select('+pred+','+val((t>>x)&1)+','+answer+')')
    return ('\n'.join(lines+['  ret('+answer+')','end'])+'\n').encode()

def ceiling(rows):
    groups=collections.defaultdict(collections.Counter)
    for inp,truth in rows:groups[inp][truth]+=1
    return dict(groups=len(groups),collisions=sum(len(c)>1 for c in groups.values()),
                max_hits=sum(max(c.values()) for c in groups.values()))

def evaluate(s,keys,fn,route,panels):
    meta=collections.Counter()
    blind=collections.Counter()
    passive=[]
    rowdata={k:[] for k in ['sensors','base','after','extended','no_contract','no_lock']}
    per={key:collections.Counter() for key in panels}
    for key in keys:
        # A separately reset simulator never obtains a line query for this route.
        trial=s.reset(key)
        locked,inserted=sim_only(trial.user_tools.check_sim_status,
                                 trial.user_tools.reseat_sim_card,trial.sync_tools)
        proposed=route(locked<<1)
        assert proposed==route((locked<<1)|4)==locked
        w=s.reset(key)
        sensor=json.dumps([s.goal(key),observe(w)],sort_keys=True)
        raw,_,missing=observations(w,False)
        x,probe,_=observations(w,True)
        y=transferred(s,key)
        passive.append((locked,y))
        assert inserted==missing and (not probe or inserted)
        blind.update(n=1,reads=1+int(inserted),writes=int(inserted),
                     extra_probes=int(inserted and not probe),routed=proposed,
                     hits=int(y==proposed),false_positive=int(not y and proposed),
                     false_negative=int(y and not proposed),
                     post_mask_disagreement=int(proposed!=x[1]))
        for k,values in dict(sensors=sensor,base=raw[1:],after=x[1:],extended=x,no_contract=(0,*x[1:]),no_lock=(x[0],0,x[2])).items():
            rowdata[k].append((values,y))
        for method,pack in panels.items():
            signals=raw if method=='initial' else x
            labels={bit(t,signals) for n,t in pack['rules']}
            per[method].update(first_ok=int(bit(pack['rules'][0][1],signals)==y),
                         conflict=int(len(labels)>1),unanimous_correct=int(labels=={y}))
        b=sum(a<<i for i,a in enumerate(x))
        call=route(b)
        assert call==bit(panels['all']['rules'][0][1],x)
        seq=['reseat_sim_card'] if probe else []
        meta.update(n=1,ref_required=y,initial_correct=int(bit(panels['initial']['rules'][0][1],raw)==y),
            route_ok=int(call==y),probes=int(probe),route_reads=2+int(probe),
            no_contract_correct=int(route(b&~1)==y),no_lock_correct=int(route(b&~2)==y))
        if call:
            # A pure string return in the pinned local toolkit.
            reply=w.tools.transfer_to_human_agents('Local simulation. Request specialist review.')
            assert reply=='Transfer successful'
            w.sync_tools()
            meta['handoffs']+=1
        elif x[-1]:
            plan,n=device(w,s.goal(key),fn)
            seq+=plan
            meta['body_reads']+=n
        else:
            meta['abstentions']+=1
        assert len(set(seq))==len(seq)<=12 and set(seq)<=set(ACTIONS)
        if y:
            spec=s.tasks[key]['evaluation_criteria']
            assert spec['reward_basis']==['ENV_ASSERTION','ACTION']
            assert len(spec['actions'])==1 and spec['actions'][0]['name']==TRANS and spec['actions'][0]['compare_args']==[]
            tests=spec['env_assertions']
            assert len(tests)==1 and tests[0]['func_name']=='assert_service_status' and tests[0]['env_type']=='user'
            check=getattr(w.user_tools,tests[0]['func_name'])(**tests[0]['arguments'])==tests[0]['assert_value']
            meta['handoff_and_assertions']+=int(call and check)
            meta['writes_on_handoff']+=len(seq)
        elif not call:
            ok=s.score(w,key)
            meta['fixed']+=int(ok)
            meta['fixed_clean']+=int(ok and not(set(seq)-set(reference(s,key))))
        meta['writes']+=len(seq)
    meta['combined']=meta['fixed']+meta['handoff_and_assertions']
    assert blind['hits']+blind['false_positive']+blind['false_negative']==blind['n']
    return dict(result=meta,sim_only=dict(summary=blind,oracle=ceiling(passive)),oracle={k:ceiling(v)for k,v in rowdata.items()},ablations=per)
def run(tau,repo,tmp):
    s=Suite(tau)
    examples=samples(s)
    tasks=s.groups['train']
    inputs=[observations(s.reset(k),True)[0]for k in tasks]
    raw=[observations(s.reset(k),False)[0]for k in tasks]
    panels={}
    for i in range(1,16):
        data=[row for j,part in enumerate(examples)if i>>j&1 for row in part]
        panels['all' if i==15 else str(i)]=train(inputs,data)
    panels['initial']=train(raw,data)
    panels['labeled']=train(inputs,[(i,transferred(s,k)) for i,k in enumerate(tasks)])
    src=emit(panels['all']['rules'][0][1])
    build=compiler(repo,tmp)
    route,stamp=build(tmp/'referral.so',src)
    for i in range(8):assert route(i)==(panels['all']['rules'][0][1]>>i)&1
    for i in (8,9,2**32-1):assert route(i)==2
    fn,old=build(tmp/'device.so',(D.parent/'telecom/evidence/merged.hia').read_bytes())
    report=dict(learned=panels,route=stamp,device=old,rules=len(rules()),source=hashlib.sha256(src).hexdigest())
    for group,keys in s.groups.items():
        report[group]=evaluate(s,keys,fn,route,panels)
        print(group,report[group]['result'],file=sys.stderr,flush=True)
    return report,src

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        r,src=run(Path(sys.argv[1]),Path(sys.argv[2]),Path(tmp))
        if len(sys.argv)>3:Path(sys.argv[3]).write_bytes(src)
        else:assert src==(D/'referral.hia').read_bytes()
        print(json.dumps(r,indent=1,sort_keys=True))
