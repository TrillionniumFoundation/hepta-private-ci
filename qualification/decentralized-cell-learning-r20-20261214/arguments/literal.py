"""No imported output values. A complete proposal must be supported by the local prefix."""
from experiment import *
import re

LIMITS=[('open',0,1),('two_thirds',2,3),('nine_tenths',9,10)]

def unmodified(rule):
    z=rule[1:] if rule[0]=='0' else rule[2:]
    assert z[0] in 'LF'
    return not z[1:].startswith(('untagged','intdigits','tagdigits','upmixed','lomixed','upemail','loemail','.tagdigits'))

def literal_matrix(tau):
    # Argument labels are not in this feature iterator.
    for _,item in sorted(meta['archives'].items()):
        raw=(tau/item['path']).read_bytes()
        assert sha(raw)==item['sha256']
        for sim in json.loads(raw)['simulations']:
            views=list(visible(sim['messages']))
            for obs in views[:-1]:
                yield {str(i)+k:v for i,p in enumerate(obs) for k,v in p.items() if unmodified(str(i)+k)}

def prepare(tau):
    labels=[]
    for _,item in sorted(meta['archives'].items()):
        raw=(tau/item['path']).read_bytes()
        assert sha(raw)==item['sha256']
        for sim in json.loads(raw)['simulations']:
            for row in calls(sim['messages'])[:-1]:
                assert TOOLS[d.y[len(labels)]]==(row[0] if row else '')
                labels.append(row[1] if row else None)
    pool={}
    def encode(v):return pool.setdefault(v,len(pool)+1)
    records=[{k:encode(v) for k,v in row.items()} for row in literal_matrix(tau)]
    assert len(records)==len(labels)==N
    cols=sorted(set().union(*(set(v)for v in records)))
    lookup={k:j for j,k in enumerate(cols)}
    x=np.zeros((N,len(cols)),np.int32)
    for i,row in enumerate(records):
        for k,v in row.items():x[i,lookup[k]]=v
    targets=[tuple((path,encode(v)) for path,v in label) if label else None for label in labels]
    return x,np.array([int(k[0])for k in cols]),targets

def learn(x,labels,tr):
    pathset=modal([key(labels[i])for i in tr])
    allowed=all(all((type(v)==int and v>=0) or
                (type(v)==str and re.fullmatch('[a-z][a-z_]*',v)) for v in path)for path in pathset)
    if not allowed or pathset==((),):return None
    keep=[i for i in tr if key(labels[i])==pathset]
    z=x[keep]
    available=np.count_nonzero(z,axis=0)
    spec=[]
    for k,p in enumerate(pathset):
        y=np.array([labels[i][k][1] for i in keep])
        hit=(y[:,None]==z).sum(0)
        ranked=[(Fraction(int(hit[j])+1,int(available[j])+2),int(available[j]),int(j))
                for j in np.flatnonzero(hit>=3)]
        ranked.sort(key=lambda r:(-r[0],-r[1],r[2]))
        spec.append((p,[(j,r)for r,_,j in ranked]))
    return spec

def emit(spec,vec,group,level,threshold):
    if not spec:return None
    row=[]
    for p,ranked in spec:
        for j,q in ranked:
            if q<threshold:return None
            if group[j]<=level and vec[j]:
                row.append((p,int(vec[j])))
                break
        else:return None
    return tuple(row)

def run_literal(tau,folds):
    trmask,tefold,pred=folds
    x,group,labels=prepare(tau)
    logs=[]
    for f in range(20):
        tr=np.flatnonzero(trmask[f]);te=np.flatnonzero(tefold==f)
        rules={}
        for t in range(1,len(TOOLS)):
            chosen=tr[d.y[tr]==t]
            rules[t]=learn(x,labels,chosen) if len(chosen) else None
        records={}
        for level,name in enumerate(['now','users','full']):
            surface={i:set(x[i,group<=level]) for i in te}
            output={}
            for tag,a,b in LIMITS:
                proposals={i:emit(rules[int(pred[i])],x[i],group,level,Fraction(a,b)) for i in te if pred[i]}
                for i,row in proposals.items():
                    assert not row or all(v in surface[i] for p,v in row)
                count=Counter(emitted=0,wrong_name=0,wrong_args=0,correct=0,waiting_error=0,missing=0)
                for i,row in proposals.items():
                    if not row:
                        count['missing']+=1
                        continue
                    count['emitted']+=1
                    if d.y[i]!=pred[i]:
                        count['wrong_name']+=1
                        count['waiting_error']+=int(not d.y[i])
                    elif row!=labels[i]:count['wrong_args']+=1
                    else:count['correct']+=1
                output[tag]=count
            output['coverage']=sum(int(bool(labels[i]) and key(labels[i])!=((),) and
                            all(v in surface[i] for _,v in labels[i])) for i in te)
            output['matched_coverage']=sum(int(bool(labels[i]) and d.y[i]==pred[i] and key(labels[i])!=((),) and
                            all(v in surface[i] for _,v in labels[i])) for i in te)
            records[name]=output
        logs.append(records)
        print(f,file=sys.stderr,flush=True)
    pins=[D/k for k in ('literal.md','literal.py','folds.py','spans.py','experiment.py')]
    return dict(totals=aggregate(logs),folds=logs,pins={p.name:sha(p.read_bytes())for p in pins})

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    tau=Path(sys.argv[1])
    print(json.dumps(run_literal(tau,split(tau)),sort_keys=True,indent=2))
