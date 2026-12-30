"""Optional reconstruction of development aggregates that motivated the handwritten weights."""
from split import *
from event import Counter,languages,observe,SENSITIVE
from reader import within
from finish import actual


def summarize(paths):
    development,_,_,meta=assign(paths)
    prepared={}
    for i,t,k,row in iterate(paths,False):
        if i not in development or t not in (0,1):continue
        g=languages(field(row,"instruction"))[0]["en"]
        if g.risk or not g.app:continue
        if t==0:
            active=tokens(field(row,"active_application"))
            prepared[i,0]=(g.app,g.width,active==("home",))
        else:
            description=field(row,"screen_description")
            counts=description.count("is_clickable: true")
            # Only the closed public search-control category enters this diagnostic.
            boxes=set()
            for n in observe(row).nodes:
                if n.hit and any(not SENSITIVE.search(s) and tokens(s)==("search",) for s in n.titles):
                    boxes.add(n.box)
            prepared[i,1]=(counts,"ProgressBar" in description,boxes)
    outcomes={}
    for i,t,k,row in iterate(paths,True):
        if (i,t) in prepared:outcomes[i,t]=actual(row)
    stats=Counter()
    for i in development:
        if (i,0) not in prepared:continue
        app,width,home=prepared[i,0]
        exact=outcomes[i,0]==("open_app",app)
        if home and width in (1,2):
            stats[f"home_{width}_terms"]+=1
            stats[f"home_{width}_exact"]+=int(exact)
        if not exact or (i,1) not in prepared:continue
        buttons,progress,boxes=prepared[i,1]
        action,p=outcomes[i,1]
        stats["after_exact"]+=1
        stats["wait"]+=int(action=="wait")
        stats["search_click"]+=int(action=="click" and any(within(box,p) for box in boxes))
        stats["no_buttons"]+=int(buttons==0)
        stats["no_buttons_wait"]+=int(buttons==0 and action=="wait")
        stats["progress"]+=int(progress)
        stats["progress_wait"]+=int(progress and action=="wait")
    return dict(binding=meta["binding"],development=stats)


if __name__=="__main__":
    print(json.dumps(summarize(files(Path(sys.argv[1]),Path(sys.argv[2]))),sort_keys=True,indent=2))
