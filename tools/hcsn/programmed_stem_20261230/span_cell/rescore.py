"""Accounting correction only. Keep the archived reader and both the original and operational EM."""
from run import (ARMS,Counter,ROOT,Path,REV,BLOB,REPO,SIZE,acquire,development,locked,infer,
                 sha,pack,require,norm,score,defaultdict,hashlib,json,sys)

def rate(data,panels,output):
    records=[e for a in data for p in a['paragraphs'] for e in p['qas']]
    ids=set()
    groups=defaultdict(Counter)
    articles=defaultdict(Counter)
    total=Counter()
    diff=defaultdict(Counter)
    by_arm=defaultdict(Counter)
    main=ARMS.index('flow')
    for e,(pi,task,coords) in zip(records,output,strict=True):
        ids.add(e['id'])
        idx,text,spans=panels[pi]
        gold=set()
        ans=set()
        for item in e['answers']:
            a=item['answer_start']
            b=a+len(item['text'])
            require(text[a:b]==item['text'])
            gold.add((a,b))
            ans.add(norm(text[a:b]))
        require(ans)
        answers=[]
        for k,(a,b) in zip(ARMS,coords):
            value=text[a:b]
            hit,f=score(norm(value),ans)
            official=hit
            if not value:hit=0
            answers.append(hit)
            c=by_arm[k]
            c.update(n=1,official_normalized=official,refusal_matching_blank=int(official>hit),exact=hit,f1=f,position=int((a,b) in gold),empty=int(value==''),
                     wrong_nonempty=int(bool(value) and not hit))
            articles[idx][k]+=hit
        ref=groups[task]
        for group in (ref,total):
            group.update(n=1,candidate_position=bool(gold&spans),flow=answers[main],sentence=answers[1],
                         attention=answers[-1],distance=answers[-2],rejected=int(coords[main]==(-1,-1)))
        for k,hit,z in zip(ARMS,answers,coords):
            diff[k].update(gain=int(answers[main]>hit),loss=int(answers[main]<hit),moved=int(z!=coords[main]))
        articles[idx]['n']+=1
    require(len(records)==len(ids))
    for c in by_arm.values():
        c['f1']=round(100*c['f1']/c['n'],7)
        require(c['wrong_nonempty']+c['empty']+c['exact']==c['n'])
    for k in ARMS:
        need=by_arm['flow']['exact']-by_arm[k]['exact']
        require(diff[k]['gain']-diff[k]['loss']==need)
        diff[k]['article_better']=sum(c['flow']>c[k] for c in articles.values())
        diff[k]['article_worse']=sum(c['flow']<c[k] for c in articles.values())
    ok=not diff['sentence']['article_worse'] and all(by_arm['flow'][m]>by_arm[k][m]
            for k in ['sentence','attention','distance'] for m in ['exact','f1'])
    return dict(n=len(records),paragraphs=len(panels),articles=len(articles),aggregate=total,
                by_type=groups,arms=by_arm,flow_vs=diff,article_counts=list(articles.values()),passed=ok)

def run(raw):
    development()
    require(len(raw)==SIZE and hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==BLOB)
    lock=locked()
    require(lock=='0fc7808857c687eae5f41c4765999fc8db0704e00df65a86d774abafde3a2068')
    data=json.loads(raw)['data']
    proposed,panels=infer(data)
    commitment=sha(pack(proposed))
    result=rate(data,panels,proposed)
    return dict(scorer=sha(Path(__file__).read_bytes()),repo=REPO,revision=REV,blob=BLOB,raw_sha256=sha(raw),locked=lock,
           predictions=commitment,external_actions=0,authority='DENY_ALL',**result)

if __name__=='__main__':
    if sys.argv[1:]==['check']:print(development())
    else:
        require(sys.argv[1:]==['dev'])
        locked()
        print(json.dumps(run(acquire()),sort_keys=True,indent=1))
