"""Explicit scene acts gate the scope of a sparse HIA-written rejection field."""
from pathlib import Path
import sys,json,io,zipfile
import numpy as np
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'veto_repair'),str(ROOT)]
from repair import *
from bilingual.lex import LABELS
from grade import summary
from transport_eval.run import views,grade
from mtop.evaluate import read,OBJECT as MTOBJECT,summary as mtgrade

TERMS={
    'explicit': 'remind|reminded|reminds|reminding|reminder|reminders|calendar|calendars|alarm|alarms|wake me|wake us|wakeup call|wake up|appointment|appointments|meeting|meetings|agenda|my diary|weather|forecast|snooze|note to self|do not let me forget|don t let me forget|remember to|remember that|notify me|alert me',
    'wrong': 'temperature|service|food|vehicle|an|company|where|bank|insurance|tires|tire|my car|today|tomorrow|hot|hot dog|burger|truck|tuesday|saturday|flight|home|change|set|that|maintenance|hours|with|dinner|next|tomorrow morning|plans'
}
def positions(ts,phrases):
    return [i for i in range(len(ts)) for j in range(i+1,min(len(ts)+1,i+11))
            if ' '.join(ts[i:j]) in phrases]

def policies(ts,key):
    pos=positions(ts,key)
    act=positions(ts,TERMS['explicit'].split('|'))
    neg=positions(ts,TERMS['wrong'].split('|'))
    x=bool(pos)
    return dict(always=x,explicit=x and not act,
        earlier=x and not (act and min(act)<min(pos)),
        local=x and not any(abs(i-j)<=6 for i in pos for j in act),
        miswired=x and not neg)

def route(s,w):
    x=encode(s,w)
    return choose(x,ExactStream().feed_scores(x).scores(),w),x

def units(folder):
    for split in ('train','val','test'):
        yield 'clinc-'+split,source(folder,split),OBJECT
    for split,_,rows in read(folder/'mtop.zip'):
        yield 'mtop-'+split,rows,MTOBJECT
    for tag,rows in views(folder)[0].items():
        yield tag,[(s,t) for _,s,t,a in rows],None

def evaluate(rows,scope,p,alternatives):
    status=Counter()
    out=[]
    order=['parent']+[w+'_'+a for w in alternatives for a in ('always','explicit','earlier','local','miswired')]
    keys=addresses(p)
    for s,t in rows:
        y,x=route(s,p)
        status.update(inputs=1)
        matches=active(keys,s)
        if not matches:
            out.append([y]*len(order))
            continue
        c=[y]
        for w,(patch,child) in alternatives.items():
            masks=policies(tokens(s),patch)
            yy,xx=route(s,child)
            hit=masks['always']
            demand(np.array_equal(xx[:,:6],x[:,:6]))
            demand((hit and yy==-1 and xx[:,6].max()==16) or
                   (not hit and yy==y and np.array_equal(x,xx)))
            status.update({w+'_touch':int(hit)})
            for a,apply in masks.items():
                # A two-branch weight mux runs on the seven-column input.
                r=int(apply)
                mux=x+r*(xx-x)
                demand(np.array_equal(mux,xx if r else x))
                got=choose(mux,ExactStream().feed_scores(mux).scores(),p)
                demand(got==(yy if apply else y))
                c.append(got)
                status.update({w+'_'+a+'_changed':int(got!=y)})
        out.append(c)
    q=np.asarray(out,dtype='i1').T
    if scope is None:
        truths=[LABELS.index(t) if t in LABELS else -1 for s,t in rows]
        def metrics(v):
            a=grade(v,truths)
            return [int(a['cm'][i][i]) for i in range(8)]
        perf=[metrics(v) for v in q]
    elif scope==OBJECT:
        y=np.asarray([OBJECT.get(t,-1) for _,t in rows])
        perf=[r['by_object']+[-r['other_false'],-r['oos_false']] for r in summary(rows,y,q//3)]
    else:
        results=[mtgrade(v,rows) for v in q//3]
        perf=[r['by_object']+[-r['false_positive']] for r in results]
    stats={}
    for name,a in zip(order,perf,strict=True):
        changes=[i-b for i,b in zip(a,perf[0],strict=True)]
        stats[name]=dict(delta=changes,net=sum(changes),safe=min(changes)>=0,
            passed=min(changes)>=0 and (scope!=OBJECT or sum(changes)>0))
    return dict(baseline=perf[0],stats=stats,counts=status)

def run(folder):
    p=load()
    variants=json.loads((ROOT/'veto_repair/EDITS.json').read_bytes())['variants']
    alts={}
    native=Native()
    for k in ('twice','protect'):
        v=variants[k]
        w,undo=join(p,v['write'],native)
        demand(digest(w)==v['program'] and restore(w,undo)==p)
        alts[k]=(v['write'],w)
    report={}
    for site,rows,scope in units(folder):
        print(site,file=sys.stderr,flush=True)
        report[site]=evaluate(rows,scope,p,alts)
    criteria={a:all(v['stats'][a]['passed'] for v in report.values()) for a in report['clinc-test']['stats']}
    return dict(hia=native.calls,field=TERMS,panels=report,all_pass=criteria,
                primary='twice_explicit',passed=criteria['twice_explicit'],
                authority='DENY_ALL',executed=False)
if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=1))
