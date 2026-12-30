"""Post-freeze accounting and synthetic counterexamples. No model changes."""
from pathlib import Path
from collections import Counter
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import source as S
from program import Resolver,Memory,Reject,answer
import trial as T

FREEZE='91d648639f5c6cec222accb6cdff846757a5aa0f783c93ac3ce8645ba8d245ae'


def check():
    raw=(HERE/'FROZEN.json').read_bytes()
    S.need(S.sha(raw)==FREEZE,'freeze anchor')
    for f,pin in json.loads(raw)['pins'].items():
        S.need(S.sha((HERE/f).read_bytes())==pin,f)


def stats(doc):
    out={}
    for key in ('full','raw_novel','shape_novel'):
        arms={a:Counter() for a in T.ARMS}
        failures=Counter()
        before,repeats=0,0
        for task in doc['tasks'].values():
            r=task[key]
            S.need(r['disagreed']==0,'dictionary disagreement')
            for k,x in r['arms'].items():
                arms[k].update(x)
                S.need(x['n']==sum(v for u,v in x.items() if u!='n'),'disposition')
            failures.update(r['failures'])
            before+=r.get('train_overlap',0)
            repeats+=r.get('duplicate',0)
        S.need(arms['main']['n']+before+repeats==12000,'coverage')
        out[key]=dict(arms=arms,failures=failures,train_overlap=before,duplicate=repeats)
    return out


def possible(gifts,ask):
    tag,args=ask
    a,b=args[0],args[-1]
    candidates=[]
    for giver,obj,recipient in gifts:
        if tag=='gift' and (giver,recipient)==args:
            candidates.append(answer('o',obj))
        if tag=='to' and (giver,obj)==args:
            candidates.append(answer('p',recipient))
        if tag=='from' and (obj,recipient)==args:
            candidates.append(answer('p',giver))
        if tag=='giver' and obj==a:
            candidates.append(answer('p',giver))
        if tag=='receiver' and obj==a:
            candidates.append(answer('p',recipient))
    return candidates


def inspect(archive,doc):
    resolver=Resolver(T.WEIGHTS)
    blind=0
    diagnostics=[]
    for i,name,data in S.members(archive,doc['split']):
        S.need(S.sha(data)==doc['tasks'][str(i)]['source'],name)
        rows=data.decode().splitlines()
        # Perturb all protected columns. The inference interface sees identical messages.
        redacted='\n'.join(row.split('\t')[0]+'\tMASK\t99999' if '\t' in row else row
                          for row in rows).encode()
        S.need(list(T.view(data))==list(T.view(redacted)),'label leakage')
        blind+=len(T.gold(data))
        if i!=5:
            continue
        reader=T.Reader(resolver,'main')
        evidence=[]
        predictions=[]
        for reset,line in T.view(data):
            if reset:
                reader.reset()
                evidence=[]
            if not line.endswith('?'):
                event=resolver.statement(line,reader.last)
                if event[0]=='give':
                    _,g,o,dest=event
                    evidence.append((g[0],o,dest))
                reader.feed(line)
            else:
                q=resolver.query(line)
                answer_value,status=reader.feed(line)
                predictions.append((q[0],answer_value,possible(evidence,q)))
        for k,((op,guess,candidates),label) in enumerate(zip(predictions,T.gold(data),strict=True)):
            if label!=guess:
                diagnostics.append(dict(index=k,query=op,events=len(candidates),
                  distinct=len(set(candidates)),prior_support_for_label=label in candidates[:-1],
                  predicts_last=bool(candidates and guess==candidates[-1])))
        S.need(len(diagnostics)==doc['tasks']['5']['full']['failures']['wrong_answer'],
               'QA5 decomposition')
    return dict(masked_question_columns=blind,gift_errors=diagnostics)


def negative():
    resolver=Resolver(T.WEIGHTS)
    r=T.Reader(resolver,'main')
    r.feed('Mary went to the kitchen.')
    first=r.feed('Where is Mary?')
    r.feed('Mary went to the office.')
    last=r.feed('Where is Mary?')
    S.need(first==('kitchen','ok') and last==('office','ok'),'update')
    r.reset()
    absent=r.feed('Where is Mary?')
    S.need(absent==(None,'missing'),'reset')
    r.feed('John went to the hallway.')
    r.feed('John grabbed the milk.')
    cached=r.feed('Where is the milk?')
    r.feed('John travelled to the bedroom.')
    current=r.feed('Where is the milk?')
    r.feed('John dropped the milk.')
    r.feed('John went to the kitchen.')
    dropped=r.feed('Where is the milk?')
    S.need(cached!=current==dropped,'dependency')
    r.feed('Alex went to the office.')
    rejected=r.feed('Where is John?')
    S.need(rejected==(None,'context_unknown_token'),'unseen')
    r.reset()
    r.feed('Mary went to the garden.')
    ok=r.feed('Where is Mary?')
    S.need(ok==('garden','ok'),'reset after unknown')
    return dict(same_name=dict(first=first,last=last,missing_after_reset=absent,
             latent_different_people=['kitchen','office'],index_disambiguates=False),
             stale_cache=dict(before=cached,carried=current,after_drop=dropped),
             unrecognized_context=rejected,new_story=ok)


def main(directory,source):
    check()
    archive=S.obtain(source)
    docs={s:json.loads((directory/k).read_bytes()) for s,k in [('train','DEV.json'),('test','TEST.json')]}
    S.need(all(v['source']==S.PIN and v['weights']==S.sha(T.WEIGHTS.read_bytes())
               for v in docs.values()),'source')
    out=dict(protocol=FREEZE,census=stats(docs['test']),negative=negative(),
             diagnostics={k:inspect(archive,v) for k,v in docs.items()})
    return out


if __name__=='__main__':
    root=Path(sys.argv[1])
    result=main(root,sys.argv[2])
    with (root/'AUDIT.json').open('x') as target:
        json.dump(result,target,sort_keys=True,indent=1)
        target.write('\n')
    print(json.dumps(result['diagnostics']))
    print([(k,v['train_overlap'],v['duplicate']) for k,v in result['census'].items()])
