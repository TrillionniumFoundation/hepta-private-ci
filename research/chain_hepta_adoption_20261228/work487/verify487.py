"""Recalculate schedules, provider stream bytes and version effects without running the solver."""
from collections import Counter
from itertools import product
from pathlib import Path
import hashlib
import json
import runpy
import struct

HERE=Path(__file__).resolve().parent
P=HERE.parent
ROLES=[3,12,5,10,9,6,3,12,9,6,5,10]
SHARED=[0,0,1,1]
RATES=[1400000,1400000,800000,800000]
NS=10**9
def check(ok,where):
    if not ok: raise ValueError(where)
def sha(data): return hashlib.sha256(data).hexdigest()

def reference():
    # Only the auditor rebuilds expected data, independently of both pipe ends.
    encode=runpy.run_path(str(P/'work468/switch468.py'))['encode']
    versions={}
    live=[{} for _ in range(4)]
    for name in 'AB':
        bodies=[bytes((n+(i%251))%256 for i in range(32769)) for n in [11,12,21,22]]
        if name=='B':
            bodies[1]=b'='*16384+bodies[1][16384:]
            bodies[2]=bodies[2][:16384]+b'>'*16384+bodies[2][-1:]
        wire=encode(name,bodies)
        wire_id=sha(wire)
        check(wire_id=={'A':'cec5a9f5ec7e4120dd6d9e7c6426539848229b3e160b09d1593e27b2576d18bb',
                        'B':'38334f5136b90226088c43fbb62a97fbe4eccd38ce5677a44e99639bfcfbf485'}[name],'TCV1')
        m=8+int.from_bytes(wire[4:8],'big')
        e=m+4+int.from_bytes(wire[m:m+4],'big')
        chunks=[b[j:j+16384] for b in bodies for j in (0,16384,32768)]
        for i,raw in enumerate(chunks):
            mask=ROLES[i] if name=='A' else {3:5,7:3}.get(i,0)
            for j,store in enumerate(live):
                if mask>>j & 1:
                    store[bytes.fromhex(sha(raw))]=raw
        proof=dict(name=name,wire=wire_id,payload_B=sum(map(len,chunks)),pieces=len(chunks),
             members=list(map(sha,bodies)),ordered_sha256=sha(b''.join(bodies)),
             model=sha(b'trnm.cell-model-release-root.v1\0'+wire[8:m]),
             env=sha(b'trnm.cell-dependency-closure.v1\0'+wire[m+4:e]),
             outer=hashlib.sha512(b'TRNM/Cell/CompleteVersion/v1\0'+wire).hexdigest())
        versions[name]=dict(parts=chunks,proof=proof,half=sha(b''.join(bodies[:2])))
    return live,versions

def time_of(amounts,choices,owners):
    sent=[0]*4
    pools=[0]*(max(owners)+1)
    for n,j in zip(amounts,choices):
        sent[j]+=n
        pools[owners[j]]+=n
    def cost(b,r,d):
        return d+(NS*b+r-1)//r
    return max([cost(b+8,r,10000) for b,r in zip(sent,RATES) if b]+
               [cost(b,1500000,5000) for b in pools if b])

def audit_plan(plan,owners,masks):
    # Enumerate every eligible assignment under the planner's own assumptions.
    choices=[[j for j in range(4) if m>>j & 1] for m in masks]
    q=len(masks)
    chosen=plan['senders']
    check(plan['owners']==owners and plan['masks']==masks and len(chosen)==q,'schedule inputs')
    check(all(j in opts for j,opts in zip(chosen,choices)),'eligibility')
    unit=plan['unit']
    t=plan['deadline_ns']
    amounts=[unit]*q
    costs=Counter(time_of(amounts,a,owners) for a in product(*choices))
    check(min(costs)==t==time_of(amounts,chosen,owners),'exact deadline')
    cert=plan['certificate']
    cut=cert['prior_cut']
    check(cert['groups']==1 and cert['shares']==q and cut['at_ns']==t-1,'certificate scope')
    # Check the prior cut using a direct quota count for each resource at T-1.
    k=6+max(owners)+1
    side=set(cut['source_side'])
    check(0 in side and 1 not in side and side<=set(range(k+1+q)),'cut nodes')
    def cap(rate,delay,fee):
        return sum((unit*i+fee)*NS<=(t-1-delay)*rate for i in range(1,q+1))
    arcs=[(0,k,q)]+[(k,k+i+1,1) for i in range(q)]
    arcs.extend((k+i+1,2+j,1) for i,opts in enumerate(choices) for j in opts)
    arcs.extend((2+j,6+owners[j],cap(r,10000,8)) for j,r in enumerate(RATES))
    arcs.extend((6+j,1,cap(1500000,5000,0)) for j in set(owners))
    check(sum(c for i,j,c in arcs if i in side and j not in side)==cut['capacity']<q,'prior cut')
    return dict(round=plan['round'],issued=plan['issued'],alternatives=sum(costs.values()),
                optimum_count=costs[t],prior_capacity=cut['capacity'],selected=chosen,model_min_ns=t,
                same_selection_shared_ns=time_of(amounts,chosen,SHARED))

def streams(name,case,stores,versions):
    absent=name=='departure'
    owners=list(range(4)) if name=='independent' else SHARED
    check(case['seed']==dict(bytes=sum(sum(map(len,s.values())) for s in stores),
          pieces=len(set().union(*stores)),replicas=sum(map(len,stores))),'physical copies')
    inventory=[sorted(s) for s in stores]
    expected=[{1:('I',0),4:('I',0)} for j in range(4)]
    for j in range(4):
        if absent and j==2:
            expected[j][6]=('X',0)
        else:
            expected[j][9]=('X',0)
            if absent: expected[j][7]=('I',0)
    check([r['round'] for r in case['plans']]==([2,3,5,8] if absent else [2,3,8]),'rounds')
    seen=set()
    plans=[]
    for plan in case['plans']:
        w=plan['round']
        v='A' if w<4 else 'B'
        unit=1 if w==3 else 16384
        ids=[i for i,b in enumerate(versions[v]['parts']) if len(b)==unit and
             (v=='A' or b not in versions['A']['parts'])]
        check((v,unit,ids,w!=5)==(plan['version'],plan['unit'],plan['ids'],plan['issued']),'missing roles')
        hashes=[bytes.fromhex(sha(versions[v]['parts'][i])) for i in ids]
        masks=[sum(1<<j for j,s in enumerate(stores) if h in s and
                   not (w==8 and absent and j==2)) for h in hashes]
        plans.append(audit_plan(plan,owners,masks))
        if w==5:
            check(2 in plan['senders'],'selected before exit')
            continue
        for h,j in zip(hashes,plan['senders']):
            check(h not in seen,'identity fetched once')
            seen.add(h)
            prev=expected[j].get(w,('G',0))[1]
            expected[j][w]=('G',prev|(1<<inventory[j].index(h)))
    check(seen==set().union(*stores),'every required identity')
    totals=Counter()
    for j,store in enumerate(stores):
        tx=bytearray()
        rx=bytearray()
        events=[]
        for w,(op,mask) in sorted(expected[j].items()):
            tx.extend(struct.pack('>cBHI',op.encode(),w,mask,0))
            if op=='I':
                data=b''.join(k+struct.pack('>H',len(store[k])) for k in inventory[j])
                totals['inventory_B']+=len(data)
            elif op=='G':
                parts=[store[h] for i,h in enumerate(inventory[j]) if mask>>i & 1]
                data=b''.join(parts)
                totals['pieces']+=len(parts)
                totals['payload_B']+=len(data)
                totals['data_batches']+=1
            else:
                data=b''
            rx.extend(struct.pack('>cBHI',{'I':b'L','G':b'D','X':b'K'}[op],w,mask,len(data))+data)
            events.append([op,w,mask,len(data)])
        end=dict(calls=len(events),request_B=len(tx),response_B=len(rx),received=sha(tx),sent=sha(rx),
                 pieces=len(store),payload_B=sum(map(len,store.values())))
        check(case['traces'][str(j)]==dict(receipt=end,events=events),'wire '+str(j))
        totals.update(requests=len(events),request_B=len(tx),response_B=len(rx))
    totals['total_B']=totals['request_B']+totals['response_B']
    check(dict(totals)==case['totals'],'traffic totals')
    return dict(plans=plans,transport=dict(totals),overhead_B=totals['total_B']-totals['payload_B'],
                sum_shared_ns=sum(r['same_selection_shared_ns'] for r in plans if r['issued']))

def effects(case,v):
    def state(seq,resident='',held=''):
        pieces=[b for k in resident for b in v[k]['parts']]
        return dict(receipts=seq,seq=seq,head=[None,'A','B','A'][seq],rollback='A' if seq==2 else None,
          references=len(pieces),chunks=len(set(pieces)),payload_B=sum(map(len,set(pieces))),
          resident=list(resident),held=list(held))
    def read(s):
        return ['read',[],dict(state=s,proof=v[s['head']]['proof'])]
    def hold(label,x,n):
        return ['hold',[label],dict(version=x,epoch=n,outer=v[x]['proof']['outer'],first_half=v[x]['half'])]
    def finish(label,x,n):
        return ['finish',[label],dict(epoch=n,proof=v[x]['proof'],seen_head=3)]
    def commit(s,label,count,size):
        return ['publish' if count else 'rollback',[str(s['seq']-1),label],dict(state=s,
          proof=v[s['head']]['proof'],applied=True,provided_chunks=count,provided_B=size)]
    one=state(1,'A')
    keep=state(3,'AB','AB')
    final=state(3,'A')
    expected=[['init',[],state(0)],commit(one,'first',12,131076),read(one),hold('old','A',1),
        commit(state(2,'AB','A'),'next',2,32768),hold('new','B',2),read(state(2,'AB','AB')),
        commit(keep,'back',0,0),['gc',[],dict(dropped_chunks=0,dropped_B=0,state=keep)],finish('new','B',2),
        ['gc',[],dict(dropped_chunks=2,dropped_B=32768,state=state(3,'A','A'))],finish('old','A',1),read(final)]
    check(case['operations']==expected,'version store')
    return final

def main():
    b=(HERE/'receipt487.json').read_bytes()
    check(sha(b)=='9d56eec5dd3d35f6125db0b7784c81d3f404688c3c7a8424dadffa1302af911d','receipt')
    d=json.loads(b)
    for f in [HERE/'run487.py',HERE/'source487.py',P/'work468/switch468.py',
              P/'work485/grouped_delivery.py',P/'work485/replica_deadline.py']:
        check(sha(f.read_bytes())==d['pins'][f.name],f.name)
    check(d['senders']==[[r,10000] for r in RATES] and d['pool']==[1500000,5000] and
          d['owners']==SHARED and d['reply_header_B']==8,'model')
    stores,v=reference()
    cases=d['cases']
    check(set(cases)=={'independent','shared','departure'},'cases')
    results={k:streams(k,c,stores,v) for k,c in cases.items()}
    states=[effects(case,v) for case in cases.values()]
    check(states[0]==states[1]==states[2],'same final state')
    # A one-round mixed-size optimum is a counterfactual only. No such round was issued.
    all_sizes=[len(piece) for piece in v['A']['parts']]
    options=[[j for j in range(4) if m>>j & 1] for m in ROLES]
    costs=Counter(time_of(all_sizes,row,SHARED) for row in product(*options))
    split=sum(r['model_min_ns'] for r in results['shared']['plans'][:2])
    summary=dict(cases=results,operations_per_case=len(cases['shared']['operations']),final=states[0],
        shared_model_difference_ns=results['independent']['sum_shared_ns']-results['shared']['sum_shared_ns'],
        exit_control_increment_B=results['departure']['overhead_B']-results['shared']['overhead_B'],
        hypothetical_A=dict(assignments=sum(costs.values()),minimum_one_mixed_batch_ns=min(costs),
                            split_minus_mixed_ns=split-min(costs),executed=False),
        observed_wall_time=False,real_network=False,production=False)
    print(json.dumps(summary,sort_keys=True,indent=2))

if __name__=='__main__':
    main()
