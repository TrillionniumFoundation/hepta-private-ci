from pathlib import Path
import sys,os,json,hashlib,collections,random
from collections import defaultdict,Counter
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import pizza_machine as base,pizza_scope as model,pizza_hia as h
from pizza_score import tree,labels,report
from pizza_dev import src
from pizza_cross import parse
from pizza_trial import shape_lookup,signature
from pizza_fetch import sha

def need(q,what):
    if not q:raise ValueError(what)


def strip(x):
    if isinstance(x,str):return None
    tag,kids=x
    return (tag,tuple(strip(y)for y in kids if not isinstance(y,str)))


def clauses(x):
    yield x[0],tuple(c[0]for c in x[1])
    for c in x[1]:yield from clauses(c)


def dev_rules():
    gold=labels('dev')
    inventory=Counter(strip(parse(y)[2])for y in gold)
    rules=defaultdict(set)
    for key in inventory:
        for tag,children in clauses(key):rules[tag].add(children)
    return inventory,{tag:tuple(sorted(prod))for tag,prod in rules.items()}

SEED=4733102520601
N=256
VOCAB={
 'NUMBER':('two','three','four','five','six'),
 'SIZE':('small','medium','large'),
 'TOPPING':('olives','onions','bacon','tomatoes','mushrooms','cheese','ham','pepperoni','garlic','spinach'),
 'STYLE':('thin crust','deep dish','thick crust'),
 'DRINKTYPE':('water','coke','sprite','pepsi','lemonade'),
 'CONTAINERTYPE':('bottles','cans'),
 'QUANTITY':('extra','light')
}


def abstract(root,rng,rules):
    prod=rng.choice(rules[root])
    return root,tuple(abstract(y,rng,rules)for y in prod)


def populate(x,rng):
    t,ch=x
    if not ch:return (t,rng.choice(VOCAB[t]))
    return (t,tuple(populate(a,rng)for a in ch))


def emit(x,aliases=None):
    tag,ch=x
    if isinstance(ch,str):return [tag,(aliases or {}).get((tag,ch),ch)]
    if tag=='ORDER':
        buf=['ORDER','please bring']
        for i,c in enumerate(ch):
            if i:buf.append('and')
            buf.append(emit(c,aliases))
        buf.append('for the table')
        return buf
    if tag=='PIZZAORDER':
        buf=['PIZZAORDER']
        meal=False
        for c in ch:
            if c[0] in ('TOPPING','NOT','COMPLEX_TOPPING') and not meal:
                buf.append('pizzas with')
                meal=True
            if c[0]=='NOT':buf.append('without')
            elif isinstance(buf[-1],list) and c[0] in ('TOPPING','COMPLEX_TOPPING')and meal:
                buf.append('and')
            buf.append(emit(c,aliases))
        if not meal:buf.append('pizzas')
        return buf
    if tag=='DRINKORDER':
        buf=[tag]
        for i,c in enumerate(ch):
            if i and ch[i-1][0]=='CONTAINERTYPE':buf.append('of')
            buf.append(emit(c,aliases))
        return buf
    return [tag]+[emit(c,aliases)for c in ch]


def flush(node,tagged):
    if isinstance(node,str):return node
    inner=' '.join(flush(v,tagged)for v in node[1:])
    return '('+node[0]+' '+inner+' )'if tagged else inner


def alias_map():
    lookup={};weights={}
    rng=random.Random(SEED+710)
    for tag,phrases in sorted(VOCAB.items()):
        k=base.TAGS.index(tag)
        for phrase in phrases:
            word=''.join(rng.choice('abcdefghijklmnopqrstuvwxyz')for _ in range(9))
            need(word not in lookup.values(),'nonce collision')
            lookup[tag,phrase]=word
            model.edit(weights,[word],k)
    return lookup,weights


def groups():
    old,rules=dev_rules()
    rng=random.Random(SEED)
    aliases,_=alias_map()
    out=defaultdict(list)
    for i in range(N):
        q=abstract('ORDER',rng,rules)
        z=populate(q,rng)
        out['recombine'].append(emit(z))
        out['nonce'].append(emit(z,aliases))
        out['reverse_items'].append(emit(('ORDER',tuple(reversed(z[1])))))
        # Root arity larger than any development order. Reuse observed subordinate productions.
        kids=tuple(abstract(rng.choice(('PIZZAORDER','DRINKORDER')),rng,rules)for _ in range(6))
        out['wide'].append(emit(populate(('ORDER',kids),rng)))
        # The two postposed markers have the same event id but opposite required scopes.
        main,extra=rng.sample(VOCAB['TOPPING'],2)
        size=rng.choice(VOCAB['SIZE'])
        amount=rng.choice(VOCAB['NUMBER'])
        for negative in (False,True):
            leaf=['TOPPING',main]
            content=['PIZZAORDER',['NUMBER',amount],['SIZE',size],'pizzas with',
                      ['NOT',leaf]if negative else leaf,'excluded'if negative else 'included',
                      'and',['TOPPING',extra]]
            out['delayed_cue'].append(['ORDER',content])
    return old,rules,out


def numeric(vals):
    return {k:sum(v)for k,v in vals.items()}


def measure(nodes,old,rules,model_set,vm,nonce):
    xs=[flush(q,False)for q in nodes]
    ys=[flush(q,True)for q in nodes]
    skeletons=[strip(parse(y)[2])for y in ys]
    need(all(parse(y)[0]==tuple(x.split())for x,y in zip(xs,ys)),'copy')
    ids=[i for i,key in enumerate(skeletons)if key not in old]
    pure=[i for i in ids if all(z in rules[t]for t,z in clauses(skeletons[i]))]
    picked={}
    for i in ids:picked.setdefault(skeletons[i],i)
    preds={}
    for key,(w,lex)in model_set.items():
        preds[key]=model.batch(xs,w,lex)
    w,lex=model_set['scope']
    rows=[base.lex(x,lex)for x in xs]
    preds['hia']=h.batch(vm,rows,w)
    need(preds['hia']==preds['scope'],'HIA parity')
    preds['retrieval']=shape_lookup('synthetic',xs,lex)
    preds['given_alias']=model.batch(xs,w,lex|nonce)
    groups={'all':range(len(xs)),'novel':ids,'novel_known_rules':pure,'novel_first_per_tree':list(picked.values())}
    records={}
    for name,indices in groups.items():
        records[name]=dict(n=len(indices),exact={k:sum(pred[i]==ys[i]for i in indices)for k,pred in preds.items()})
    digest=sha(json.dumps(preds,sort_keys=True,separators=(',',':')).encode())
    return dict(counts=records,unique=len(set(xs)),node_shapes=len(set(skeletons)),max_words=max(len(x.split())for x in xs),
                over_limit=sum(len(x.split())>base.MAXLEN for x in xs),outputs=digest),rows,preds['scope']


def trial(deps):
    # Hard isolation: a fresh projection requires no official test file, predictions or scores.
    need(not (ROOT/'corpus/data/PIZZA_test.json').exists(),'isolate synthetic review')
    raw=(ROOT/'pizza_lock.json').read_bytes()
    need(sha(raw)=='d20ec47620cf4f3766ada4d3e5a0af6d6fb16baddd84ea1b83b09e2c2b8bd40c','version')
    for key,digest in json.loads(raw)['source'].items():need(sha((ROOT/key).read_bytes())==digest,'pinned source')
    vm=h.Engine(deps)
    old,rules,sets=groups()
    w=model.weights();lex=model.lexicon();nonce=alias_map()[1]
    need(not set(nonce).intersection(lex),'alias overlap')
    model_set={'scope':(w,lex),'hand':(w,model.lexicon(hand=True)),'updated':(w,model.lexicon(learned=True)),
               'reset':(model.weights(arm='reset'),lex),'single':(model.weights(arm='single'),lex),
               'nowrap':(model.weights(arm='nowrap'),lex)}
    totals={}
    for key,nodes in sets.items():
        record,rows,ys=measure(nodes,old,rules,model_set,vm,nonce)
        totals[key]=record
        if key=='delayed_cue':
            ev=lambda z:tuple(a for a,x in z)
            twins=sum(ev(rows[i])==ev(rows[i+1])for i in range(0,len(rows),2))
            need(twins==N,'cue differs')
            need(record['counts']['all']['exact']['scope']<=N,'alias impossible')
            record['event_twins']=twins
        print(key,record['counts']['all'],record['counts']['novel_known_rules']['n'],record['counts']['novel']['n'],flush=True)
    return dict(seed=SEED,n=N,distinct_dev_shapes=len(old),local_productions=sum(map(len,rules.values())),
                code=sha(Path(__file__).read_bytes()),protocol=sha((ROOT/'PIZZA_SYNTH_PLAN_ZH.md').read_bytes()),
                arms=totals,vm=vm.details())


if __name__=='__main__':
    result=trial(Path(sys.argv[1]).resolve())
    b=(json.dumps(result,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode()
    p=ROOT/'pizza_synth_result.json'
    if '--check'in sys.argv:need(p.read_bytes()==b,'replay')
    else:
        with p.open('xb')as f:f.write(b)
    print(len(b),sha(b),flush=True)
