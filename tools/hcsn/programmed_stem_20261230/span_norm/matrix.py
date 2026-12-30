"""Matched ablations. Acquires only pinned public bytes, retains only aggregate counts."""
from matched import HERE,ARMS,RIVALS,MAIN,Matched,require,source,direct_check
import io,json,hashlib,sys
from zipfile import ZipFile
from collections import Counter,defaultdict
from run import norm,score,sha,pack
URL='https://dl.fbaipublicfiles.com/dynabench/qa/aqa_v1.0.zip'
ZIP_SHA='f4f3c23224a5060b28c35e35581bd5cf46256dda3665418fb83d036d0e0c93cf'
SPLITS={'1_dbidaf':574087,'2_dbert':579017,'3_droberta':626723}
def locked():
    require(source.locked()=='0fc7808857c687eae5f41c4765999fc8db0704e00df65a86d774abafde3a2068')
    b=(HERE/'FROZEN.json').read_bytes()
    for k,v in json.loads(b).items():require(sha((HERE/k).read_bytes())==v)
    return sha(b)

def checked_download(url,size,h):
    for suffix in ('','?v=1','?raw=1'):
        try:
            with source.urlopen(url+suffix,timeout=90) as f:b=f.read(size+1)
            if len(b)==size and sha(b)==h:return b
        except OSError:continue
    raise ValueError('pinned bytes unavailable')

def acquire():
    squad=checked_download('https://raw.githubusercontent.com/'+source.REPO+'/'+source.REV+'/'+source.PATH,
        source.SIZE,'95aa6a52d5d6a735563366753ca50492a658031da74f301ac5238b03966972c9')
    aqa=checked_download(URL,9018914,ZIP_SHA)
    return squad,aqa

def load_inputs(squad,aqa):
    require(len(squad)==source.SIZE and hashlib.sha1(b'blob '+str(len(squad)).encode()+b'\0'+squad).hexdigest()==source.BLOB)
    out={'squad':squad}
    require(len(aqa)==9018914 and sha(aqa)==ZIP_SHA)
    with ZipFile(io.BytesIO(aqa)) as z:
        for s,size in SPLITS.items():
            name=s+'/dev.json'
            require(z.namelist().count(name)==1 and z.getinfo(name).file_size==size)
            out[s]=z.read(name)
    return out

def infer(data):
    panels=[]
    pred=[]
    faces=defaultdict(set)
    def note(key,a,b):
        faces[key+'_literal'].add((a,b))
        faces[key+'_fold'].add(tuple(' '.join(s.casefold().split()) for s in (a,b)))
    for idx,article in enumerate(data):
        for p in article['paragraphs']:
            doc=p['context']
            m=Matched(doc)
            spans=frozenset(m.span) if m.parts else frozenset()
            panels.append((idx,doc,spans))
            note('context',doc,'')
            for e in p['qas']:
                q=e['question']
                note('query','',q)
                note('pair',doc,q)
                intent,coords=m.predict(q)
                require(len(coords)==len(ARMS) and all(z==(-1,-1) or z in spans for z in coords))
                pred.append((len(panels)-1,intent,coords))
    return pred,panels,faces

def rate(data,out,panels):
    records=[e for a in data for p in a['paragraphs'] for e in p['qas']]
    require(len(records)==len({e['id'] for e in records}))
    metrics=defaultdict(Counter)
    by_article=defaultdict(Counter)
    groups=defaultdict(Counter)
    diff=defaultdict(Counter)
    totals=Counter()
    ix=ARMS.index(MAIN)
    for e,(pi,task,coords) in zip(records,out,strict=True):
        idx,doc,spans=panels[pi]
        targets=set()
        ans=set()
        for item in e['answers']:
            a=item['answer_start']
            b=a+len(item['text'])
            require(a>=0 and b<=len(doc) and doc[a:b]==item['text'])
            targets.add((a,b))
            ans.add(norm(item['text']))
        require(ans)
        tmp={}
        for a,b in set(coords):
            value=doc[a:b]
            exact,f=score(norm(value),ans)
            tmp[a,b]=(int(bool(value) and exact),exact,f,int((a,b) in targets),int(not value))
        main=tmp[coords[ix]][0]
        for name,z in zip(ARMS,coords,strict=True):
            hit,exact,f,ok,empty=tmp[z]
            metrics[name].update(exact=hit,official_normalized=exact,f1=f,position=ok,empty=empty,
                                 wrong_nonempty=1-hit-empty)
            diff[name].update(gain=int(main>hit),loss=int(main<hit),moved=int(z!=coords[ix]))
            by_article[idx][name]+=hit
        for g in (groups[task],totals):
            g.update(n=1,candidate_position=int(bool(spans&targets)),rejected=int(coords[ix]==(-1,-1)),main=main)
            for name in RIVALS:g[name]+=tmp[coords[ARMS.index(name)]][0]
    for name,v in metrics.items():
        require(v['exact']+v['empty']+v['wrong_nonempty']==len(out))
        v['f1']=round(100*v['f1']/len(out),7)
        require(diff[name]['gain']-diff[name]['loss']==metrics[MAIN]['exact']-v['exact'])
        diff[name].update(article_better=sum(t[MAIN]>t[name] for t in by_article.values()),
                          article_worse=sum(t[MAIN]<t[name] for t in by_article.values()))
    passed=all(metrics[MAIN][m]>metrics[a][m] for a in RIVALS for m in ('exact','f1'))
    return dict(metrics=metrics,main_vs=diff,totals=totals,by_type=groups,passed=passed,
                paragraphs=len(panels),articles=len(by_article))

def run(squad,aqa):
    lock=locked()
    checks=direct_check()
    inputs=load_inputs(squad,aqa)
    corpora={s:json.loads(b)['data'] for s,b in inputs.items()}
    # Infer and commit all four sets before reading any reference fields.
    done={s:infer(v) for s,v in corpora.items()}
    hashes={s:sha(pack(v[0])) for s,v in done.items()}
    out={}
    for s,(pred,panels,faces) in done.items():
        common={r:{k:len(t & other[k]) for k,t in faces.items()} for r,(_,_,other) in done.items()}
        out[s]=dict(predictions=hashes[s],input_sha256=sha(inputs[s]),shared_unique=common,
                    **rate(corpora[s],pred,panels))
    return dict(main=MAIN,rivals=RIVALS,checked_scores=checks,locked=lock,zip_sha256=ZIP_SHA,
                splits=out,passed=all(out[s]['passed'] for s in SPLITS),external_actions=0)
if __name__=='__main__':
    locked()
    if sys.argv[1:]==['check']:print(direct_check())
    else:
        require(sys.argv[1:]==['dev'])
        print(json.dumps(run(*acquire()),sort_keys=True,indent=1))
