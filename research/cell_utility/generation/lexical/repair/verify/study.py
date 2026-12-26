"""Same committed simulator, deterministic user, and action dictionary."""
import json
from pathlib import Path
import sys
from time import process_time_ns as clock

from ....data import require
from .. import fit
from ..queries.audit import protected,reply,run
from ..queries.policy import inspect_group,OPS,CENTER
from ..simulator import Local,inventory

HERE = Path(__file__).resolve().parent
ORDER = (0,1,2,4)
MODES = ("last","every","writes")


def protocol(model,mode):
    """No simulator access. Each question consumes exactly one explicit answer."""
    require(mode in MODES,"verification policy")
    for g in ORDER:
        response = yield "ask",g
        actions = inspect_group(model,g,response)
        for a in actions:
            yield "execute",a
        if g==ORDER[-1] or mode=="every" or (mode=="writes" and actions):
            if (yield "verify",None):
                return True
    # With perfect compliance, the only remaining issue has one fixed remedy.
    for a in OPS[CENTER]:
        yield "execute",a
    return (yield "verify",None)


def replay(initial,model,mode,standard,reference):
    user = initial.copy()
    frame = protected(user)
    account = user.world.tools.db.model_dump()
    stream = protocol(model,mode)
    response = None
    actions = []
    questions = checks = 0
    while True:
        try:
            name,index = stream.send(response)
        except StopIteration as stop:
            declared = stop.value
            break
        if name=="ask":
            response = reply(user,index)
            questions += 1
        elif name=="execute":
            user.request(index)
            actions.append(index)
            response = None
        else:
            require(name=="verify","purpose")
            response = user.available()
            checks += 1
        require(protected(user)==frame and user.world.tools.db.model_dump()==account,
                "unexpected field change")
    passed = user.terminal()
    require(user.world.tools.db.model_dump()==account and
            user.world.user_tools.db==reference.world.user_tools.db,"full terminal match")
    require(tuple(actions)==standard.first and passed==declared,"operation sequence or answer")
    return questions,len(actions),checks,passed


def panel(users,model):
    data = {m:[] for m in MODES}
    standard = []
    for user in users:
        row,reference = run(user,model)
        require(row.passed and row.checks==1 and row.questions==5,"strict baseline")
        standard.append(row)
        for mode in MODES:
            data[mode].append(replay(user,model,mode,row,reference))
    records = {}
    for mode,items in data.items():
        q,w,v,p = (sum(col) for col in zip(*items))
        totals = [i+j+k for i,j,k,_ in items]
        saved = [b.calls-c for b,c in zip(standard,totals)]
        records[mode] = dict(passed=p,reads=q,writes=w,checks=v,calls=sum(totals),
                             less=sum(d>0 for d in saved),same=saved.count(0),
                             more=sum(d<0 for d in saved),net_saved=sum(saved),
                             worst=max(totals),mean=sum(totals)/len(standard),
                             sequence_equal=len(items),state_equal=len(items))
    return dict(n=len(standard),last_fault=sum(7 in b.first for b in standard),
                strict_calls=sum(b.calls for b in standard),strict_worst=max(b.calls for b in standard),
                strict_writes=sum(b.writes for b in standard),models=records)


def study(repo,phase):
    require(phase in ("train","score"),"phase")
    start = clock()
    frozen,_,(lib,held,models) = fit.prepare(repo)
    require(frozen==json.loads((HERE.parent/"lock.json").read_text()),"source model")
    roster,_ = fit.sources(repo)
    cases,_ = inventory(repo,roster)
    times = dict(rebuild_ns=clock()-start)
    start = clock()
    train = panel([Local(lib,r) for r in cases["train"]],models["stump"])
    locked = dict(digest=frozen["summary"]["digest"],training=train)
    times["training_ns"] = clock()-start
    if phase=="train":
        return locked,times
    require(locked==json.loads((HERE/"lock.json").read_text()),"training summary")
    start = clock()
    result = panel([Local(lib,r) for r in held["four"]+held["many"]],models["stump"])
    previous = json.loads((HERE.parent/"queries/results.json").read_text())["strict_reference"]
    require((result["strict_calls"],result["strict_worst"],result["strict_writes"])==
            (previous["requests"],previous["worst"],previous["writes"]),"prior accounting")
    times["replay_ns"] = clock()-start
    return result,times


if __name__=="__main__":
    results,timing = study(Path(sys.argv[1]),sys.argv[2])
    print(json.dumps(timing,sort_keys=True,indent=2),file=sys.stderr)
    fit.emit(results)
