"""Re-evaluate the frozen editor under five disjoint target-expression folds."""
import json,sys,hashlib,time
from functools import lru_cache
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
import film_adapt as ad
from film_adapt import base,key,keys,mm,check,Edits
from film_roles import tokenize
from mq_facts import digest
HERE=Path(__file__).resolve().parent
@lru_cache(maxsize=None)
def fold(t):
    data=json.dumps(tokenize(t),ensure_ascii=False,separators=(',',':')).encode()
    return int.from_bytes(hashlib.sha256(b'hepta-movie-fold-v1\0'+data).digest()[:8],'big')%5

def streams(p):
    check(base.file(p)==ad.PAIRS,'pairs')
    parts=[]
    receipt=[]
    h=[hashlib.sha256() for _ in range(5)]
    count=[0]*5
    stage=[Counter() for _ in range(5)]
    with p.open('rb') as inp:
        for i,line in enumerate(inp,1):
            a,b=json.loads(line)
            check(a.count('[]')==b.count('[]')==1,'alignment')
            t=fold(b)
            for j in range(5):
                if t==j:continue
                h[j].update(line)
                count[j]+=1
                stage[j][a,b]+=1
            if i in (41160,82320,164641,329282):
                parts.append(stage)
                receipt.append([dict(n=n,sha256=s.hexdigest()) for n,s in zip(count,h)])
                stage=[Counter() for _ in range(5)]
    check(i==329282 and sum(count)==4*i,'complete')
    return parts,receipt

def question_groups(folder,g,m):
    path=folder/'blind_questions.jsonl'
    check(base.file(path)==base.PINS[path.name],'questions')
    parts=[[] for _ in range(5)]
    h=[hashlib.sha256() for _ in range(5)]
    rows=[]
    with path.open('rb') as f:
        for i,line in enumerate(f):
            s,t=base.project(json.loads(line))
            k=fold(t or '')
            h[k].update(line)
            parts[k].append(i)
            idx=g.code.get(s)
            plan=m.parse(t,g.domain[idx])['pulse'] if idx else None
            rows.append((s,t,plan))
    check(len(rows)==78186,'all')
    return rows,parts,[dict(n=len(x),sha256=v.hexdigest()) for x,v in zip(parts,h)]

def infer(fold_id,stage,e,rows,g,bucket,out):
    count=Counter()
    for i in bucket:
        s,t,orig=rows[i]
        a=g.domain.get(g.code.get(s))
        check(fold(t or '')==fold_id,'wrong fold')
        check(not t or keys(t)[0] not in e.keys,'direct question leak')
        fine=e.select(t,a,orig,1)
        check(fine==orig,'fine must equal parent')
        pick=e.select(t,a,orig,3)
        check(i not in out,'duplicate')
        out[i]=pick
        if orig!=pick:
            count['changed']+=1
            count['same_words' if e.select(t,a,orig,2)==pick else 'role_only']+=1
        count['checked']+=1
    return dict(count)

def save(g,rows,pred,where):
    count=Counter()
    check(len(pred)==len(rows),'alignment')
    with where.open('xb') as f:
        for i,(s,t,parent) in enumerate(rows):
            v=g.read(s,pred[i])
            count['changed']+=int(pred[i]!=parent)
            count['empty']+=int(not v)
            count['n']+=1
            f.write((json.dumps(v,ensure_ascii=False,separators=(',',':'))+'\n').encode())
    return dict(count,identity=base.file(where))
def experiment(folder,pairs,out):
    t0=time.monotonic()
    check(base.body()[0]==ad.BODY and base.file(Path(ad.__file__))==
          '3ec5562542d66e4ecd3d468d6d64f619b3bb6f3eac9b0ac80b89c7de6226de3a','editor')
    out.mkdir(mode=0o700)
    chunks,training=streams(pairs)
    engine=mm.CarryNative()
    g=base.Cinema(base.read(folder,'kb.txt'),engine)
    m=base.Roles(base.read(folder,'vanilla_train_templates.txt'),
            (HERE/'film_routes.txt').read_text(),HERE/'weights'/'mq_synapse.json')
    rows,parts,queries=question_groups(folder,g,m)
    initial={i:x[2] for i,x in enumerate(rows)}
    reports=[]
    predictions=[{} for _ in range(4)]
    for j in range(5):
        e=Edits(m,engine)
        states=[]
        for k,chunk in enumerate(chunks):
            check(all(fold(b)!=j for a,b in chunk[j]),'fold leak')
            e.apply(chunk[j])
            state=e.stats()
            state['reads']=infer(j,k,e,rows,g,parts[j],predictions[k])
            states.append(state)
        for i in range(3,-1,-1):
            e.apply(chunks[i][j],reverse=True)
            check(e.bank.fingerprint()==(states[i-1]['identity'] if i else e.empty),'rollback')
        check(not e.keys and not e.stack and not e.loaded and not e.used,'uncleared')
        reports.append(states)
    results={'fine':save(g,rows,initial,out/'fine.jsonl')}
    check(results['fine']['identity']==ad.OLD,'parent replay')
    for i,p in enumerate(predictions,1):
        results['g'+str(i)]=save(g,rows,p,out/f'g{i}.jsonl')
    check(g.bank.fingerprint()==g.start,'graph')
    detail=dict(training=training,queries=queries,states=reports)
    version=base.dump(out/'folds.json',detail)
    record=dict(program=base.file(Path(__file__)),body=ad.BODY,editor=base.file(Path(ad.__file__)),
         input=base.PINS['blind_questions.jsonl'],train=ad.PAIRS,counts=[len(s) for s in parts],
         calls=engine.calls,folds=version,outputs=results,gpu=False,seconds=time.monotonic()-t0)
    return dict(seal=base.dump(out/'receipt.json',record),capture=record)
if __name__=='__main__':
    print(json.dumps(experiment(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
