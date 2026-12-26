"""Three processes: project the user and simulator inputs, run without targets, then score."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256

from project_cases import encode
from sense_prepare import put
from tele_fit import *
from tele_read import Snapshot


def groups(repo,phase):
    check(phase in {"B","C","dev"},"phase")
    tasks,parts = load(repo,"telecom")
    split = json.loads(Snapshot(repo).data("split_tasks.json"))
    keys = set(map(str,split["full"]))
    check(len(keys)==len(split["full"])==2285 and keys==tasks.keys(),"full split")
    fresh = sorted(keys-set(map(str,split["base"])),key=lambda k:sha256(
               ("hepta-tele-observe-v1|"+k).encode()).digest())
    check(len(fresh)==2171 and not set(fresh)&set(sum(parts.values(),[])),"reserved")
    use = dict(B=fresh[:543],C=fresh[543:],dev=parts["C"])
    return tasks,parts["A"],use[phase]


def bind(phase):
    names = ["TELE_PLAN.md","tele_A.json","tele_driver.py","tele_score.py"]
    if phase=="C":
        names.extend(["tele_B.json","tele_input_B.json","tele_run_B.json"])
    return {k:digest(HERE/k) for k in names}


def extract(repo,phase,file):
    tasks,train,keys = groups(repo,phase)
    model = read("tele_A.json")
    check(model["code"]==sources() and model["plan"]==PLAN,"training code")
    check(model["ids"]==pin(dump(train)),"training order")
    if phase=="C":
        check(read("tele_B.json")["code"]==bind("B"),"B decision frozen")
    refs = [item(tasks[i]) for i in train]
    reasons = sorted(set(disclosed(tasks[i])[2] for i in train))
    check(model["ordered_reasons"]==pin(dump(reasons)),"encoding")
    nearest = []
    for reason in reasons:
        # This development example is in A, not one of the current tasks.
        j = next(j for j,k in enumerate(train) if disclosed(tasks[k])[2]==reason)
        nearest.append(encode(refs[j],refs,NAMES,None)[2])
    public = []
    for k in keys:
        phone,x = context(tasks[k],reasons)
        public.append([phone,x,tasks[k]["initial_state"]])
    data = dump(dict(phase=phase,cases=public,nearest=nearest))
    put(file,data)
    return dict(code=bind(phase),phase=phase,ids=pin(dump(keys)),n=len(keys),inputs=pin(data))


def configure(folder,source,model,selected):
    global API,SIMULATION,MODEL,SELECTED
    SELECTED = selected
    API = Ops(Path(folder))
    SIMULATION = Simulator(Path(source))
    check(SIMULATION.snapshot.names==read("tele_checks.json")["bindings"],"simulation")
    MODEL = model


def trial(entry):
    number,context,settings,nearest = entry
    x = str(context)
    service = context>=4
    away = context%2
    pool = MODEL["pooled"]["order"]
    trained = MODEL["grouped"].get(x,MODEL["pooled"])["order"]
    mode = MODEL["modes"].get(x,MODEL["global_mode"])
    answers = {}
    for label in (("installed",)+METHODS if SELECTED else METHODS):
        arm = SELECTED if label=="installed" else label
        if arm in {"mode","nearest"}:
            answers[label] = [mode if arm=="mode" else nearest,[],0,False,0]
            continue
        env = SIMULATION.open(settings)
        point = Ticket(env)
        missing = False
        caught = 0
        try:
            rd = Reader(point.invoke,number)
            if arm=="passive" or arm=="all":
                z = fixed(rd,service,away,arm=="all")
            elif arm=="table":
                state = key([context,*rd.all()])
                missing = state not in MODEL["tables"]
                z = MODEL["tables"].get(state,mode)
            else:
                code = ROUTES.index(arm) if arm in ROUTES else pool if arm=="pooled" else trained
                z = decide(API,rd,service,away,code)
            check(env.stamp()==env.initial and point.moved==(RESET in env.audit),"effect")
            check(len(env.audit)<=10 and env.audit.count(RESET)<=1,"budget")
            check(0<=z<32,"output")
        except (KeyError,ValueError,TypeError,AssertionError,RuntimeError):
            z = None
            caught = 1
        answers[label] = [z,list(env.audit),env.started,missing,caught]
    return [context,answers]


def predict(source,folder,phase,file,output,workers):
    note = read(f"tele_input_{phase}.json")
    model = read("tele_A.json")
    check(model["code"]==sources() and note["code"]==bind(phase),"identity")
    check(pin(file.read_bytes())==note["inputs"] and 1<=workers<=8,"inputs")
    packet = json.loads(file.read_bytes())
    check(packet["phase"]==phase==note["phase"] and len(packet["cases"])==note["n"],"phase")
    # source is a simulator-only object store. It need not contain the tasks.
    jobs = [[phone,x,data,packet["nearest"][x//2]] for phone,x,data in packet["cases"]]
    selected = None
    if phase=="C":
        b = read("tele_B.json")
        check(b["phase"]=="B" and b["code"]==bind("B"),"B source")
        control,proposal = (b["scores"][k] for k in ("line","learnt"))
        take = proposal["net"]>control["net"] and proposal["hit"]>=control["hit"]
        selected = "learnt" if take else "line"
        check(b["decision"]==selected,"installed decision before C")
    with ProcessPoolExecutor(max_workers=workers,initializer=configure,initargs=(folder,source,model,selected)) as pool:
        values = list(pool.map(trial,jobs,chunksize=10))
    out = dump(values)
    put(output,out)
    return dict(phase=phase,installed=selected,digest=pin(out),n=len(values),code=bind(phase),
                input=digest(HERE/f"tele_input_{phase}.json"),
                failed=sum(r[4] for _,row in values for r in row.values()))


if __name__=="__main__":
    if sys.argv[1]=="extract":
        result = extract(Path(sys.argv[2]),sys.argv[3],Path(sys.argv[4]))
    else:
        check(sys.argv[1]=="predict","mode")
        result = predict(Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4],Path(sys.argv[5]),
                         Path(sys.argv[6]),int(sys.argv[7]))
    print(json.dumps(result,sort_keys=True,indent=2))
