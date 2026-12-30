"""Post hoc terminal-status audit. Same new-task denominator. No test-time action labels."""
from replay import *
from event import named
from prespec import seal

DONE=("terminal","successful")
POLICIES=("silent","active","explicit","after_any")
SIMPLE=set("a an the my your in on to for please launch open access go app application start navigate visit".split())


def choose(p,last,g,x):
    if p is not None:return dict.fromkeys(POLICIES,p)
    launched=bool(last and last[0]=="open_app" and last[1]==x.current==g.app)
    residual=set(g.seq)-set(named(g.seq))-SIMPLE
    return dict(silent=None,active=DONE if launched else None,
                explicit=DONE if launched and not residual else None,after_any=DONE if last else None)


def subset(paths):
    old=set()
    labels=set()
    goals={}
    for i,t,k,row in iterate(paths,False):
        q=key(tokens(field(row,"instruction")))
        check(goals.setdefault(i,q)==q,"question")
        if k in (0,6):old.add(i);labels.add(q)
    fresh={i for i,v in goals.items() if i not in old and v not in labels}
    histories=defaultdict(dict)
    instructions={}
    for i,t,k,row in iterate(paths,False):
        if i not in fresh:continue
        if i not in instructions:instructions[i]=languages(field(row,"instruction"))[0]
        g=instructions[i]["en"]
        a=tokens(field(row,"active_application"))
        home=a in (("home",),("home","screen"),("launcher",),("pixel","launcher"))
        histories[i][t]=screen(row) if not g.risk and (home or g.wordset&NAV) else Screen(home,key(a),frozenset(),(),False)
    return histories,instructions


def propose(histories,instructions):
    model=Arithmetic()
    stamp=hashlib.sha256()
    outs={}
    for i,h in sorted(histories.items()):
        for lang in ("en","concept"):
            g=instructions[i][lang]
            prev=None
            for t,x in sorted(h.items()):
                if prev is None or prev+1!=t:
                    state,integer=State(),State()
                    last=None
                a=decide(model,g,x,state,True)["hia"]
                b=decide(model,g,x,integer,False)["integer"]
                check(a==b,"integer")
                choices=choose(a,last,g,x)
                stamp.update(pack([i,t,lang,choices]))
                outs[i,t,lang]=choices
                prev,last=t,a
    return outs,stamp.hexdigest()


def actual(row):
    y=label(row)
    if y[0]!="terminal":return y
    s=field(row,"assistant")
    raw=json.loads(s[s.index("{"):])["parameters"].get("goal_status","").casefold()
    return "terminal",raw if raw in ("successful","infeasible","failed","unsuccessful") else "other"


def classify(ys):
    counts=Counter()
    for i,y in ys.items():
        times=sorted(y)
        ends=[t for t,v in y.items() if v[0]=="terminal"]
        counts.update(n=1,terminal_rows=len(ends),start_zero=int(times[0]==0))
        for t in ends:counts[y[t][1]]+=1
        if not ends:counts["none"]+=1
        elif ends!=[times[-1]]:counts["unexpected_end"]+=1
        elif times!=list(range(len(y))):counts["gap_or_late_start"]+=1
        elif y[ends[0]]!=DONE:counts["other_end"]+=1
        elif len(y)==1:counts["only_marker"]+=1
        else:
            counts["verified"]+=1
            counts["verified_multi_operation"]+=int(len(y)>2)
            counts["all_prior_types_supported"]+=int(all(y[t][0] in ("click","open_app") for t in times[:-1]))
    return counts


def run_diagnostic(home,old,prior):
    locks()
    for p,v in json.loads((HERE/"FINISH_LOCK.json").read_bytes()).items():
        check(digest((HERE/p).read_bytes())==v,"changed")
    paths=files(home,old)
    hist,goals=subset(paths)
    offers,stamp=propose(hist,goals)
    print("sealed",stamp,file=sys.stderr,flush=True)
    ys=defaultdict(dict)
    for i,t,k,row in iterate(paths,True):ys[i][t]=actual(row)
    subset_y={i:ys[i] for i in hist}
    groups=defaultdict(lambda:defaultdict(lambda:defaultdict(Counter)))
    mirror=defaultdict(Counter)
    for i,h in hist.items():
        ts=sorted(h)
        y=[ys[i][t] for t in ts]
        verified=(len(y)>1 and ts==list(range(len(ts))) and y[-1]==DONE and
                  all(z[0]!="terminal" for z in y[:-1]))
        g=["fresh"]
        if verified:
            g.append("confirmed_marker")
            g.append("multi_operation" if len(y)>2 else "one_operation")
        for lang in ("en","concept"):
            silent=[offers[i,t,lang]["silent"] for t in ts]
            mirror[lang].update(metrics(ts,y,silent))
            for a in POLICIES:
                ps=[offers[i,t,lang][a] for t in ts]
                status=[(p==DONE,z==DONE) for p,z in zip(ps,y)]
                done_hit=sum(k and v for k,v in status)
                done_bad=sum(k and not v for k,v in status)
                # Standalone equality for terminal states; never treat stop as terminal success.
                grades=[(1 if z==DONE else -1) if p==DONE else match(p,z) for p,z in zip(ps,y)]
                streak=0
                while streak<len(ts) and ts[streak]==streak and grades[streak]==1:streak+=1
                wrong=int(streak<len(ts) and ts[streak]==streak and grades[streak]<0)
                paused=int(streak<len(ts) and ts[streak]==streak and grades[streak]==0)
                operations=int(verified and streak>=len(ts)-1)
                complete=int(verified and streak==len(ts))
                for group in g:
                    groups[group][lang][a].update(tasks=1,steps=len(ts),status_hit=done_hit,status_wrong=done_bad,
                        net=grades.count(1)-4*grades.count(-1),declared_complete=complete,all_operations=operations,
                        prefix=streak,first_error=wrong,first_pause=paused,utility=complete-4*wrong)
    baseline=json.loads(prior.read_bytes())
    for lang,total in mirror.items():
        check(dict(total)==baseline["groups"]["fresh"][lang]["hia"],"primary not replicated")
    return dict(phase="posthoc",sealed=stamp,full=classify(ys),fresh=classify(subset_y),groups=groups)


if __name__=="__main__":
    print(json.dumps(run_diagnostic(*(Path(v) for v in sys.argv[1:4])),sort_keys=True,indent=2))
