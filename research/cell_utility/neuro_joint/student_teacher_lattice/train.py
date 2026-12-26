"""Calibrate without observing any input stream, then replay the same exposed panels."""
from collections import Counter
import json
from pathlib import Path
import sys

from . import enclose as b

s,l,x,p,check,np = b.s,b.l,b.x,b.p,b.check,b.np
prev,q,t,m = s.a.prev,p.q,p.t,p.m
tr,HERE = prev.tr,s.HERE
FILES = ("PLAN.md","__init__.py","scale.py","enclose.py","solve.cc","test_enclose.py",
         "train.py","evaluate.py","test_replay.py","../student_teacher_tail/refine.py",
         "../student_teacher_stopping/selection.json","../student_teacher_stopping/results.json",
         "../student_teacher_stopping/train.py","../student_teacher_stopping/evaluate.py")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def sources():
    selection = json.loads((l.HERE/"selection.json").read_bytes())
    check(selection["files"]==tr.identity())
    score = json.loads((l.HERE/"results.json").read_bytes())
    check(score["selection"]==x.digest((l.HERE/"selection.json").read_bytes()))
    return selection,score,tr.sources()


def prepare(fn,reference):
    clocks = {v:Counter() for v in s.OPTIONS}
    clocks["search"] = Counter()
    data,plans = {},{}
    for j,rate in enumerate(x.RATES):
        start = x.source.timestamp()
        options = s.options(rate)
        clocks["search"].update(p.interval(start))
        for form in p.FORMS:
            source = reference["methods"][form][j]
            check(source["rate"]==rate)
            family = f"{form}_{rate}"
            records = {}
            for kind,item in options.items():
                start = x.source.timestamp()
                old = source["full"] if kind==s.COARSE else None
                records[kind],plan = b.calibrate(fn,item,source["cutoff"],old)
                clocks[kind].update(p.interval(start))
                plans[f"{family}_{kind}"] = plan
            data[family] = dict(versions=records,intersection=b.intersection(records))
    return data,plans,clocks


def decide(plan,codes):
    check(codes.shape==(m.P,s.N))
    steps,cuts,price = plan
    scores = steps[codes].cumsum(axis=1,dtype=np.int64)
    flags = scores+cuts[s.N:0:-1]>=price
    stops = np.where(flags.any(axis=1),1+flags.argmax(axis=1),0)
    check((stops<m.N).all())
    return dict(first=stops.tolist(),flags=x.digest(np.packbits(flags).tobytes()))


def replay(plans,codes,previous):
    data = {}
    for name,plan in plans.items():
        result = decide(plan,codes[:,:s.N])
        form,rate,kind = name.split("_")
        if kind==s.COARSE:
            row = previous[f"{form}_first_{rate}"]
            check(row["first"]==result["first"] and row["flags"]==result["flags"])
        data[name] = result
    return data


def tapes(archive,trial,cache=None):
    # Optional local cache consists solely of the already simulated public codes.
    # Validate every panel against the original input commitment before use.
    old = cache is not None and cache.exists()
    size = m.P*m.N
    if old:
        stream = cache.read_bytes()
        check(len(stream)==len(t.CONDITIONS)*t.PANELS*size)
    else:
        certificate,lookup = x.source.cert.build()
        check(json.loads(json.dumps(certificate))==json.loads((x.source.HERE/"certificate.json").read_bytes()))
        stream = bytearray()
    index = 0
    for category in t.CONDITIONS:
        for j,session in enumerate(archive["panels"][category]):
            if old:
                raw = stream[index:index+size]
            else:
                raw,binding = q.source(trial,category,j,lookup)
                check(binding==session["binding"])
                stream.extend(raw)
            check(x.digest(raw)==session["selected"]["input"])
            index += size
            yield category,j,m.r.project(raw)
    check(len(stream)==index)
    if cache is not None and not old:
        with cache.open("xb") as fp:
            fp.write(stream)


def run(cache=None):
    files = identity()
    start = x.source.timestamp()
    reference,_,(trial,_,archive) = sources()
    clocks = dict(cached=cache is not None and cache.exists())
    noted = x.source.timestamp()
    with b.library() as (fn,compiler):
        clocks["build"] = p.interval(noted)
        data,plans,clocks["calibrate"] = prepare(fn,reference)
    panels = {category:[] for category in t.CONDITIONS}
    meter = Counter()
    noted = x.source.timestamp()
    for category,j,codes in tapes(archive,trial,cache):
        t0 = x.source.timestamp()
        decisions = replay(plans,codes,reference["panels"][category][j])
        meter.update(p.interval(t0))
        panels[category].append(decisions)
    clocks["source_and_replay"] = p.interval(noted)
    clocks["decisions"] = meter
    check(all(len(rows)==t.PANELS for rows in panels.values()) and identity()==files)
    clocks["all"] = p.interval(start)
    return dict(files=files,compiler=compiler,calibration=data,panels=panels),clocks


if __name__=="__main__":
    report,clock = run(Path(sys.argv[2]) if len(sys.argv)>2 else None)
    with Path(sys.argv[1]).open("x") as fp:
        print(json.dumps(clock,indent=2,sort_keys=True),file=fp)
    print(json.dumps(report,indent=2,sort_keys=True))
