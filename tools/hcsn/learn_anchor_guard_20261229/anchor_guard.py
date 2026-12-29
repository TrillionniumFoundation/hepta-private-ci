"""Sidecar audit of direct rows. Does not feed accepted outputs back into the source issuer."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_learn_anchor_guard_20261229'
SOURCE=HERE.parent/'learn_matched_20261229'
sys.path.insert(0,str(SOURCE))
from energy import ARMS,N,Q,anchor,cap,check,clamp,np,sha
from controller import Control,Writer,read,basis,outputs
from evaluate_matched import recover
import second_matched

POLICIES=('incumbent','project_exact','project_bounded')
S=1<<27
CAP=1<<34
LIMIT=.25+np.sqrt(609.)/16


def worst(target,current):
    # Bounded binary32 predictions are exact multiples of 2^-27.
    def grid(v):
        x=clamp(v).astype(float)*S
        a=x.astype('<i8')
        check(np.array_equal(a,x) and a.min()>=S//16 and a.max()<=15*S//16,'grid')
        return a
    t=grid(target)
    x=grid(current)
    return np.maximum(x*x-t*t,(S-x)*(S-x)-(S-t)*(S-t))


def valid(name,earlier,reference,proposed):
    original=read(earlier,proposed)
    if name=='project_bounded':
        condition=worst(reference,original)<=CAP
    else:
        condition=original.view('<u4')==reference.view('<u4')
    return condition.all(axis=0),original


def solve(B,coefficients,active,H,reference):
    # Only slots 12:36 are permitted to move in the nominal row.
    completed=coefficients.copy()
    approved=np.zeros((4,3),dtype=bool)
    for i,j in zip(*np.nonzero(active),strict=True):
        design=H[:,i,j].astype(float)@B/4.
        desired=reference[:,i,j].astype(float)-.5
        rhs=desired-design@coefficients[i,j]
        move=np.linalg.lstsq(design[:,12:],rhs,rcond=1e-12)[0]
        candidate=coefficients[i,j,12:]+move
        if np.sum(abs(candidate[:8]))<=.25 and np.linalg.norm(candidate[8:])<=LIMIT:
            completed[i,j,12:]=candidate
            approved[i,j]=True
    check(np.array_equal(completed[:,:,:12],coefficients[:,:,:12]),'fixed mixture')
    return completed,approved


def encode_rows(coefficients,B):
    desired=np.empty((4,3,1025))
    for i,v in enumerate(coefficients):desired[i,:,:-1]=(v@B.T)/4.
    desired[:,:,-1]=.5
    return desired


class Guarded:
    def __init__(self,name):
        self.name=name
        self.current=None
        self.anchors=[]
        self.probes=[]
        self.reports=[]
        self.rows=sha256()
        self.counts={k:np.zeros((4,3),dtype='<i8') for k in
                     ['same_proposal','direct','repair_requested','over_budget','repair_admitted',
                      'repair_rejected','returned','changed']}
        self.writes=0
        self.peak=0
        self.max_spend=0

    def propose(self,j,H,W,B,C,earlier,writer):
        previous=self.current
        selected=W.copy()
        if previous is not None:
            self.counts['same_proposal']+=np.all(previous.view('<u4')==W.view('<u4'),axis=2)
        if len(self.anchors)==0:
            self.counts['direct']+=1
        else:
            reference=np.stack(self.anchors)
            approve,_=valid(self.name,earlier,reference,W)
            self.counts['direct']+=approve
            if self.name!='incumbent' and not approve.all():
                active=~approve
                self.counts['repair_requested']+=active
                coefficients,in_range=solve(B,C,active,earlier,reference)
                self.counts['over_budget']+=active&~in_range
                if in_range.any():
                    attempted,_=writer.write(encode_rows(coefficients,B))
                    self.writes+=attempted.nbytes
                    success,_=valid(self.name,earlier,reference,attempted)
                    passed=success&in_range
                    self.counts['repair_rejected']+=in_range&~success
                    self.counts['repair_admitted']+=passed
                    selected[passed]=attempted[passed]
                    approve|=passed
            self.counts['returned']+=~approve
            selected[~approve]=previous[~approve]
            ok,probes=valid(self.name,earlier,reference,selected)
            check(ok.all(),'inductive preservation')
            self.probes.append(probes.copy())
            self.max_spend=max(self.max_spend,int(worst(reference,probes).max()))
        if previous is not None:
            self.counts['changed']+=np.any(selected.view('<u4')!=previous.view('<u4'),axis=2)
        self.rows.update(selected.tobytes())
        self.current=selected
        proposal=read(H,selected)
        self.reports.append(proposal)
        if anchor(j):self.anchors.append(proposal.copy())

    def report(self,y,original):
        check(len(self.anchors)==19 and len(self.reports)==N,'issued')
        references=np.stack(self.anchors)
        positions=np.arange(31,N,32)
        j,k=np.nonzero(np.arange(N)[:,None]>positions[None,:])
        latest=np.concatenate(self.probes,axis=0)
        check(len(latest)==5852 and latest.shape==(len(j),4,3),'scope')
        def loss(x,y):return (clamp(x).astype(float)-y[:,None,:])**2
        direct=np.stack(self.reports)
        regular=loss(direct,y)
        delta=regular-loss(original,y)
        prior=y[positions[k]]
        revisit=loss(latest,prior)
        own=revisit-loss(references[k],prior)
        old=revisit-loss(original[positions[k]],prior)
        allowed=2.**-20 if self.name=='project_bounded' else 0.
        check(own.max()<=allowed+1e-14 and self.max_spend<=int(allowed*S*S),'recheck')
        c=self.counts
        check(np.all(c['direct']+c['repair_admitted']+c['returned']==N),'counts')
        check(np.all(c['over_budget']+c['repair_admitted']+c['repair_rejected']==c['repair_requested']),'repairs')
        result={}
        for i,name in enumerate(ARMS):
            def summarize(data):
                leads=data[:,i].mean(axis=0)
                return dict(leads=leads.tolist(),mean=float(leads.mean()))
            result[name]=dict(score=summarize(regular),loss_minus_original=summarize(delta),
                              revisit_minus_own=summarize(own),revisit_minus_original=summarize(old),
                              worst_own=float(own[:,i].max()),worst_original=float(old[:,i].max()),
                              counts={k:v[i].tolist() for k,v in self.counts.items()})
        return dict(proposals=N*12,pairs=len(j),comparisons=int(own.size),
                    observed_max_worst_case_extra=self.max_spend/(S*S),allowed=allowed,
                    actual_writes_bytes=self.writes,extra_pack_calls=self.writes//4,
                    rows=self.rows.hexdigest(),predictions=sha(direct.tobytes()),
                    retained=sha(latest.tobytes()),arms=result)

def replay(repo,weights,inputs,private,receipt,secondary=None):
    policies=[Guarded(k) for k in POLICIES]
    old=[]
    seen={}
    def prepare(model,modes):
        B,error=basis(model,modes)
        seen['B']=B
        return B,error
    class Observe(Control):
        def start(self,j,r,frames,b,q,B):
            desired=super().start(j,r,frames,b,q,B)
            _,_,_,coefficients=self.pending
            beta=cap(np.linalg.solve(self.A,self.v[...,None])[...,0])
            C=np.empty((4,3,36))
            for i,(P,g,a) in enumerate(coefficients):
                v=g*a[:,None]
                C[i]=np.column_stack((q.astype(float)/(2*Q),v,beta-(P@v[...,None])[...,0]))
            check(np.array_equal(encode_rows(C,B),desired),'original row')
            seen.update(j=j,C=C)
            return desired
    with TemporaryDirectory() as tmp:
        sys.path.insert(0,str(repo.resolve()))
        writer=Writer(repo,Path(tmp))
        def observe(H,W):
            value=outputs(H,W)
            j=seen['j']
            earlier=np.stack(old) if old else None
            for policy in policies:
                policy.propose(j,H,W,seen['B'],seen['C'],earlier,writer)
            if anchor(j):old.append(H.copy())
            return value
        original=second_matched.basis,second_matched.Control,second_matched.outputs
        try:
            second_matched.basis,second_matched.Control,second_matched.outputs=prepare,Observe,observe
            result=second_matched.replay(repo,weights,inputs,private,receipt)
        finally:
            second_matched.basis,second_matched.Control,second_matched.outputs=original
    info,_,_,_,y,p=recover(inputs,private,receipt)
    check(len(old)==19 and writer.artifact==info['native']['pack'],'HIA identity')
    unrestricted=p[:,:,27:31].transpose(0,2,1)
    summary={k.name:k.report(y,unrestricted) for k in policies}
    if secondary:
        with secondary.open('x') as f:
            print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False),file=f)
    return dict(program=sha(Path(__file__).read_bytes()),plan=sha((OUT/'PLAN.md').read_bytes()),
                receipt=sha(receipt.read_bytes()),common_input_source=sha((SOURCE/'second_matched.py').read_bytes()),
                source_replay=result['verified'],retained_hidden_bytes=sum(x.nbytes for x in old),
                current_row_bytes=4*3*1025*4,post_hoc=True,changes_eligibility=False,
                reran_backbone=True,shared_forward=True,no_new_supervised_update=True,
                renewed_hia_for_attempted_repairs=True,policies=summary)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','weights','inputs','private','receipt'):cli.add_argument(name,type=Path)
    cli.add_argument('--secondary',type=Path)
    args=cli.parse_args()
    print(json.dumps(replay(args.repo,args.weights,args.inputs,args.private,args.receipt,args.secondary),
                     indent=2,sort_keys=True,allow_nan=False))
