"""A frozen English MLQA test split. Scores are read only after all decisions."""
from grow import *
import measure as source
import hia_theta as ht
from run import norm,score
matrix=source.matrix
TEST='MLQA_V1/test/test-context-en-question-en.json'

def locked():
    require(source.frozen()=='8e4c0514359fbc85a8202087be59aad1f189f3d8b2e638201e69f703108a1749')
    b=(HERE/'LOCK.json').read_bytes()
    for k,h in json.loads(b).items():require(sha((HERE/k).read_bytes())==h)
    return sha(b)

def inputs(cache=None):
    def get(k,url,size,h):
        if cache is None:return matrix.checked_download(url,size,h)
        b=(Path(cache)/k).read_bytes()
        require(len(b)==size and sha(b)==h)
        return b
    first=matrix.source
    s=get('squad.json','https://raw.githubusercontent.com/'+first.REPO+'/'+first.REV+'/'+first.PATH,
            first.SIZE,'95aa6a52d5d6a735563366753ca50492a658031da74f301ac5238b03966972c9')
    a=get('aqa.zip',matrix.URL,9018914,matrix.ZIP_SHA)
    b=get('mlqa.zip',source.ML_URL,source.ML_SIZE,source.ML_SHA)
    docs=matrix.load_inputs(s,a)
    with matrix.ZipFile(matrix.io.BytesIO(b)) as z:
        require(z.namelist().count(source.MNAME)==1 and z.getinfo(source.MNAME).file_size==1191027)
        docs['mlqa']=z.read(source.MNAME)
    def passages(blob):
        return [p['context'] for a in json.loads(blob)['data'] for p in a['paragraphs']]
    streams=[passages(docs['squad']),[d for t in matrix.SPLITS for d in passages(docs[t])],passages(docs['mlqa'])]
    return streams,b

def test_bytes(zipped):
    require(sha(zipped)==source.ML_SHA)
    with matrix.ZipFile(matrix.io.BytesIO(zipped)) as z:
        require(z.namelist().count(TEST)==1 and z.getinfo(TEST).file_size==12470555)
        return z.read(TEST)

def predict(doc,q,snapshots,full):
    common=doc.scores(q)
    best=lambda s:doc.span[int(np.argmax(s))]
    bare=best(common[1][PARENT]) if common[1] is not None else (-1,-1)
    old_pos,k,c=read(doc,q,EMPTY,shared=common)
    old_vocab=any(m.group().lower() in KNOWN for m in TOK.finditer(q))
    candidates=[(a,'theta') for a in snapshots]+[(snapshots[-1],mode)
        for mode in ('flat','direct','reverse')]+[(full,'flat'),(EMPTY,'theta')]
    checks=[read(doc,q,v,mode,common) for v,mode in candidates]
    pos=[bare,old_pos]+[x[0] for x in checks]
    require(len(pos)==len(ARMS) and pos[-1]==old_pos)
    if old_vocab:require(all(z==old_pos for z in pos[2:]))
    return pos,old_vocab,[int(x[1]>=len(KNOWN) and x[2]) for x in checks]

def infer(data,streams,snapshots,full):
    prior={v for docs in streams for v in docs}
    folds={fold(v) for v in prior}
    contexts=set()
    counters=Counter()
    rows=[]
    text=[]
    for article in data:
        for group in article['paragraphs']:
            doc=group['context']
            contexts.add(doc)
            i=len(text)
            text.append(doc)
            model=Relation(doc)
            spans=set(model.span if model.parts else [])
            new=fold(doc) not in folds
            for e in group['qas']:
                pos,guard,trig=predict(model,e['question'],snapshots,full)
                require(all(z==(-1,-1) or z in spans for z in pos))
                rows.append((i,new,guard,trig,pos))
                counters.update(n=1,literal=int(doc in prior),folded=int(not new),protected=int(guard),
                               protected_change=int(guard and len(set(pos[1:]))>1))
    counters.update(contexts=len(contexts),overlap_literal=len(contexts&prior),
                    overlap_folded=sum(fold(t) in folds for t in contexts))
    return rows,text,counters

def rate(data,rows,text):
    items=[e for a in data for p in a['paragraphs'] for e in p['qas']]
    require(len(items)==len({e['id'] for e in items}))
    results={s:defaultdict(Counter) for s in ('all','novel','unprotected','activated')}
    stages=defaultdict(Counter)
    bad_offset=0
    for e,(pi,new,guard,trig,pos) in zip(items,rows,strict=True):
        doc=text[pi]
        refs=set()
        targets=set()
        for v in e['answers']:
            a=v['answer_start']
            b=a+len(v['text'])
            refs.add(norm(v['text']))
            if 0<=a<=b<=len(doc) and doc[a:b]==v['text']:targets.add((a,b))
            else:bad_offset+=1
        require(refs)
        vals={}
        for a,b in set(pos):
            s=doc[a:b]
            hit,f=score(norm(s),refs)
            vals[a,b]=int(bool(s) and hit),f,int((a,b) in targets),int(not s)
        parent=vals[pos[1]][0]
        for k,(name,z) in enumerate(zip(ARMS,pos,strict=True)):
            hit,f1,location,empty=vals[z]
            for group,include in [('all',True),('novel',new),('unprotected',new and not guard),
                                  ('activated',new and bool(trig[2]))]:
                if include:
                    results[group][name].update(n=1,exact=hit,f1=f1,position=location,reject=empty,
                      activated=trig[k-2] if k>=2 else 0,moved=int(z!=pos[1]),gain=int(hit>parent),loss=int(hit<parent))
            if new and 2<=k<=4:
                old=vals[pos[k-1]][0]
                stages[name].update(moved=int(z!=pos[k-1]),gain=int(hit>old),loss=int(hit<old),
                     any_previous_activation=int(k>=3 and trig[k-3] and pos[k-1]!=z))
    for t in results.values():
        if not t:continue
        for name,v in t.items():
            require(v['exact']-t['old']['exact']==v['gain']-v['loss'])
            v['f1']=round(100*v['f1']/v['n'],7)
        require(t['old']==t['reverted'])
    v=results['novel']
    tests=[('gen1','old'),('gen2','gen1'),('gen3','gen2'),('gen3','direct'),('gen3','flat')]
    passed=bool(v) and all(v[a][k]>v[b][k] for a,b in tests for k in ('exact','f1'))
    return dict(results=results,stages=stages,passed=passed,invalid_reference_offsets=bad_offset)

def checks():
    q='Who did Miro defeat?'
    obj=Relation('Alba defeated Miro. Miro defeated Dara. Alba invited Miro. Miro invited Dara.')
    before=read(obj,q,EMPTY)
    require(before==read(obj,q,EMPTY.minus(FIELD['names'].index('invite'))))
    require(obj.doc[slice(*before[0])]=='Dara')
    try:
        f=r.Columns()
        f.withdraw('invite')
        obj.predict(q,f)
    except ValueError:pass
    else:raise ValueError('old counterexample no longer fails')
    stages=[['Alba was greeted by Miro.'],[],['The sky was painted by Genny.']]
    h,full,a=grow(stages,'hia')
    m,full2,b=grow(stages,'q24')
    require(h==m and full==full2)
    return [v.version for v in h]

def run(cache=None,backend='hia'):
    lock=locked()
    sanity=checks()
    streams,archive=inputs(cache)
    snapshots,full,audit=grow(streams,backend)
    versions=[v.version for v in snapshots]+[full.version]
    raw=test_bytes(archive)
    data=json.loads(raw)['data']
    rows,docs,counters=infer(data,streams,snapshots,full)
    fingerprint=sha(pack(rows))
    return dict(backend=backend,lock=lock,test_sha256=sha(raw),sanity=sanity,counters=counters,
          predictions=fingerprint,versions=versions,editor=audit,external_actions=0,authority='DENY_ALL',
          **rate(data,rows,docs))

if __name__=='__main__':
    locked()
    if sys.argv[1:]==['check']:print(checks())
    else:
        require(sys.argv[1:]==['test'])
        print(json.dumps(run(),sort_keys=True,indent=1))
