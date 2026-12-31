"""Two sources nominate one operation. Only then is the last source allowed to veto."""
import sys,itertools,json,base64,zlib,tempfile
from pathlib import Path
from collections import Counter
from functools import lru_cache
from fractions import Fraction as F
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from domain import (pf,prior,panels,NAMES,IDS,OPS,need,sha,h,pack,score,flows,build_stats)
from risk import EPS,RADII,delta,describe,lower,contamination
from edit import Session,failures
PRIMARY=('CO','SV','AS')
ARMS=('primary','pooled','nominal','all_robust','point','legacy')
def slots_for(ids,pair):
    return sorted(set.union(*(set(x.index) for x in pair)))
class Compare:
    def __init__(self,groups,images,cell):
        self.groups=groups
        self.images=images
        self.cell=cell
        self.initial=images['final'][0]
        self.legacy={slot:sorted({int(images[label][1][slot]) for label in IDS})
                   for slot in itertools.product(range(11),range(128))}
        self.seen={}
        self.verified={}
        self.images_log={}
    def page(self,parent,ids,panels):
        # panels contains precisely the two proposer panels. No third-panel scoring in this routine.
        key=(parent,tuple(p.name for p in panels))
        if key not in self.seen:
            old=[p.vector(ids) for p in panels]
            points=[]
            for slot in slots_for(ids,panels):
                for op in range(len(OPS)):
                    if ids[slot]==op:continue
                    gains=tuple(delta(v,p.after(ids,v,slot,op)) for p,v in zip(panels,old))
                    points.append((slot,op,gains))
            self.seen[key]=points
        return self.seen[key]
    def propose(self,session,proposers,mode):
        pts=self.page(session.meta['weight'],session.ids,proposers)
        considered=0
        eligible=[]
        for slot,op,gains in pts:
            if mode=='legacy' and op not in self.legacy[slot]:continue
            considered+=1
            if not all(d.permits(mode) for d in gains):continue
            avg=sum(d.utility(F(0)) for d in gains)/2
            width=F(0) if mode in ('pooled','nominal') else EPS
            robust=sum(d.utility(width) for d in gains)/2
            if robust<=0:continue
            eligible.append((-robust,-avg,slot,op))
        desc=dict(evaluated=considered,qualified=len(eligible))
        if not eligible:return desc,None
        r,n,slot,op=min(eligible)
        desc.update(rank=str(-r),nominal=str(-n))
        return desc,(slot,op)
    def validate(self,session):
        k=session.meta['weight']
        if k not in self.verified:
            self.verified[k]={s:p.verify(self.cell,session.ids) for s,p in self.groups.items()}
        return self.verified[k]
    def metrics(self,x,y,full=False):
        old={s:p.vector(x) for s,p in self.groups.items()}
        new={s:p.vector(y) for s,p in self.groups.items()}
        res={s:describe(old[s],new[s],full) for s in NAMES}
        if full:
            for s,p in self.groups.items():
                res[s].update(start=score(old[s]),end=score(new[s]),transitions=flows(old[s],new[s]),
                          far=dict(n=int(p.far.sum()),**describe(old[s][p.far],new[s][p.far])))
        return res

    def play(self,order,mode,trace):
        state=Session(self.initial)
        stack=[]
        records=[]
        allcols=[]
        for r,held in enumerate(order*3):
            proposers=[self.groups[k] for k in NAMES if k!=held]
            before=state.ids
            token=state.ticket()
            record,proposal=self.propose(state,proposers,mode)
            record.update(round=r+1,check=held,parent=token[1])
            if proposal is None:
                record['decision']='same'
                records.append(record)
                continue
            slot,op=proposal
            receipt,details=state.push(token,slot,op)
            # Physically read action decisions, then unseal scores for the remaining panel.
            self.validate(state)
            p=self.groups[held]
            base,trial=p.vector(before),p.vector(state.ids)
            accepted=delta(base,trial).permits(mode)
            record.update(edit=details,decision='commit' if accepted else 'revert')
            if trace:record['effects']=self.metrics(before,state.ids)
            if accepted:
                stack.append(receipt)
                allcols.append([slot[0],slot[1],op])
            else:
                need(state.pop(receipt)==token[1] and np.array_equal(before,state.ids))
            records.append(record)
        end=state.ids
        summary=dict(order=list(order),arm=mode,counts=dict(Counter(x['decision'] for x in records)),
             ancestry=allcols,final=state.meta['weight'],scores={s:score(p.vector(end)) for s,p in self.groups.items()})
        if trace:
            summary.update(rounds=records,effects=self.metrics(self.images['final'][1],end,True))
            self.images_log[mode]=dict(sha=state.meta['weight'],f32=base64.b64encode(zlib.compress(state.export(),9)).decode())
        for receipt in reversed(stack):state.pop(receipt)
        need(state.export()==self.initial.tobytes())
        summary['reverted']=True
        return summary
    def old(self):
        report={}
        for before,after in [('first','revised'),('revised','final'),('first','final')]:
            x,y=self.images[before][1],self.images[after][1]
            changes=[tuple(map(int,i)) for i in np.argwhere(x!=y)]
            s=Session(self.images[before][0])
            stack=[]
            for slot in changes:
                rec,_=s.push(s.ticket(),slot,int(y[slot]))
                stack.append(rec)
            need(s.export()==self.images[after][0].tobytes())
            self.validate(s)
            for rec in reversed(stack):s.pop(rec)
            need(s.export()==self.images[before][0].tobytes())
            report[before+'_'+after]=dict(changes=len(changes),matching_images=True,effects=self.metrics(x,y,True),
                     active={source:sum(slot in panel.index for slot in changes)
                             for source,panel in self.groups.items()})
        return report

def run(root):
    images=prior()
    with pf.DecimalCell(root/'deps') as cell:
        all_data=panels(root,cell,images)
        bench=Compare(all_data,images,cell)
        original=bench.old()
        controls=failures(images)
        records={m:bench.play(PRIMARY,m,True) for m in ARMS}
        perms={m:[bench.play(p,m,False) for p in itertools.permutations(NAMES) if p!=PRIMARY] for m in ARMS}
        # All program/operand combinations were generated before grading, so replay should incur no new commands.
        actual=cell.stats()
        need(actual['by_reason']['fault']==0)
        need(actual['calls']==sum(p.stats['distinct_operands'] for p in all_data.values()))
        return dict(inputs=build_stats(all_data),identity=cell.identity,usage=actual,
              prior=original,rollbacks=controls,paths=records,orders=perms,
              deployed=bench.images_log,scored_images=bench.verified)
if __name__=='__main__':
    need(len(sys.argv)==2 and __debug__)
    with tempfile.TemporaryDirectory(dir=D) as tmp:
        tempfile.tempdir=tmp
        result=run(Path(sys.argv[1]))
        print(json.dumps(result,sort_keys=True,separators=(',',':')))
