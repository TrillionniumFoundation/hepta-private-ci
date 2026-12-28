"""Numerical/state/edit checks with independent ODE and retained evidence."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import time
import traceback
import numpy as np
import provider as p
import independent_oracle as oracle
from fixtures import authored_fixtures

class Qualification:
    def __init__(self,model,output):
        self.out=Path(output);self.out.mkdir(parents=True,exist_ok=False)
        self.w=p.load_weights(model);self.model=model;self.fixtures=authored_fixtures()
        self.rows=[];self.checks=0;self.metrics={};self.saved={};self.edited=None
        self.events=np.stack(list(self.fixtures.values())*4)
    def check(self,condition,message):
        self.checks+=1
        if not condition:raise AssertionError(message)
    def rejected(self,call):
        try:call()
        except (ValueError,TypeError,ArithmeticError):return True
        return False
    def run_case(self,name):
        begin=time.perf_counter()
        try:getattr(self,name)();row=dict(name=name,passed=True)
        except BaseException as error:
            row=dict(name=name,passed=False,error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
        row['seconds']=time.perf_counter()-begin;self.rows.append(row)
        with (self.out/'case_results.jsonl').open('a') as f:f.write(json.dumps(row,allow_nan=False)+'\n')
    def binary_contract(self):
        w=self.w;c=self.check
        c(len(w.binary)==16432,'bytes');c(sum(v.size for v in w.tensors.values())==4092,'parameters')
        c(p.encode_weights(w.tensors)==w.binary,'roundtrip')
        for n,s,o in p.TENSORS:
            c(w[n].shape==s,n+' shape');c(np.shares_memory(w[n],np.frombuffer(w.binary,dtype='<f4',offset=64)),n+' payload')
        c(p.load_weights(self.model,expected_sha256=w.sha256).binary==w.binary,'expected hash')
        c(self.rejected(lambda:p.load_weights(self.model,expected_sha256='0'*64)),'hash rejection')
    def immutable_weights(self):
        def write():self.w['drive_weight'][0,0]=0
        def flag():self.w['head_weight'].setflags(write=True)
        self.check(self.rejected(write),'write');self.check(self.rejected(flag),'writable toggle')
        f=p.step(self.w,self.events[0],p.initial_state())
        self.check(self.rejected(lambda:f.state.setflags(write=True)),'state immutable')
    def binary_rejections(self):
        for i in range(14):
            b=bytearray(self.w.binary);struct.pack_into('<I',b,8+4*i,(p.HEADER_VALUES[i]+1)&0xffffffff)
            self.check(self.rejected(lambda:p.read_weights_bytes(bytes(b))),'header '+str(i))
        for b in (self.w.binary[:-1],self.w.binary+b'0',b'badmagic'+self.w.binary[8:]):
            self.check(self.rejected(lambda:p.read_weights_bytes(b)),'envelope')
        for value in (float('nan'),float('inf'),17.):
            b=bytearray(self.w.binary);struct.pack_into('<f',b,64,value)
            self.check(self.rejected(lambda:p.read_weights_bytes(bytes(b))),'coefficient')
    def domain_rejections(self):
        base=self.events[0]
        for bad in (base[:-1],base.astype(bool),['1']*32):
            self.check(self.rejected(lambda:p.step(self.w,bad,p.initial_state())),'input type')
        for i,v in ((0,float('nan')),(0,float('inf')),(0,-.01),(0,1.01),(31,0)):
            x=base.copy();x[i]=v
            self.check(self.rejected(lambda:p.step(self.w,x,p.initial_state())),'input range')
        for bad in (np.ones(63),np.full(64,-.01),np.full(64,1.01),np.full(64,np.nan)):
            self.check(self.rejected(lambda:p.step(self.w,base,bad)),'state range')
        x=base.astype(np.float64);x[24]=.1;s=np.full(64,.1,np.float64)
        a=p.step(self.w,x,s);b=p.step(self.w,x.astype(np.float32),s.astype(np.float32))
        self.check(np.array_equal(a.heads,b.heads) and np.array_equal(a.state,b.state),'F32 API port normalization')
    def independent_rk4(self):
        state=p.initial_state();reference=state.copy();ms=mh=0.
        events=self.events[:15]
        for x in events:
            actual=p.step(self.w,x,state);rs,rh,_=oracle.step(self.w.tensors,x,reference)
            ms=max(ms,float(np.max(np.abs(actual.state-rs))));mh=max(mh,float(np.max(np.abs(actual.heads-rh))))
            state,reference=actual.state,rs
        self.check(ms<=2e-7,'ODE state');self.check(mh<=2e-6,'ODE heads')
        self.metrics['independent_ode']=dict(events=len(events),rk4_substeps=512,max_state_error=ms,max_head_error=mh)
        self.saved.update(ode_events=events,ode_final_state=state,ode_reference_final_state=reference)
    def near_equal_rate(self):
        lo,hi=-5.,5.
        for _ in range(80):
            mid=(lo+hi)/2
            if oracle.scalar_channels(mid)[2]<.25:lo=mid
            else:hi=mid
        for eps in (0.,1e-8,-1e-8):
            drive=np.full(32,(lo+hi)/2+eps);t=np.linspace(-5,5,32);q=p.prepare_coefficients(drive,t)
            for initial in (np.zeros(64),np.ones(64),p.initial_state()):
                expected=oracle.integrate(drive,t,initial)
                actual=np.concatenate((q['db']*initial[:32]+q['g']*initial[32:]+q['rb'],q['da']*initial[32:]+q['ra']))
                self.check(float(np.max(np.abs(actual-expected)))<1e-10,'equal-rate ODE')
        self.metrics['equal_rate_drive']=float((lo+hi)/2)
    def long_state_invariant(self):
        current=np.zeros(64,np.float32)
        for t in range(1024):
            x=np.mod(np.arange(32)*17+t*7,101).astype(np.float32)/100;x[31]=1
            current=p.step(self.w,x,current).state
        self.check(np.isfinite(current).all() and np.min(current)>=0 and np.max(current)<=1,'long invariant')
        self.metrics['long_sequence_steps']=1024
    def stream_and_causality(self):
        all=p.sequence(self.w,self.events);left=p.sequence(self.w,self.events[:7]);right=p.sequence(self.w,self.events[7:],left['final_state'])
        self.check(np.array_equal(all['heads'],np.concatenate((left['heads'],right['heads']))),'chunk heads')
        self.check(np.array_equal(all['final_state'],right['final_state']),'chunk state')
        changed=self.events.copy();changed[11:,0]=0
        self.check(np.array_equal(all['heads'][:11],p.sequence(self.w,changed)['heads'][:11]),'future leakage')
        self.saved.update(stream_events=self.events,stream_heads=all['heads'],stream_states=all['states'])
    def state_ablation(self):
        a=p.sequence(self.w,np.stack([self.fixtures['note_type']]*12))['final_state']
        b=p.sequence(self.w,np.stack([self.fixtures['uncertain']]*12))['final_state']
        x=self.fixtures['flight_click'];diff=float(np.max(np.abs(p.step(self.w,x,a).heads-p.step(self.w,x,b).heads)))
        self.check(diff>1e-3,'different history did not affect output')
        actual=p.sequence(self.w,self.events)['heads']
        ablated=np.stack([p.step(self.w,x,p.initial_state()).heads for x in self.events])
        delta=float(np.max(np.abs(actual-ablated)));self.check(delta>1e-3,'state reset ablation')
        self.metrics['state_ablation']=dict(same_event_different_history_max_head_delta=diff,reset_every_event_max_head_delta=delta)
    def candidate_fences(self):
        s=p.Session(self.w,'run-A');original=s.snapshot()
        a=s.preview(self.events[0],expected_epoch=0,expected_revision=0)
        b=s.preview(self.events[1],expected_epoch=0,expected_revision=0)
        self.check(s.snapshot()==original,'preview mutated state')
        other=p.Session(self.w,'run-A')
        b2=other.preview(self.events[1],expected_epoch=0,expected_revision=0)
        a2=other.preview(self.events[0],expected_epoch=0,expected_revision=0)
        self.check(np.array_equal(a.forward.heads,a2.forward.heads) and np.array_equal(b.forward.heads,b2.forward.heads),'candidate order')
        self.check(self.rejected(lambda:s.commit(a2)),'foreign preview')
        s.commit(a)
        self.check(self.rejected(lambda:s.commit(a)),'replayed preview')
        self.check(self.rejected(lambda:s.commit(b)),'unchosen preview')
        self.check(self.rejected(lambda:s.run(self.events[0],expected_epoch=0,expected_revision=0)),'stale revision')
        self.check(self.rejected(lambda:s.run(self.events[0],expected_epoch=1,expected_revision=1)),'stale epoch')
    def snapshot_and_reset(self):
        s=p.Session(self.w,'run-S',3)
        for x in self.events[:7]:s.run(x,expected_epoch=3,expected_revision=s.revision)
        snap=s.snapshot();restored=p.Session.restore(self.w,'run-S',3,json.loads(json.dumps(snap)))
        for x in self.events[7:]:
            first=s.run(x,expected_epoch=3,expected_revision=s.revision)
            second=restored.run(x,expected_epoch=3,expected_revision=restored.revision)
            self.check(np.array_equal(first.heads,second.heads) and np.array_equal(first.state,second.state),'restored stream')
        for key,value in (('scope','wrong'),('epoch',4),('epoch',True),('profile','wrong'),('weights_sha256','0'*64),('revision',-1),('state_f32_le_hex','z'*512)):
            bad=dict(snap);bad[key]=value
            self.check(self.rejected(lambda:p.Session.restore(self.w,'run-S',3,bad)),'snapshot '+key)
        s.reset(expected_epoch=3,expected_revision=s.revision)
        f=s.run(self.events[0],expected_epoch=3,expected_revision=s.revision)
        self.check(np.array_equal(f.heads,p.step(self.w,self.events[0],p.initial_state()).heads),'reset result')
        (self.out/'session_snapshot.json').write_text(json.dumps(snap,indent=2)+'\n')
    def protected_edit(self):
        w=self.w;values=list(self.fixtures.values());outputs=[p.step(w,x,p.initial_state()) for x in values]
        keys=[np.append(f.latent.astype(np.float64),1.) for f in outputs]
        a=np.column_stack(keys[:3]);k=keys[3][:,None]
        old=np.column_stack((w['head_weight'],w['head_bias'])).astype(np.float64)
        v=old@k;v[23,0]+=.25
        edited,receipt=p.protected_head_edit(w,k,v,a)
        self.check(edited.sha256!=w.sha256,'edit identity')
        actual=p.step(edited,self.fixtures['note_finish'],p.initial_state())
        delta=float(actual.heads[23]-outputs[3].heads[23]);self.check(abs(delta-.25)<2e-6,'actual edit target')
        retention=0.
        for x,f in zip(values[:3],outputs[:3]):
            current=p.step(edited,x,p.initial_state());retention=max(retention,float(np.max(np.abs(current.heads-f.heads))))
            self.check(np.array_equal(current.state,f.state),'head edit changed dynamics')
        self.check(retention<2e-6,'actual retained anchors')
        for n,_,_ in p.TENSORS:
            if not n.startswith('head'):self.check(np.array_equal(edited[n],w[n]),'body '+n)
        self.check(np.array_equal(actual.heads[:23],outputs[3].heads[:23]) and np.array_equal(actual.heads[24:],outputs[3].heads[24:]),'unrequested heads')
        (self.out/'edited_weights.bin').write_bytes(edited.binary)
        cold=p.load_weights(self.out/'edited_weights.bin',expected_sha256=edited.sha256)
        self.check(np.array_equal(p.step(cold,self.fixtures['note_finish'],p.initial_state()).heads,actual.heads),'edited cold reload')
        contradictory=(old@a[:,:1]).copy();contradictory[23,0]+=1
        self.check(self.rejected(lambda:p.protected_head_edit(w,a[:,:1],contradictory,a)),'incompatible preserved key')
        receipt.update(actual_forward_delta=delta,actual_protected_forward_max_delta=retention)
        (self.out/'edit_receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        self.metrics['edit']=receipt;self.edited=edited
    def epoch_rollback(self):
        s=p.Session(self.w,'run-E');old=s.snapshot()
        ticket=s.preview(self.fixtures['note_finish'],expected_epoch=0,expected_revision=0)
        self.check(self.rejected(lambda:s.adopt(self.edited,expected_epoch=0,expected_revision=0,parent_sha256='0'*64)),'wrong parent')
        s.adopt(self.edited,expected_epoch=0,expected_revision=0,parent_sha256=self.w.sha256)
        self.check(s.epoch==1 and np.array_equal(s.state,p.initial_state()),'adoption reset')
        self.check(self.rejected(lambda:s.commit(ticket)),'old ticket')
        self.check(self.rejected(lambda:p.Session.restore(self.edited,'run-E',1,old)),'old snapshot')
        changed=s.run(self.fixtures['note_finish'],expected_epoch=1,expected_revision=0)
        self.check(abs(float(changed.heads[23]-ticket.forward.heads[23])-.25)<2e-6,'active successor')
        s.adopt(self.w,expected_epoch=1,expected_revision=1,parent_sha256=self.edited.sha256)
        back=s.run(self.fixtures['note_finish'],expected_epoch=2,expected_revision=0)
        self.check(s.epoch==2,'rollback epoch');self.check(np.array_equal(back.heads,ticket.forward.heads),'rollback behavior')
    def finish(self,elapsed):
        scores={}
        for name,x in self.fixtures.items():
            f=p.step(self.w,x,p.initial_state())
            scores[name]=dict(features=x.tolist(),heads=f.heads.tolist(),act_minus_abstain=(f.heads[20:24]-f.heads[27]).tolist())
        (self.out/'authored_scores.json').write_text(json.dumps(scores,indent=2)+'\n')
        np.savez(self.out/'numerical_outputs.npz',**self.saved)
        current=p.initial_state();steps=[]
        for i,x in enumerate(self.events):
            f=p.step(self.w,x,current);current=f.state
            steps.append(dict(index=i,features=x.tolist(),expected_cpu_state=f.state.tolist(),expected_cpu_heads=f.heads.tolist()))
        trace=dict(schema=p.SCHEMA+'.trace',weights_sha256=self.w.sha256,initial_state=p.initial_state().tolist(),steps=steps,
          source='authored numerical fixtures only; no real phone observations',gpu_state_atol=5e-6,gpu_head_atol=1e-4)
        (self.out/'trace.json').write_text(json.dumps(trace,indent=2)+'\n')
        report=dict(schema=p.SCHEMA+'.cpu-qualification',passed=all(r['passed'] for r in self.rows),cases=len(self.rows),checks=self.checks,
          rows=self.rows,metrics=self.metrics,elapsed_seconds=elapsed,weights_sha256=self.w.sha256,
          python=sys.version,numpy=np.__version__,profile=p.PROFILE,old_llm_calls=0,phone_calls=0,gpu_calls=0,npu_calls=0,
          task_success_claim=False,foundation_quality_claim=False,recursive_self_improvement_claim=False,
          sources={n:hashlib.sha256((Path(__file__).parent/n).read_bytes()).hexdigest() for n in ('provider.py','independent_oracle.py','fixtures.py','qualify.py')})
        (self.out/'RESULT.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
        print(json.dumps(dict(passed=report['passed'],cases=len(self.rows),checks=self.checks,output=str(self.out))))
        return 0 if report['passed'] else 1

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--model',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args();started=time.perf_counter();q=Qualification(args.model,args.output)
    for name in ('binary_contract','immutable_weights','binary_rejections','domain_rejections','independent_rk4',
      'near_equal_rate','long_state_invariant','stream_and_causality','state_ablation','candidate_fences',
      'snapshot_and_reset','protected_edit','epoch_rollback'):
        q.run_case(name)
    return q.finish(time.perf_counter()-started)

if __name__=='__main__':raise SystemExit(main())
