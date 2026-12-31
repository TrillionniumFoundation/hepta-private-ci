"""Exercise the unmodified SQLite owner, including denial controls and cold checks."""
from dataclasses import dataclass
import hashlib,json
import numpy as np
from lease_setup import need,sha
from lease_elapsed import event_step
from edit_data import x,clock_for,lookup,target,tally

def hashjson(v):return sha(json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode())
def state_id(s):
    from tools.hcsn.leased_stem_20261230.owner import encode_state
    return sha(encode_state(s))
@dataclass
class History:
    model: object
    path: tuple
    start: int
    version: int

class Book:
    def __init__(self,path,native,first,gate):
        self.path=path;self.n=native;self.gate=gate
        self.held={};self.history=[];self.open()
        self.o.register('work','MEM',first)
        self.new('trunk0',first)
        self.push('trunk0',0,1.);self.push('trunk0',None,1.)
    def open(self):
        from tools.hcsn.leased_stem_20261230.owner import Owner
        self.o=Owner(self.path,native=self.n,retention_tolerance=0.)
    def reopen(self):
        self.o.close();self.open()
    def lock(self,name,m,path=(),start=0):
        d,s=self.o.snapshot(name)
        need(s.cursor==len(path)and d['model']==m.identity,'lock')
        self.held[name]=History(m,path,start,d['epoch'])
    def new(self,name,m):
        self.o.begin('work',name);self.lock(name,m)
    def push(self,name,b,dt):
        rec=self.held[name]
        row=event_step(self.o,name,len(rec.path),x(b),elapsed=dt)
        rec.path+=((b,dt),)
        need((row['model'],row['epoch'])==(rec.model.identity,rec.version),'lease version')
        return row['values']
    def probe(self,stage,m,r):
        seen=tally();calls=self.n.calls
        for ix in range(510):
            name=f'train-{stage}-{ix}'
            self.new(name,m)
            path=lookup(ix)
            for b in path:
                dt=clock_for(None,b,r)
                self.push(name,b,dt)
                scores=self.push(name,None,dt)
            tag=target(path)
            bad,_=self.gate.apply(tag,scores,scores,seen)
            if bad:
                need(bad in (1,2),'simultaneous failure needs a different protocol')
                h=self.held[name]
                return dict(session=name,history=''.join(map(str,path)),target=tag,epoch=h.version,
                    index=bad-1,observation=h.path,scores=scores,scanned=seen[0],
                    measured_radius=max(abs(dt-1)for _,dt in h.path),calls=self.n.calls-calls)
        raise ValueError('no actual trigger, no right to edit')
    def audit(self):
        # A second cold execution: each session from the exact initial state of
        # the model it leased. Check inherited frontier, local output history,
        # event digest, identity and state, including inactive historical versions.
        self.reopen()
        before=self.n.calls
        dig=hashlib.sha256()
        segments=steps=stored=0
        out={}
        for sid,rec in sorted(self.held.items()):
            tag,stored_state=self.o.snapshot(sid)
            m=rec.model
            need(tag['model']==m.identity and tag['epoch']==rec.version,'active changed old lease')
            s=None
            for k,(b,dt) in enumerate(rec.path):
                a=x(b)
                out1,s,_=m.step(a,s,native=self.n,elapsed=dt)
                steps+=1
                if k>=rec.start:
                    old=event_step(self.o,sid,k,a,elapsed=dt)
                    need(old['sequence']==k and old['model']==m.identity and old['epoch']==rec.version
                         and old['core']==m.core_id and out1.tobytes()==np.array(old['values']).tobytes(),'dedup')
                    stored+=1
            actual=state_id(stored_state)
            need(actual==state_id(s or m.initial()),'replay state')
            out[sid]=(m.identity,actual,len(rec.path))
            dig.update(hashjson([sid,tag,actual]).encode())
            segments+=int(rec.start>0)
        count=self.o.db.execute('SELECT COUNT(*) FROM events').fetchone()[0]
        need(self.n.calls-before==steps*376 and count==stored,'native accounting')
        snapshot=dict(sessions=len(out),forks=segments,stored_events=count,cold_steps=steps,
            cold_calls=self.n.calls-before,commitment=dig.hexdigest())
        for v in self.history:
            need(all(out[name]==record for name,record in v.items()),'prior snapshot drift')
        self.history.append(out)
        return snapshot
    def adopt(self,parent,items,decisions,stage,logfile,prior):
        from tools.hcsn.leased_stem_20261230.owner import Evaluation
        before=self.o.active('work')
        need(before['epoch']==stage-1 and before['model']==parent.identity,'adoption context')
        for (tag,c),d in zip(items,decisions,strict=True):
            need(c.identity==d['id']and tag==d['name'],'proposal')
            guard=d['accepted']
            def evaluate(p,q):
                need((p.identity,q.identity)==(parent.identity,c.identity),'different base')
                evidence=d['policy_operands']
                verdict=self.gate.commit(*evidence)
                need(verdict==(int(guard),d['reject_mask']),'native decision replay')
                tot,old,new,_=d['held']
                # Binary failure of the joint safety contract. True observed
                # held losses are reported independently in both branches.
                return Evaluation(old/tot,new/tot,float(not guard),tot,
                       'hepta.synthetic.held-clock-and-verifier.v1.'+hashjson(evidence))
            prior_state=sha('\n'.join(self.o.db.iterdump()).encode())
            try:epoch=self.o.adopt('work',c,before['epoch'],evaluate)
            except ValueError as ex:
                need(not guard and str(ex)=='independent task/retention acceptance failed','wrong refusal')
                need(prior_state==sha('\n'.join(self.o.db.iterdump()).encode()),'partial denial')
                d.update(owner='refused',no_ledger_change=True)
            else:
                need(guard and epoch==stage,'unexpected grant')
                d.update(owner='accepted',epoch=epoch)
            record=dict(stage=stage,decision=d,previous=prior)
            prior=hashjson(record)
            with logfile.open('a') as stream:
                stream.write(json.dumps(record,sort_keys=True)+'\n')
        need(self.o.active('work')['model']==items[-1][1].identity and
             [d['accepted'] for d in decisions]==[False,False,True],'controls or accepted model')
        return prior
    def fork(self,sid,new,m):
        before=self.o.snapshot(sid)[1]
        self.o.divide(sid,'cell-'+new,new,'shadow')
        self.lock(new,m,self.held[sid].path,before.cursor)
        need(state_id(self.o.snapshot(new)[1])==state_id(before),'division frontier')
    def revisit(self,stage,trigger,old,new):
        src=trigger['session']
        self.fork(src,f'old-{stage}',old)
        a,b='trunk'+str(stage-1),'trunk'+str(stage)
        self.o.continue_with_active(a,b)
        self.lock(b,new,self.held[a].path,len(self.held[a].path))
        need(state_id(self.o.snapshot(a)[1])==state_id(self.o.snapshot(b)[1]),'head-only mismatch')
        self.push(b,1,1.);self.push(b,None,1.)
        f=f'child{stage}'
        self.fork(b,f,new)
        self.push(f,0,.975);self.push(f,None,.975)
        g='leaf'+str(stage)
        self.fork(f,g,new)
        self.push(g,1,1.);self.push(g,None,1.)
        for s in (src,g):
            name=s+'-replayed'
            body=self.o.replay_with_active(s,name)
            self.lock(name,new,self.held[s].path)
            need(body['replayed_events']==len(self.held[s].path) and
                 state_id(self.o.snapshot(name)[1])==state_id(self.o.snapshot(s)[1]),'replay drift')
            if s==src:
                commands=self.held[s].path
                value=event_step(self.o,name,len(commands)-1,x(None),elapsed=commands[-1][1])['values']
                count=tally()
                self.gate.apply(trigger['target'],trigger['scores'],value,count)
                need(count==[1,1,0,0],'replay did not repair')
        return dict(prior_model=old.identity,updated_model=new.identity,trigger_corrected=count,
                    preserved_old_prefix=self.held[f'old-{stage}'].model.identity,
                    refreshed_leaf_depth=len(self.held[g].path))
    def final(self,models,recent):
        previous=models[-2];victim=models[-1]
        need(self.o.rollback('work',2,previous.identity)==3,'rollback')
        self.new('new-after-rollback',previous)
        self.push('new-after-rollback',0,.95);self.push('new-after-rollback',None,.95)
        # A diagnostic, outside the restored contract. Explicit rollback alone
        # also restores the old model's failure on the recently fixed trace.
        probe=recent['session']
        body=self.o.replay_with_active(probe,'rollback-pressure')
        self.lock('rollback-pressure',previous,self.held[probe].path)
        path=self.held[probe].path
        y=event_step(self.o,'rollback-pressure',len(path)-1,x(None),elapsed=path[-1][1])['values']
        z=event_step(self.o,probe+'-replayed',len(path)-1,x(None),elapsed=path[-1][1])['values']
        controls=tally()
        self.gate.apply(recent['target'],z,y,controls)
        need(controls==[1,0,1,1] and body['model']==previous.identity,'rollback capability')
        pre=self.audit()
        self.o.revoke(victim.identity)
        self.reopen()
        dead=live=0
        for sid,rec in self.held.items():
            try:tag,st=self.o.snapshot(sid)
            except ValueError as exc:
                need(str(exc)=='unknown or revoked model' and rec.model.identity==victim.identity,'revocation')
                dead+=1
            else:
                need(tag['model']==rec.model.identity!=victim.identity,'live bind')
                live+=1
        need(live>0 and dead>=4,'affected set')
        for check in [lambda:self.o.rollback('work',3,victim.identity),
                      lambda:self.o.begin('cell-leaf2','unexpected')]:
            try:check()
            except ValueError as exc:need('revoked' in str(exc),'revocation mismatch')
            else:raise AssertionError('revoked model reopened')
        lineage=self.o.db.execute('SELECT epoch,model,reason FROM lineage WHERE cell=? ORDER BY epoch',('work',)).fetchall()
        need([v for _,v,_ in lineage]==[s.identity for s in models]+[previous.identity],'lineage')
        integrity=self.o.db.execute('PRAGMA integrity_check').fetchone()[0]
        need(integrity=='ok','SQLite')
        self.o.close()
        return dict(rolled_back_epoch=3,diagnostic_rollback=controls,pre_revoke=pre,blocked=dead,surviving=live,lineage=lineage,
                   failed_reopen_and_reroll=True,db_check=integrity)
