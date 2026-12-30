"""Issue all pre-feedback answers, reveal exactly one block, edit, audit, and roll back locally."""
from stream import *
from cell import Circuit,parent,Native,toggles,BASE,read,active,on,exact,raw,resume
from collections import Counter,defaultdict
import argparse,tempfile,base64,zlib
ARMS={
 'frozen':(1,'fixed',0),'confirmed':(1,'raw',3),'single':(1,'raw',1),'value':(1,'value',0),
 'keep3':(1,'safe',3),'keep1':(1,'safe',1),'long3':(2,'safe',3),'long1':(2,'safe',1),
 'depth3':(3,'safe',3),'depth1':(3,'safe',1)}
def metric():
    return Counter(correct=0,wrong=0,missed=0,intercept=0,gained=0,lost=0,added_bad=0,removed_bad=0,utility=0)
def score(y,p,z):
    c=metric()
    for g,out,ref in zip(y,p,z,strict=True):
        c[(('intercept','wrong'),('missed','correct'))[g][out]]+=1
        if out!=ref:c[(('removed_bad','added_bad'),('lost','gained'))[g][out]]+=1
        c['utility']+=out*(5*g-4)
    return c
def claims(mask,stats):
    return toggles(a for a,(bad,good,n) in stats.items() if (good if active(mask,a) else bad))
def choose(manager,kind,q,stats):
    parent=manager.parent
    issue=parent
    for a,(bad,good,n) in stats.items():
        if kind=='value':
            if good!=4*bad and (good>4*bad)!=active(parent,a):issue^=1<<a
        elif kind!='fixed' and n>=q and not (bad and good) and bool(good)!=active(parent,a):issue^=1<<a
    return issue
def projection(table,k,flat):return tuple(active(table,encode(a,d,k)) for a,d in flat)
def retrospect(online,ever_on,ever_off,counts):
    # Successful predictions by any issued version on every *previously seen* record versus retroactive replay.
    retrospective=defaultdict(lambda:[0,0])
    for a,(b,g,n) in counts.items():
        retrospective[a]=[b*active(ever_off,a),g*active(ever_on,a)]
    return dict(mixed=sum(b*g>0 for b,g in retrospective.values()),
        inevitable=sum(min(b,g) for b,g in retrospective.values()),
        final_losses=sum(r[1-active(online,a)] for a,r in retrospective.items()))
def repair(ever_on,ever_off,hist):
    # Hindsight legacy protection with no new input, one fixed bit, any bit of depth, or full depth.
    demand=defaultdict(lambda:[[0,0] for _ in range(3)])
    for a,d,y in hist:
        if active(ever_on if y else ever_off,a):demand[a][d-2][y]+=1
    out=Counter(old=0,long=0,three=0,four=0,adaptive_bit=0,exact=0,old_mixed=0,depth_mixed=0)
    examples={}
    for a,rows in sorted(demand.items()):
        b,g=map(sum,zip(*rows))
        fixed=min(b,g)
        split=[min(u,v)+min(b-u,g-v) for u,v in rows]
        exact=sum(min(u,v) for u,v in rows)
        assert fixed>=min(split)==exact
        out.update(old=fixed,long=split[0],three=split[1],four=split[2],adaptive_bit=min(split),exact=exact,
                   old_mixed=int(fixed>0),depth_mixed=sum(u*v>0 for u,v in rows))
        if fixed>exact:examples.setdefault('relieved',dict(address=a,bad_good_by_depth=rows))
        if exact>0:examples.setdefault('irreducible',dict(address=a,bad_good_by_depth=rows))
    return dict(counts=out,examples=examples)
class Arm:
    def __init__(self,kernel,spec,initial):
        self.k,self.kind,self.q=spec
        self.c=Circuit(kernel,initial,self.k)
        self.stat=defaultdict(lambda:[0,0,0])
        self.pre,self.transfer=metric(),metric()
        self.loss=Counter(displaced_good=0,reopened_bad=0,distinct_good=0,distinct_bad=0)
        self.rows=[]
        self.fixed=None
        self.ever_on=self.c.mask
        self.ever_off=~self.c.mask
        self.prior_right=[]
        self.first_loss=None
    def decide(self,flat):
        return projection(self.c.mask,self.k,flat)
    def feedback(self,public,feedback,pred,oldpred,step):
        c=self.c
        history=self.stat
        before=c.mask
        labels=[v for row in feedback for v in row]
        self.pre.update(score(labels,pred,oldpred))
        positions=[]
        for row,truth in zip(public,feedback,strict=True):
            seen=set()
            for (a,d),y in zip(row,truth,strict=True):
                s=encode(a,d,self.k)
                history[s][y]+=1
                seen.add(s)
                positions.append(s)
                self.prior_right.append([s,y,int(active(before,s)==y),0])
            for s in seen:history[s][2]+=1
        assert tuple(active(before,s) for s in positions)==pred
        protected=claims(before,history)
        wish=choose(c,self.kind,self.q,history)
        begin=len(c.actions)
        unsafe=c.propose(wish,protected if self.kind=='safe' else 0)
        after=c.mask
        impact=on(after^before)
        old_good=sum(history[s][1] for s in impact if active(before,s))
        old_bad=sum(history[s][0] for s in impact if not active(before,s))
        repeated=[0,0]
        # Explicit per-record audit independent of the compact lock used to approve the edit.
        for rec in self.prior_right:
            s,y,was,lost=rec
            ok=active(after,s)==y
            if was and not ok:
                if not lost:repeated[y]+=1
                rec[3]=1
                if self.first_loss is None:self.first_loss=dict(block=step,address=s,truth=y)
            if ok:rec[2]=1
        self.loss.update(displaced_good=old_good,reopened_bad=old_bad,distinct_bad=repeated[0],distinct_good=repeated[1])
        if self.kind=='safe':
            assert self.first_loss is None and old_good==old_bad==0
            assert (after^before)&(before^c.parent)==0
        prev=sum((g-4*b)*active(before,s) for s,(b,g,n) in history.items())
        value=sum((g-4*b)*active(after,s) for s,(b,g,n) in history.items())
        if self.kind=='safe':assert value>=prev
        self.ever_on|=after
        self.ever_off|=~after
        snap=c.snap()
        self.rows.append(dict(serial=snap.serial,sha256=sha(snap.raw),edits=c.actions[begin:],
            blocked=len(on(unsafe)),prefix=[prev,value],loss=[old_good,old_bad,*repeated[::-1]],
            protected=protected.bit_count(),pre=score(labels,pred,oldpred)))
    def finish(self,hist):
        m=self.c.mask
        flat=[(a,d) for a,d,z in hist]
        y=[z for a,d,z in hist]
        played=score(y,self.decide(flat),projection(BASE,1,flat))
        retro=retrospect(m,self.ever_on,self.ever_off,self.stat)
        if self.kind=='safe':assert played['utility']==self.rows[-1]['prefix'][1]
        answer=dict(pre=self.pre,final=played,loss=self.loss,retro=retro,
            first_loss=self.first_loss,observed=len(self.stat),work=self.c.footprint,
            end_sha=sha(self.c.snap().raw),total_flips=(m^self.c.parent).bit_count())
        if self.fixed is not None:answer.update(transfer=self.transfer,transfer_sha=self.frozen_sha)
        if self.k==1:answer['depth_repair']=repair(self.ever_on,self.ever_off,hist)
        end,undo=self.c.close()
        return answer,dict(initial=self.c.actions[0] if self.c.actions and self.c.actions[0]['kind']=='pack' else None,
                           batches=self.rows,undo=undo),end
def result(kernel,base,root,streams,schedule,boundary):
    arms={name:Arm(kernel,spec,base) for name,spec in ARMS.items()}
    reader=Receipts(root)
    history=[]
    for step,piece in enumerate(schedule,1):
        public=[r.public for r in piece]
        flat=[x for row in public for x in row]
        outputs={key:a.decide(flat) for key,a in arms.items()}
        if boundary and step>boundary:
            for key,a in arms.items():outputs['transfer_'+key]=projection(a.fixed,a.k,flat)
        fb=reader.reveal(piece,outputs)
        old=outputs['frozen']
        labels=[y for row in fb for y in row]
        history.extend((x,d,z) for (x,d),z in zip(flat,labels,strict=True))
        for key,a in arms.items():
            a.feedback(public,fb,outputs[key],old,step)
            if step==boundary:
                a.fixed=a.c.mask
                a.frozen_sha=sha(a.c.snap().raw)
            if boundary and step>boundary:a.transfer.update(score(labels,outputs['transfer_'+key],old))
    reader.close(streams)
    summary,log,heads={},{'commitments':reader.commitments},{}
    for name,a in arms.items():
        summary[name],log[name],heads[name]=a.finish(history)
        # Re-open each final head from saved F32 bytes and consume two real events independently.
        probe=resume(raw(heads[name]['F32']),a.k)
        for s,d in sorted(set((s,d) for s,d,y in history)):
            assert probe(s%16,s//16,d)==active(read(raw(heads[name]['F32']))[0],encode(s,d,a.k))
    return summary,log,heads,history
def impossibility(history):
    out={}
    for k in (1,2,3):
        c=defaultdict(lambda:[0,0])
        for a,d,y in history:c[encode(a,d,k)][y]+=1
        out[k]=dict(addresses=len(c),mixed=sum(b*g>0 for b,g in c.values()),
            information_lower=sum(min(b,g) for b,g in c.values()),
            utility_ceiling=sum(max(0,g-4*b) for b,g in c.values()),
            all_correct_min_wrong=sum(b for b,g in c.values() if g),
            all_intercept_lost_good=sum(g for b,g in c.values() if b))
    return out
def write(out,name,buf):
    path=out/name
    if path.exists():assert path.read_bytes()==buf,name
    else:path.write_bytes(buf)
def run(root,deps,dest):
    assert __debug__
    base=parent(root)
    streams={}
    sizes={}
    for tag in IDS:
        x,n=groups(root,tag)
        streams[tag]=index(tag,x)
        count=sum(map(len,x))
        sizes[tag]=dict(total=n,eligible=count,absent=n-count,groups=len(x))
    report=dict(plan=sha((D/'PLAN_ZH.md').read_bytes()),inputs=sizes,ledgers=IDS,base=sha(base),
                certificate=exact()['margin'],streams={})
    receipts,heads={},{}
    with tempfile.TemporaryDirectory(dir=D) as folder:
        kernel=Native(deps,Path(folder))
        report['build']=kernel.receipt
        for name,(order,cut) in schedules(streams).items():
            print(name,flush=True)
            r,l,h,history=result(kernel,base,root,streams,order,cut)
            report['streams'][name]=r
            receipts[name]=l
            heads[name]=h
            if name=='dev_new':report['limits']=impossibility(history)
    # Results and compressed receipts contain no original question, answer name, or per-example ID.
    write(dest,'RESULTS.json',pack(report)+b'\n')
    write(dest,'HEADS.json',pack(heads)+b'\n')
    write(dest,'AUDIT.z.base64',base64.b64encode(zlib.compress(pack(receipts),9))+b'\n')
    print('done',sha(pack(report)))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--deps',type=Path)
    p.add_argument('--out',type=Path,default=D)
    v=p.parse_args()
    run(v.root.resolve(),(v.deps or v.root/'deps').resolve(),v.out.resolve())
