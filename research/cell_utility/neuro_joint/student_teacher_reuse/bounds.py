"""Transfer one simultaneous event for the fixed four-bin student, then weaken independence."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json

HERE=Path(__file__).parent
FILES=("PLAN.md","bounds.py","test_bounds.py","../student_teacher_tilt/constants.json",
       "../student_teacher_duo/audit.json","../student_teacher_ambiguous/selection.json",
       "../student_teacher_ambiguous/audit.json","../student_teacher_ambiguous/replay.py",
       "../student_teacher_ambiguous/results.json","../student_teacher_ambiguous/runtime.json",
       "../student_teacher_pilot/price.json","../student_teacher_discrete/results.json")
N,M=64,62
D=10**9
G=10**12
POINTS=(0,10**3,10**4,10**5,5*10**5,10**6,5*10**6,10**7,11*10**6,2*10**7,5*10**7)
KINDS=("hidden","one")
METHODS=("adaptive_110","double_110","single_110","single_100")
MAIN=METHODS[0]


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def check(value):
    if not value:
        raise ArithmeticError("inconsistent proof data")


def read(project,name):
    return json.loads((HERE/f"../student_teacher_{project}/{name}.json").read_bytes())


def outward(lower,upper,scale=G):
    return [int(lower*scale//1),-((-upper*scale)//1)]


def amplitude(name,limit):
    # X includes z>=38. Use absolute D for the entire support, including negative margins.
    allowed=(range(8),range(8,32),range(32,96)) if name=="hidden" else (range(96),)
    return limit*sum(max(abs(Q(2048-55*z,614400)) for z in band) for band in allowed)/len(allowed)


def possible(method,get):
    one=get(method)
    return Q(one["active"][0],G),Q(one["active"][1],G)


def conditional(rho,lo,hi,lower,bound):
    # An independent nominal component has weight at least 1-rho, even given all history.
    survive=(1-rho)**(N-1)
    low=lo*survive
    high=M-(M-hi)*survive
    guaranteed=(1-rho)*lower-rho*bound
    return guaranteed*(low if guaranteed>=0 else high)/N


def copying(rho,lo,hi,lower,bound):
    # Exactly fresh or one-step copy. There is at most one start and one stop.
    survive=(1-rho)**(N-1)
    coefficient=rho*(1-rho**M)/(1-rho) if rho<1 else Q(M)
    return max(-M*bound,lo*survive*lower-2*bound*coefficient)/N


def paired(rho,advantage,lower,bound,copy):
    # The shared path agrees with the nominal path up to the first changed report.
    survive=(1-rho)**(N-1)
    min_active=advantage*survive-M*(1-survive)
    value=min_active*(lower if min_active>=0 else bound)
    if copy:
        factor=rho*(1-rho**M)/(1-rho) if rho<1 else Q(M)
        correction=4*bound*factor
    else:
        # The difference of the two opening indicators belongs to {-1,0,1}.
        correction=2*bound*M*rho
    return max(-M*bound,value-correction)/N


def bracket(guarantee):
    lo,hi=0,D
    check(guarantee(Q(0))>0 and guarantee(Q(1))<=0)
    while lo+1<hi:
        mid=(lo+hi)//2
        if guarantee(Q(mid,D))>0:
            lo=mid
        else:
            hi=mid
    return dict(positive=lo,nonpositive=hi)


def witness():
    # Two states have X in {-1,+1}. The rule opens on observing -1, so on copied
    # boards the advantage reverses. The unconditional law is stationary.
    q=Q(3,4)
    mu=2*q-1
    rate=1-q
    rho=Q(1,2)
    return dict(positive=str(q),opening=str(rate),copy=str(rho),predicted=str(mu*rate),
                realized=str(rate*((1-rho)*mu-rho)))


def series(lo,hi,lower,bound):
    check(0<lo<=hi<=M)
    output={}
    for kind,fn in (("drift",conditional),("copy",copying)):
        evaluate=lambda rho:fn(rho,lo,hi,lower,bound)
        values={p:outward(evaluate(Q(p,D)),evaluate(Q(p,D))) for p in POINTS}
        output[kind]=dict(values=values,last=bracket(evaluate))
    return output


def pricing(row,clock,fees):
    # Estimated marginal work, in CPU seconds and bytes per device window. Neither
    # this approximation nor the switch measurements carry a confidence interval.
    cpu=Q(clock["switch"])
    tree=Q(fees["tree"])
    student=Q(fees["extra_choice"])
    inputs={}
    for side,tag in ((0,"low"),(1,"high")):
        sent=Q(row["sent"][side],G*N)
        active=Q(row["active"][side],G*N)
        total=cpu+tree*sent+student*active
        inputs[tag]=dict(cpu=str(total),payload=str(sent*Q(145,48)),
                         extra_board=str(Q(row["repeat"][side],G*N)))
    return inputs


def contrast(gain,target,reference=None):
    check(gain>0)
    output={}
    for key,v in target["high"].items():
        cost=Q(v)-(Q(reference["low"][key]) if reference else Q(0))
        output[key]=dict(added=str(cost),one_cost_cap=str(gain/cost) if cost>0 else None)
    return output


def run():
    files=identity()
    stats=read("duo","audit")
    source=read("ambiguous","selection")
    verification=read("ambiguous","audit")
    check(verification["selection"]==files["../student_teacher_ambiguous/selection.json"])
    check(source["grid"]==G and source["main"]==11*10**7)
    archive=read("ambiguous","results")
    clock=read("ambiguous","runtime")
    fees=read("pilot","price")
    limit=read("tilt","constants")["rest"]
    check(limit==458)
    results={}
    for name in KINDS:
        lower=Q(stats[name]["base_lower"])
        check(stats[name]["passed"] and stats[name]["panels"]==6144 and lower>0)
        bound=amplitude(name,limit)
        def get(method):
            group,tag=method.split("_")
            table=source["levels"][str(int(tag)*10**6)]["tiers"][group]["pick"]
            check(table["feasible"] and table["rule"][0][0]>=2)
            return table["laws"][name]
        clocks=clock["prices"][name]
        estimates={tag:pricing(get(tag),clocks[tag],fees) for tag in METHODS}
        risks={}
        for tag in METHODS:
            lo,hi=possible(tag,get)
            risks[tag]=series(lo,hi,lower,bound)
        active=possible(MAIN,get)[0]
        stable={}
        for tag in ("local",*METHODS[1:]):
            prior=possible(tag,get)[1] if tag!="local" else Q(0)
            delta=active-prior
            check(delta>0)
            benefit=lower*delta/N
            paired_caps={}
            for copy in (False,True):
                evaluate=lambda rho:paired(rho,delta,lower,bound,copy)
                if tag!="local":
                    paired_caps["copy" if copy else "drift"]=bracket(evaluate)
            pair=archive["results"][name]["pairs"][MAIN+"__"+tag]
            stable[tag]=dict(additional_active=str(delta),expected_lower=str(benefit),
                             paired_positive=paired_caps,observed=pair["delta"],
                             prices=contrast(benefit,estimates[MAIN],estimates.get(tag)))
        results[name]=dict(amplitude=str(bound),lower=str(lower),estimates=estimates,
                           stress=risks,paired=stable)
    check(files==identity())
    return dict(files=files,scale=G,denominator=D,results=results,example=witness(),
                cold=dict(table=archive["packet"],previous=read("discrete","results")["packet"]))


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
