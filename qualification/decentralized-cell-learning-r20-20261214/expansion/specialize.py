"""Freeze the merged HIA head, eliminate dead sensor calls and replay both worlds."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse, hashlib, json, os, sys, tempfile
if not __debug__:
    raise RuntimeError('assertions required')
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'
D=Path(__file__).resolve().parent
PROTOCOL='dd3cb454ac4077c26bad2df621a17b9a60085556be8b3c057da4f5b3b864ecba'
GOAL_BITS={'data':15,'mms':16,'service':17}
SENSORS={'check_network_mode_preference':(4,), 'check_data_restriction_status':(5,),
         'check_wifi_calling_status':(6,), 'check_vpn_status':(7,),
         'check_apn_settings':(8,9), 'check_app_permissions':(10,11)}
READS=set(SENSORS)|{'get_details_by_id','check_network_status','get_data_usage'}

def sha(b):
    return hashlib.sha256(b).hexdigest()
def read(path):
    return json.loads(path.read_bytes())
def enc(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(x):
    return sha(enc(x).encode())
def pins(root):
    t=root/'telecom'
    names=['manifest.json','evidence/merged.hia','evidence/merged.json','evidence/deployed.json']
    names+=['stage.py','lower.py','world.py','run.py','repair.py','learn.py','shift.py','federate.py']
    return {k:sha((t/k).read_bytes()) for k in names}

def specialize(fn,profile,expected):
    import numpy as np
    fields=profile['features']
    assert tuple(fields[4:12])==('mode','saver','wifi','vpn','apn','mmsc','sms','storage')
    assert fields[15:18]==list(GOAL_BITS)
    native=np.fromiter(map(fn,range(1<<21)),dtype='<u4')
    assert sha(native.tobytes())==expected['check']['compared_sha256']
    mask=(7<<15)
    plan={}
    proof={}
    for goal,bit in GOAL_BITS.items():
        x=np.arange(1<<21)
        x=x[(x&mask)==1<<bit]
        assert len(x)==1<<18
        diff={j:int(np.count_nonzero(native[x]!=native[x^(1<<j)])) for j in range(4,12)}
        omit=sorted(k for k,bits in SENSORS.items() if all(diff[j]==0 for j in bits))
        clear=sum(1<<j for k in omit for j in SENSORS[k])
        assert np.array_equal(native[x],native[x&~clear])
        plan[goal]=frozenset(omit)
        proof[goal]=dict(states=len(x),ignored=omit,cleared_field_mismatches=0,
            changed_bit_counts={fields[j]:n for j,n in diff.items()})
    return plan,proof

class Endpoint:
    def __init__(self,host,real):
        self.host=host
        self.real=real
    def __getattr__(self,name):
        def invoke(*args,**kwargs):
            host=self.host
            assert not host.skip_sync
            if name in host.omit:
                host.retired[name]+=1
                host.skip_sync=True
                return ''
            if name in READS:
                host.reads[name]+=1
            else:
                host.writes.append([name,args,kwargs])
            return getattr(self.real,name)(*args,**kwargs)
        return invoke

class Host:
    def __init__(self,w,omit):
        self.w=w
        self.omit=omit
        self.tools=Endpoint(self,w.tools)
        self.user_tools=Endpoint(self,w.user_tools)
        self.skip_sync=False
        self.reads=Counter()
        self.writes=[]
        self.retired=Counter()
    def sync_tools(self):
        if not self.skip_sync:
            self.w.sync_tools()
        self.skip_sync=False

def evaluate(s,k,indices,fn,omit):
    from run import reference
    from stage import device
    from shift import inject
    from repair import features
    from world import observe
    w=inject(s,k,indices)
    goal=s.goal(k)
    host=Host(w,omit)
    calls=[]
    def invoke(z):
        out=fn(z)
        calls.append(out)
        return out
    seq,total=device(host,goal,invoke)
    assert not host.skip_sync and len(host.writes)==len(seq)
    assert sum(host.reads.values())+sum(host.retired.values())==total
    assert not set(host.reads)&set(omit)
    # Cover both complete database objects immediately after the controller.
    state=[q.db.model_dump(mode='json') for q in (w.user_tools,w.tools)]
    success=int(s.score(w,k))
    ref=reference(s,k)
    extra=len(set(seq)-set(ref))
    exact=int(None not in ref and set(seq)==set(ref))
    z=features(goal,observe(w))
    sensors=['vpn','saver','sms','storage','wifi','mmsc']
    drift=sum(int(z[sensors[i]]!=(i in (0,1,4,5))) for i in indices)
    outcome=dict(n=1,success=success,clean=int(success and not extra),extra=extra,
        exact=exact,writes=len(seq),preserved=int(success and not drift),changed=drift)
    same=digest([calls,state,seq,host.writes,outcome,z])
    return same,outcome,host.reads,host.retired

def partitions(s,keys):
    exact={}
    goals={}
    identities=set()
    op_owner={}
    parent=list(range(len(keys)))
    def find(i):
        while i!=parent[i]:
            parent[i]=parent[parent[i]]
            i=parent[i]
        return i
    def join(i,j):
        a,b=find(i),find(j)
        parent[max(a,b)]=min(a,b)
    blocks=[]
    for i,k in enumerate(keys):
        src=s.tasks[k]['initial_state']['initialization_actions']
        ids=[enc(a) for a in src if a['func_name']=='set_user_info']
        assert len(ids)==1
        identities.add(ids[0])
        ops=tuple(enc(a) for a in src if a['func_name']!='set_user_info')
        for op in ops:
            join(i,op_owner.setdefault(op,i))
        goal=s.goal(k)
        blocks.append([exact.setdefault(ops,len(exact)),goals.setdefault(goal,len(goals))])
    assert len(identities)==1
    comps={}
    for i,b in enumerate(blocks):
        b.append(comps.setdefault(find(i),len(comps)))
    return blocks,dict(common_initial_identity=len(identities),operation_variants=len(op_owner),
        exact=len(exact),goals=len(goals),connected=len(comps))

def run(root,tau,hepta):
    assert sha((D/'PROTOCOL.md').read_bytes())==PROTOCOL
    t=root/'telecom'
    sys.path.insert(0,str(t))
    from world import Suite
    from lower import compiler
    from shift import SETS
    expected=read(t/'evidence/deployed.json')
    before=pins(root)
    s=Suite(tau)
    keys=s.groups['extra']
    blocks,counts=partitions(s,keys)
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        fn,machine=compiler(str(hepta),tmp)(tmp/'merged.so',(t/'evidence/merged.hia').read_bytes())
        assert expected['binary']==machine
        plan,proof=specialize(fn,read(t/'evidence/merged.json'),expected)
        mode_report={}
        for mode in ('original','joint'):
            totals=Counter()
            observed=Counter()
            reduced=Counter()
            skipped=Counter()
            effects=Counter()
            state=hashlib.sha256()
            for i,k in enumerate(keys):
                goal=s.goal(k)[0]
                extra=() if mode=='original' else SETS[goal]
                left=evaluate(s,k,extra,fn,frozenset())
                right=evaluate(s,k,extra,fn,plan[goal])
                assert left[:2]==right[:2] and not left[3]
                assert left[2]==right[2]+right[3]
                n,m=sum(left[2].values()),sum(right[2].values())
                assert 0<=n-m<=len(plan[goal])
                observed.update(left[2])
                reduced.update(right[2])
                skipped.update(right[3])
                effects[n-m]+=1
                totals.update(left[1])
                state.update(bytes.fromhex(left[0]))
                blocks[i].extend([n,m,left[1]['writes'],left[1]['extra'],left[1]['clean']])
            totals.update(reads=sum(observed.values()))
            assert dict(totals)==expected['splits']['extra/'+mode]
            mode_report[mode]=dict(earlier=dict(totals),new_reads=sum(reduced.values()),
                retained=dict(reduced),retired=dict(skipped),paired_state_action_outcome=state.hexdigest(),
                effect_histogram={str(k):v for k,v in sorted(effects.items())},
                retired_total=sum(skipped.values()),mismatches=0)
    assert pins(root)==before
    return dict(schema='r20-conditional-sensor-pruning-v1',protocol=PROTOCOL,inputs=before,
        machine_sha256=machine,canonical_cube=expected['check']['compared_sha256'],
        proof=proof,scenarios=len(keys),group_counts=counts,mode_report=mode_report,
        columns=['initial','goal_region','connected']+
        [m+'_'+k for m in ('original','joint') for k in ('old','new','writes','extra','clean')],
        rows=blocks)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('root','tau','hepta'):
        p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    buf=enc(run(a.root.resolve(),a.tau.resolve(),a.hepta.resolve()))+'\n'
    if a.out:
        with a.out.open('x') as f:f.write(buf)
    else:
        assert buf==(D/'panel.json').read_text()
    print('verified paired staged HIA worlds')
