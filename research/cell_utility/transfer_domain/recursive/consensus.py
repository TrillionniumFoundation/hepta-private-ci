"""Frozen training-only supports. Consensus denotes agreement of input spans only."""
from dataclasses import dataclass
import numpy as np
from .support import outside,experts,require
from .integer import exact
from .bilateral import WORKFLOW,FILES,agent_view,read_target,project,empty_audit,split,task_root,matrix


@dataclass(frozen=True)
class Index:
    x: np.ndarray
    y: np.ndarray
    task: np.ndarray
    gpt: np.ndarray
    valid: np.ndarray

    def keep(self,mask):
        return Index(*(v[mask] for v in (self.x,self.y,self.task,self.gpt,self.valid)))


def workflow(folder,held):
    rows,task,gpt,valid = [],[],[],[]
    reference = None
    for kind,source in {"default":WORKFLOW,**FILES}.items():
        for name in ("o4","gpt"):
            data,_ = read_target(folder,name,source,"_telecom-workflow_"+kind+"_")
            keys,test = split(sorted({task_root("telecom",ep["task_id"]) for ep in data}))
            if reference is None:
                reference = keys
            require(len(keys)==76 and not set(keys)&held and reference==keys and set(test)==held,"training roster")
            indices = {k:i for i,k in enumerate(keys)}
            for ep in agent_view(data):
                key = task_root("telecom",ep["task_id"])
                if key not in indices:
                    continue
                states = list(project(ep,empty_audit()))
                rows.extend(states)
                task.extend([indices[key]]*len(states))
                gpt.extend([name=="gpt"]*len(states))
                valid.extend([ep["reward_info"]["reward"]==1]*len(states))
    x,y = matrix(rows)
    return Index(x,y,np.array(task),np.array(gpt),np.array(valid))


def train(data,anchor,p0):
    return experts(data.x,data.y,anchor,p0)


def predict(x,ctx,pool,extra=None):
    # Only binary pre-decision variables reach this interface.
    parent,prior,off_old,on_first = ctx
    available = np.zeros(len(x),dtype=bool)
    expert = np.zeros_like(parent)
    independent = np.zeros(len(x),dtype=bool)
    for u,w in enumerate(pool):
        use = x[:,23]==u
        if w.count:
            available[use] = ~outside(x[use],w.null)
            expert[use] = x[use]@w.anchored
            if extra is not None:
                independent[use] = np.logical_and.reduce([
                    ~outside(x[use],basis) for basis in extra[u]])
    exposed = off_old&available
    common = exposed&((x[:,23]==0)|on_first)
    base = (np.where(common[:,None],expert,parent),common)
    if extra is None:
        return base
    visible = x[:,23].astype(bool)
    old_expert = np.where(visible[:,None],prior,expert)
    verified = common&independent
    return dict(primary=base,previous=(np.where(exposed[:,None],expert,parent),exposed),
                first=(np.where(common[:,None],old_expert,parent),common),
                independent=(np.where(verified[:,None],expert,parent),verified))


def by_source(data):
    return [[exact(data.x[(data.gpt==teacher)&(data.x[:,23]==u)])[0] for teacher in [False,True]]
            for u in [0,1]]


def make_context(x,anchor,p0,chunks,adapted):
    old_basis = exact(anchor)[0]
    first_basis = exact(np.vstack([u for u,v in chunks]))[0]
    return x@p0,x@adapted,outside(x,old_basis),~outside(x,first_basis)


def rates(out,counts):
    """Per-row selection probabilities under uniform matching per evaluation panel."""
    chosen = out["primary"][1]
    eligible = out["previous"][1]
    require(not (chosen&~eligible).any(),"route not nested")
    q = np.zeros(len(chosen))
    for indices in counts:
        size = int(eligible[indices].sum())
        if size:
            q[indices] = eligible[indices]*(int(chosen[indices].sum())/size)
    return q
