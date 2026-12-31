"""Two phases. seal writes only predictions. score requires a separately accepted digest."""
from pathlib import Path
import hashlib,json,sys,collections
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import pizza_machine as base,pizza_scope as child,pizza_hia as h,pizza_dev as d,pizza_score as scorer
from pizza_fetch import sha
from pizza_dev import put,serial
from pizza_hia import check


def signature(text,vocab):
    events=base.lex(text,vocab)
    return tuple((ev,len(payload))for ev,payload in events)if events is not None else ()


def structure(top):
    if not isinstance(top,str):return ()
    return tuple(tok if tok.startswith('(')or tok==')'else''for tok in top.split())


def shape_lookup(split,texts,vocab):
    """Dev-only surface skeleton copying. No label-conditioned neighbor choice."""
    train=d.src('dev')
    labels=scorer.labels('dev')
    index=collections.defaultdict(list)
    for j,(x,t)in enumerate(zip(train,labels,strict=True)):
        if scorer.tree(t)[0]==tuple(x.split()):
            index[signature(x,vocab)].append((j,structure(t)))
    result=[]
    for i,x in enumerate(texts):
        choices=[t for j,t in index[signature(x,vocab)]if split!='dev'or j!=i]
        if not choices:
            result.append(None);continue
        tree=collections.Counter(choices).most_common(1)[0][0]
        v=iter(x.split())
        result.append(' '.join(token or next(v)for token in tree))
    return result


def specs():
    for name in ('hand','catalog','scopehand','scope','updated','scope_single','scope_reset','nowrap','hia'):
        if name in ('hand','catalog'):
            yield name,base.weights(),base.lexicon(catalog=name=='catalog')
        else:
            sub=name.removeprefix('scope_')
            w=child.weights(arm=sub if sub in ('single','reset','nowrap')else'scope')
            yield name,w,child.lexicon(learned=name=='updated',hand=name=='scopehand')


def models():
    return {name:dict(table=sha(w.tobytes()),lex=base.lex_digest(v),keys=len(v))for name,w,v in specs()}


def initial():
    b=(ROOT/'pizza_initial.json').read_bytes()
    check(sha(b)==scorer.INIT,'pre-dev seal')
    s=json.loads(b)
    check(s['module']==sha((ROOT/'pizza_machine.py').read_bytes()),'initial code')
    return s


def bind():
    return {n:sha((ROOT/n).read_bytes()) for n in (
            'pizza_machine.py','pizza_scope.py','pizza_hia.py','pizza_hia_gen.py','pizza_executor.hepta',
            'compiler.json','pizza_fetch.py','pizza_blobs.json','pizza_trial.py','pizza_score.py','pizza_dev.py',
            'PIZZA_PLAN_ZH.md','PIZZA_DEVELOP_ZH.md','pizza_initial.json','pizza_development.json')}


def protocol():
    return dict(source=bind(),models=models(),initial=scorer.INIT,expected=1357,
                primary='scope',implementation='hia',
                hia='4fb4a07873c9586088756eac9ea24e766bff4f2d15b0ba94ed5c505a63c4a0a4')


def predict(split,deps,replay):
    first=initial()
    manifest=serial([protocol()])
    if split=='dev':
        put('pizza_lock.json',manifest,replay)
    else:
        # Verify registered program and all fitted aliases before retrieving visible test fields.
        check((ROOT/'pizza_lock.json').read_bytes()==manifest,'lock drift')
    texts=d.src(split)
    (ROOT/'private').mkdir(exist_ok=True)
    vm=h.Engine(deps)
    check(vm.program.sha256==protocol()['hia'],'HIA identity')
    output={}
    state={}
    for name,w,v in specs():
        if name in ('hand','catalog'):
            z=base.batch(texts,w,v)
            if split=='dev':check(sha(serial(z))==first['arms'][name]['outputs'],'initial replay')
        elif name=='hia':
            z=h.batch(vm,[base.lex(x,v)for x in texts],w)
        else:
            z=child.batch(texts,w,v)
        if name=='scope':
            rows=[base.lex(t,v)for t in texts]
            occ=collections.Counter()
            def act(index):
                occ.update(map(int,index))
                return w[index]
            check(child.streams(rows,act)==z,'stream replay')
            state=dict(events=sum(occ.values()),addresses=len(occ))
        output[name]=z
    output['retrieval']=shape_lookup(split,texts,child.lexicon())
    check(output['scope']==output['hia'],'port mismatch')
    rec={}
    for k,v in output.items():
        raw=serial(v)
        rec[k]=dict(outputs=put('private/'+split+'_'+k+'.jsonl',raw,replay or (split=='dev'and k in first['arms'])))
    result=dict(split=split,n=len(texts),projection=sha(serial(texts)),arms=rec,hia=vm.details(),
                lock=sha(manifest),state=state)
    b=serial([result])
    key=put('pizza_'+split+'_seal.json',b,replay)
    print('register',result['lock'],'seal',key,'n',len(texts),'state',state,flush=True)
    return key


def secondary(split,receipt):
    pred=scorer.projections(split,receipt)
    texts=d.src(split)
    targets=scorer.labels(split)
    signatures=child.lexicon()
    train=d.src('dev')
    known=set(train)
    types={signature(x,signatures)for x in train}
    forms={structure(t)for t in scorer.labels('dev')}
    subgroups=collections.defaultdict(list)
    hist=collections.Counter()
    for i,(x,g)in enumerate(zip(texts,targets,strict=True)):
        subgroups['source_seen'if x in known else'source_novel'].append(i)
        subgroups['lexical_seen'if signature(x,signatures)in types else'lexical_novel'].append(i)
        subgroups['structure_seen'if structure(g)in forms else'structure_novel'].append(i)
        y,nodes=scorer.tree(g)
        hist.update(set(k for k,_,_ in nodes))
    extra={}
    for name,ids in subgroups.items():
        extra[name]=dict(n=len(ids),exact={k:sum(isinstance(v[i],str)and v[i].split()==targets[i].split()for i in ids)
                        for k,v in pred.items()})
    return dict(rows_by_node=dict(hist),subgroups=extra)


def score(split,expected,replay):
    b=(ROOT/('pizza_'+split+'_seal.json')).read_bytes()
    check(sha(b)==expected,'seal mismatch')
    rec=json.loads(b)
    check(rec['lock']==sha(serial([protocol()]))and rec['split']==split,'scope mismatch')
    result=scorer.evaluate(split,rec)
    result.update(seal=expected,diagnostic=secondary(split,rec))
    raw=scorer.stable(result)
    print('scores',put('pizza_'+split+'_score.json',raw,replay))
    for k,v in result['results'].items():
        row=v['groups']['all']
        print(k,row['exact'],row['restore'],round(row['f1'],6))
    return result


if __name__=='__main__':
    mode,arg=sys.argv[1:3]
    replay='--check'in sys.argv
    if mode=='develop':
        score('dev',predict('dev',Path(arg),replay),replay)
    elif mode=='predict':predict('test',Path(arg),replay)
    elif mode=='score':score('test',arg,replay)
    else:raise ValueError('mode')
