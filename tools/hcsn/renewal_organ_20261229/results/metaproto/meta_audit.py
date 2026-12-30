"""Owner-only structural audit. Never display rows or individual case hashes."""
import sys,json,hashlib,os
from collections import Counter,defaultdict
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from meta_project import need,TRAIN,DEV,TEST,lines,verified
def graph(source,pins):
    raw=verified(source,'kb.txt',pins)
    entities=set();dest=defaultdict(set);relations=Counter()
    for record in raw.decode('utf8').split('\n'):
        if not record:continue
        s,r,o=record.removesuffix('\r').split('|')
        need(s and o and r in ('directed_by','written_by','starred_actors','release_year','in_language',
               'has_tags','has_genre','has_imdb_votes','has_imdb_rating'))
        entities.add(s);entities.add(o)
        dest[(s,r)].add(o);relations[r]+=1
    return entities,dict(rows=sum(relations.values()),entities=len(entities),relation_counts=dict(relations),
      edges=sum(len(v)for v in dest.values()),keys=len(dest),multiple_objects=sum(len(v)>1 for v in dest.values()))
def audit(source,pins):
    entities,kb=graph(source,pins);details={}
    for hop in range(1,4):
        for split,counts in [('train',TRAIN),('dev',DEV),('test',TEST)]:
            n=counts[hop-1];prefix=f'{hop}-hop/'
            vanilla=lines(verified(source,prefix+'vanilla/qa_'+split+'.txt',pins),n)
            ntm=lines(verified(source,prefix+'ntm/qa_'+split+'.txt',pins),n)
            categories=verified(source,prefix+'qa_'+split+'_qtype.txt',pins).decode('utf8').splitlines()
            z=Counter(n=n,types=len(set(categories)),type_rows=len(categories))
            for a,b in zip(vanilla,ntm,strict=True):
                q,raw=a.split('\t');x,y=b.split('\t')
                vs=raw.split('|');us=set(vs)
                z['same_raw_target']+=int(raw==y)
                z['same_target_set']+=int(us==set(y.split('|')))
                z['empty_labels']+=int(''in us)
                z['any_missing_from_kb']+=int(bool(us-entities))
                z['duplicate_answers']+=int(len(vs)!=len(us))
                z['multi']+=int(len(us)>1)
                z['max_set_size']=max(len(us),z['max_set_size'])
                z['all_gold_positions']+=len(us)
                z['same_surface']+=int(q==x)
                entity=lambda s:s[s.index('[')+1:s.rindex(']')]if '['in s and ']'in s else None
                z['matching_marked_subject']+=int(entity(q)==entity(x))
                z['subject_in_kb']+=int(entity(q)in entities)
                z['variant_in_kb']+=int(entity(x)in entities)
            details[str(hop)+'_'+split]=dict(z)
    return dict(kb=kb,details=details)
if __name__=='__main__':
    need(len(sys.argv)==4)
    os.umask(0o077)
    source,pins,destination=map(Path,sys.argv[1:])
    with destination.open('x')as out:
        json.dump(audit(source,json.loads(pins.read_bytes())),out,sort_keys=True,indent=2)
