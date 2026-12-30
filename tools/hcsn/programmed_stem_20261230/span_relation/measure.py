"""Public evaluation of fixed event directions. No parameters are selected by outcomes."""
from roles import *
import matrix
from run import norm,score
from collections import Counter,defaultdict
ML_URL='https://dl.fbaipublicfiles.com/MLQA/MLQA_V1.zip'
ML_SHA='246e8089933d13007fe80684d5c5c0713d6834cf8b3b4a0ec7c66f0a0d2baac8'
ML_SIZE=75719050
MNAME='MLQA_V1/dev/dev-context-en-question-en.json'
def frozen():
    require(matrix.locked()=='cfe505e637d0292464ba671d910ae9f8869b48cf98f9f5ad8ae0793c6dc3482f')
    b=(HERE/'FROZEN.json').read_bytes()
    for k,h in json.loads(b).items():require(sha((HERE/k).read_bytes())==h)
    return sha(b)
def acquire():
    upstream=matrix.load_inputs(*matrix.acquire())
    b=matrix.checked_download(ML_URL,ML_SIZE,ML_SHA)
    with matrix.ZipFile(matrix.io.BytesIO(b)) as z:
        require(z.namelist().count(MNAME)==1 and z.getinfo(MNAME).file_size==1191027)
        upstream['mlqa']=z.read(MNAME)
    return upstream

def infer(data):
    field=Columns()
    pred=[]
    docs=[]
    texts=defaultdict(set)
    groups=Counter()
    for article in data:
        for p in article['paragraphs']:
            doc=p['context']
            ix=len(docs)
            docs.append(doc)
            obj=Relation(doc)
            spans=set(obj.span if obj.parts else [])
            texts['context'].add(doc)
            for e in p['qas']:
                q=e['question']
                texts['question'].add(q)
                texts['pair'].add((doc,q))
                kind,col,n,coords=obj.predict(q,field)
                require(len(coords)==len(ROUTES) and all(z==(-1,-1) or z in spans for z in coords))
                require(coords[0]==coords[-1])
                if n==0:require(all(coords[j]==coords[0] for j in (2,3,4,5,6,9)))
                pred.append((ix,kind,col,n,coords))
                if n:groups[FIELD['names'][col]]+=1
    return pred,docs,texts,groups

def score_all(data,pred,docs):
    records=[e for a in data for p in a['paragraphs'] for e in p['qas']]
    tally=Counter()
    metrics={k:defaultdict(Counter) for k in ('all','triggered')}
    by_question=defaultdict(Counter)
    require(len(records)==len({e['id'] for e in records}))
    for e,(idx,kind,col,n,coords) in zip(records,pred,strict=True):
        doc=docs[idx]
        refs=set()
        positions=set()
        for item in e['answers']:
            a=item['answer_start']
            t=item['text']
            b=a+len(t)
            require(0<=a<=b<=len(doc) and doc[a:b]==t)
            positions.add((a,b))
            refs.add(norm(t))
        require(refs)
        values={}
        for z in set(coords):
            raw=doc[z[0]:z[1]]
            hit,f=score(norm(raw),refs)
            values[z]=int(bool(raw) and hit),f,int(z in positions),int(not raw)
        old_hit=values[coords[0]][0]
        changed=coords[6]!=coords[0]
        for g in (tally,by_question[kind]):
            g.update(n=1,parse_and_parent=int(col>=0),triggered=int(n>0),changed=int(changed),
                     parent=old_hit,flow=values[coords[6]][0])
        for k,z in zip(ROUTES,coords,strict=True):
            hit,f,ok,empty=values[z]
            for s in (('all','triggered') if n else ('all',)):
                metrics[s][k].update(n=1,hit=hit,f1=f,position=ok,reject=empty,changed=int(z!=coords[0]),
                    gain=int(hit>old_hit),loss=int(hit<old_hit))
    for batch in metrics.values():
        for k,v in batch.items():
            v['f1']=round(100*v['f1']/v['n'],7)
            require(v['hit']-batch['parent']['hit']==v['gain']-v['loss'])
        require(batch['withdraw']==batch['parent'])
    return dict(metrics=metrics,counts=tally,by_type=by_question)

def withdrawal():
    # Every question uses all other columns as negative controls.
    field=Columns()
    r=Relation('Alba defeated Miro. Miro defeated Dara. Alba invited Miro. Miro invited Dara.')
    probes=['Who did Miro defeat?','Who invited Miro?','Who did Miro invite?',
        'Who did Miro appoint?','Who did Miro invite and defeat?','How tall was the hill?']
    baseline=[r.predict(q,field) for q in probes]
    n=outside=edits=0
    for i,name in enumerate(FIELD['names']):
        field.withdraw(name)
        for q,ref in zip(probes,baseline):
            new=parse(q,field)
            if ref[1]!=i:
                require(new==parse(q,Columns()))
                if new:
                    left=r.add(new,field)[0]
                    right=r.add(new,Columns())[0]
                    require(np.array_equal(left,right))
                outside+=1
            else:
                require(new is None)
                edits+=1
            n+=1
        field.restore()
        require([r.predict(q,field) for q in probes]==baseline)
    return dict(probes=n,outside=outside,withdrawn=edits,restored=len(FIELD['names']),unexpected=0)

def run(inputs):
    lock=frozen()
    controlled=examples()
    require(controlled['correct']==controlled['n']==24)
    smoke=withdrawal()
    blocks={k:json.loads(b)['data'] for k,b in inputs.items()}
    done={k:infer(v) for k,v in blocks.items()}
    hashes={k:sha(pack(z[0])) for k,z in done.items()}
    all_results={}
    for k,(pred,docs,texts,groups) in done.items():
        common={s:{p:len(v&x[2][p]) for p,v in texts.items()} for s,x in done.items()}
        all_results[k]=dict(shared=common,groups=groups,input_sha256=sha(inputs[k]),predictions=hashes[k],
                            **score_all(blocks[k],pred,docs))
    def better(k,v):
        m=all_results[k]['metrics']['all']
        return all(m['flow'][key]>m[v][key] for key in ('hit','f1'))
    passed=all(better(k,'parent') for k in [*matrix.SPLITS,'mlqa']) and all(
        better('mlqa',u) for u in ['undirected','direct','exp_role'])
    return dict(lock=lock,shape=[len(FIELD['entries']),len(FIELD['names'])],zip_sha256=ML_SHA,
        controlled={k:sum(row['output'][j]==row['expected'] for row in controlled['rows']) for j,k in enumerate(ROUTES)},
        withdrawals=smoke,splits=all_results,passed=passed,external_actions=0)
if __name__=='__main__':
    frozen()
    if sys.argv[1:]==['check']:print(examples()['correct'],withdrawal())
    else:
        require(sys.argv[1:]==['dev'])
        print(json.dumps(run(acquire()),sort_keys=True,indent=1))
