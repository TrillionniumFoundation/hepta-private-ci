"""Select before any suffix is sampled. Only publish aggregates and replay digests."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import policies as u

g,b,p,k,q,t,m,np,check,x = u.g,u.b,u.p,u.k,u.q,u.t,u.m,u.np,u.check,u.x
HERE = g.HERE
WIDTH = len(u.METHODS)+len(u.MODES)
PANEL_BYTES = m.P*WIDTH*2
FILES = ("projection.json","policies.py","test_policy.py","train.py","test_train.py",
         "evaluate.py","test_evaluate.py","../student_teacher_response/selection.json",
         "../student_teacher_response/train.py","../student_teacher_response/policy.py",
         "../student_teacher_response/curve.py","../student_teacher_structure/kernel.py",
         "../student_teacher_empirical/mixture.py")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def sources():
    projection = json.loads((HERE/"projection.json").read_bytes())
    check(projection["files"]==g.identity())
    previous = json.loads((u.a.HERE/"selection.json").read_bytes())
    check(previous["files"]==g.r.identity())
    return projection,previous,g.r.sources()


def old_panels(path,tables,fn,old,earlier,structure,archive):
    # Optional compatibility check on exposed panels. Every input must match its prior digest.
    data = path.read_bytes()
    size = m.N*m.P
    check(len(data)==len(t.CONDITIONS)*t.PANELS*size)
    index = 0
    for name in t.CONDITIONS:
        for j,session in enumerate(archive["panels"][name]):
            raw = data[index:index+size]
            index += size
            check(x.digest(raw)==session["selected"]["input"])
            codes = m.r.project(raw)
            chosen,_ = u.select(tables,fn,codes[:,:m.B])
            outputs,_ = u.finish(tables.policy,chosen,codes)
            policy = old["panels"][name][j]["records"]
            near = earlier["panels"][name][j]
            structure_record = structure["panels"][name][j]
            refs = (policy[b.PEER],policy[b.SOLO],near[g.prev.prev.SHARE],near[g.prev.prev.SOLO],
                    near[g.prev.prev.ANCHOR],session["selected"]["records"][u.FIXED],
                    structure_record["variants"]["fast"]["half"])
            for z,row in enumerate(refs):
                check(outputs[:,z].tolist()==row["first"])
                if z<len(u.MODES):
                    check(outputs[:,len(u.METHODS)+z].tolist()==[i+1 for i in row["arms"]])
    check(index==len(data))
    u.relative.cache_clear()
    return len(data)


def panel(draw,law,seed,category,index,table,fn):
    start = x.source.timestamp()
    population = g.profiles(seed,category,index)
    actor = g.initial(seed,category,index)
    known,current = g.draw(draw,law,seed,category,index,population,actor,g.PREFIX)
    before = p.interval(start)
    choice,timing = u.select(table,fn,known)
    timing["first_draw"] = before
    start = x.source.timestamp()
    continuation,_ = g.draw(draw,law,seed,category,index,population,current,g.CONTINUE)
    codes = np.concatenate((known,continuation),axis=1)
    timing["remaining_draw"] = p.interval(start)
    result,extra = u.finish(table.policy,choice,codes)
    timing.update(extra)
    check(result.shape==(m.P,WIDTH) and result.nbytes==PANEL_BYTES)
    return codes,result,timing


def run(stream,exposed=None):
    files = identity()
    start = x.source.timestamp()
    projection,previous,(earlier,_,(_,structure,archive)) = sources()
    seed,commit = g.seed()
    law = g.tables(projection)
    check(x.digest(law[1].astype("<u8").tobytes())==projection["cumulative"])
    noted = x.source.timestamp()
    times = {}
    records = {}
    complete = sha256()
    with g.library() as (draw,cc), u.a.library() as (compute,response_cc), k.library() as (fn,prior_cc), b.c.library() as (dll,risk_cc):
        check(cc==projection["compiler"] and response_cc==previous["compiler"])
        check(prior_cc==structure["compiler"] and risk_cc==earlier["compiler"])
        check(g.endpoints(draw,law)==projection["endpoints"])
        times["build"] = p.interval(noted)
        table,report,times["prepare"] = b.prepare(dll,compute,earlier)
        check(report==previous["profiles"])
        if exposed is not None:
            noted = x.source.timestamp()
            times["exposed_events"] = old_panels(exposed,table,fn,previous,earlier,structure,archive)
            times["old_audit"] = p.interval(noted)
        for category,count in g.PANEL.items():
            u.relative.cache_clear()
            costs = {}
            codes,chosen = sha256(),sha256()
            noted = x.source.timestamp()
            for j in range(count):
                data,result,phases = panel(draw,law,seed,category,j,table,fn)
                raw = result.tobytes()
                stream.write(raw)
                codes.update(data.tobytes())
                chosen.update(raw)
                complete.update(raw)
                for key,clock in phases.items():
                    costs.setdefault(key,Counter()).update(clock)
                if (j+1)%256==0:
                    print(category,j+1,count,round(p.interval(noted)["wall"]*1e-9,2),file=sys.stderr,flush=True)
            info = u.relative.cache_info()
            times[category] = dict(total=p.interval(noted),phases=costs,cache_rows=info.currsize,
                                   cache_hits=info.hits,cache_bytes=info.currsize*96*np.dtype(k.F).itemsize)
            records[category] = dict(panels=count,devices=count*m.P,events=count*m.P*m.N,observations=codes.hexdigest(),
                                     choices=chosen.hexdigest(),bytes=PANEL_BYTES*count)
    check(files==identity() and g.seed()[1]==commit)
    times["all"] = p.interval(start)
    return dict(files=files,seed=commit,projection=projection["cumulative"],numpy=np.__version__,
                choices=complete.hexdigest(),columns=(*u.METHODS,*u.MODES),conditions=records),times


if __name__=="__main__":
    with Path(sys.argv[2]).open("xb") as stream:
        result,clock = run(stream,Path(sys.argv[3]) if len(sys.argv)>3 else None)
    with Path(sys.argv[1]).open("x") as target:
        print(json.dumps(clock,indent=2,sort_keys=True),file=target)
    print(json.dumps(result,indent=2,sort_keys=True))
