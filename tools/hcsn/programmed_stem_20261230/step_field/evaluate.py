"""Report every item, including unparsed edges, ties and contradictions."""
from hashlib import sha256
import sys,json,collections
from pathlib import Path
from source import HERE,DEV,TEST,read,need
from lex import W,MODES,clause,query,translate,vocab
from field import compile_field,describe,direct


def oneline(s):
    return json.dumps(s,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()


def panel(k,rows,h,roles):
    stats=collections.Counter()
    outcomes=[]
    encountered=set()
    vocabulary=set(v for row in W['labels'] for v in row)
    for row in rows:
        q=query(row['question'])
        source=tuple(clause(s) for s in row['story'])
        valid=tuple(s for s in source if s is not None)
        stats['stories']+=1
        stats['sentences']+=len(source)
        stats['unparsed_sentences']+=len(source)-len(valid)
        stats['incomplete_stories']+=len(source)!=len(valid)
        encountered.update(z[2] for z in valid)
        guess={}
        memo={}
        for mode in MODES:
            facts=tuple(z for p in valid if (z:=translate(p,roles[mode])) is not None)
            if facts not in memo:
                field=compile_field(facts)
                memo[facts]=field.predict(q)
                if mode=='hia48':
                    guess['algorithm']=describe(direct(facts,q))
                    need(guess['algorithm']==memo[facts])
                    links={tuple(sorted(e[:2])) for e in facts}
                    guess['edge_only']=memo[facts] if q and tuple(sorted(q)) in links else 'absent'
                    guess['all_parsed']=memo[facts] if len(valid)==len(source) else 'incomplete'
                    guess['one_axis']=describe(direct([(u,v,x,0) for u,v,x,y in facts],q))
                    stats['connected_pairs']+=field.writes//6
                    stats['derived_pairs']+=field.writes//6-len(links)
                    stats['assigned_slots']+=field.writes
                    stats['direct_pairs']+=len(links)
                    stats['joins']+=field.links
                    stats['cycle_checks']+=len(facts)-field.links
                    if q and type(field.offset(*q))==tuple:
                        stats['query_no_explicit_edge']+=tuple(sorted(q)) not in links
            guess[mode]=memo[facts]
        outcomes.append(guess)
    digest=sha256(oneline(outcomes)).hexdigest()
    # No label has been accessed before this prediction digest.
    labels=[row['label'] for row in rows]
    need(set(labels)<=vocabulary and len(labels)>0)
    arms={}
    correct=[g['hia48']==y for g,y in zip(outcomes,labels,strict=True)]
    for mode in outcomes[0]:
        right=[g[mode]==y for g,y in zip(outcomes,labels,strict=True)]
        refusals=collections.Counter(g[mode] for g in outcomes if g[mode] not in vocabulary)
        arms[mode]=dict(correct=sum(right),refused=sum(refusals.values()),causes=dict(refusals),
            changed=sum(g[mode]!=g['hia48'] for g in outcomes),
            gain=sum(a and not b for a,b in zip(right,correct,strict=True)),
            loss=sum(b and not a for a,b in zip(right,correct,strict=True)))
    counts=collections.Counter(labels)
    secondary=collections.Counter()
    for g,y in zip(outcomes,labels,strict=True):
        if g['hia48']!=y:
            kind='unparsed' if g['all_parsed']=='incomplete' else (
                g['hia48'] if g['hia48'] not in vocabulary else 'wrong_vector_sign')
            secondary[kind]+=1
    return dict(file=k,sha256=h,stream=digest,activity=dict(stats),role_patterns=len(encountered),
        counts=dict(counts),arms=arms,error_partition=dict(secondary))


def run(mode):
    parts={'dev':DEV,'test':TEST}[mode]
    identity=None
    if mode=='test':
        b=(HERE/'LOCK.json').read_bytes()
        identity=sha256(b).hexdigest()
        for f,pin in json.loads(b).items():need(sha256((HERE/f).read_bytes()).hexdigest()==pin)
    roles,clock=vocab()
    reports=[panel(k,*read(k),roles) for k in parts]
    return dict(group=mode,lock=identity,clock=clock,reports=reports,external_actions=0)


if __name__=='__main__':print(json.dumps(run(sys.argv[1]),indent=1,sort_keys=True))
