from pathlib import Path
from collections import Counter,defaultdict
import sys,json,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_factor_graph import parse,pin,load,multi,plan,check

def tokens(t):
    return tuple(re.findall(r'\[\]|[a-z0-9]+',t.lower()))


def audit(book,sound,voice,src):
    exact,rows=parse(book,sound,src)
    g,words,_,_=load(book/'kb.txt',src/'film_routes.txt',src/'film_graph.py')
    pin(voice/'kb_entity_dict.txt')
    stems={tuple(tokens(r.split('\t')[1])) for r in (voice/'kb_entity_dict.txt').read_text().splitlines()}
    anchors={t[0] for t in stems if len(t)==1}
    known={p for _,_,p in rows};hidden=set(words)-known
    prepared=plan(words)
    focus={p:Counter() for p in hidden}
    unique=defaultdict(set)
    observed=set()
    for t,p in exact.items():
        for w in tokens(t):
            if w!='[]':unique[w].add(p)
    for _,t,p in rows:observed.update(tokens(t))
    for p in hidden:
        prof=focus[p]
        for t,q in exact.items():
            if p!=q:continue
            lex=[x for x in tokens(t) if x!='[]']
            prof['templates']+=1
            prof['contains_exclusive_word']+=int(any(unique[x]=={p} for x in lex))
            prof['exclusive_standalone_entity']+=int(any(unique[x]=={p} and x in anchors for x in lex))
            prof['all_lexemes_standalone_entity']+=int(set(lex)<=anchors)
            prof['all_lexemes_seen_in_recordings']+=int(set(lex)<=observed)
            prof['all_lexemes_union']+=int(set(lex)<=anchors|observed)
            prof['complete_side_copy']+=int(all(not y or tokens(y) in stems for y in map(str.strip,t.split('[]'))))
        prof['exclusive_word_count']=sum(z=={p} for z in unique.values())
        prof['distinct_exclusive_standalone']=sum(z=={p} and x in anchors for x,z in unique.items())
    for i in range(len(g)):
        available={p for p,v in zip(words,multi(g,i,prepared),strict=True) if v}
        for p in available&hidden:
            prof=focus[p]
            prof['graph_nonempty']+=1
            prof['only_possible_nonempty']+=int(len(available)==1)
            prof['unique_if_novel_given']+=int(len(hidden&available)==1)
            prof['unique_if_neither_L_nor_dD']+=int(p in ('R','V') and len(available&{'R','V'})==1)
            prof['RV_together']+=int(p in ('R','V') and {'R','V'}<=available)
    return dict(scope='structural prior and literal lexeme support',diagnostics=focus)

if __name__=='__main__':
    print(json.dumps(audit(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
