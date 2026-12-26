"""Transfer pre-existing H/O mean evidence to the marginal score of one retry."""
from hashlib import sha256
from fractions import Fraction as Q
from pathlib import Path
import json
import sys

from . import moments as m
from ..student_teacher_recovery import verify as retry
from ..student_teacher_lag import replay as lag

HERE=Path(__file__).parent
G,check,r,b,t=m.G,m.check,m.r,lag.b,lag.t
H,O,I,S=m.KINDS
FIELDS=("pilot","verify","extra","wait","before","after","active","sent")
COLUMNS=("cut","entry",*FIELDS,"given_before","given_after","given_sent","support_only","profile",
         "lower","bad_required","payload_high","cpu_high","byte_limit","second_limit")
FILES=("PLAN.md","__init__.py","moments.py","test_moments.py","report.py","test_report.py",
       "../student_teacher_continuation/selection.json","../student_teacher_continuation/audit.json",
       "../student_teacher_recovery/selection.json","../student_teacher_recovery/audit.json",
       "../student_teacher_recovery/verify.py","../student_teacher_lag/verify.py",
       "../student_teacher_duo/audit.json","../student_teacher_pilot/price.json",
       "../student_teacher_tilt/constants.json","../student_teacher_exchange/evaluate.py",
       "../student_teacher_predictable/evaluate.py")


def identity():
    return {x:sha256((HERE/x).read_bytes()).hexdigest() for x in FILES}


def evidence():
    proof=b.read("duo","audit")
    constants=b.read("tilt","constants")
    limit=constants["rest"]
    check(limit==458 and all(x["attained_left"]<=limit for x in constants["arms"]))
    check(all(proof[g]["passed"] and proof[g]["panels"]==6144 for g in (H,O)))
    values=lag.r.e.gain_table()
    raw=[Q(int(p),lag.r.e.UNIT) for p in values]
    check(all(raw[z]==Q(2048-55*z,614400) for z in range(96)))
    negative=Q(constants["limits"]["M"])
    bands=((0,8),(8,32),(32,96))
    views={name:{tag:Q(proof[tag]["base_lower"]) for tag in (H,O)}
           for name in ("support_only","profile","lower")}
    for label,k in ((I,1),(S,3)):
        def weight(fn):
            return sum(fn(raw[96*i+z])/(3*k*(hi-lo)) for lo,hi in bands for i in range(k) for z in range(lo,hi))
        check(weight(lambda x:Q(1))==1)
        views["support_only"][label]=-limit*max(map(abs,raw[:96*k]))
        views["profile"][label]=-limit*weight(abs)
        views["lower"][label]=-limit*weight(lambda x:max(x,Q(0)))-negative if k==1 else views["profile"][label]
        check(views["support_only"][label]<=views["profile"][label]<=views["lower"][label]<0)
    return views


def picks():
    exact=b.read("continuation","selection")
    check(not exact["uncertain"] and exact["grid"]==G)
    for name in ("continuation","recovery"):
        prefix=f"../student_teacher_{name}/selection.json"
        check(b.read(name,"audit")["selection"]==sha256((HERE/prefix).read_bytes()).hexdigest())
    output={}
    for scheme in ("binned","exact"):
        data=exact["tables"][scheme]
        for mode in r.MODES:
            who=data["ranks"][mode]["main"]
            value=data["picks"][who]
            key=mode if mode==r.REJECTED else scheme
            check(key not in output or value==output[key])
            output[key]=value
    return output


def floor(x):
    return int((x*G)//1)


def ceil(x):
    return -floor(-x)


def lower(price,first,last,stats):
    score=Q(0)
    for part,kind in (("before",first),("after",last)):
        slope=price[kind]
        score+=slope*Q(stats[part][int(slope<0)],G)
    return score/64


def limits(known,unknown,stable):
    # For an adverse source with unknown lower mean <=0. A positive value is
    # sufficient when no good-source occupancy remains.
    if unknown[1]==0:
        return None
    return ceil(-stable*Q(known[0],unknown[1]))


def entry(cut,first,last,stats,proof,fees):
    full=stats["added"]
    given=stats["conditional"]
    reports=Q(full["sent"][1],G*64)
    uses=Q(full["active"][1],G*64)
    wire=reports*Q(145,48)
    cpu=reports*Q(fees["tree"])+uses*Q(fees["extra_choice"])
    good=(first if first in (H,O) else last)
    good_count,bad_count=(full["before"],full["after"]) if first==good else (full["after"],full["before"])
    condition=limits(good_count,bad_count,proof["lower"][good])
    gains=[lower(proof[k],first,last,full) for k in ("support_only","profile","lower")]
    check(gains[0]<=gains[1]<=gains[2])
    benefit=gains[-1]
    levels=[floor(benefit/x) if benefit>0 and x>0 else None for x in (wire,cpu)]
    record=[cut,stats["eligible"],*[full[k] for k in FIELDS],
            *[given[k] for k in ("before","after","sent")],*map(floor,gains),condition,
            ceil(wire),ceil(cpu),*levels]
    check(len(record)==len(COLUMNS))
    return record


def repeated(item,table,moves,totals):
    result={}
    for name,row in zip(m.KINDS,totals,strict=True):
        active=charged=chance=0
        support=0
        for j in moves:
            use,paid=retry.repeated(item["first"],j,table,item["life"]["cap"],64)
            eligible=not use or item["mode"]=="retired" and paid<=32
            if not eligible:
                continue
            extra,bill=retry.repeated(item["second"],j,table,r.CAP,32)
            support+=int(extra>0)
            count=row[j+m.R]
            chance+=count
            active+=extra*count
            charged+=bill*count
        def span(w,limit):
            if not w:
                return [0,0]
            return m.f.span((max(0,Q(w,m.T)-limit*m.E),min(limit,Q(w,m.T)+limit*m.E)))
        result[name]=dict(steps=support,eligible=span(chance,1),active=span(active,32),sent=span(charged,32))
    return result


def counterexample():
    # An abstract two-state source. Retry only when the last observed sign was
    # negative. With a fresh independent score the conditional mean is 1/2.
    p=Q(1,4)
    return dict(miss=str(p),mean=str(1-2*p),fresh=str(p*(1-2*p)),all_copied=str(-p))


def run(raw,packet):
    stamp=t.start()
    files=identity()
    settings=picks()
    proof=evidence()
    fees=b.read("pilot","price")
    table,totals,moves,rows=m.audit.read(raw,packet)
    check(all({j-m.R for j,x in enumerate(row) if x}==moves for row in totals))
    changes=m.Changes(table,totals,rows)
    clock=dict(prepare=t.elapsed(stamp),methods={})
    output={}
    for key,item in settings.items():
        start=t.start()
        records={}
        for old in range(4):
            for new in range(4):
                if (old<2)==(new<2):
                    continue
                first,last=m.KINDS[old],m.KINDS[new]
                record=[]
                for cut in range(65):
                    state=changes.integral(item,old,new,cut)
                    row=entry(cut,first,last,state,proof,fees)
                    record.append(row)
                positive=[row[0] for row in record if row[COLUMNS.index("lower")]>0]
                check(len({str(row[1]) for row in record[32:]})==1)
                check(len({str(row[10:13]) for row in record[:33]})==1)
                records[first+"_to_"+last]=dict(positive=positive,rows=record)
        output[key]=dict(key=item["key"],cap=item["life"]["cap"],bytes=3+7*item["m2"],
                         records=records,copied=repeated(item,table,moves,totals))
        clock["methods"][key]=t.elapsed(start)
        print(key,item["key"],item["life"]["cap"],file=sys.stderr,flush=True)
    check(files==identity())
    info={group:{k:str(v) for k,v in z.items()} for group,z in proof.items()}
    clock["total"]=t.elapsed(stamp)
    return dict(files=files,grid=G,columns=COLUMNS,proof=info,methods=output,witness=counterexample()),clock


if __name__=="__main__":
    result,clock=run(*(Path(v).read_bytes() for v in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,sort_keys=True,indent=2),file=out)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
