"""Paired public task replay. Never infer from answer or support columns."""
from pathlib import Path
from collections import Counter,defaultdict
import sys,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from stage import need,corpus,examples,summarize,S,T,sha
from bridge import original,L
from spatial import ARMS,one,reference,bind,convert,test,V,DIR,xy
from orbit import keys


def inference(buf,roles):
    msgs=list(T.view(buf))
    guesses=original(buf,roles)
    guesses.update({k:[] for k in ARMS})
    meta=[]
    for story,q in examples(msgs):
        outcome,info=one(story,q,roles)
        for k in ARMS:
            guesses[k].append(outcome[k])
        sig=sha(json.dumps((*story,q)).encode())
        meta.append((info,(sig,*keys(info))))
    return guesses,meta


def select(pred,truth,ids):
    ys=[truth[i] for i in ids]
    summary={k:summarize([g[i] for i in ids],ys) for k,g in pred.items()}
    return dict(n=len(ids),arms=summary,discrepancy={
        k:sum(pred[k][j]!=pred['full'][j] for j in ids) for k in ('last','direct')})


def check_meta(pred,truth,meta):
    bins=[defaultdict(Counter) for _ in range(2)]
    hist,patterns,exact_length,types=Counter(),Counter(),Counter(),Counter()
    for j,((data,_),y) in enumerate(zip(meta,truth,strict=True)):
        v,status=pred['full'][j]
        if not data:
            hist['missing_binding']+=1
            continue
        n,edges,s,t,d,z,native,events=data
        for seq in events:
            patterns[str(seq)]+=1
        if d is not None:
            types['side']+=1
            hist['diag']+=bool(z[0] and z[1])
            hist['axis_vs_project']+=pred['pure_axis'][j][0]!=v
            hist['zero_projection']+=int(z[0]*V[d][0]+z[1]*V[d][1]==0)
            hist['axis_only_correct']+=int(pred['pure_axis'][j][0]==y and v!=y)
            hist['project_only_correct']+=int(pred['pure_axis'][j][0]!=y and v==y)
        else:
            types['path']+=1
            for table,key in zip(bins,(native,z)):
                table[key][y]+=1
            paths,best=reference(n,edges,s,t)
            valid={','.join(w) for w in paths}
            hist['unique_simple']+=len(paths)==1
            hist['reference_simple']+=y in valid
            hist['reference_shortest']+=y in {','.join(w) for w in best}
            hist['xy_legal']+=xy(z) in valid
            hist['yx_legal']+=xy(z,True) in valid
            hist['xy_or_yx']+=y in (xy(z),xy(z,True))
            hist['unavoidable_detour']+=int(len(y.split(','))>abs(z[0])+abs(z[1]))
            exact_length[str(len(y.split(',')))]+=1
        if v!=y:
            hist['fail_'+status]+=1
    collision={}
    for table,name in zip(bins,('sign','delta')):
        collision[name]=dict(groups=len(table),conflicting=sum(len(c)>1 for c in table.values()),
            n=sum(sum(c.values()) for c in table.values()),
            oracle_exact=sum(max(c.values()) for c in table.values()))
    return dict(types=types,hist=hist,events=patterns,reference_length=exact_length,limits=collision)


def verify():
    raw=(ROOT/'LOCK.json').read_bytes()
    for name,pin in json.loads(raw)['hashes'].items():
        need(sha((ROOT/name).read_bytes())==pin,'file '+name)
    return sha(raw)


def run(raw,split):
    lock=verify() if split=='test' else None
    roles,clock=L.vocab()
    queue=[(task,buf,*inference(buf,roles)) for task,buf in corpus(raw,split)]
    prior={k:[set(),set(),set()] for k,_,_,_ in queue}
    if split=='test':
        for t,buf in corpus(raw,'train'):
            for s,q in examples(T.view(buf)):
                meta=one(s,q,roles)[1]
                for i,key in enumerate((sha(json.dumps((*s,q)).encode()),*keys(meta))):
                    if key is not None:prior[t][i].add(key)
    # First access to the answer fields for this split.
    out={}
    for t,buf,pred,meta in queue:
        alt=b'\n'.join(r.split(b'\t')[0]+(b'\tMASK\tMASK' if b'\t' in r else b'')
              for r in buf.splitlines())
        need(list(T.view(buf))==list(T.view(alt)),'column masking')
        truth=T.gold(buf)
        need(len(meta)==len(truth)==1000,'all questions')
        full=select(pred,truth,range(len(meta)))
        if split=='train':
            old=json.loads((ROOT/'OLD_DEV.json').read_bytes())['tasks'][str(t)]
            need(sha(buf)==old['file'] and all(full['arms'][k]==v for k,v in old['arms'].items()),
               'replay of transfer')
        report=dict(file=sha(buf),full=full,diagnosis=check_meta(pred,truth,meta))
        for i,name in enumerate(('text','iso','dihedral')):
            seen=set()
            keep=[]
            counts=Counter()
            for j,(_,sigs) in enumerate(meta):
                key=sigs[i]
                if key is None:counts['unavailable']+=1
                elif key in prior[t][i]:counts['prior']+=1
                elif key in seen:counts['repeated']+=1
                else:
                    keep.append(j)
                    seen.add(key)
            report[name]=dict(excluded=counts,**select(pred,truth,keep))
        out[t]=report
    return dict(source=S.PIN,clock=clock,split=split,lock=lock,tasks=out)


def brief(result):
    for t,it in result['tasks'].items():
        print(result['split'],t,[(k,(r['correct'],r['wrong'],r['refused']))
            for k,r in it['full']['arms'].items()])
        print(it['diagnosis'],it['full']['discrepancy'])
        for k in ('text','iso','dihedral'):
            section=it[k]
            print(k,section['n'],section['excluded'],
                {a:section['arms'][a]['correct'] for a in ('xy','yx','full')})


if __name__=='__main__':
    need(sys.argv[2] in ('train','test'),'split')
    result=run(S.obtain(sys.argv[1]),sys.argv[2])
    with Path(sys.argv[3]).open('x') as f:
        f.write(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n')
    brief(result)
