"""Post hoc scheduling extension, never a replacement for the original q25/main gate."""
from collections import defaultdict,Counter
from pathlib import Path
import hashlib,json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import visible_select as v
import visible_score as score
RANK=('main','single','votes','minus_shape','minus_previous')
def cuts(A):
    pool=defaultdict(list)
    counts=Counter()
    for _,ep in A:
        for t,(_,arms,_,r,tie)in enumerate(ep):
            counts[min(t,1)]+=1
            if arms['g6']:
                for name in RANK:pool[name,min(t,1)].append((r[name],tie))
    return {(k,slot,q):sorted(values,reverse=True)[counts[slot]*q//100-1]
             for (k,slot),values in pool.items()for q in [10,25,50,75]}
def live(ep,cut):
    active={}
    for t,(_,arms,agree,ranks,tie)in enumerate(ep):
        p={}
        # The first question establishes a budget for the dialogue.
        # A blank at any point closes this candidate chain until a fresh dialogue.
        def permit(key,rule):
            active[key]=active.get(key,True) and bool(arms['g6']) and rule
            p[key]=arms['g6']if active[key] else frozenset()
        for name in RANK:
            for q in [10,25,50]:
                for later in [25,50,75,100]:
                    k=name+'/'+str(q)+'_'+str(later)
                    threshold=later if t else q
                    ok=threshold==100 or (ranks[name],tie)>=cut[name,int(t>0),threshold]
                    permit(k,ok)
        for key in ['six','all_controls','first_full','cross','static_agree','previous_agree']:
            permit('first/'+key,agree[key]if not t else True)
            permit('all/'+key,agree[key])
        permit('always',True)
        yield p
def before(z,cut):
    for stage in z:
        saved=[]
        for i,ep in stage:
            out=list(live(ep,cut))
            for n in range(1,len(out)):
                v.need(out[:n]==list(live(ep[:n],cut)))
            saved.append((i,ep,out))
        yield saved
def after(saved,truth):
    c=defaultdict(Counter)
    for i,ep,out in saved:
        reference=[frozenset(map(tuple,x))for x in truth[i]]
        initial=[a[1]['g6']for a in ep]
        current=[bool(k)and k==l for k,l in zip(initial,reference)]
        for name in out[0]:
            a=c[name];p=[x[name]for x in out]
            active=list(map(bool,p));m=sum(active)
            v.need(active==sorted(active,reverse=True))
            v.need(all(not v0 or v0==u for v0,u in zip(p,initial)))
            hits=sum(current[:m]);full=m==len(initial)
            a['dialogs']+=1;a['turns']+=len(initial)
            a['accepted']+=m;a['hit']+=hits;a['error']+=m-hits
            a['old_correct_withheld']+=sum(current[m:])
            a['admitted_dialogues']+=m>0;a['full_visible']+=full
            a['full_exact']+=full and all(current)
            a['partial_dialogs']+=0<m<len(initial)
            a['old_full_withheld']+=all(current) and not full
    r={}
    for name,t in c.items():
        o=dict(t)
        o.update(precision=score.rate(t['hit'],t['accepted']),coverage=t['accepted']/t['turns'],
            unconditional=t['hit']/t['turns'],full_precision=score.rate(t['full_exact'],t['full_visible']),
            full_coverage=t['full_visible']/t['dialogs'],full_unconditional=t['full_exact']/t['dialogs'],
            per_turn_unit_utility=(2*t['hit']-t['accepted'])/t['turns'])
        r[name]=o
    return r
def run(inp,panel,key):
    score.verify()
    groups=v.prepare(inp,panel)
    a,b=before(groups,cuts(groups[0]))
    truth=v.corpus(key,score.TRAIN_KEY)
    return dict(posthoc=True,reference_availability='after both schedules',A=after(a,truth),B=after(b,truth))
if __name__=='__main__':print(json.dumps(run(*sys.argv[1:4]),sort_keys=True,separators=(',',':')))
