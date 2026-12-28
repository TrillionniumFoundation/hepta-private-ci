"""Finite public controlled generator and complete policy/value reverse.

Only the policy parameters are trained. Hard bytes and deterministic refinement
do not depend on those parameters. No encoder, native worker or target file.
"""
from fractions import Fraction
import math

import protocol as P
from records import Vector
from action_portfolio_solver import normalized_log_ce

QPRICE=Fraction(1,2000)

def _finite(values):
    if any(type(x) is not float or not math.isfinite(x) for x in values):
        raise ValueError("Finite original binary64 vector required")

def _round_even(value):
    whole,rem=divmod(value.numerator,value.denominator)
    twice=2*rem
    return whole+(twice>value.denominator or (twice==value.denominator and whole%2==1))

def quantize(raw):
    result=[]
    for value in raw:
        if type(value) is not float or not math.isfinite(value) or not -1.0<=value<=1.0:
            raise ValueError("Public raw coordinate outside fixed byte domain")
        result.append(_round_even(Fraction(255,2)*(Fraction.from_float(value)+1)))
    if len(result)!=4 or any(not 0<=x<=255 for x in result):
        raise ValueError("Four byte coordinates required")
    return bytes(result)

def hard_quality(raw,x):
    payload=quantize(raw)
    target=bytes(255 if z==1.0 else 0 for z in x)
    return Fraction(1)-Fraction(sum(abs(a-b) for a,b in zip(payload,target)),1020),payload

def refine(raw,x,mode):
    if type(mode) is not int or not 0<=mode<4:
        raise ValueError("One of the four public refinement modes")
    result=list(raw)
    result[mode]=(result[mode]+x[mode])/2.0
    return tuple(result)

def make_row(pattern,prefix):
    if type(pattern) is not int or not 0<=pattern<16 or type(prefix) is not int or not 0<=prefix<6:
        raise ValueError("Fixed public row identity")
    x=tuple(1.0 if (pattern>>i)&1 else -1.0 for i in range(4))
    raw=(0.0,)*4
    trajectory=list(raw)
    actions=[]
    for mode,count in enumerate(P.COUNTS[prefix]):
        for _ in range(count):
            raw=refine(raw,x,mode)
            actions.append(mode)
            trajectory.extend(raw)
    quality,payload=hard_quality(raw,x)
    return {"row_id":f"x{pattern:02d}.p{prefix}","pattern":pattern,"prefix":prefix,
            "split":"train" if pattern.bit_count()%2==0 else "evaluation",
            "input":Vector(x),"raw":Vector(raw),"warmup":tuple(actions),
            "warmup_trajectory":Vector(tuple(trajectory)),"warmup_n":len(actions),
            "quality":quality,"payload":payload,"target":bytes(255 if z>0 else 0 for z in x),
            "counts":{"warmup_refinements":len(actions)}}

def features(row,raw,remaining,arm):
    if arm not in P.ARMS or remaining not in (1,2):
        raise ValueError("Fixed arm and positive remaining budget")
    x=row["input"].values
    # Both arms calculate this same visible alignment statistic before masking.
    residual=tuple((1.0-x[j]*raw[j])/2.0 for j in range(4))
    shown=residual if arm=="raw_aware" else (0.0,)*4
    return x+shown+(remaining/2.0,row["warmup_n"]/12.0)+(0.0,)*12

def sigmoid(value):
    if value>=0.0:
        return 1.0/(1.0+math.exp(-value))
    exp_value=math.exp(value)
    return exp_value/(1.0+exp_value)

def softmax(values):
    maximum=max(values)
    shifted=tuple(math.exp(x-maximum) for x in values)
    total=math.fsum(shifted)
    return tuple(x/total for x in shifted)

def F(value):
    return (1.0+P.RHO)*value+P.KAPPA*value**3

def inverse(value):
    if type(value) is not float or not math.isfinite(value) or not 0.0<=value<=1.0:
        raise ValueError("Fixed public forward inverse input domain")
    lo,hi=0.0,1.0
    for _ in range(P.BISECTIONS):
        mid=(lo+hi)/2.0
        if F(mid)<=value:
            lo=mid
        else:
            hi=mid
    root=(lo+hi)/2.0
    return (lo,hi,root,F(lo),F(hi),F(root)-value,
            1.0+P.RHO+3.0*P.KAPPA*root*root,value)

def forward(row,theta,arm):
    theta=tuple(theta)
    if len(theta)!=P.PARAMETERS:
        raise ValueError("Fixed 115-word policy owner")
    _finite(theta)
    if any(abs(x)>P.BOX for x in theta):
        raise ValueError("Policy owner outside predeclared box")
    x=row["input"].values
    node_meta=[]
    words=[]
    def visit(raw,remaining,path):
        idx=len(node_meta)
        g,payload=hard_quality(raw,x)
        offset=len(words)
        length=96 if remaining else 6
        node_meta.append([path,remaining,g.numerator,g.denominator,payload.hex(),offset,length])
        words.extend([0.0]*length)
        if remaining==0:
            value=float(g)
            words[offset:offset+6]=list(raw)+( [value,float(g)] )
            return idx,value
        next_values=[]
        inverse_words=[]
        for mode in range(4):
            _,child=visit(refine(raw,x,mode),remaining-1,path+str(mode))
            inv=inverse(child)
            inverse_words.extend(inv)
            next_values.append(inv[2]-P.PRICE)
        f=features(row,raw,remaining,arm)
        affine=tuple(math.fsum([theta[110+a]]+[theta[a*22+j]*f[j] for j in range(22)]) for a in range(5))
        sig=tuple(sigmoid(z) for z in affine)
        head=tuple(P.LOW+P.SPAN*z for z in sig)
        logits=tuple(P.ETA*z for z in head)
        prior=softmax(logits)
        actions=(float(g),)+tuple(next_values)
        posterior=softmax(tuple(l-P.ETA*q for l,q in zip(logits,actions)))
        ce=normalized_log_ce(actions,logits,P.ETA)
        value=ce-P.PRICE
        flat=raw+(value,float(g))+f+affine+sig+head+logits+prior+posterior+actions+tuple(inverse_words)+(ce,)
        if len(flat)!=length:
            raise RuntimeError("Forward layout implementation mismatch")
        words[offset:offset+length]=flat
        return idx,value
    _,value=visit(row["raw"].values,P.HORIZON,"")
    return {"row_id":row["row_id"],"arm":arm,"nodes":node_meta,"words":Vector(tuple(words)),
            "value":value,"warmup_n":row["warmup_n"],"net_value":value-row["warmup_n"]*P.PRICE,
            "counts":{"actor_row_forward":1,"actor_nodes":5,"actor_refinement_edges":20}}

def reverse(graph):
    words=graph["words"].values
    nodes=graph["nodes"]
    by_path={m[0]:i for i,m in enumerate(nodes)}
    seeds=[0.0]*len(nodes)
    seeds[0]=1.0
    gradient=[0.0]*P.PARAMETERS
    bars=[]
    for i,meta in enumerate(nodes):
        path,remaining,_,_,_,off,_=meta
        seed=seeds[i]
        if not remaining:
            continue
        f=words[off+6:off+28]
        sig=words[off+33:off+38]
        prior=words[off+48:off+53]
        posterior=words[off+53:off+58]
        logit_bars=tuple(seed*(p-b)/P.ETA for p,b in zip(prior,posterior))
        raw_bars=tuple(seed*(p-b)*P.SPAN*s*(1.0-s) for p,b,s in zip(prior,posterior,sig))
        value_bars=tuple(seed*b for b in posterior)
        for a,bar in enumerate(raw_bars):
            for j in range(22):
                gradient[a*22+j]+=bar*f[j]
            gradient[110+a]+=bar
        children=[]
        for mode in range(4):
            derivative=words[off+63+8*mode+6]
            child_bar=value_bars[mode+1]/derivative
            seeds[by_path[path+str(mode)]]+=child_bar
            children.append(child_bar)
        bars.extend((seed,)+logit_bars+raw_bars+value_bars+tuple(children))
    return {"row_id":graph["row_id"],"arm":graph["arm"],"gradient":Vector(tuple(gradient)),
            "decision_bars":Vector(tuple(bars)),"all_node_value_bars":Vector(tuple(seeds)),
            "counts":{"actor_row_reverse":1,"reverse_nodes":5},
            "layout":"per decision: seed, 5 logit bars, 5 affine bars, 5 Q bars, 4 child bars"}

def aggregate(values,gradients=None):
    values=tuple(values)
    if len(values)!=48:
        raise ValueError("Each predeclared context batch has 48 rows")
    objective=normalized_log_ce(values,(0.0,)*48,P.ETA)
    posterior=softmax(tuple(-P.ETA*x for x in values))
    result={"values":Vector(values),"objective":objective,"posterior":Vector(posterior)}
    if gradients is not None:
        if len(gradients)!=48 or any(len(g)!=115 for g in gradients):
            raise ValueError("One complete policy gradient per context")
        result["gradient"]=Vector(tuple(math.fsum(p*g[j] for p,g in zip(posterior,gradients)) for j in range(115)))
    return result

def update(theta,gradient):
    theta,gradient=tuple(theta),tuple(gradient)
    if len(theta)!=115 or len(gradient)!=115:
        raise ValueError("Two complete policy-owner vectors")
    _finite(theta)
    _finite(gradient)
    direction=[]
    norms=[]
    for begin,end in ((0,110),(110,115)):
        norm=math.sqrt(math.fsum(x*x for x in gradient[begin:end]))
        norms.append(norm)
        direction.extend(x/norm if norm else 0.0 for x in gradient[begin:end])
    proposed=tuple(x+P.STEP*d for x,d in zip(theta,direction))
    after=tuple(min(P.BOX,max(-P.BOX,x)) for x in proposed)
    return {"before":Vector(theta),"gradient":Vector(gradient),"norms":Vector(tuple(norms)),
            "direction":Vector(tuple(direction)),"unprojected":Vector(proposed),"after":Vector(after),
            "clipped_indices":tuple(i for i,(a,b) in enumerate(zip(proposed,after)) if a!=b),
            "step":P.STEP,"counts":{"updates":1}}

def fd_direction():
    return tuple(((j%7)-3)/64.0 for j in range(110))+(1.0,-0.25,-0.25,-0.25,-0.25)

def metrics(row,graph):
    nodes=graph["nodes"]
    words=graph["words"].values
    by_path={m[0]:i for i,m in enumerate(nodes)}
    paths=[]
    path_words=[]
    def visit(path,prob,logprob,steps,critics):
        meta=nodes[by_path[path]]
        _,remaining,n,d,hex_payload,off,_=meta
        g=Fraction(n,d)
        def finish(tag,p,lp,k,c):
            fee=QPRICE*(row["warmup_n"]+k+c)
            net=g-fee
            paths.append([tag,k,c,hex_payload,g,fee,net])
            path_words.extend((p,lp,float(net),float(g)))
        if remaining==0:
            finish(path,prob,logprob,steps,critics)
            return
        prior=words[off+48:off+53]
        finish(path+"S",prob*prior[0],logprob+math.log(prior[0]),steps,critics+1)
        for mode in range(4):
            visit(path+str(mode),prob*prior[mode+1],
                  logprob+math.log(prior[mode+1]),steps+1,critics+1)
    visit("",1.0,0.0,0,0)
    probabilities=tuple(path_words[4*i] for i in range(len(paths)))
    logs=tuple(path_words[4*i+1] for i in range(len(paths)))
    net_values=tuple(path_words[4*i+2] for i in range(len(paths)))
    mass=math.fsum(probabilities)
    normalized=tuple(p/mass for p in probabilities)
    ext_ce=normalized_log_ce(net_values,logs,P.ETA)
    return {"row_id":row["row_id"],"arm":graph["arm"],"paths":paths,"path_words":Vector(tuple(path_words)),
            "raw_probability_sum":mass,"external_hard_net_CE":ext_ce,"recursive_training_NDU":graph["net_value"],
            "expected_hard_quality":math.fsum(p*float(info[4]) for p,info in zip(normalized,paths)),
            "expected_refinements":math.fsum(p*info[1] for p,info in zip(normalized,paths)),
            "expected_actor_calls":math.fsum(p*info[2] for p,info in zip(normalized,paths)),
            "path_word_layout":"probability, log probability, float(exact hard net), float(exact hard gross)"}

def stop(row):
    gross=row["quality"]
    net=gross-QPRICE*row["warmup_n"]
    return {"row_id":row["row_id"],"payload":row["payload"],"hard_quality":gross,"exact_net":net,
            "recursive_training_NDU":float(net),"external_hard_net_CE":float(net),
            "expected_hard_quality":float(gross),"expected_refinements":0.0,"expected_actor_calls":0.0,
            "actor_calls":0,"refinements":0}

def schedule(row,actions):
    actions=tuple(actions)
    if len(actions)>2 or any(type(a) is not int or not 0<=a<4 for a in actions):
        raise ValueError("A fixed schedule of length zero, one or two")
    raw=row["raw"].values
    x=row["input"].values
    trajectory=list(raw)
    for mode in actions:
        raw=refine(raw,x,mode)
        trajectory.extend(raw)
    g,payload=hard_quality(raw,x)
    value=float(g)
    inverse_words=[]
    for _ in reversed(actions):
        inv=inverse(value)
        inverse_words.extend(inv)
        value=inv[2]-P.PRICE
    net=g-QPRICE*(row["warmup_n"]+len(actions))
    return {"row_id":row["row_id"],"actions":actions,"trajectory":Vector(tuple(trajectory)),
            "inverse_words":Vector(tuple(inverse_words)),"payload":payload,"hard_quality":g,
            "exact_external_net":net,"recursive_training_NDU":value-row["warmup_n"]*P.PRICE,
            "external_hard_net_CE":float(net),"actor_calls":0,"refinements":len(actions)}

def metric_summary(items):
    if len(items)!=48:
        raise ValueError("A fixed 48-row metric batch")
    recursive=tuple(x["recursive_training_NDU"] for x in items)
    external=tuple(x["external_hard_net_CE"] for x in items)
    def scalar(item,name,fallback):
        return float(item[name] if name in item else item[fallback])
    return {"row_ids":tuple(x["row_id"] for x in items),
            "row_recursive":Vector(recursive),"row_external":Vector(external),
            "recursive_training_NDU":normalized_log_ce(recursive,(0.0,)*48,P.ETA),
            "external_hard_net_CE":normalized_log_ce(external,(0.0,)*48,P.ETA),
            "mean_hard_quality":math.fsum(scalar(x,"expected_hard_quality","hard_quality") for x in items)/48.0,
            "mean_refinements":math.fsum(scalar(x,"expected_refinements","refinements") for x in items)/48.0,
            "mean_actor_calls":math.fsum(scalar(x,"expected_actor_calls","actor_calls") for x in items)/48.0}

