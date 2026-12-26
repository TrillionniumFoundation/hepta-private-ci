"""Project an arbitrary bank member's visible history onto the mandatory prefix."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path

from ..student_teacher_anytime import audit as bank

a,check,o = bank.a,bank.check,bank.o
HERE = Path(__file__).parent
FILES = ("PLAN.md","project.py","test_project.py","../student_teacher_anytime/online.py",
         "../student_teacher_anytime/audit.py","../student_teacher_anytime/certificate.json",
         "../student_teacher_owner/power.py","../student_teacher_passive/likelihood.py")
PRE,POST = a.PRE,a.POST
FIRST = "first_read"
SILENT = 117
MASS = bank.MASS
ORDERS = (F(1,2),F(1,3),F(1,6))
MODES = FIRST,PRE,POST


def identity():
    return {name:sha256((HERE/name).read_bytes()).hexdigest() for name in FILES}


def project(frame,mode,observing,feedback):
    check(mode in MODES and observing and (mode!=POST or feedback))
    check((mode==POST and frame.success in (0,1)) or (mode!=POST and frame.success is None))
    reads = 0
    cue = False
    for kind,payload in frame.moves:
        if kind!=a.s.z.READ:
            continue
        reads += 1
        cue |= bool(payload[4] or payload[5])
        if mode==FIRST:
            return "C" if cue else "S1"
        if payload[1]==frame.before:
            if cue:
                return "C"
            if mode==POST and frame.success and frame.choice==(1<<(reads-1)):
                return "B"
            return f"S{reads}"
    raise ArithmeticError("teacher stopped before the mandated prefix")


def expected(world,mode):
    k = next(j for j,row in enumerate(world.observed) if row[1]==world.before)
    end = 1 if mode==FIRST else k+1
    if any(row[4] or row[5] for row in world.observed[:end]):
        return "C"
    if mode==POST and world.truth==1<<k:
        return "B"
    return f"S{end}"


def letters(mode):
    if mode==FIRST:
        return ("S1","C")
    return (("B",) if mode==POST else ())+("S3","S2","S1","C")


def likelihood(role,mode):
    if role=="C":
        return None
    if role=="B":
        return F(0)
    if mode==FIRST:
        return F(3,8)
    return F(1,2**(int(role[-1])+int(mode==PRE)))


def probabilities(q,mode,sizes=(1,1,1,1)):
    check(mode in MODES and 0<=q<=1)
    if mode==FIRST:
        no = q+(1-q)*F(3,4*2**sizes[0])
        return no,1-no
    vals = {"B":q/2 if mode==POST else F(0)}
    for m,freq in enumerate(ORDERS,1):
        blank = F(1,2**(1+sum(sizes[:m])))
        vals[f"S{m}"] = freq*((q/2 if mode==POST else q)+(1-q)*blank)
    vals["C"] = 1-sum(vals.values())
    return tuple(vals[key] for key in letters(mode))


def measure(lookup,mode):
    tags = {world:expected(world,mode) for world in lookup}
    counts = defaultdict(Counter)
    for world,tag in tags.items():
        if world.kind=="blind":
            counts[None][tag] += o.law.weights(world,(1,)*4)
        else:
            for sizes in bank.SIZES:
                counts[sizes][tag] += o.law.weights(world,sizes)
    support = letters(mode)
    fixed = (1,1,1,1)
    check(len(counts)==82)
    for param,hist in counts.items():
        cond = F(param is None)
        table = probabilities(cond,mode,param or fixed)
        check(hist.total()==MASS and tuple(F(hist[code],MASS) for code in support)==table)
        if not cond:
            # Every nonexclusive color cell shrinks as additional goods are included.
            check(all(hist[k]<=counts[fixed][k] for k in support if k!="C"))
    blind,color = [probabilities(q,mode) for q in map(F,(1,0))]
    steps = [a.factor(likelihood(code,mode)) for code in support]
    m = sum(x*f for x,f in zip(blind,steps,strict=True))
    n = sum(x*f for x,f in zip(color,steps,strict=True))
    check(m>=n and a.Q0*m+(1-a.Q0)*n==1)
    return dict(order=support,blind=list(map(str,blind)),color=list(map(str,color)),
                blind_moment=str(m),max_color_moment=str(n),evidence=list(map(str,steps)))


def verify_bank(lookup):
    mismatch = Counter()
    witnesses = {}
    paths = {mode:set() for mode in bank.MODES}
    starts = Counter()
    blind_checks = 0
    calls = 0
    for world,scores in lookup.items():
        wanted = {mode:expected(world,mode) for mode in MODES}
        k = next(j for j,row in enumerate(world.observed) if row[1]==world.before)
        starts[k+1] += 1
        for teacher in range(bank.N):
            (prefix,full),bill = bank.execute(world,teacher)
            calls += 1
            ok,reads,query,item = bill
            check(100*ok-2*reads-query-item==scores[teacher])
            if world.kind=="blind":
                check(prefix.choice==1<<k)
                blind_checks += 1
            for mode in MODES:
                trace = full if mode==POST else prefix
                value = project(trace,mode,True,mode==POST)
                if value!=wanted[mode]:
                    mismatch[mode] += 1
                    witnesses.setdefault(mode,dict(source=teacher,position=k+1))
            if teacher==SILENT:
                for mode,path in zip(bank.MODES,(prefix,full),strict=True):
                    paths[mode].add(path)
                    label = wanted[mode]
                    if label!="C":
                        check(reads==k+1 and query==item==0 and path.choice==1<<k)
                    index = a.classify(path,mode,True,mode==POST)
                    check(a.RATIOS[index]==likelihood(label,mode))
    return dict(events=calls,first=dict(starts),blind_choices=blind_checks,
                distinct_silent={m:len(h) for m,h in paths.items()},
                differences={m:mismatch[m] for m in MODES},witness=witnesses)


def run():
    files = identity()
    lookup = o.law.Population().lookup
    result = verify_bank(lookup)
    check(files==identity())
    return dict(files=files,bank=result,passed=not any(result["differences"].values()),
                vertices=len(bank.SIZES),channels={mode:measure(lookup,mode) for mode in MODES})


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
