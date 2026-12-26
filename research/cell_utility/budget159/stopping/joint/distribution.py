"""A subtree recurrence and a queue traversal on real Actor calls. All masses are exact."""
from collections import Counter,deque
from fractions import Fraction as F
from math import isfinite
from ...causal.tree import END,observe
from ...reproduce import require


def clean(mass):
    result = {k:v for k,v in mass.items() if v}
    require(sum(result.values())==1 and min(result.values())>0,"unit mass")
    return result


def suffix(ctx,pub,oracle,tree):
    """Future reward net of *future* fees only, number of decisions still to take."""
    def recurse(state,sub):
        action,branches = sub
        require(ctx.legal(pub,state)[action],"illegal action")
        if action in END:
            require(not branches,"nonempty terminal")
            if action==0:
                return {(F(),1):F(1)}
            prob = F(oracle.posterior(state))
            win = prob if action==5 else 1-prob
            return clean({(F(1),1):win,(F(-1),1):1-win})
        due,children = observe(ctx,pub,state,action)
        if due is None:
            weights = [F(1)]
        else:
            p = pub["failure_probability"]
            vec = (oracle.belief(state)@oracle.transitions[state["tick"]])@oracle.emissions[due-1]
            weights = [F(float(p))]+[F(float((1-p)*v)) for v in vec]
        s = sum(weights)
        require(min(weights)>=0 and abs(float(s)-1)<1e-11,"weights")
        result = Counter()
        for w,child,node in zip(weights,children,branches,strict=True):
            cost = F(float(child["charges"]-state["charges"]))
            require(cost>=0,"negative charges")
            for (reward,n),m in recurse(child,node).items():
                result[reward-cost,n+1] += m*w/s
        return clean(result)
    return recurse(ctx.initial(pub),tree)


def forward(ctx,pub,oracle,actor,parent=None):
    """Always compute the action from Actor scores. Never consult a saved cut when deciding."""
    live = deque([((),ctx.initial(pub),F(1),F())])
    occupied,trace,mass = {},{},Counter()
    while live:
        path,state,prob,fees = live.popleft()
        legal = ctx.legal(pub,state)
        scores = actor.predict(pub,state)["q"]
        require(len(legal)==len(scores)==6 and all(map(isfinite,scores)),"scores")
        a = min(j for j in range(6) if legal[j])
        for j in range(a+1,6):
            if legal[j] and scores[j]>scores[a]:
                a = j
        require(path not in occupied and state["tick"]==len(path),"state")
        ident = ctx.canonical(state)
        occupied[path] = (prob,ident,a)
        if parent is not None:
            weight,old,action = parent[path]
            require(weight==prob and ident==old and (a==action or action not in END and a in END),
                    "candidate not a parent prefix")
        if a in END:
            n = len(path)+1
            trace[path] = (a,0)
            if not a:
                mass[-fees,n] += prob
            else:
                r = F(oracle.posterior(state))
                require(0<=r<=1,"posterior")
                # Enumerate the two possible latent labels instead of conditioning on success.
                for label,w in enumerate((1-r,r)):
                    payoff = 1 if a==4+label else -1
                    mass[payoff-fees,n] += w*prob
            continue
        due = ctx.due_request(pub,state,a)
        if due is None:
            choices = [(None,F(1))]
        else:
            p = pub["failure_probability"]
            prediction = oracle.belief(state)@oracle.transitions[len(path)]
            y = prediction@oracle.emissions[due-1]
            choices = [(dict(observation_tick=due,failure=True),F(float(p)))]
            for j in (0,1):
                choices.append((dict(observation_tick=due,observation=j),F(float((1-p)*y[j]))))
        trace[path] = (a,len(choices))
        z = sum(w for _,w in choices)
        require(abs(float(z)-1)<1e-11 and all(w>=0 for _,w in choices),"law")
        for j,(signal,w) in enumerate(choices):
            child = ctx.successor(pub,state,a,signal)
            extra = F(float(child["charges"]-state["charges"]))
            require(extra>=0,"fee")
            live.append((path+(j,),child,prob*w/z,fees+extra))
    result = clean(mass)
    calls = sum(n*p for (r,n),p in result.items())
    require(calls==sum(t[0] for t in occupied.values()),"expected visits")
    def reconstruct(path):
        a,count = trace[path]
        return a,tuple(reconstruct(path+(i,)) for i in range(count))
    return result,occupied,reconstruct(())


def serialize(x):
    return dict(numerator=str(x.numerator),denominator=str(x.denominator))


def delta(old,new):
    return {k:d for k in sorted(set(old)|set(new)) if (d:=new.get(k,0)-old.get(k,0))}


def stream(series,maximum):
    for i,history in enumerate(series):
        world = f"{i:04}"
        before = {}
        require(history[0][0]==0 and history[-1][0]<=maximum,"range")
        last = -1
        for word,after in history+[(maximum+1,{})]:
            require(word>last,"word order")
            changes = delta(before,after)
            yield dict(kind="endpoint",world=world,parameter_word=word,
                       parameter_word_hex=f"{word:016x}",term_count=len(changes))
            for (r,n),p in changes.items():
                yield dict(kind="delta",world=world,parameter_word=word,
                           reward=serialize(r),calls=n,mass_change=serialize(p))
            before,last = after,word
