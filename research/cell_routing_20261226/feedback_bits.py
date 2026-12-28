"""Counterfactual binary feedback. No verifier here is a real host or a training example."""
from hashlib import sha256
import sys

from dispatch_risk import INPUT,charge,passed
from massive_panel import body,digest,require
from risk_input import ORDER,REJECT,inputs,sequence

GATES=('off','common','separate','open')
SIGNALS=('perfect','agreement','positive','negative')
NAMES=('correct','wrong','service','unknown','old_calls','new_calls',
       'old_bit_errors','new_bit_errors','pointwise_breaks')
FLIPS=('all','old','new','old_damaging','new_damaging','lost_joint',
       'wrong_excess','service_excess','unknown_excess')


def new_offer(row,gate):
    return (False,row.common,row.separate,True)[gate]


class Router:
    """The only information crossing this interface about truth is a single answer bit."""
    def __init__(self,gate):
        self.gate=gate
        self.added=False

    def decide(self,r,ask):
        if r.old:
            if r.a==r.b:
                return r.a
            return r.a if ask(r.a) else r.b
        if not self.added and new_offer(r,self.gate) and ask(r.merged):
            self.added=True
            return r.merged
        return REJECT


def evaluate(rows,truth,order,gate,signal,flip=-1):
    out=[0]*len(NAMES)
    router=Router(gate)
    transcript=sha256()
    for j in order:
        r,y=rows[j],truth[j]
        bit=2
        def ask(x):
            nonlocal bit
            require(bit==2,'one bit')
            v=(x==y,r.vote==x,True,False)[signal]
            bit=int(v) ^ int(j==flip)
            out[4+int(not r.old)]+=1
            out[6+int(not r.old)]+=int(bit!=int(x==y))
            return bool(bit)
        a=router.decide(r,ask)
        transcript.update(bytes((a+3,bit)))
        if a!=REJECT:
            out[charge(a,y)]+=1
        broken=(r.old and y in (r.a,r.b) and a!=y) or (not r.old and a!=REJECT and a!=y)
        out[8]+=int(broken)
    if signal==0 and flip<0:
        require(not any(out[6:]),'truthful dominance')
    return out,transcript.hexdigest()


def plan(rows,truth,order,gate):
    # This is audited ex post. It is never used as a policy input.
    disagreements=[j for j in order if rows[j].old and rows[j].a!=rows[j].b]
    useful=[j for j in disagreements if truth[j] in (rows[j].a,rows[j].b)]
    stream=[j for j in order if not rows[j].old and new_offer(rows[j],gate)]
    wins=[i for i,j in enumerate(stream) if rows[j].merged==truth[j]]
    called=stream[:wins[0]+1] if wins else stream
    return disagreements,useful,stream,wins,called


def perturbations(rows,truth,order,gate,total,ref):
    old,useful,stream,wins,called=plan(rows,truth,order,gate)
    require(total[4:6]==[len(old),len(called)],'perfect question count')
    fields=[0]*len(FLIPS)
    def add(n,kind,miss,error):
        raw=total[:4]
        raw[0]-=miss
        if error:
            raw[error]+=1
        fields[0]+=n
        fields[1+kind]+=n
        fields[3+kind]+=n*int(bool(miss or error))
        fields[5]+=n*int(passed(total,ref) and not passed(raw,ref))
        for i in range(1,4):
            fields[5+i]+=n*int(raw[i]>ref[i])
    add(len(useful),0,1,1)
    add(len(old)-len(useful),0,0,0)
    for j in called:
        r=rows[j]
        err=charge(r.merged,truth[j])
        if err==0:
            add(1,1,int(len(wins)==1),0)
        else:
            add(1,1,int(bool(wins)),err)
    return fields


def group(panel,rows,truth,ref):
    both=sum(r.old and y==r.a==r.b for r,y in zip(rows,truth,strict=True))
    cross=[sum(r.old and r.a!=r.b and y==r[k] for r,y in zip(rows,truth,strict=True))
           for k in (2,3)]
    require(ref[0]==both+max(cross),'base math')
    result=[]
    for gate in range(len(GATES)):
        counters=[]
        logs=sha256()
        for seed in ORDER:
            order=sequence(panel,rows,seed)
            stats=[]
            for mode in range(len(SIGNALS)):
                t,h=evaluate(rows,truth,order,gate,mode)
                logs.update(bytes.fromhex(h))
                stats.append(t)
            d,useful,stream,wins,called=plan(rows,truth,order,gate)
            m=min(cross)
            expected=[ref[0]+m+int(bool(wins)),ref[1]-m,*ref[2:]]
            require(stats[0][:4]==expected,'exact marginal')
            flips=perturbations(rows,truth,order,gate,stats[0],ref)
            require(flips[0]==sum(stats[0][4:6]),'flip inventory')
            counters.append(dict(stats=stats,flips=flips))
        result.append(dict(eligible=len(stream),positive=len(wins),
                           logs=logs.hexdigest(),runs=counters))
    return dict(reference=ref,n=len(rows),cross=cross,disagreements=len(d),gates=result)


def summarize(groups):
    def totals(t):
        return list(map(sum,zip(*t,strict=True)))
    out={}
    for g,gate in enumerate(GATES):
        flows=[r['gates'][g] for r in groups]
        counts={}
        for i,signal in enumerate(SIGNALS):
            results=[]
            for pos in range(len(ORDER)):
                current=[f['runs'][pos]['stats'][i] for f in flows]
                good=sum(passed(t,r['reference']) for t,r in zip(current,groups,strict=True))
                results.append([*totals(current),good])
            counts[signal]=dict(first=results[0],low=list(map(min,zip(*results))),
                                high=list(map(max,zip(*results))))
        impact=[totals(f['runs'][j]['flips'] for f in flows) for j in range(len(ORDER))]
        out[gate]=dict(signals=counts,flips=totals(impact),first_flips=impact[0],
                       eligible=sum(f['eligible'] for f in flows),
                       true=sum(f['positive'] for f in flows))
    return out


def run(*args):
    panels={}
    for p,all_rows,all_truth,h in inputs(*args):
        require(digest(all_rows)==INPUT[p],'frozen offers')
        services=[group(p,rows,truth,u['reference'])
                  for rows,truth,u in zip(all_rows,all_truth,h['services'],strict=True)]
        by_service=[dict(reference=x['reference'],disagreements=x['disagreements'],cross=x['cross'],
                         gates=[dict(eligible=g['eligible'],positive=g['positive'],logs=g['logs'],
                                     metrics=digest(g['runs'])) for g in x['gates']]) for x in services]
        panels[p]=dict(summary=summarize(services),services=by_service)
    return dict(input=INPUT,orders=ORDER,gates=GATES,signals=SIGNALS,
                columns=(*NAMES,'joint_services'),flip_columns=FLIPS,panels=panels)


if __name__=='__main__':
    sys.stdout.buffer.write(body(run(*sys.argv[1:]))+b'\n')
