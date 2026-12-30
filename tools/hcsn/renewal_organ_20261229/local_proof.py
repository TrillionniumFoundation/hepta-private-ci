"""Small finite checks for the transfer theorems, conflicts and limit cases."""
from hashlib import sha256
from itertools import combinations
from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import local_eval as test
from local_opt import Transfer
m=test.v1
ID=m.ID
need=test.need
LOCAL=[p for p in m.b.ITEMS if sum(i!=j for i,j in enumerate(p))<=2]


def parts(n,total):
    if n==1:
        yield (total,)
        return
    for k in range(total+1):
        for rest in parts(n-1,total-k):yield (k,)+rest


def cost():
    # A relaxed lower bound on the total lengths over 22 honest local hypotheses.
    F=[0]
    for r in range(1,22):
        F.append(r+1+min(k*(k+1)//2-1+F[r-k] for k in range(1,r+1)))
    need(F[-1]==112,'aggregate no-lie optimum')
    star=[p for p in LOCAL if p==ID or p[0]!=0]
    need(len(star)==7,'restricted family')
    splits=[]
    for i in ID:
        for j in ID:
            yes=sum(q[i]==j for q in star)
            splits.append(min(yes,len(star)-yes))
    need(max(splits)==1,'singleton restriction')
    count=0
    # Seven singleton visit counts plus slack for non-informative questions.
    for vector in parts(8,11):
        v=vector[:7]
        need((0 in v and sum(x<2 for x in v)>=2) or v.count(1)>=3,
             'cannot resolve in one more question')
        count+=1
    # Every transposition of the actual child must be farther than the lie allowance.
    catalog={}
    for budget in (0,1):
        rows=[]
        for total in range(9):
            possible=[]
            for yes in range(total+1):
                for y in parts(7,yes):
                    deficit=sum(max(0,budget+1-y[i]-y[j]) for i,j in combinations(ID,2))
                    if deficit<=total-yes:possible.append((total-yes,sum(x>0 for x in y)))
            rows.append(sorted(set(possible)))
        catalog[budget]=rows
    need(not any(catalog[0][:6]) and all(z<=1 for z,_ in catalog[0][6]),'reliable certificate')
    need(not any(catalog[1][:7]) and catalog[1][7]==[(0,7)],'seven confirmations')
    need(all(z==0 or (z==1 and active==7) for z,active in catalog[1][8]),'eight queries')
    return dict(local_no_flip_dp=F,star_hypotheses=star,constant_or_singleton=len(splits),
                visit_patterns=count,global_certificates=catalog,
                guarded0_min_honest_sum=7*6+15*7,guarded1_min_honest_sum=7+6*8+15*9)


def conflicts():
    a=(1,0,2,3,4,5,6)
    b=(1,2,0,3,4,5,6)
    first=test.execute(ID,a,'guard',1,9)
    second=test.execute(ID,b,'guard',1,3)
    need(first.history[:9]==second.history[:9] and first.history[9]!=second.history[9],'indistinguishable')
    unsafe=test.execute(ID,b,'promise',1,3)
    need(unsafe.mapping()==a and unsafe.fallback_at is None,'undetected prior conflict')
    two=(0,1,2,3,4,6,5)
    noise=Transfer(ID)
    nonstationary=Transfer(ID)
    for agent in (noise,nonstationary):
        while agent.next_query() is not None:
            i,j=agent.next_query()
            if agent is noise:
                value=(two[i]==j)^(agent.calls in (5,6))
            else:
                truth=two if agent.calls<2 else a
                value=truth[i]==j
            agent.observe(value)
        need(agent.mapping()==ID and agent.calls==7,'failure outside assumptions')
    need(nonstationary.history==noise.history,'identical transcript')
    worst=test.execute(ID,two,'guard',1,6)
    need(worst.calls==13 and worst.mapping()==two,'tight upper bound')
    restored=0
    for session in (first,second,worst,unsafe):
        serial=session.snapshot()
        for n in range(session.calls+1):
            state=dict(serial,history=serial['history'][:n])
            regen=Transfer.restore(json.loads(json.dumps(state)))
            if n<session.calls:
                need(regen.next_query()==session.history[n][:2] and not regen.edits and
                     regen.hia_rows()==m.rows_for(ID),'restore before commit')
            else:
                need(regen.mapping()==session.mapping() and regen.edits==session.edits,'restore result')
            restored+=1
    return dict(protected_ambiguity=dict(first=a,flip_first=9,second=b,flip_second=3,
                shared_prefix=first.history[:9],resolution=[first.history[9],second.history[9]],
                fallback_call=second.fallback_at,prior_only_output=unsafe.mapping()),
                outside_model=dict(two_error_truth=two,two_error_positions=[6,7],
                 changing_truth=[two,a],switch_after=2,same_record=noise.history,
                 inferred=noise.mapping()),snapshots=restored,
                 worst_local=dict(child=two,flip=6,history=worst.history,edits=worst.edits))


def main():
    test.verify()
    return dict(program_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
        bounds=cost(),witnesses=conflicts(),service_actions=0)


if __name__=='__main__':
    print(json.dumps(main(),indent=1,sort_keys=True))
