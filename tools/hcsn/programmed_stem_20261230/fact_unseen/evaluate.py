"""Predict every question, score only after inference over the whole split."""
from pathlib import Path
import json,sys,re
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from panels import S,T,Resolver,Reject,old,panels,need,sha
import algebra as A
from direct import Direct

ARMS=('old','empty',*A.PROFILES,'direct')
# Preserve direction, relation, tense, mood and question words. Rename concrete
# entities, classes, colors and objects in their own namespaces.
TYPES={w:i for i,vs in enumerate([A.PEOPLE,A.PLACES,A.KINDS,A.SHADES,A.OBJECTS]) for w in vs}
NOUN=re.compile(r'\b(?:box of chocolates|[a-z]+)\b')


def signatures(story,question):
    raw='\n'.join(' '.join(s.lower().split()) for s in [*story,question])
    seen={}
    def replace(m):
        name=A.PLURAL.get(m[0],m[0])
        if name not in TYPES:
            return name
        typ=TYPES[name]
        found=seen.setdefault(typ,{})
        return '<%d.%d>'%(typ,found.setdefault(name,len(found)))
    return sha(raw.encode()),sha(NOUN.sub(replace,raw).encode())


def stream_keys(messages):
    context=[]
    for reset,msg in messages:
        if reset:
            context=[]
        if msg.endswith('?'):
            yield signatures(context,msg)
        else:
            context.append(msg)


def answer(func,*args):
    try:
        return func(*args),'ok'
    except Reject as e:
        return None,str(e)


def live(stream,lex,dictionary):
    # The question path never mutates another story's evidence. Empty is a
    # separate, freshly constructed controller with the same lexical priors.
    profiles=('direct',) if dictionary else ('empty',*A.PROFILES)
    blank=A.Relations(lex.spec) if not dictionary else None
    guesses=[]
    for reset,msg in stream:
        if reset:
            state=Direct() if dictionary else A.Relations(lex.spec)
            failure=None
        ask=msg.endswith('?')
        if failure:
            if ask:
                guesses.append({a:(None,failure) for a in profiles})
            continue
        try:
            rec=A.parse(msg,lex,dictionary)
        except Reject as e:
            if ask:
                guesses.append({a:(None,str(e)) for a in profiles})
            else:
                failure='context_'+str(e)
            continue
        if not ask:
            state.update(rec)
        elif dictionary:
            guesses.append({'direct':answer(state.query,rec)})
        else:
            result={p:answer(state.query,rec,p) for p in A.PROFILES}
            result['empty']=answer(blank.query,rec,'full')
            guesses.append(result)
    return guesses


def predict(messages,lex,previous):
    obs=list(messages)
    before=old(obs,previous)
    matrix=live(obs,lex,False)
    direct=live(obs,lex,True)
    return [(s,dict(old=o,**m,**d)) for s,o,m,d in zip(
        stream_keys(obs),before,matrix,direct,strict=True)]


def stats(rows,labels):
    scores={a:dict(correct=0,wrong=0,refused=0) for a in ARMS}
    mismatch=0
    for (_,gs),y in zip(rows,labels,strict=True):
        mismatch+=gs['full']!=gs['direct']
        for a,(v,status) in gs.items():
            scores[a]['correct' if v==y else ('refused' if v is None else 'wrong')]+=1
    return dict(n=len(labels),arms=scores,disagreement=mismatch)


def detail(rows,labels):
    out=stats(rows,labels)
    out['status']={a:Counter(gs[a][1] for _,gs in rows) for a in ARMS}
    out['sha']={a:sha(json.dumps([v[a] for _,v in rows]).encode()) for a in ARMS}
    out['change']={}
    for a,b in [('old','full'),('literal','logic'),('logic','context'),('context','full')]:
        v=Counter()
        for (_,gs),y in zip(rows,labels,strict=True):
            if gs[a][0]!=gs[b][0]:
                v['changed']+=1
                v['gain']+=gs[b][0]==y
                v['loss']+=gs[a][0]==y
        out['change'][a+'_'+b]=v
    return out


def verify_frozen():
    frozen=json.loads((HERE/'FROZEN.json').read_bytes())
    for name,digest in frozen['pins'].items():
        need(sha((HERE/name).read_bytes())==digest,'frozen '+name)
    return sha((HERE/'FROZEN.json').read_bytes())


def run(raw,split):
    pin=verify_frozen() if split=='test' else None
    lex=A.Lexicon()
    need(lex.spec==json.loads(json.dumps(A.author())),'deterministic authoring')
    resolver=Resolver(T.WEIGHTS)
    pending=[]
    for task,buf in panels(raw,split):
        rows=predict(T.view(buf),lex,resolver)
        need(len(rows)==1000,'whole task')
        pending.append((task,buf,rows))
    prior=[set(),set()]
    passed=[set(),set()]
    if split=='test':
        for _,d in panels(raw,'train'):
            for sig in stream_keys(T.view(d)):
                for k in (0,1):
                    prior[k].add(sig[k])
    report={}
    for task,buf,rows in pending:
        labels=T.gold(buf)
        complete=detail(rows,labels)
        if split=='train':
            prev=json.loads((HERE/'OLD_DEV.json').read_bytes())[str(task)]
            need(complete['sha']['old']==prev['digest'] and sha(buf)==prev['file'],'old replay')
        item=dict(file=sha(buf),full=complete)
        for k,name in enumerate(('text','shape')):
            keep=[]
            repeated=overlap=0
            for j,(sig,_) in enumerate(rows):
                if sig[k] in prior[k]:
                    overlap+=1
                elif sig[k] in passed[k]:
                    repeated+=1
                else:
                    keep.append(j)
                passed[k].add(sig[k])
            item[name]=dict(overlap=overlap,repeated=repeated,
              **stats([rows[j] for j in keep],[labels[j] for j in keep]))
        report[task]=item
        print(split,task,[complete['arms'][a]['correct'] for a in ARMS],
          complete['status']['full'],complete['disagreement'],flush=True)
    return dict(source=S.PIN,split=split,lock=pin,weights=sha((HERE/'WEIGHTS.json').read_bytes()),tasks=report)


if __name__=='__main__':
    need(sys.argv[2] in ('train','test'),'split')
    result=run(S.obtain(sys.argv[1]),sys.argv[2])
    with Path(sys.argv[3]).open('x') as target:
        target.write(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n')
