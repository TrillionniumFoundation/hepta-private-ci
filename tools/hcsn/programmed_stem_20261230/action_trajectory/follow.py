"""Joint re-execution. The primary must match its first output bytes exactly."""
from replay import *
from phrases import surfaces,recognize

EXTRA=("original","direct_zh","reordered_zh","reordered_literal")
def supplemental(histories,goals,quality,new):
    model=Arithmetic()
    h=hashlib.sha256()
    pending={}
    shapes=Counter()
    for i in sorted(histories):
        request=goals[i]["en"]
        pair=surfaces(request)
        if not pair:continue
        a,b=pair
        # Confirm both surfaces are actually interpreted independently of the English helper.
        items=(request,recognize(a),recognize(b),recognize(b,True))
        shapes["with_page" if "查看" in a else "app_only"]+=1
        shapes["changed_parse"]+=int(items[1]!=items[2])
        previous=None
        for t,x in sorted(histories[i].items()):
            if previous is None or t!=previous+1:states=[(State(),State()) for _ in items]
            previous=t
            offers=[]
            for g,(ea,eb) in zip(items,states):
                first=decide(model,g,x,ea,True)
                mirror=decide(model,g,x,eb,False)
                check(first==mirror and ea.channels==eb.channels,"direct mirror")
                offers.append(first["hia"])
            h.update(pack([i,t,a,b,offers]))
            pending[i,t]=tuple(offers)
    return pending,dict(shape=shapes,proposal=h.hexdigest(),updates=model.transitions,products=model.products)

def summarize_supp(histories,extra,new,ys):
    reports=defaultdict(lambda:defaultdict(Counter))
    for i,frames in histories.items():
        ts=sorted(frames)
        if (i,ts[0]) not in extra:continue
        labels=[ys[i,t] for t in ts]
        settings=["all","fresh" if i in new else "seen","multi" if len(ts)>1 else "single"]
        if i in new and len(ts)>1:settings.append("fresh_multi")
        for j,title in enumerate(EXTRA):
            y=metrics(ts,labels,[extra[i,t][j] for t in ts])
            for g in settings:reports[g][title].update(y)
    return reports

def run_again(home,old,first):
    frozen=locks()
    for name in ("PHRASE_LOCK.json","FOLLOW_LOCK.json"):
        for p,v in json.loads((HERE/name).read_bytes()).items():
            check(digest((HERE/p).read_bytes())==v,"language source changed")
    paths=files(home,old)
    histories,goals,quality,new,info=prepare(paths)
    pending,execution=predict(histories,goals)
    extra,details=supplemental(histories,goals,quality,new)
    print("sealed",execution["frozen_predictions"],details["proposal"],file=sys.stderr,flush=True)
    ys={}
    for i,t,idx,row in iterate(paths,True):
        check((i,t) in pending and (i,t) not in ys,"duplicate label")
        ys[i,t]=label(row)
    check(len(ys)==len(pending)==info["read_steps"],"denominator")
    r=dict(lock=frozen,counts=info,native=execution,**summarize(histories,goals,quality,new,pending,ys))
    payload=(json.dumps(r,sort_keys=True,separators=(",",":"))+"\n").encode()
    check(payload==first.read_bytes(),"primary did not replicate")
    return dict(primary=digest(payload),details=details,groups=summarize_supp(histories,extra,new,ys))

if __name__=="__main__":
    print(json.dumps(run_again(*(Path(v) for v in sys.argv[1:4])),sort_keys=True,indent=2))
