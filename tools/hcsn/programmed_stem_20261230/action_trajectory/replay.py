"""Two-pass, offline trajectory replay. All models are frozen before joining rows."""
from event import *
from collections import defaultdict
import pyarrow.parquet as pq
from fetch_parts import SPEC,valid
import hashlib

def locks():
    b=(HERE/"LOCK.json").read_bytes()
    for folder,name in [(HERE,"LOCK.json"),(HERE,"PRESPEC.json"),(HERE.parent/"action_semantic_v2","LOCK.json")]:
        for f,d in json.loads((folder/name).read_bytes()).items():
            check(digest((folder/f).read_bytes())==d,"input drift")
    return digest(b)


def files(home,old):
    result=[]
    for i,item in enumerate(SPEC["files"]):
        path=home/Path(item["name"]).name
        if not path.exists() and i in (0,6):path=old/("last.parquet" if i else "test.parquet")
        check(valid(path,item),"invalid source")
        result.append(path)
    return result


def iterate(paths,answer):
    fields={"assistant"} if answer else {"instruction","screen_description","active_application"}
    for index,path in enumerate(paths):
        for b in pq.ParquetFile(path).iter_batches(batch_size=32,columns=["episode_id","step_id","messages"],use_threads=False):
            for row in b.to_pylist():
                i,t=row["episode_id"],row["step_id"]
                check(type(i)==int and type(t)==int and t>=0,"keys")
                messages=[x for x in row["messages"] if x["role"] in fields]
                check(len(messages)==len(fields),"projection")
                yield i,t,index,messages
        print("labels" if answer else "views",index,file=sys.stderr,flush=True)


def prepare(paths):
    histories=defaultdict(dict)
    old_tasks=set()
    old_words=set()
    goals={}
    quality={}
    norm={}
    original={}
    nonidentical=0
    parsed=0
    for i,t,idx,row in iterate(paths,False):
        check(t not in histories[i],"duplicate time")
        s=field(row,"instruction")
        h=digest(s.encode())
        if i not in goals:
            norm[i]=key(tokens(s))
            original[i]=h
            goals[i],quality[i]=languages(s)
        else:
            nonidentical+=int(h!=original[i])
            check(h==original[i],"inconsistent task")
        if idx in (0,6):
            old_tasks.add(i)
            old_words.add(norm[i])
        g=goals[i]["en"]
        a=tokens(field(row,"active_application"))
        # No literal/navigation candidate and a non-home state imply an upper score of 12
        # for any button, and at most 20 for launch. The broad arm still sees current app identity.
        home=a in (("home",),("home","screen"),("launcher",),("pixel","launcher"))
        if not g.risk and (home or g.wordset&NAV):
            x=screen(row)
            parsed+=1
        else:x=Screen(home,key(a),frozenset(),(),False)
        histories[i][t]=x
    new={i for i in histories if i not in old_tasks and norm[i] not in old_words}
    check(len(old_tasks)==10553,"old count")
    info=dict(old_tasks=len(old_tasks),norm_old=len(old_words),read_steps=sum(map(len,histories.values())),
              tasks=len(histories),fresh=len(new),norm_overlap=len(histories)-len(old_tasks)-len(new),
              parsed_screens=parsed,nonidentical=nonidentical)
    return histories,goals,quality,new,info


def predict(histories,goals):
    model=Arithmetic()
    seal=hashlib.sha256()
    pending={}
    differences=0
    for i in sorted(histories):
        last=None
        for t,frame in sorted(histories[i].items()):
            if last is None or t!=last+1:
                states={k:(State(),State()) for k in MODES}
            last=t
            pred={}
            for language,goal0 in goals[i].items():
                trace,independent=states[language]
                left=decide(model,goal0,frame,trace,True)
                right=decide(model,goal0,frame,independent,False)
                check(left==right and trace.channels==independent.channels,"integer mismatch")
                left["integer"]=right["hia"]
                pred[language]=tuple(left[a] for a in ARMS)
            differences+=int(pred["en"]!=pred["mixed"])
            seal.update(pack([i,t,pred]))
            pending[i,t]=pred
    return pending,dict(frozen_predictions=seal.hexdigest(),masks=len(model.scores),products=model.products,
                      votes=model.calls,updates=model.transitions,roundtrip_differences=differences)


def label(row):
    # No target is opened until ALL proposals are sealed. Unused parameters are discarded.
    s=field(row,"assistant")
    r=json.loads(s[s.index("{"):])
    typ=re.split(r"[./:]",r["name"].casefold())[-1]
    p=r["parameters"]
    if typ in ("click","tap","single_click"):
        x,y=p.get("x"),p.get("y")
        check(type(x)==int and type(y)==int,"coordinate")
        return "click",(x,y)
    if typ in ("open_app","launch_app"):
        s=next((p[k] for k in ("app_name","application","name","app") if type(p.get(k))==str),"")
        return "open_app",key(tokens(s)) if s and not SENSITIVE.search(s) else ""
    if typ in ("status","done","finish","complete","terminate","task_complete"):return "terminal",None
    if typ in ("scroll","wait","input_text","long_press","navigate_back","navigate_home","long_click"):return typ,None
    return "other",None


def match(p,y):
    if p is None:return 0
    if p[0]!=y[0]:return -1
    if p[0]=="open_app":return 1 if p[1] and p[1]==y[1] else -1
    l,t,r,b=p[1]
    x,z=y[1]
    return 1 if l<=x<r and t<=z<b else -1


def metrics(steps,ys,ps):
    feedback=[match(x,y) for x,y in zip(ps,ys)]
    good=feedback.count(1)
    err=feedback.count(-1)
    horizon=0
    stop="end"
    for t,grade in zip(steps,feedback):
        if t!=horizon:stop="gap";break
        if grade!=1:stop="abstain" if grade==0 else "error";break
        horizon+=1
    complete=int(stop=="end")
    bad=int(stop=="error")
    pause=int(stop=="abstain")
    return Counter(rows=len(ys),tasks=1,hit=good,error=err,pause=len(ys)-good-err,net=good-4*err,
                   net10=good-10*err,launch_hit=sum(g==1 and y[0]=="open_app" for g,y in zip(feedback,ys)),
                   tap_hit=sum(g==1 and y[0]=="click" for g,y in zip(feedback,ys)),
                   wrong_kind=sum(p is not None and p[0]!=y[0] for p,y in zip(ps,ys)),
                   any_step=int(good>0),reached1=int(horizon>=1),reached2=int(horizon>=2),
                   reached3=int(horizon>=3),prefix_hits=horizon,off_prefix_hits=good-horizon,
                   prefix_net=horizon-4*bad,all_recorded=complete,first_error=bad,first_pause=pause,
                   gap=int(stop=="gap"),task_utility=complete-4*bad,task_net10=complete-10*bad,
                   task_pause_cost=complete-4*bad-pause)


def summarize(histories,goals,quality,new,pending,ys):
    stats=defaultdict(lambda:defaultdict(Counter))
    reports=defaultdict(lambda:defaultdict(lambda:defaultdict(Counter)))
    target=Counter()
    for i,record in histories.items():
        ts=sorted(record)
        seq=[ys[i,t] for t in ts]
        target.update(y[0] for y in seq)
        full=ts==list(range(len(ts)))
        many=len(ts)>1
        groups=["all","fresh" if i in new else "seen"]
        groups.extend([g+("_multi" if many else "_single") for g in groups])
        if full and many:groups.append("fresh_dense" if i in new else "seen_dense")
        if quality[i][2]:groups.append("fresh_transformed" if i in new else "seen_transformed")
        q=quality[i]
        h=sum(y[0] in ("open_app","click") for y in seq)
        for g in groups:
            stats[g]["denominator"].update(n=1,rows=len(ts),dropped=int(goals[i]["en"].risk),complete_index=int(full),
                multi=int(many),from_zero=int(ts[0]==0),terminal_actions=sum(y[0]=="terminal" for y in seq),
                structurally_possible=int(h==len(ts) and full),supported_actions=h,
                translated_words=q[1],original_words=q[0],changed=q[2],all_words_translated=q[3],entity=q[4])
        for lang in MODES:
            selections=[pending[i,t][lang] for t in ts]
            for index,arm in enumerate(ARMS):
                pred=[p[index] for p in selections]
                v=metrics(ts,seq,pred)
                for g in groups:reports[g][lang][arm].update(v)
    return dict(labels=target,structure={k:v["denominator"] for k,v in stats.items()},groups=reports)


def run(home,old):
    frozen=locks()
    paths=files(home,old)
    histories,goals,quality,new,info=prepare(paths)
    pending,execution=predict(histories,goals)
    print("sealed",execution["frozen_predictions"],file=sys.stderr,flush=True)
    ys={}
    for i,t,idx,row in iterate(paths,True):
        check((i,t) in pending and (i,t) not in ys,"duplicate label")
        ys[i,t]=label(row)
    check(len(ys)==len(pending)==info["read_steps"],"full denominator")
    return dict(lock=frozen,counts=info,native=execution,
                **summarize(histories,goals,quality,new,pending,ys))


if __name__=="__main__":
    home=Path(sys.argv[1])
    old=Path(sys.argv[2]) if len(sys.argv)>2 else home
    print(json.dumps(run(home,old),sort_keys=True,separators=(",",":")))
