"""Post-seal, label-bearing evaluation. No policy import and no tuning output."""
import json,math,sys
from pathlib import Path
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from world_seal import pins,project,visible_rows,validate,store_file,ARMS,PAIRS,sha
from world_data import group_rows,original,check,key,encode,TYPES
from world_metric import score
from review import world_recompute as other
def read(path,h):
    raw=path.read_bytes()
    check(sha(raw)==h,'identity')
    x=json.loads(raw,object_pairs_hook=other.strictobj)
    check(raw==encode(x),'canonical')
    return x
def verify(src,run,h):
    m=read(run/'release.json',h)
    check(type(m['dry'])is bool and type(m['cap'])is int and m['cap']>=0 and (m['dry'] or not m['cap']),'cap')
    parts=['train']if m['dry']else ['dev','test']
    check(m['schema']=='blocks.single-action.v1' and m['lock']==pins() and m['arms']==list(ARMS)
          and m['pairs']==PAIRS and sorted(m['panels'])==parts,'manifest')
    views={};policy={}
    for part in parts:
        p=run/part
        seal=read(p/'seal.json',m['panels'][part])
        ws=project(src/part,part,m['cap']);n=len(visible_rows(ws))
        chained=sum(len(w['steps'])for w in ws if w['complete'])*len(ARMS)
        check(seal['split']==part and seal['worlds']==len(ws) and seal['projection']==key(ws)
              and seal['independent']==n and seal['chain_inputs']==chained
              and seal['checked_reversals']==n*len(ARMS)and set(seal['outputs'])==set(ARMS),'projection')
        views[part]=ws;policy[part]={}
        for arm,d in seal['outputs'].items():
            preds=read(p/(arm+'.json'),d)
            for w,x in zip(ws,preds,strict=True):
                check(set(x)=={'independent','chain'} and len(x['independent'])==sum(map(len,w['steps']))
                      and len(x['chain'])==(len(w['steps'])if w['complete']else 0),'coverage')
                for v in x['independent']+x['chain']:validate(v,len(w['initial']))
            policy[part][arm]=preds
    return m,views,policy
def overlaps(source,panels):
    def indices(ws):
        rows=visible_rows(ws)
        return dict(text=[key(r['text'])for r in rows],board=[key(r['board'])for r in rows],
                initial=[key(w['initial'])for w in ws],full=[key(r)for r in rows])
    tab={'train':indices(project(source/'train','train'))}
    out={}
    for part,views in panels.items():
        values=indices(views)
        for prior,q in tab.items():
            if prior==part:continue
            counts={}
            for name,v in values.items():
                known=set(q[name])
                counts[name]=dict(rows=len(v),matched=sum(x in known for x in v),
                                    distinct=len(set(v)),distinct_matches=len(known.intersection(v)))
            out[part+'_vs_'+prior]=counts
        tab[part]=values
    return out
def gold(src,k,cap):
    data=[];check2=[]
    for g in TYPES:
        data.extend(list(group_rows(src/k,g,k))[:cap or None])
        check2.extend(other.world(g,w)for w in original(src/k,g,k)[:cap or None])
    return data,check2
def action_stats(truth,preds):
    # Single-step changes vs initial. Assumption about real targets is checked only here.
    out=Counter()
    for seq,a,b,c in zip(truth,preds['edited'],preds['initial'],preds['linear'],strict=True):
        out['chain_changed_vs_linear']+=sum(x!=y for x,y in zip(a['chain'],c['chain'],strict=True))
        out['chain_changed_vs_initial']+=sum(x!=y for x,y in zip(a['chain'],b['chain'],strict=True))
        idx=0
        for step in seq['steps']:
            t=step['gold']
            for row in step['rows']:
                x=a['independent'][idx];y=b['independent'][idx]
                out['changed_vs_linear']+=x!=c['independent'][idx];idx+=1
                if x==y:continue
                out['changed']+=1;out['new_subject']+=x[0]!=y[0]
                if not t['valid']:
                    out['invalid']+=1;continue
                pt=t['point']
                on_grid=abs(pt[1]-.1)<=1e-6 and all(abs(pt[j]-round(pt[j]*6)/6)<=1e-6 for j in (0,2))
                out['outside_assumptions']+=row['side']!=.1524 or not on_grid
                gap=math.dist(x[1:],pt)-math.dist(y[1:],pt)
                out['farther']+=gap>0;out['nearer']+=gap<0;out['same_distance']+=gap==0
    return out
def panel(data,reference,preds):
    out=dict(results={},comparisons={},macro={},checks=Counter(),changes=action_stats(data,preds))
    for start in range(1,len(ARMS),5):
        others=ARMS[start:start+5]
        z={a:preds[a]for a in ('edited',)+others}
        pairs=['edited/'+a for a in others]
        v=score(data,z,pairs)
        u,w=other.scoring(reference,z,pairs)
        out['checks'].update(other.compare(u,v))
        for name in ('results','comparisons'):out[name].update(v[name])
        out['macro'].update(w)
    return out
def gate(report):
    d={k:report[k]['comparisons']['edited/literal']['joint']['delta'] for k in ('dev','test')}
    q=report['pooled'];groups={}
    for g in TYPES:
        groups[g]=q['results']['edited']['independent'][g]['joint']-q['results']['literal']['independent'][g]['joint']
    edit=q['comparisons']['edited/initial']['joint']
    flags=dict(each_split_gain=min(d.values())>0,each_family_kept=min(groups.values())>=0,
               edited_gain=edit['delta']>0,edited_retention=edit['lost']==0)
    return dict(flags=flags,passed=all(flags.values()),delta=d,group_delta=groups,edit=edit)
def run(src,runpath,h):
    m,v,pred=verify(src,runpath,h)
    stats={};dupes=overlaps(src,v)
    sources={k:gold(src,k,m['cap'])for k in v}
    for k,rows in sources.items():
        stats[k]=panel(*rows,pred[k])
    if not m['dry']:
        a,b=sources['dev'];c,d=sources['test']
        joined={arm:pred['dev'][arm]+pred['test'][arm]for arm in ARMS}
        stats['pooled']=panel(a+c,b+d,joined)
    check(pins()==m['lock'],'drift')
    return dict(release=h,lock=m['lock'],dry=m['dry'],scores=stats,overlaps=dupes,
                acceptance=None if m['dry']else gate(stats))
if __name__=='__main__':
    s,p,h,out=sys.argv[1:]
    data=run(Path(s),Path(p),h)
    print(store_file(Path(out),encode(data)))
