"""Actual numerical program, optional feedback purchase and bounded editor policy."""
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import hashlib
import json
import math

import original as base

np=base.np
PLAN=json.loads((Path(__file__).parent/"STOP_PLAN.json").read_bytes())
DENSE=PLAN["prices"]["dense_mac"]
PROPOSAL=PLAN["prices"]["proposal_mapping_call"]
STATE=PLAN["prices"]["dynamic_state_read_and_lookup"]
STARTS=PLAN["solver_starts"]
SEED=PLAN["seed_editor"]

def data_rng(*parts):
    return base.random("separate-optional-stop-v1",*parts)

def plain(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def sha(obj):
    return hashlib.sha256(plain(obj)).hexdigest()


class Task:
    def __init__(self,phase,seed,family,residual,counters):
        self.identity=[phase,seed,family,residual]
        a,_=np.linalg.qr(data_rng("new-axes",phase,seed).normal(size=(64,5)))
        angle=float(data_rng("angle",phase,seed).uniform(-np.pi,np.pi))
        target=np.sqrt(1-residual**2)*(np.cos(angle)*a[:,:1]+np.sin(angle)*a[:,1:2])+residual*a[:,2:3]
        self.laws=(a[:,:1],a[:,1:2],target)
        self.interaction=a[:,3:5]
        old={name:self.panel(k,"old",128) for k,name in enumerate(("A0","A1"))}
        budget=base.MacBudget(2_000_000)
        self.prior,_=base.learned_prior(old,seed,budget)
        counters["prior_fits"]+=1;counters["prior_mac"]+=budget.used
        self.train=self.panel(2,"train",16)
        self.dev=self.panel(2,"inner-development",128)
        self._feedback=None
        self._protected=None
        self._sealed=False

    def panel(self,which,purpose,n):
        rng=data_rng("panel",self.identity,which,purpose)
        family=self.identity[2]
        if family=="sparse_rotated_linear":
            x=rng.choice((-2.,0.,2.),size=(n,64),p=(.125,.75,.125))
        elif family=="block_factor_interaction":
            x=(rng.normal(size=(n,64))+np.repeat(rng.normal(size=(n,16)),4,axis=1))/np.sqrt(2)
        else:
            x=rng.normal(size=(n,64))
            if family=="ar_linear":
                b=x.copy()
                x[:,1:]=.6*b[:,:-1]+.8*b[:,1:]
            else:assert family=="dense_linear"
        y=x@self.laws[which]
        if which==2 and family=="block_factor_interaction":
            a=x@self.interaction
            y=y+.2*a[:,:1]*a[:,1:2]
        return x,y+rng.normal(0,.1,(n,1))

    def feedback_panel(self):
        if self._feedback is None:self._feedback=self.panel(2,"paid-feedback",64)
        return self._feedback

    def seal_choices(self):
        assert not self._sealed
        self._sealed=True
        self._protected=self.panel(2,"protected",256)

    def score(self,trial,counts):
        assert self._sealed
        value,mac,digest=base.evaluate(trial.model,self._protected)
        counts["protected_scores"]+=1;counts["protected_mac"]+=mac
        return value,mac,digest


@dataclass
class Trial:
    code:int
    model:object
    short:bool
    adapt:int
    feedback:object=None

    def buy(self,task,counts):
        assert self.feedback is None and not task._sealed
        err,mac,digest=base.evaluate(self.model,task.feedback_panel())
        self.feedback=(err,mac,digest)
        counts["feedback_reads"]+=1;counts["feedback_mac"]+=mac

    def inner(self):
        err,mac,_=self.feedback
        return err+DENSE*(self.adapt+mac)


def adapt(task,code,counts):
    assert not task._sealed
    i,j=divmod(code,5)
    p=base.Program(residual_threshold=base.PLAN["solver_thresholds"][i],
                   private_scale=base.PLAN["solver_scales"][j],development_rows=32)
    budget=base.MacBudget(2_000_000)
    model,proposals,rec=base.apply_program(task.prior,task.train,task.dev,p,budget,parameter_price=.0001)
    assert model.digest==rec["selected_digest"]
    counts["fits"]+=1;counts["adapt_mac"]+=budget.used;counts["inner_proposals"]+=len(proposals)
    counts["external_scalar_multiplies"]+=rec["scalar_multiplies_outside_dense_mac"]
    return Trial(code,model,rec["shared_shortcut"],budget.used)


def mapped(editor,code,tape):
    return base.grid_code(base.edit(base.decode(editor),base.decode(code),tape))


def tapes(phase,lineage,identity,start):
    rng=data_rng("dispatch-tape",phase,lineage,identity,start)
    return [base.draw_tape(rng) for _ in range(3)]


def live(task,editor,gate,start,draws,counts):
    typ,policy=gate
    current=adapt(task,start,counts)
    adapter=current.adapt;feedback=0;lookups=0;proposals=0;accepted=0
    last=current.short;history=[]
    for depth in range(3):
        if typ=="dynamic":
            lookups+=1
            go=bool(policy & 1<<(2*depth+int(last)))
        else:
            assert typ=="fixed";go=depth<policy
        if not go:break
        if depth==0:
            current.buy(task,counts);feedback+=current.feedback[1]
        nxt=mapped(editor,current.code,draws[depth]);proposals+=1
        proposal=adapt(task,nxt,counts);adapter+=proposal.adapt
        proposal.buy(task,counts);feedback+=proposal.feedback[1]
        last=proposal.inner()<current.inner()
        history.append([nxt,int(last)])
        if last:current=proposal;accepted+=1
    assert (current.feedback is None)==(proposals==0)
    counts["live_episodes"]+=1;counts["gate_reads"]+=lookups;counts["mapping_calls"]+=proposals
    # Protected output is deliberately absent until seal_choices.
    return current,[start,current.code,adapter,feedback,lookups,proposals,accepted,history]


def charged(row,mse):
    return float(mse+DENSE*(row[2]+row[3])+STATE*row[4]+PROPOSAL*row[5])


def unscored_table(task,counts):
    cells=[]
    for x in range(25):
        t=adapt(task,x,counts);t.buy(task,counts);cells.append(t)
    return cells


def table_after_seal(task,cells,counts):
    output=[]
    for t in cells:
        m,mac,digest=task.score(t,counts)
        output.append([t.adapt,t.feedback[1],t.feedback[0],m,int(t.short),mac,digest])
    return output
