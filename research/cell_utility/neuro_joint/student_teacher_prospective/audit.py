"""Fixed tariff and whole-period inference. This file also checks the submitted summaries."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from math import factorial
from pathlib import Path

HERE=Path(__file__).parent
UNIT,BOUND,N,D,W,H=9830400,50832*458,4096,48,64,1625
RESERVE=Q(64,10**6)


def check(ok):
    if not ok:
        raise ArithmeticError("inconsistent phase or unit")


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def tariff():
    prices=read("../student_teacher_pilot/price")
    history=read("../student_teacher_suffixbound/price")["options"]["166"]["records"][str(H)]
    tree,extra=Q(prices["tree"]),Q(prices["extra_choice"])
    per_board=Q(145,D*100000)+tree/10
    activation=extra/10
    policy=Q(26,W*100000)+RESERVE/10
    paid=Q(166,100000)+H*(2*per_board+RESERVE/10)
    check(paid==Q(history["charge"]) and Q(history["wire"])==166+H*Q(290,D))
    return per_board,activation,policy,paid


def price(tag,counts,adaptive,clock):
    check(tag in (0,75,90))
    board,extra,policy,past=tariff()
    charged=counts["extra"]
    active=counts["added"]
    check(0<=active<=charged<=N*32)
    if not tag:
        check(active==charged==0)
    hist=past if adaptive else Q(0)
    variable=board*charged+extra*active
    reserve=policy*N if tag else Q(0)
    measured=hist+variable+reserve
    if adaptive:
        measured+=(Q(clock["history"]["control"]["cpu"],D*10**9)-H*RESERVE)/10
    if tag:
        measured+=(Q(clock["future"][str(tag)]["cpu"],D*10**9)-N*RESERVE)/10
    return dict(history=str(hist),variable=str(variable),controller=str(reserve),
                future_report_bytes=145*charged,control_bytes=26*(N//W) if tag else 0,
                cost=str((hist+variable+reserve)/(N*W)),measured_control_cost=str(measured/(N*W)))


def factors(tag,adaptive):
    board,extra,policy,past=tariff()
    fixed=policy if tag else Q(0)
    if adaptive:
        fixed+=past/N
    # A period contains W boards with D targets. Reports are charged per board.
    return Q(1,D*W*UNIT),-board/W,-extra/W,-fixed/W


def worst():
    board,extra,policy,past=tariff()
    return Q(BOUND,2*UNIT)+(32*(board+extra)+policy+past/N)/W


def stats(rows):
    # In order: raw numerator, extra paid boards, extra active boards, constant.
    check(len(rows)==N)
    for a,b,c,z in rows:
        check(all(type(x)==int for x in (a,b,c,z)))
        check(z==1 and 0<=c<=b<=32 and abs(a)<=BOUND*D*c)
    totals=[sum(x[i] for x in rows) for i in range(4)]
    gram=[[sum(x[i]*x[j] for x in rows) for j in range(4)] for i in range(4)]
    return dict(totals=totals,gram=gram)


def bounds(stat,tag,adaptive):
    coeff=factors(tag,adaptive)
    mu=sum(x*y for x,y in zip(stat["totals"],coeff,strict=True))/N
    second=sum(coeff[i]*coeff[j]*stat["gram"][i][j] for i in range(4) for j in range(4))/N
    B=worst()
    check(mu**2<=second<=B*B and sum(Q(7**n,factorial(n)) for n in range(25))>1024)
    penalty=second/(2*B)+14*B/N
    # The two forced choices remain descriptive.
    return dict(net=str(mu),square=str(second),
                interval=[str(mu-penalty),str(mu+penalty)] if adaptive else None)


def frequency(data):
    return [sum(x>0 for x in data),sum(x<0 for x in data),sum(x==0 for x in data)]


def summary(rows,tag,counts,adaptive,clock):
    moments=stats(rows)
    invoice=price(tag,counts,adaptive,clock)
    cert=bounds(moments,tag,adaptive)
    gross=Q(moments["totals"][0],D*W*UNIT*N)
    check(moments["totals"][1:]==[counts["extra"],counts["added"],N])
    check(gross-Q(invoice["cost"])==Q(cert["net"]))
    coeff=factors(tag,adaptive)
    net=[sum(x*v for x,v in zip(r,coeff,strict=True)) for r in rows]
    check(sum(net)/N==Q(cert["net"]) and sum(x*x for x in net)/N==Q(cert["square"]))
    check(max(map(abs,net))<=worst())
    return dict(tag=tag,gross=str(gross),charged=invoice,stats=moments,certificate=cert,
                measured_net=str(gross-Q(invoice["measured_control_cost"])),
                gross_sign=frequency([r[0] for r in rows]),net_sign=frequency(net))


def run():
    selected=read("selection")
    clock=read("select_runtime")
    scored=read("results")
    for name,key in (("selection.json","selection"),("select_runtime.json","clock"),("seed.txt","entropy")):
        check(sha256((HERE/name).read_bytes()).hexdigest()==scored[key])
    check(all(sha256((HERE/name).read_bytes()).hexdigest()==h for name,h in selected["files"].items()))
    check(scored["entropy"]==selected["entropy"])
    check(set(scored["panels"])==set(selected["panels"])=={"low","high","switch"})
    for case,panel in selected["panels"].items():
        observed=scored["panels"][case]
        score=panel["admit"]["total"]
        tag=90 if score>=16705 else 75 if score>=2061 else 0
        check(panel["admit"]["tag"]==tag)
        check(len(panel["batches"])==64 and sum(panel["path_counts"])==N)
        check(sum(panel["admit"]["path_counts"])==sum(panel["admit"]["classes"])==H)
        check(observed["suffix_items"]==panel["totals"]["union"]["changed"]*479)
        for name in ("0","75","90","adaptive"):
            actual=tag if name=="adaptive" else int(name)
            record=observed["cases"][name]
            totals=panel["totals"][str(actual)]
            net=record["periods"]
            check(net["tag"]==actual and sum(net["gross_sign"])==sum(net["net_sign"])==N)
            check(net["charged"]==price(actual,totals,name=="adaptive",clock["panel"][case]))
            check(net["certificate"]==bounds(net["stats"],actual,name=="adaptive"))
            check(net["stats"]["totals"][1:]==[totals["extra"],totals["added"],N])
            check(Q(net["gross"])==Q(net["stats"]["totals"][0],N*W*D*UNIT))
            check(Q(net["gross"])-Q(net["charged"]["cost"])==Q(net["certificate"]["net"]))
            check(Q(net["gross"])-Q(net["charged"]["measured_control_cost"])==Q(net["measured_net"]))
            check(record["up"]+record["down"]<=totals["changed"]<=totals["added"]*D)
            check(record["up"]+record["down"]+record["zero"]==N*D*W)
            check(max(record["triggers"])<=totals["changed"])
            check(max(record["opportunities"])<=458*totals["changed"])
        check(observed["cases"]["adaptive"]["periods"]["stats"]==observed["cases"][str(tag)]["periods"]["stats"])
    return dict(panels=3,periods=3*N,windows=3*N*D*W,amplitude=str(worst()),
                joint_coverage=str(1-Q(6,1024)),observed_histories=3)


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
