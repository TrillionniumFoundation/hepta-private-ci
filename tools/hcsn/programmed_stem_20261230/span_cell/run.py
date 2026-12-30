"""Fixed, public dev replay. No raw source, answer or question copied into the report."""
from collections import Counter,defaultdict
import hashlib,json,re,string,sys
from urllib.request import urlopen
from pathlib import Path
from reader import Passage,ARMS,ROOT
REPO='rajpurkar/SQuAD-explorer'
REV='eee5fdbf62f8613a7812b03419e6b29617b74fd1'
PATH='dataset/dev-v1.1.json'
BLOB='e9a3f913ad1468ebe105b891334ca7b0bc0e2510'
SIZE=4854279

def require(v):
    if not v:raise ValueError('corpus or model identity')

def sha(b):return hashlib.sha256(b).hexdigest()
def pack(o):return json.dumps(o,sort_keys=True,separators=(',',':')).encode()

def acquire():
    with urlopen('https://raw.githubusercontent.com/'+REPO+'/'+REV+'/'+PATH,timeout=120) as f:
        raw=f.read(SIZE+1)
    require(len(raw)==SIZE and hashlib.sha1(b'blob '+str(SIZE).encode()+b'\0'+raw).hexdigest()==BLOB)
    return raw

def locked():
    b=(ROOT/'FROZEN.json').read_bytes()
    for name,s in json.loads(b).items():require(sha((ROOT/name).read_bytes())==s)
    return sha(b)

def norm(text):
    t=text.lower().translate(str.maketrans('','',string.punctuation))
    return ' '.join(re.sub(r'\b(a|an|the)\b',' ',t).split())

def score(out,answers):
    exact=f1=0
    c=Counter(out.split())
    for y in answers:
        exact=max(exact,int(y==out))
        d=Counter(y.split())
        n=(c&d).total()
        if n:f1=max(f1,2*n/(c.total()+d.total()))
    return exact,f1

def development():
    cases=[('Merle won the first trophy in 1984. Dia took the title in 1989.',
        'When did Dia take the title?','1989'),
        ('The signal arrived in Prague on March 3, 1970.','Where did the signal arrive?','Prague'),
        ('The cloud rose over Helena.','When did blue birds fly?','')]
    for text,q,want in cases:
        _,idx=Passage(text).predict(q)
        a,b=idx[ARMS.index('flow')]
        require(text[a:b]==want)
    require(norm('A red, striped fox!')=='red striped fox')
    require(score('a b b',{'b c'})==(0,.4))
    return len(cases)

def infer(data):
    output=[]
    panels=[]
    for idx,article in enumerate(data):
        for p in article['paragraphs']:
            source=p['context']
            ref=Passage(source)
            spans=frozenset(ref.span) if ref.parts else frozenset()
            panels.append((idx,source,spans))
            for entry in p['qas']:
                task,coords=ref.predict(entry['question'])
                require(all(z==(-1,-1) or z in spans for z in coords))
                output.append((len(panels)-1,task,coords))
    return output,panels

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
            answers.append(hit)
            c=by_arm[k]
            c.update(n=1,exact=hit,f1=f,position=int((a,b) in gold),empty=int(value==''),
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
    lock=locked()
    data=json.loads(raw)['data']
    proposed,panels=infer(data)
    commitment=sha(pack(proposed))
    result=rate(data,panels,proposed)
    return dict(repo=REPO,revision=REV,blob=BLOB,raw_sha256=sha(raw),locked=lock,
           predictions=commitment,external_actions=0,authority='DENY_ALL',**result)

if __name__=='__main__':
    if sys.argv[1:]==['check']:print(development())
    else:
        require(sys.argv[1:]==['dev'])
        locked()
        print(json.dumps(run(acquire()),sort_keys=True,indent=1))
