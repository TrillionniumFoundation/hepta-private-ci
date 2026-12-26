"""Compare next-intent prediction separately from finite horizon switching on the same previous tapes."""
from fractions import Fraction as Q
import json

from . import predict as q

t,c,m,p,k,check = q.t,q.c,q.m,q.p,q.k,q.check
old = m.old
P = m.P


def prediction(values,rates,oracle):
    check(len(values)==len(rates) and len(values)%P==0)
    truth = [Q(rate,256) for rate in rates]
    forecast = [Q(v,k.SCALE) for v in values]
    noise = old.mean([v*(1-v) for v in truth])
    loss = [(a-b)**2 for a,b in zip(forecast,truth,strict=True)]
    result = dict(noise=str(noise),squared=str(old.mean(loss)),brier=str(noise+old.mean(loss)))
    if oracle is not None:
        target = [Q(v,k.SCALE) for v in oracle]
        regret = old.mean([(a-b)**2 for a,b in zip(forecast,target,strict=True)])
        optimum = old.mean([v*(1-v) for v in target])
        result.update(posterior_brier=str(optimum+regret),posterior_regret=str(regret))
    return result


def effects(stops,gains):
    check(len(stops)==len(gains) and len(stops)%P==0)
    outcomes = list(zip(*(old.outcomes(pos,gain) for pos,gain in zip(stops,gains,strict=True)),strict=True))
    data = dict(within=str(old.mean(outcomes[0])),future=str(old.mean(outcomes[1])),
                drift=str(old.mean(outcomes[2])),drift_losses=sum(u<0 for u in outcomes[2]),
                extreme=str(old.mean(outcomes[3])),changed=sum(pos>0 for pos in stops),
                errors=sum(v>0 and g<=0 for v,g in zip(stops,gains,strict=True)))
    return data,list(outcomes[0])


def integrate(trial,name,panels,source):
    check(len(panels)==len(source)==t.PANELS)
    rates,gains = [],[]
    fixed = {kind:[] for kind in m.r.FIXED}
    for index,session in enumerate(source):
        profiles,order = t.setup(trial,name,index)
        check(session["binding"]==t.digest(profiles,order))
        rates.extend(v for v,_ in profiles)
        gains.extend(old.gain(*pair) for pair in profiles)
        for kind in fixed:
            fixed[kind].extend(session["selected"]["records"][kind]["first"])
    baseline = {key:effects(stops,gains) for key,stops in fixed.items()}
    best = max(baseline,key=lambda key:Q(baseline[key][0]["within"]))
    reference,pay = baseline[best]
    def flattened(kind):
        return [v for session in panels for v in session["variants"][kind]["prediction"]]
    oracle = None if name==t.SIZES else flattened(name)
    results = {}
    scores = {}
    for kind in q.MODELS:
        report = prediction(flattened(kind),rates,oracle)
        report["sent"] = 0 if kind=="independent" else (P-1)*2
        scores[kind] = {}
        for strategy in q.STRATEGIES:
            stops = [v for session in panels for v in session["variants"][kind][strategy]["first"]]
            row,individual = effects(stops,gains)
            row["paired"] = old.comparison(individual,pay,report["sent"])
            report[strategy] = row
            scores[kind][strategy] = individual
        results[kind] = report
    comparisons = {strategy:old.comparison(scores["fast"][strategy],scores["combined"][strategy],0)
                   for strategy in q.STRATEGIES}
    prior = {}
    for variant in ("combined","fast"):
        posterior = list(zip(*(session[variant] for session in panels),strict=True))
        prior[variant] = [str(Q(sum(values),k.SCALE*t.PANELS)) for values in posterior]
    return dict(models=results,best=best,reference=reference,fast_vs_combined=comparisons,
                structure_probabilities=prior,users=len(rates),matched=None if oracle is None else name)


def run():
    raw = (q.HERE/"selection.json").read_bytes()
    selection = json.loads(raw)
    check(q.identity()==selection["files"])
    archive = json.loads((t.HERE/"selection.json").read_bytes())
    trial,seed = t.seed()
    check(archive["files"]==t.identity() and archive["seed"]==seed)
    reports = {name:integrate(trial,name,selection["panels"][name],archive["panels"][name]) for name in t.CONDITIONS}
    check(raw==(q.HERE/"selection.json").read_bytes() and selection["files"]==q.identity())
    return dict(selection=q.x.digest(raw),classes=reports,logical_sends=len(reports)*t.PANELS*P*(P-1))


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
