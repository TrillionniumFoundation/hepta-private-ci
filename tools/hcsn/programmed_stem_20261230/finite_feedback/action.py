"""Review the locked action field against all six prior transport views."""
from propose import APIN,predict_batch,HERE,Path,sha256,sys,demand,json,LABELS
from transport_eval.run import views,spans,changes
from bilingual.evaluate import grade
from bilingual.cell import params,encode,ExactStream,choose
from action_field.field import LABELS as NEW
ARMS=('clock','static','transformer','no_theta')

def run(data):
    demand(tuple(NEW)==tuple(LABELS))
    for k,p in APIN.items():
        demand(sha256((HERE.parent/'action_field'/k).read_bytes()).hexdigest()==p)
    by,_=views(Path(data))
    out={}
    previous=json.loads((HERE.parent/'transport_eval/RESULTS.json').read_bytes())['views']
    p=params()
    for key,rows in by.items():
        print(key,file=sys.stderr,flush=True)
        text=[s for i,s,t,a in rows]
        y=[LABELS.index(t) if t in LABELS else -1 for _,s,t,a in rows]
        pred={a:predict_batch(text,a).astype(int).tolist() for a in ARMS}
        old=[]
        for s in text:
            x=encode(s,p)
            old.append(choose(x,ExactStream().feed_scores(x).scores(),p))
        demand(grade(old,y)==previous[key]['intent']['scores']['clock'])
        scores={a:grade(v,y) for a,v in pred.items()}
        correct=lambda r:[b>=0 and b==a for a,b in zip(r,y,strict=True)]
        moved=changes(correct(old),correct(pred['clock']))
        cnt=spans(rows,{'clock':old,'full':pred['clock']},key[:5])
        demand(cnt['scores']['clock_new']==previous[key]['spans']['scores']['clock_new'])
        h=scores['clock']
        tests=dict(coverage=h['correct']*10>=h['n']*7,rejection=h['false_positive']*100<=h['negative'],
           mechanism=all(h['macro']>scores[a]['macro'] for a in ARMS[1:]),
           current_span=cnt['comparisons']['clock_new_to_full_new']['passed'])
        out[key]=dict(scores=scores,changes=moved,spans=cnt,tests=tests)
    return dict(views=out,order=[*LABELS,'unsupported'],authority='DENY_ALL',executed=False,
                 passed=all(all(v['tests'].values()) for v in out.values()))
if __name__=='__main__':
    print(json.dumps(run(sys.argv[1]),sort_keys=True,indent=1,allow_nan=False))
