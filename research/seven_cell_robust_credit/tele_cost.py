"""Compute minimal decision tree costs directly from original simulated readbacks."""
from collections import Counter,defaultdict
from pathlib import Path
import json
import sys

from tele_driver import groups
from tele_fit import assess,bits,context,read
from tele_policy import CARD,RESET
from tele_read import DETAIL,Panel,SIM,Simulator,check,digest,disclosed,dump,pin,HERE


def classify(service,away,line,usage,status):
    suspended,roaming,expired = line
    if service:
        return 16 if suspended*expired or status==2 else suspended*12
    return 2*usage+away*(1-roaming)


def costs(service,expired,first,last,lines):
    # Values are read count and intervention count. One authenticated lookup is always included.
    missing = int(first==3)
    full = (3+lines+missing,missing)
    passive = (2+lines,0)
    if service:
        a = (1+lines+(1-expired)*(1+missing),(1-expired)*missing)
        b = (2+missing+lines*int(last!=2),missing)
        c = (2+lines*int(first!=2)+(1-expired)*missing,(1-expired)*missing)
    else:
        a = b = c = passive
    return dict(line=a,device=b,mixed=c,all=full,passive=passive,table=full)


def price(pair):
    return pair[0]*64+pair[1]*256


def segment(repo,tree,phase):
    sim = Simulator(repo)
    tasks,training,ids = groups(repo,phase)
    expected = read(f"tele_{phase}.json")
    results = tree/f"{phase}.log"
    check(digest(results)==read(f"tele_run_{phase}.json")["digest"],"run")
    events = json.loads(results.read_bytes())
    reasons = sorted(set(disclosed(tasks[i])[2] for i in training))
    labels,by_type = defaultdict(Counter),defaultdict(Counter)
    service_rows = []
    totals = defaultdict(Counter)
    traces = []
    counts = Counter()
    for case,(x,records) in zip(ids,events,strict=True):
        task = tasks[case]
        phone,group = context(task,reasons)
        check(group==x,"context")
        session = sim.open(task["initial_state"])
        panel = Panel(session.read,phone)
        line = panel.buy("line")
        lines = session.audit.count(DETAIL)
        usage = panel.buy("usage")
        # Replay only the full diagnostic, independent of the controller.
        raw = session.read("user",SIM)
        first = last = CARD[raw]
        if first==3:
            state = session.tools.db.model_copy(deep=True)
            session.user_tools.reseat_sim_card()
            session.sync_tools()
            check(state==session.tools.db,"account")
            last = CARD[session.user_tools.check_sim_status()]
            check(last!=3,"response")
        obs = (x,*line,usage,first)
        final = (*obs,last)
        goal,extra = bits(task)
        check(extra==0,"known reference")
        labels[obs][goal] += 1
        by_type[final][goal] += 1
        service = x>=4
        end = int(line[0] and line[2])
        answers = costs(service,end,first,last,lines)
        actual = classify(service,x%2,line,usage,last)
        coarse = classify(service,x%2,line,usage,first)
        if service:
            service_rows.append([end,first,last,lines])
            counts["service"] += 1
            counts["hidden_lock"] += int(first==3 and last==2)
            counts["expired"] += end
        for arm,(read_n,write_n) in answers.items():
            out,calls,_,_,fail = records[arm]
            check(fail==0 and calls.count(RESET)==write_n and len(calls)==read_n+write_n,"action costs")
            if arm!="table":
                check(out==(coarse if arm=="passive" else actual),"direct program")
            score,hit,cost,net,_ = assess(out,goal,extra,price([read_n,write_n]))
            totals[arm].update(read=read_n,write=write_n,cost=cost,net=net,hit=hit)
        for v in ("line","mixed","device"):
            check(records[v][0]==actual,"same outputs")
        counts["clairvoyant_cost"] += min(price(answers[v]) for v in ("line","device","mixed"))
        traces.append([x,goal,actual,coarse,answers])
    for name,tally in totals.items():
        check(all(tally[k]==expected["scores"][name][k] for k in ("cost","net","hit")),"cost total")
    bound = {}
    for label,partition in (("before",labels),("after",by_type)):
        bound[label] = dict(states=len(partition),collisions=sum(len(r)>1 for r in partition.values()),
                   maximum=sum(max(v.values()) for v in partition.values()))
    return dict(n=len(ids),counters=dict(counts),costs={k:dict(v) for k,v in totals.items()},limits=bound,
                stream=pin(dump(traces)),service_inputs=pin(dump(service_rows)))


def main(repo,tree):
    return dict(code={p:digest(HERE/p) for p in ("tele_cost.py","tele_checks.json","tele_C.json","tele_B.json",
                "tele_dev.json","tele_driver.py","tele_score.py","tele_fit.py")},
                groups={p:segment(repo,tree,p) for p in ("dev","B","C")})


if __name__=="__main__":
    print(json.dumps(main(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
