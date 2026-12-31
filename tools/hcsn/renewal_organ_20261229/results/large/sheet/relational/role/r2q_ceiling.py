"""Post-score diagnostic. No maximizing map, examples or reference records are exported."""
from collections import defaultdict,Counter
from functools import lru_cache
from pathlib import Path
import json,gzip,hashlib
if __name__=='__main__':
    import argparse,os,sys
    p=argparse.ArgumentParser()
    for key in ('sheet','legacy','clock','direct','tools','data','deps','out'):
        p.add_argument('--'+key,required=True,type=Path)
    p.add_argument('--split',required=True,choices=['dev','train'])
    p.add_argument('--pin',required=True)
    a=p.parse_args()
    os.umask(0o077)
    sys.path[:0]=[str(p.resolve())for p in (Path(__file__).resolve().parent,a.legacy,a.sheet,a.direct,a.clock,a.tools)]
import r2q_main,numpy as np
from r2q_judge import audit
from rq_slots import columns,compile_query
from r2q_rank import parse,locate_slots
from r2q_vote import attributes,Proxy,Vote
from rq_clock import Bank,ClockHead,reopen
from rq_control import restore
from rq_judge import exact
from sheet_split import check,write,sha
HERE=Path(r2q_main.__file__).resolve().parent
def boundary(groups):
    # Discrete columns are (extra SUM hits, current all-task losses).
    # Identity stays feasible. Negative gains never help an at-least target.
    choices=[]
    for row in groups:
        options=sorted(set((g,l)for g,l in row if g>0))
        if options:choices.append(options)
    costs={0:0}
    for info in choices:
        nxt=costs.copy()
        for g,l in info:
            for score,spent in costs.items():
                k=score+g
                nxt[k]=min(nxt.get(k,10**9),spent+l)
        costs=nxt
    n=max(costs)
    # Independent loss-indexed DP with a prefix envelope.
    largest=max(costs.values())
    cap=np.zeros(largest+1,dtype='i8')
    for row in reversed(choices):
        temp=cap.copy()
        for score,spent in row:
            if spent<=largest:temp[spent:]=np.maximum(temp[spent:],cap[:largest+1-spent]+score)
        cap=temp
    best=np.full(n+1,10**9,dtype='i8')
    for score,spent in costs.items():best[score]=spent
    best=np.minimum.accumulate(best[::-1])[::-1]
    check(np.array_equal(np.searchsorted(cap,np.arange(n+1)),best),'frontier mismatch')
    return [int(x)for x in best],len(choices)
def inspect(a,h):
    d=a.out
    r=json.loads((d/'r2q_result.json').read_bytes())
    check(r['seal']==a.pin and r['protocol']==h,'result')
    path,t,q,groups,meta,refs,conn,pin=audit(a,h)
    conn.close()
    check(pin==r['database'],'database')
    rec=json.loads((a.legacy/'rq_child.json').read_bytes())
    head=ClockHead(restore(rec['packets']),Bank(reopen(rec['clock'])))
    child=Vote(json.loads((HERE/'r2q_child.json').read_bytes()))
    tab=lru_cache(maxsize=512)(lambda k:columns(t[k]))
    sums=Counter()
    blocks=defaultdict(list)
    acc=hashlib.sha256()
    with gzip.open(path,'rb')as stream:
        for (k,text),z,(group,clean),line in zip(q,refs,groups,stream,strict=True):
            acc.update(line)
            if not clean:continue
            bundle=json.loads(line)
            table=tab(k)
            now=locate_slots(parse(table,text),head.bank,'clock')
            agg,op=head.run(now[2],'clock')
            attrs=tuple(attributes(now,table,agg));current=child.winner(attrs)[0]
            prot=bundle['strict']is not None
            goal=exact([z['sel'],z['agg'],z['conds']])
            old_ok=int(exact(bundle['old'])==goal)
            before=int(exact(bundle['edited'])==goal)
            answer=[]
            for action in range(6):
                raw=compile_query(now,'main','clock',Proxy(action,op))[0]
                if action==current:check(raw==bundle['raw'],'projection')
                test=bundle['old']if prot else raw
                answer.append(int(exact(test)==goal))
            check(before==answer[current],'sealed selection')
            is_sum=int(z['agg']==4)
            sums.update(n=1,old=old_ok,now=before,old_sum=old_ok*is_sum,now_sum=before*is_sum,
                individual=max(answer),individual_sum=max(answer)*is_sum,locked=int(prot),
                old_sum_lost=old_ok*(1-before)*is_sum,new_sum=before*(1-old_ok)*is_sum,
                lost_sum_reachable=old_ok*(1-before)*is_sum*max(answer))
            blocks[attrs].append((answer,before,is_sum,old_ok,current))
    check(acc.hexdigest()==json.loads((d/'r2q_seal.json').read_bytes())['predictions'],'sealed digest')
    for key,tgt in [('old','old'),('edited','now')]:
        check(r['table']['clean'][key]['logical']==sums[tgt],'baseline')
    frontier=[];hist=Counter()
    for rows in blocks.values():
        check(len(set(r[-1]for r in rows))==1,'duplicate context')
        cur=sum(row[1]for row in rows)
        oldsum=sum(row[1]*row[2]for row in rows)
        outcomes=[]
        for i in range(6):
            tot=sum(y[i]for y,b,s,o,c in rows)
            sum_new=sum(y[i]*s for y,b,s,o,c in rows)
            loss=sum(b*(1-y[i])for y,b,s,o,c in rows)
            recov=sum(o*(1-b)*s*y[i]for y,b,s,o,c in rows)
            outcomes.append((tot,sum_new,loss,recov))
        z=[item for item in outcomes if item[2]==0]
        check(z and max(item[0]for item in z)>=cur,'identity')
        sums.update(unrestricted=max(item[0]for item in outcomes),
            preserve=max(item[0]for item in z),sum_max=max(item[1]for item in outcomes),
            sum_preserved=max(item[1]for item in z),lost_sum_preserved=max(item[3]for item in z))
        frontier.append([(m-oldsum,l)for t,m,l,v in outcomes])
        hist['unique_context']+=len(rows)==1
        hist['different_mask']+=len({tuple(y)for y,b,s,o,c in rows})>1
    costs,b=boundary(frontier)
    check(len(costs)-1==sums['sum_max']-sums['now_sum'],'max sum')
    check(sum(k==0 for k in costs)-1==sums['sum_preserved']-sums['now_sum'],'zero loss')
    goal=max(0,sums['old_sum']-sums['now_sum'])
    needed=costs[goal]if goal<len(costs)else None
    report=dict(seal=a.pin,protocol=h,split=a.split,script=sha(Path(__file__).read_bytes()),
        groups=len(blocks),summary=hist,counts=sums,min_loss_to_restore_sum_total=needed,
        groups_with_sum_uplift=b,min_loss_by_required_sum_increase=costs)
    print(write(d/'r2q_ceiling.json',report))
    print(json.dumps({k:v for k,v in report.items()if k!='min_loss_by_required_sum_increase'}))
if __name__=='__main__':inspect(a,r2q_main.bind(a))
