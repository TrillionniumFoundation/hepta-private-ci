"""Owner-assisted diagnostic. Route supplied by the acoustic run, ORIGINAL
topic supplied by the scorer only. Not an end-to-end audio answer metric."""
from pathlib import Path
from collections import Counter,defaultdict
import json,os,sys
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent)]
from pilot_project import init,order,load_index,sha,need,verified,COUNT,questions,HOPS
from pilot_score import RECEIPT,add,finish
from pilot_relation import score as relation_score,classes
from meta_project import TEST,lines
CODES=dict(starred_actors='A',directed_by='D',written_by='W',has_genre='G',
           release_year='Y',in_language='L',has_tags='T',has_imdb_rating='R',has_imdb_votes='V')
KB='9b4d3b3066266075ad1577b4beed68e6e112e76e1a29ed2cb00a2896d2b792af'
def graph(rows):
    edges=defaultdict(set)
    for record in rows:
        movie,tag,value=record.split('|')
        need(movie and value and tag in CODES)
        symbol=CODES[tag]
        edges[symbol,movie].add(value)
        edges[symbol.lower(),value].add(movie)
    return edges
def follow(d,root,program):
    if not program:return ()
    heads={root}
    for symbol in program:
        next_nodes=set()
        for name in heads:next_nodes.update(d.get((symbol,name),()))
        next_nodes.discard(root)
        heads=next_nodes
        if not heads:return ()
    return tuple(sorted(heads))
def subject(q):
    need(q.count('[')==q.count(']')==1)
    term,sep,_=q.partition('[')[2].partition(']')
    need(sep and term)
    return term
def canonical(s):return ' '.join(s.casefold().split())
def training(source,pins):
    seen={};full=set()
    for hop in HOPS:
        selected=set(load_index(hop,'train'))
        names=set()
        for i,q in enumerate(questions(source,pins,hop,'train')):
            term=subject(q)
            if i in selected:names.add(term)
            full.add(term)
        seen[hop]=names
    return seen,set.union(*seen.values()),full
def result(source,pinfile,seedfile,projection,owner,predict,pin,program):
    # Ask the existing strict role scorer to lock route format and input
    # identities first. End-to-end answer predictions are never arguments.
    role=relation_score(source,pinfile,seedfile,projection,owner,predict,pin,program)
    raw=predict.read_bytes();need(sha(raw)==pin)
    pred=[json.loads(line)for line in raw.splitlines()]
    seed=seedfile.read_bytes()
    pins=init(pinfile,seed)
    kb=verified(source,'kb.txt',pins);need(sha(kb)==KB)
    db=graph(kb.decode('utf8').splitlines())
    need(sum(map(len,db.values()))==267164)
    by_hop,mixed,full=training(source,pins)
    norm={h:set(map(canonical,v))for h,v in by_hop.items()}
    mixed_norm=set(map(canonical,mixed));full_norm=set(map(canonical,full))
    gold={};overlap=defaultdict(Counter);topics=defaultdict(set)
    for h in HOPS:
        trials=list(lines(verified(source,f'{h}-hop/vanilla/qa_test.txt',pins),TEST[h-1]))
        codes=classes(source,pins,'test',h)
        for j,i in enumerate(load_index(h,'test')):
            q,b=trials[i].split('\t');target=set(b.split('|'))
            t=subject(q);gold[h,j]=(t,codes[i],target)
            for key in ('all',str(h)):
                c=overlap[key];c['n']+=1;topics[key].add(t)
                for name,r,n in [('same_hop',by_hop[h],norm[h]),('mixed',mixed,mixed_norm),
                                 ('full_train',full,full_norm)]:
                    c[name+'_exact']+=t in r
                    c[name+'_normalized']+=canonical(t)in n
    # The normalized overlap totals were committed before this extension.
    check=(owner/'overlap.json').read_bytes()
    sig=(owner/'receipt.json').read_bytes();need(sha(sig)==RECEIPT)
    need(sha(check)==json.loads(sig)['overlap_sealed_sha256'])
    checks=json.loads(check)
    for key,c in overlap.items():
        for name,alias in [('mixed','mixed'),('full_train','full'),('same_hop','own')]:
            if key=='all'and alias=='own':continue
            need(c[name+'_normalized']==checks[key][alias]['matches']['topic'])
        c['distinct_topics']=len(topics[key])
        c['distinct_seen_mixed_exact']=len(topics[key]&mixed)
        c['distinct_seen_full_exact']=len(topics[key]&full)
    stats=defaultdict(Counter);oracle=defaultdict(Counter);joint=defaultdict(Counter)
    for (h,j),path in zip(order(seed,'test'),pred,strict=True):
        root,reference,target=gold[h,j]
        answer=follow(db,root,path)
        ref_answer=follow(db,root,reference)
        for k in ('all',f'{h}-hop','seen_in_sample_train'if root in mixed else 'not_in_sample_train'):
            add(stats[k],answer,target)
            add(oracle[k],ref_answer,target)
            route=path==reference;correct=set(answer)==target
            joint[k]['both']+=route and correct
            joint[k]['correct_path_wrong_set']+=route and not correct
            joint[k]['wrong_path_correct_set']+=not route and correct
            joint[k]['neither']+=not route and not correct
    need(stats['all']['n']==3*COUNT)
    need(joint['all']['both']+joint['all']['correct_path_wrong_set']==role['scores']['all']['exact_path'])
    return dict(assistance='ORIGINAL SUBJECT supplied only on owner side; no end-to-end answer score here',
                predictions=pin,program_sha256_as_declared=program,route_scorer=role['scorer'],
                dependency_check='normalized subject overlap agrees with preregistered commitment',
                kb_sha256=KB,code=sha(Path(__file__).read_bytes()),
                predicted_path_plus_original_subject={k:finish(c)for k,c in stats.items()},
                official_type_plus_original_subject_reference={k:finish(c)for k,c in oracle.items()},
                joint_path_and_set={k:dict(c)for k,c in joint.items()},
                topic_overlap_by_source={k:dict(c)for k,c in overlap.items()})
def controls():
    db=graph(['m|starred_actors|x','m|starred_actors|y','m|starred_actors|y',
              'n|starred_actors|x','m|directed_by|t','n|directed_by|u',
              'v|directed_by|t','w|starred_actors|Y'])
    need(follow(db,'m','A')==('x','y') and follow(db,'x','a')==('m','n'))
    need(follow(db,'x','aA')==('y',))
    # Without intermediate root exclusion, 't' would be incorrectly present.
    need(follow(db,'m','AaD')==('u',))
    need(follow(db,'y','aA')==('x',))
    need(not follow(db,'m','')and not follow(db,'z','A')and not follow(db,'m','d'))
    need(follow(db,'Y','a')==('w',))
    need(subject('a[First]b')=='First' and canonical(' First  x ' )=='first x')
    return dict(duplicates=True,direction=True,intermediate_root_exclusion=True,
                case_sensitive=True,empty_and_missing_abstain=True)
if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1:]==['--synthetic-only']:report=controls()
    else:
        need(len(sys.argv)==9)
        report=result(*map(Path,sys.argv[1:7]),*sys.argv[7:])
    print(json.dumps(report,sort_keys=True,indent=2))
