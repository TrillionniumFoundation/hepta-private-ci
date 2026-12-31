"""Developer summaries from one seen split only; retain no per-user rows."""
from slot_score import *
def run(d,base,infer):
    meta=json.loads((base/'slot_source.json').read_bytes())
    need(meta['part']=='dev','must inspect dev only')
    y=get(base,'y');x=get(base,'x')
    p=json.loads((infer/'cmd.json').read_bytes())
    raw=json.loads((infer/'spans.json').read_bytes())
    out=[]
    for j in range(2):
        summary={};arms=Counter();evidence=Counter()
        for i,row in enumerate(y):
            label,fields,ok=row[j]
            words,idx=split(x[i][j])
            pred=p[i][j]
            if label not in (2,9):continue
            gold=[s for s in fields if s[2]in TAGS]
            guess=raw['hcsn'][i][j]
            possible=[[idx[l],idx[r],k]for l,r,k,w in atoms(words)]
            evidence[str(label)+'->'+str(pred)]+=1
            if gold and pred!=label:evidence[str(label)+'_timed_wrong']+=1
            arms['all']+=1
            if not gold:continue
            arms['present']+=1
            arms['route']+=label==pred
            arms['exact']+=gold==guess
            arms['possible']+=all(v in possible for v in gold)
            arms['bothpossible']+=label==pred and all(v in possible for v in gold)
            arms['any']+=label==pred and any(gold==raw[k][i][j]for k in ARMS)
            for k in TAGS:
                a=summary.setdefault(k,Counter())
                g=[s for s in gold if s[2]==k];q=[s for s in guess if s[2]==k]
                for s,e,_ in g:
                    a['total']+=1
                    a['ok']+=[s,e,k]in q
                    a['available']+=[s,e,k]in possible
                    if [s,e,k]in q:continue
                    overlaps=[(l,r,t)for l,r,t in guess if min(e,r)>max(s,l)]
                    if not overlaps:a['empty']+=1
                    for l,r,t in overlaps:
                        a[t+'_'+str(l-s)+'_'+str(r-e)]+=1
                for l,r,t in q:
                    if not any(min(e,r)>max(s,l)for s,e,_ in gold):a['extra']+=1
        out.append(dict(fields=summary,routes=evidence,criteria=arms))
    save(d,'slot_diag.json',out)
