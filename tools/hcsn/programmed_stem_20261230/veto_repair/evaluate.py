"""Exact replay on all three CLINC partitions and the six reused MASSIVE views."""
from repair import *
from grade import summary
from transport_eval.run import views,grade,LABELS
import numpy as np

def decide(text,w):
    x=encode(text,w)
    return choose(x,ExactStream().feed_scores(x).scores(),w)

def run(folder):
    data=json.loads((HERE/'EDITS.json').read_bytes())
    demand(data==repair(folder))
    p=load()
    n=Native()
    allkeys=addresses(p)
    models={'parent':p,'unrepaired':compile_program(p,fields(),48,n)}
    tables={'parent':{},'unrepaired':allkeys}
    for k,v in data['variants'].items():
        w,undo=join(p,v['write'],n)
        demand(undo==v['undo'] and digest(w)==v['program'] and restore(w,undo)==p)
        models[k]=w
        tables[k]=v['write']
    reference=json.loads((ROOT/'finite_feedback/FINAL.json').read_bytes())['data']
    old=json.loads((ROOT/'transport_eval/RESULTS.json').read_bytes())['views']
    multi=views(Path(folder))[0]
    results={}
    passed={k:True for k in list(models)[1:]}
    for site in ['train','val','test',*multi]:
        print(site,file=sys.stderr,flush=True)
        clinc=site not in multi
        samples=source(folder,site) if clinc else [(s,t) for _,s,t,_ in multi[site]]
        out={k:[] for k in models}
        checked=0
        for s,t in samples:
            y0=decide(s,p)
            out['parent'].append(y0)
            a=active(allkeys,s)
            for k,w in list(models.items())[1:]:
                touched=bool(a&tables[k].keys())
                pred=-1 if touched else y0
                if a:
                    demand(decide(s,w)==pred)
                    checked+=1
                out[k].append(pred)
        tests={}
        if clinc:
            y=np.array([OBJECT.get(t,-1) for s,t in samples])
            stats=dict(zip(models,summary(samples,y,np.array(list(out.values()))//3),strict=True))
            base=stats['parent']
            if site in reference:
                demand(base==reference[site]['groups']['0'] and stats['unrepaired']==reference[site]['groups']['48'])
            for name in passed:
                cur=stats[name]
                tests[name]=(cur['correct']>base['correct'] and cur['oos_false']<=base['oos_false']
                  and cur['other_false']<=base['other_false']
                  and all(a>=b for a,b in zip(cur['by_object'],base['by_object'],strict=True)))
        else:
            y=[LABELS.index(t) if t in LABELS else -1 for _,t in samples]
            stats={k:grade(pred,y) for k,pred in out.items()}
            base=stats['parent']
            demand(base==old[site]['intent']['scores']['clock'])
            for name in passed:
                tests[name]=all(stats[name]['cm'][i][i]>=base['cm'][i][i] for i in range(8))
            for k,v in stats.items():
                v['diagonal']=[v['cm'][i][i] for i in range(8)]
                del v['cm']
        results[site]=dict(n=len(samples),scores=stats,criteria=tests,touch_replays=checked)
        for name in passed:
            passed[name]&=tests[name]
    selected='protect' if passed['protect'] else 'parent'
    return dict(results=results,passed=passed,selection=selected,version=digest(models[selected]),
                authority='DENY_ALL',executed=False,production_updated=False)
if __name__=='__main__':
    print(json.dumps(run(sys.argv[1]),sort_keys=True,indent=1))
