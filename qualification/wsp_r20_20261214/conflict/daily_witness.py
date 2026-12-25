"""Independent direct forward check of the two surviving clocks."""
from daily import *


def run(archive,ticks):
    model,p,_=load(archive,ticks)
    target=json.loads(Path(__file__).with_name('daily.json').read_text())
    by_key={}
    for key in CLOCKS:
        if not list(target[key].values())[-1]:
            continue
        rows=[]
        check(daily_options(key,p,model,rows)==target[key])
        by_key[key]=rows
    common=intersect(*([r for _,r in v] for v in by_key.values()))
    checks={}
    for key,candidates in by_key.items():
        rect=common[0] if common else candidates[0][1]
        x,y=representative(rect)
        rule=next(rule for rule,(a,b,c,d) in candidates if a<x<=b and c<y<=d)
        verification={}
        for k,period in p.items():
            if k[1]==key:
                for j,d in enumerate(np.unique(period.dates)):
                    subset=period.sub(np.array([d]))
                    verification[k[0]+str(j+1)]=rescore(model,subset,rule,x,y)
        checks[key]=dict(offsets=[x,y],rule=list(rule),verified=verification)
    return dict(common_offsets_exist=bool(common),checks=checks)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),indent=1,allow_nan=False))
