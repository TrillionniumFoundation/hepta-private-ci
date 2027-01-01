"""Trainable initial states and sample-and-hold HCSN output-feature dynamics.
Outputs are frozen-encoder features, not natural media. Rates depend on the
joint prestate and are frozen within each action; no parallel scan is claimed.
"""
import math
import torch
from torch import nn
from tools.hcsn.direct_stem_20261227.upstream.model import affine_coefficients

MODALITIES = ("text", "audio", "image", "video")
PATHS = ((),) + tuple((a,) for a in range(4)) + tuple((a,b) for a in range(4) for b in range(4))

def feature_loss(prediction, target, observed):
    if prediction.shape != target.shape or target.ndim != 3:
        raise ValueError("expect matching [batch, modality, feature] tensors")
    hidden = 1.0 - torch.nn.functional.one_hot(observed,4).to(target.dtype)
    return ((prediction-target).square().mean(-1)*hidden).sum(-1)/3

def root_loss(costs, log_probabilities, eta):
    """Negative root CE including the law-changing derivative; eta=0 is explicit."""
    if eta < 0 or not math.isfinite(eta):
        raise ValueError("finite nonnegative risk required")
    if costs.shape != log_probabilities.shape or costs.ndim != 2:
        raise ValueError("expect [contexts, paths]")
    if eta == 0:
        return (costs*log_probabilities.exp()).sum(-1).mean()
    return (torch.logsumexp(log_probabilities+eta*costs,dim=(0,1))-math.log(costs.shape[0]))/eta

class InitialStatePortfolio(nn.Module):
    def __init__(self, dimension, width=12, seed=2801):
        super().__init__()
        torch.manual_seed(seed)
        self.dimension,self.width=dimension,width
        self.encoders=nn.ModuleList(nn.Linear(dimension,width) for _ in range(4))
        self.mode_embedding=nn.Parameter(torch.zeros(4,width))
        self.initializer=nn.Linear(width,8*width)
        state_dimension=9*width+1
        self.rates=nn.ModuleList(nn.Linear(state_dimension,2*width) for _ in range(4))
        self.readouts=nn.ModuleList(nn.Linear(2*width,dimension) for _ in range(4))
        self.actor=nn.Linear(state_dimension,5)

    def encode(self,features,observed):
        if features.ndim!=3 or features.shape[1:]!=(4,self.dimension) or features.shape[0]<1:
            raise ValueError("features must be nonempty [batch,4,dimension]")
        if observed.shape!=features.shape[:1] or observed.dtype!=torch.int64:
            raise ValueError("one integer observed modality per context")
        if observed.min()<0 or observed.max()>=4:
            raise ValueError("invalid modality")
        pieces=[]
        for index in range(features.shape[0]):
            mode=int(observed[index])
            value=self.encoders[mode](features[index,mode])+self.mode_embedding[mode]
            pieces.append(torch.tanh(value))
        context=torch.stack(pieces)
        state=torch.sigmoid(self.initializer(context)).reshape(-1,4,2,self.width)
        return context,state

    @staticmethod
    def state_features(context,state,steps):
        return torch.cat((context,state.flatten(1),torch.full_like(context[:,:1],steps/2)),dim=-1)

    def refine(self,context,state,mode,steps):
        if mode not in range(4) or steps not in (0,1):
            raise ValueError("refinement outside two-step contract")
        drive,time=self.rates[mode](self.state_features(context,state,steps)).chunk(2,-1)
        q=affine_coefficients(drive,time,.05,.8)
        boundary,ready=state[:,mode].unbind(1)
        updated=torch.stack((q["db"]*boundary+q["g"]*ready+q["rb"],
                             q["da"]*ready+q["ra"]),dim=1)
        return torch.stack([updated if m==mode else state[:,m] for m in range(4)],dim=1)

    def decode(self,state):
        return torch.stack([layer(state[:,m].flatten(1)) for m,layer in enumerate(self.readouts)],dim=1)

    def log_policy(self,context,state,steps):
        if steps not in (0,1):
            raise ValueError("terminal emits without another actor call")
        return self.actor(self.state_features(context,state,steps)).log_softmax(-1)

    def enumerate(self,features,observed):
        """Exactly 21 stopped paths with shared physical prefixes."""
        context,root=self.encode(features,observed)
        root_log=self.log_policy(context,root,0)
        predictions,log_probs=[self.decode(root)],[root_log[:,0]]
        children=[]
        for first in range(4):
            child=self.refine(context,root,first,0)
            child_log=self.log_policy(context,child,1)
            children.append((child,child_log))
            predictions.append(self.decode(child))
            log_probs.append(root_log[:,first+1]+child_log[:,0])
        for first in range(4):
            child,child_log=children[first]
            for second in range(4):
                final=self.refine(context,child,second,1)
                predictions.append(self.decode(final))
                log_probs.append(root_log[:,first+1]+child_log[:,second+1])
        return torch.stack(predictions,dim=1),torch.stack(log_probs,dim=1)

    def costs(self,features,observed,step_cost):
        if not math.isfinite(step_cost) or step_cost<0:
            raise ValueError("step cost must be finite nonnegative")
        predictions,probabilities=self.enumerate(features,observed)
        errors=torch.stack([feature_loss(predictions[:,i],features,observed) for i in range(len(PATHS))],dim=1)
        steps=torch.tensor([len(path) for path in PATHS],dtype=errors.dtype,device=errors.device)
        return errors+step_cost*steps,probabilities,errors

    def run(self,features,observed,path=None,*,policy="greedy",generator=None):
        """Causal execution without targets or hypothetical decoders.
        The two-step profile does not reuse MP1's unrelated fixed MAC numbers.
        """
        if features.shape[0]!=1 or (path is not None and tuple(path) not in PATHS):
            raise ValueError("one request and an admissible path required")
        if policy not in ("greedy","sample") or (path is not None and policy!="greedy"):
            raise ValueError("choose greedy, sampled actor, or an explicit fixed path")
        context,state=self.encode(features,observed)
        actions=[]
        for step in range(2):
            if path is None:
                log_probabilities=self.log_policy(context,state,step)
                choice=(int(torch.multinomial(log_probabilities.exp(),1,generator=generator)[0,0])
                        if policy=="sample" else int(log_probabilities.argmax(-1)[0]))
                if choice==0:
                    break
                mode=choice-1
            else:
                if step==len(path):
                    break
                mode=path[step]
            before=state
            state=self.refine(context,state,mode,step)
            if not all(torch.equal(before[:,m],state[:,m]) for m in range(4) if m!=mode):
                raise RuntimeError("unrelated modality changed")
            actions.append(mode)
        return self.decode(state),tuple(actions)

class DirectFeatures(nn.Module):
    def __init__(self,dimension,width=12,seed=2801):
        super().__init__()
        torch.manual_seed(seed)
        self.encoders=nn.ModuleList(nn.Linear(dimension,width) for _ in range(4))
        self.readout=nn.Linear(width,4*dimension)
        self.dimension=dimension

    def forward(self,features,observed):
        hidden=torch.stack([torch.tanh(self.encoders[int(m)](features[i,int(m)])) for i,m in enumerate(observed)])
        return self.readout(hidden).reshape(-1,4,self.dimension)
