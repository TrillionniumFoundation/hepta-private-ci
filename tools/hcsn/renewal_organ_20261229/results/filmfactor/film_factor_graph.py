"""Read-only structural route audit. Training projections and public graph only."""
from pathlib import Path
from collections import Counter,defaultdict
from hashlib import sha256
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_factor_core import load,read,multi,plan,check

PINS={
'vanilla_train_templates.txt':'41643e0114149558471051a779642554143ad2d6e2280b48e18e415c33b95642',
'train_questions.jsonl':'618b143fcc651426bab082fd783d2bf8320b5d8067c60fe20c1d6987253485f0',
'train.npz':'06ebe04df9f9d57a8bf35fa0cfda995e994c8e631d7f6e0a36a96e0d9872343f',
'kb_entity.npz':'c8d5cd7924ed80208be621d8b27f8c1c90d01ec43525c2a5dea3d22f3a16f0fc',
'kb_entity_dict.txt':'9c15b4b7d5b0bf4fe035361fa8a8737722c0019ad8296c9c7e57f540c8741661',
'film_ear.py':'4a2a41c154de5ad10d13e15892f52966b4f2eda1dfd2d0d1387ebfbdb1646faa',
'film_predict.py':'5b12f4693b6879a608c2e9ad56eb7e92cdfe6aad47b7ef8f58d9f398bb41c8c3',
'core_small.py':'571a0e8c50446892df68325a2208d1962fdec2da653b3ee0d224990dd7985da1',
'film_routes.txt':'4c0a870b2239aac6156fb657871d4b09ac1b27c4edc99dff5d9ee7604abfd0f2'}

def pin(p):
    h=sha256()
    with p.open('rb') as f:
        while chunk:=f.read(1<<20):h.update(chunk)
    check(h.hexdigest()==PINS[p.name],p.name)

def parse(book,sound,src):
    for p in (book/'vanilla_train_templates.txt',sound/'train_questions.jsonl',src/'film_routes.txt'):
        pin(p)
    texts=(book/'vanilla_train_templates.txt').read_text().splitlines()
    rules=[]
    for row in (src/'film_routes.txt').read_text().splitlines():
        i,*r=row.split()
        check(int(i)==len(rules),'rule order')
        rules.extend(r)
    exact=dict(zip(texts,rules,strict=True))
    rows=[]
    for line in (sound/'train_questions.jsonl').read_text().splitlines():
        q=json.loads(line)
        check(q.count('[')==q.count(']')==1,'single span')
        left=q.find('[');right=q.rfind(']')
        subject=q[left+1:right]
        t=q[:left]+'[]'+q[right+1:]
        rows.append((subject,t,exact[t]))
    check(len(rows)==288 and len(exact)==521 and len(set(rules))==49,'pinned counts')
    return exact,rows


def collect(book,sound,voice,src):
    pin(voice/'kb_entity_dict.txt')
    g,words,_,_=load(book/'kb.txt',src/'film_routes.txt',src/'film_graph.py')
    exact,rows=parse(book,sound,src)
    names=sorted({x for r in (book/'kb.txt').read_text().splitlines() for x in r.split('|')[::2]})
    by_id={}
    for row in (voice/'kb_entity_dict.txt').read_text().splitlines():
        idx,name=row.split('\t')
        check(int(idx)==len(by_id),'dictionary indices')
        by_id[int(idx)]=name
    check(sorted(by_id.values())==names,'dictionary graph bijection')
    ids={k:i for i,k in enumerate(names)}
    counts=Counter(p for x,t,p in rows)
    seen=set(counts)
    missing=sorted(set(words)-seen)
    atoms=set(''.join(seen))
    parents={ids[x] for x,t,p in rows}
    paired={(ids[x],p) for x,t,p in rows}
    byprog=Counter(exact.values())
    template=defaultdict(set)
    for x,t,p in rows:template[p].add(t)
    cols=['eligible','nonempty','one_output','unique_nonempty','order_three',
          'equal_to_observed_nonempty','touches_observed_entity','paired_nonempty',
          'nonempty_on_new_entity','answer_support_size']
    profile={p:Counter(dict.fromkeys(cols,0)) for p in words}
    summary={k:Counter() for k in ('whole','seen_program','missing_program','composable',
        'paired','recombination','seen_subject','new_subject')}
    sets=plan(words)
    distinct=Counter()
    expanded=seen|{p for p in missing if set(p)<=atoms}
    for x in range(len(g)):
        ans=multi(g,x,sets)
        allout=dict(zip(words,ans,strict=True))
        pattern=Counter(a for a in ans if a)
        observed={allout[p] for p in seen if allout[p]}
        wide={allout[p] for p in expanded if allout[p]}
        distinct['full']+=len(pattern)
        distinct['observed']+=len(observed)
        distinct['with_composable']+=len(wide)
        distinct['paired']+=len({a for p,a in allout.items() if a and (x,p) in paired})
        distinct['inactive_entities']+=int(not pattern)
        for p,y in allout.items():
            if p in missing:check(y==read(g,x,p),'missing route direct')
            choices=['whole','seen_program' if p in seen else 'missing_program',
                     'paired' if (x,p) in paired else 'recombination',
                     'seen_subject' if x in parents else 'new_subject']
            if p in expanded:choices.append('composable')
            for arm in choices:
                summary[arm]['all']+=1
                if p[0] in g[x]:summary[arm]['eligible']+=1
                if y:summary[arm]['nonempty']+=1
            v=profile[p]
            if p[0] in g[x]:v['eligible']+=1
            if not y:continue
            v['nonempty']+=1
            v['answer_support_size']+=len(y)
            v['one_output']+=int(len(y)==1)
            v['unique_nonempty']+=int(pattern[y]==1)
            v['equal_to_observed_nonempty']+=int(y in observed)
            v['touches_observed_entity']+=int(x in parents)
            v['paired_nonempty']+=int((x,p) in paired)
            v['nonempty_on_new_entity']+=int(x not in parents)
    for p,v in profile.items():
        del v['order_three']
        v.update(training_recordings=counts[p],canonical_templates=byprog[p],
                 observed_templates=len(template[p]))
        v['all_symbols_observed']=set(p)<=atoms
    weighted=sum(bool(read(g,ids[x],p)) for x,t,p in rows)
    return dict(scope='capacity, not recognizer accuracy',graph_entities=len(g),
        recordings=len(rows),recordings_nonempty=weighted,subjects=len(parents),
        paired_types=len(paired),template_types=len({t for x,t,p in rows}),
        observed_programs=len(seen),missing=missing,missing_symbols=sorted(set(''.join(words))-atoms),
        missing_heads=sorted({p[0] for p in words}-{p[0] for p in seen}),
        profiles=profile,total=summary,distinct_nonempty_signatures=distinct,
        dictionary_bijective=True)

if __name__=='__main__':
    print(json.dumps(collect(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
