"""A local vocabulary guard and one four-bit state per active no-repeat request."""
import json
import sys
from .desk_fit import collect,freeze,episodes,HERE,INDEX
from .wide_archive import digest
from .wide_peer import need


def restrict(a,used):
    need(type(used) is int and 0<=used<16 and type(a) is int and 0<=a<=4,"input")
    return 4 if used>>a&1 else a


def play(path,table,history):
    used = calls = 0
    for i,want in path:
        a = int(table[i])
        if history:
            a = restrict(a,used)
        calls += a!=4
        if a!=want:
            return False,calls
        if a==4:
            return True,calls
        used |= 1<<a
    raise ValueError("missing stop")


def protected(words,w,local,joined):
    known = {s for row in words[:6] for s in row[1:]}
    need(len(known)==30,"training")
    def prior(f,c,a,b):
        return words[f][1+(b if w[c] else a)] in known
    return "".join(local[i] if prior(*t) else joined[i] for i,t in enumerate(INDEX))


def score(paths,table,guard):
    return [play(p,table,guard) for f,p in paths]


def compare(values,baseline):
    gained = lost = saved = extra = 0
    for (ok,c),(old,d) in zip(values,baseline,strict=True):
        gained += ok and not old
        lost += old and not ok
        saved += max(d-c,0)
        extra += max(c-d,0)
    return [gained,lost,saved,extra]


def summarize(rows,paths):
    groups = [0]*6
    count = calls = 0
    for (ok,c),(j,path) in zip(rows,paths,strict=True):
        groups[j] += ok
        count += ok
        calls += c
    return dict(hits=count,calls=calls,net=100*count-calls,groups=groups)


def policies(a,fixture,d):
    tables,lock = freeze(a,fixture,d)
    need(json.loads((HERE/"desk_cross_lock.json").read_bytes())==lock,"training")
    result = {}
    for i in range(8):
        for j in range(8):
            key = f"set-{i}{j}"
            local = tables[f"set-{i}0"]
            joint = tables[key]
            seen = protected(d["words"],lock["locks"][key]["wire"],local,joint)
            result[key] = (joint,seen)
    return result


def audit(a,fixture,d):
    policies_by_mask = policies(a,fixture,d)
    reference = json.loads((HERE/"desk_cross_score.json").read_bytes())
    panels = {}
    passed = 0
    for phase in ("length","novel"):
        paths = list(episodes(phase))
        need(all(len({a for i,a in p})==len(p) and p[-1][1]==4 for g,p in paths),"environment")
        arms = {}
        control = reference["panels"][phase]["results"]
        for key,(base,local) in policies_by_mask.items():
            outputs = [score(paths,t,h) for t in (base,local) for h in (False,True)]
            checks = {}
            for ix,(arm,results) in enumerate(zip(("plain","repeat","known","both"),outputs)):
                u = summarize(results,paths)
                u["relative"] = compare(results,outputs[0])
                if ix==0:
                    need(u["hits"]==control[key]["hits"] and u["calls"]==control[key]["calls"] and
                         digest([o for o,c in results])==control[key]["wins"],"old")
                if ix%2:
                    delta = compare(results,outputs[ix-1])
                    need(delta[1]==delta[3]==0,"path regression under repeat guard")
                    passed += len(results)
                checks[arm] = u
            arms[key] = checks
        primary = score(paths,policies_by_mask["set-77"][1],True)
        comparisons = {}
        for k in ("learnt","interaction","local","merged"):
            t = (policies_by_mask["set-70"][0] if k=="local" else policies_by_mask["set-77"][0]
                 if k=="merged" else d["rank_policies"]["7"][k])
            u = score(paths,t,False)
            comparisons[k] = dict(summarize(u,paths),delta=compare(primary,u))
        panels[phase] = dict(arms=arms,comparison=comparisons)
    repeat = [(0,0),(0,0),(1,4)]
    need(play(repeat,"04",False)==(True,2) and play(repeat,"04",True)==(False,1),"exception")
    return dict(panels=panels,checked=passed,repeat_counterexample=True,settlement=False)


if __name__=="__main__":
    print(json.dumps(audit(*collect(*sys.argv[1:])),sort_keys=True,separators=(",",":")))
