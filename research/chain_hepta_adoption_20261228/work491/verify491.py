"""Audit mixed-size IPC transcripts and prove the fixed fixture deadlines by independent counts."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import runpy
import struct

HERE=Path(__file__).resolve().parent
PREV=HERE.parent/'work487'
SHARED=(0,0,1,1)
RATES=(1400000,1400000,800000,800000)
NS=10**9
HEADER=struct.Struct('>cBHI')
def sha(b): return hashlib.sha256(b).hexdigest()
def ck(ok,where):
    if not ok: raise ValueError(where)
def checkfile(path,pin):
    b=path.read_bytes()
    ck(sha(b)==pin,path.name)
    return b
def limits(t,r,d=10000): return max(0,(t-d)*r//NS)

def groups(load,owners):
    return [sum(b for b,k in zip(load,owners) if k==g) for g in sorted(set(owners))]
def charges(size,row):
    return tuple(sum(b for b,k in zip(size,row) if k==j) for j in range(4))
def score(load,owners,fee):
    # Direct ceiling via negative floor division.
    lane=[10000-(-(n+fee)*NS//r) for n,r in zip(load,RATES) if n]
    pool=[5000-(-n*NS//1500000) for n in groups(load,owners) if n]
    return max(lane+pool)
def proof(p,owners):
    unit=p['unit_B']
    masks=p['masks']
    row=p['assignment']
    t=p['cost_ns']
    ck(len(row)==len(unit)==len(masks) and all((m>>j)&1 for m,j in zip(masks,row)),'eligibility')
    actual=charges(unit,row)
    ck(list(actual)==p['starts_B'] and groups(actual,owners)==p['pooled_B'],'loads')
    ck(score(actual,owners,8)==t,'matching upper bound')
    # Simple independent necessary conditions. A sender has to hold a requested piece.
    q=[max(0,limits(t-1,r)-8) if any(m>>j&1 for m in masks) else 0 for j,r in enumerate(RATES)]
    pool=limits(t-1,1500000,5000)
    cap_B=sum(min(pool,b) for b in groups(q,owners))
    cap_large=sum(min(pool//16384,b) for b in groups([b//16384 for b in q],owners))
    ck(cap_B<sum(unit) or cap_large<unit.count(16384),'strict lower bound')
    # DP compresses labeled choices with equal accumulated per-sender byte vectors.
    states=Counter({(0,0,0,0):1})
    for n,m in zip(unit,masks):
        nxt=Counter()
        for vector,mult in states.items():
            for j in range(4):
                if (m>>j)&1:
                    v=list(vector)
                    v[j]+=n
                    nxt[tuple(v)]+=mult
        states=nxt
    def feasible(deadline,f):
        send=[max(0,limits(deadline,r)-f) for r in RATES]
        pool=limits(deadline,1500000,5000)
        return sum(count for v,count in states.items() if all(b<=bound for b,bound in zip(v,send))
                   and max(groups(v,owners))<=pool)
    ck(sum(states.values())==p['alternatives'] and feasible(t,8)==p['minimum_ties'] and
       feasible(t-1,8)==0,'multiplicities')
    lo,hi=p['exact_fee_B']
    ck(0<=lo<=8<=hi and feasible(t,hi) and not feasible(t,hi+1),'fee upper')
    ck(not feasible(t-1,lo) and (not lo or feasible(t-1,lo-1)),'fee lower')
    ck(score(actual,owners,hi)==t,'fixed assignment at upper fee')
    return dict(stage=p['round'],issued=p['issued'],deadline_ns=t,fee_B=[lo,hi],
        capacity_at_previous_ns=dict(bytes=cap_B,large_count=cap_large),
        demand_B=sum(unit),large_count=unit.count(16384),distinct_vectors=len(states),
        assignments=sum(states.values()),ties=feasible(t,8),same_selection_shared_ns=score(actual,SHARED,8),
        same_selection_shared_plus_ready_ns=score(actual,SHARED,9))

def streams(case,stores,v,exit2):
    exp=[{1:('I',0),4:('I',0)} for _ in range(4)]
    for j in range(4):
        if exit2 and j==2:
            exp[j][6]=('X',0)
        else:
            if exit2: exp[j][7]=('I',0)
            exp[j][9]=('X',0)
    seen=set()
    for plan in case['plans']:
        w=plan['round']
        name='A' if w==2 else 'B'
        ids=[i for i,b in enumerate(v[name]['parts']) if name=='A' or b not in v['A']['parts']]
        parts=[v[name]['parts'][i] for i in ids]
        keys=[hashlib.sha256(b).digest() for b in parts]
        masks=[sum(1<<j for j,s in enumerate(stores) if k in s and not (w==8 and exit2 and j==2)) for k in keys]
        ck((plan['ids'],plan['masks'],plan['unit_B'],plan['version'])==(ids,masks,list(map(len,parts)),name),'fixture')
        ck(plan['issued']==(w!=5),'request flag')
        if not plan['issued']:
            ck('barrier' not in plan and 2 in plan['assignment'],'preview only')
            continue
        peers=sorted(set(plan['assignment']))
        width=len(peers)
        ck(width==(4 if w==2 else 2),'parallel width')
        ck(plan['barrier']==dict(peers=peers,stages=''.join(c*width for c in 'GYTD')),'pending requests')
        for key,j in zip(keys,plan['assignment']):
            ck(key not in seen,'unique delivery')
            seen.add(key)
            prior=exp[j].get(w,('G',0))[1]
            exp[j][w]=('G',prior|(1<<sorted(stores[j]).index(key)))
    ck(len(seen)==14,'coverage')
    total=Counter()
    for j,store in enumerate(stores):
        tx=bytearray()
        rx=bytearray()
        events=[]
        gates=[]
        order=sorted(store)
        for w,(op,mask) in sorted(exp[j].items()):
            tx.extend(HEADER.pack(op.encode(),w,mask,0))
            if op=='G':
                rx.extend(b'Y')
                tx.extend(b'T')
                gates.append(w)
                b=b''.join(store[k] for i,k in enumerate(order) if (mask>>i)&1)
                total['payload_B']+=len(b)
            elif op=='I':
                b=b''.join(k+struct.pack('>H',len(store[k])) for k in order)
                total['inventory_B']+=len(b)
            else:
                b=b''
            events.append([op,w,mask,len(b)])
            rx.extend(HEADER.pack({'I':b'L','G':b'D','X':b'K'}[op],w,mask,len(b))+b)
        rec=dict(sent=sha(rx),received=sha(tx),response_B=len(rx),request_B=len(tx),gated=gates,
                 payload_B=sum(map(len,store.values())),pieces=len(store))
        ck(case['streams'][str(j)]==dict(receipt=rec,events=events),'provider duplex bytes')
        total.update(request_B=len(tx),response_B=len(rx),frames=2*len(events),batches=len(gates))
    ck(case['byte_counts']=={k:total[k] for k in ('request_B','response_B')},'receiver accounting')
    total['synchronization_B']=2*total['batches']
    total['total_B']=total['request_B']+total['response_B']
    total['messages']=total['frames']+total['synchronization_B']
    ck(total['total_B']==8*total['frames']+total['payload_B']+total['inventory_B']+
       total['synchronization_B'],'partition')
    return dict(total)

def main():
    d=json.loads(checkfile(HERE/'receipt491.json','78d86f821f8548656a4e8e7e98b4f7fe0ed5636f4fe4e5a2d33ea354323fddcb'))
    for path in (HERE/'run491.py',HERE/'mixed491.py',HERE/'supply491.py',PREV/'run487.py',
                 PREV/'source487.py',PREV/'receipt487.json',HERE.parent/'work468/switch468.py'):
        checkfile(path,d['pins'][path.name])
    checkfile(PREV/'verify487.py','0f7b2be879c89b6858436656c767a51ffedfb68c8d30272054adcf2bfd92874e')
    prev=runpy.run_path(str(PREV/'verify487.py'))
    prior=json.loads((PREV/'receipt487.json').read_bytes())
    stores,v=prev['reference']()
    output={}
    ck(set(d['cases'])==set(prior['cases']),'three layouts')
    for k,case in d['cases'].items():
        old=prior['cases'][k]
        prior_stats=prev['streams'](k,old,stores,v)
        prev['effects'](old,v)
        ops=json.dumps(old['operations'],sort_keys=True,separators=(',',':')).encode()
        ck(sha(ops)==case['operations_sha256'] and case['operations']==len(old['operations'])==13,'store operation identity')
        ck(old['seed']==case['seed'],'same source files')
        owners=list(range(4)) if k=='independent' else list(SHARED)
        ck(case['owners']==owners,'pools')
        ck([r['round'] for r in case['plans']]==([2,5,8] if k=='departure' else [2,8]),'planned rounds')
        wire=streams(case,stores,v,k=='departure')
        plans=[proof(r,owners) for r in case['plans']]
        new_t=sum(r['same_selection_shared_ns'] for r in plans if r['issued'])
        fee9=sum(r['same_selection_shared_plus_ready_ns'] for r in plans if r['issued'])
        older=prior_stats['transport']
        saves=older['total_B']-wire['total_B']
        ck(older['payload_B']==wire['payload_B']==163844 and saves==20,'comparison')
        output[k]=dict(plans=plans,traffic=wire,previous_B=older['total_B'],saved_B=saves,
                  extra_messages=wire['messages']-older['requests']*2,
                  model_shared_ns=new_t,model_shared_gain_ns=prior_stats['sum_shared_ns']-new_t,
                  model_shared_gain_if_fee9_ns=prior_stats['sum_shared_ns']-fee9)
    print(json.dumps(dict(cases=output,equivalent_store_operations=39,measured_network=False,
         measured_wall_time=False),sort_keys=True,indent=2))

if __name__=='__main__':
    main()
