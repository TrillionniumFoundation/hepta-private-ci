"""Development observation-versus-reference inventory. Aggregates only."""
from view import *
from empty import canonical

def audit(root):
    data={}
    for split in ("dev","hold"):
        tab=Counter()
        dist=Counter()
        for path,meta in prefixes(root,split):
            for raw in records(path,meta):
                goal,tree=frame0(raw)
                pkg,wname,home=current(tree)
                f,items=window(tree)
                titles={tokens(s) for b in items for s in b.names if s}
                q=tokens(goal)
                ep=canonical(raw,True)
                if not ep[b"actions"]:
                    continue
                a=json.loads(bytes(ep[b"actions"][0]))
                kind=a.get("action_type")
                dist[("home" if home else "other")+"_"+kind]+=1
                tab.update(n=1,package=int(bool(pkg)),window_title=int(bool(wname)),home=int(home),
                           app_word=int("app" in q),app_title=int(bool(wname) and span(q,wname)))
                if kind=="open_app":
                    target=tokens(a["app_name"])
                    tab.update(open=1,named=int(span(q,target)),named_app=int(span(q,target+("app",))),
                               title=int(target in titles),named_title=int(span(q,target) and target in titles),
                               one_word=int(len(target)==1),in_window=int(target==wname),
                               coded=int(bool("." in a["app_name"])))
                if kind=="click":
                    x,y=a["x"],a["y"]
                    point_titles={tokens(s) for b in items if b.rect[0]<=x<b.rect[2] and b.rect[1]<=y<b.rect[3] for s in b.names if s}
                    tab.update(click=1,visible_click_title=int(bool(point_titles)),goal_click_title=int(any(span(q,t) for t in point_titles)))
        data[split]=dict(tab=tab,by_action=dist)
    return data

if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1])),indent=2))
