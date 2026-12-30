"""Post-score output-support bound. Does not edit, train or select new predictions.
No actual test-row output; measures only the fixed strategy of copying one
indexed training topic and its own already supplied relation program.
"""
from pathlib import Path
import hashlib,sys,os,json
from collections import defaultdict,Counter
from fractions import Fraction
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from pilot_project import init,order,load_index,verified,need
from pilot_condition import graph,follow,subject
from meta_project import lines,TEST
from pilot_relation import classes
from audio_decision import paths,ARMS,verified as fixed,sha

TABLE='4c0a870b2239aac6156fb657871d4b09ac1b27c4edc99dff5d9ee7604abfd0f2'
MASKS='41643e0114149558471051a779642554143ad2d6e2280b48e18e415c33b95642'
TRAIN='618b143fcc651426bab082fd783d2bf8320b5d8067c60fe20c1d6987253485f0'
def bounds(source,pinfile,seedfile,proj,pred,weights,forms):
    files=paths(pred)
    seed=seedfile.read_bytes();pins=init(pinfile,seed)
    db=graph(verified(source,'kb.txt',pins).decode().splitlines())
    labels=[]
    for l in fixed(weights,TABLE).decode().splitlines():
        k,*r=l.split();need(int(k)==len(labels));labels.extend(r)
    book=dict(zip(fixed(forms,MASKS).decode().splitlines(),labels,strict=True))
    support=defaultdict(set)
    subjects=set();codes=set()
    for line in fixed(proj/'train_questions.jsonl',TRAIN).splitlines():
        q=json.loads(line);root=subject(q)
        template=q.partition('[')[0]+'[]'+q.partition(']')[2]
        p=book[template];codes.add(p);subjects.add(root)
        support[p,frozenset(follow(db,root,p))].add(root)
    possible=set(v for p,v in support)
    # Unobserved, more permissive diagnostic: use any one of 49 prior routes
    # on any of the sampled topics. Still no additional subject source.
    liberal={frozenset(follow(db,root,p))for root in subjects for p in set(book.values())}
    need(possible.issubset(liberal))
    truth={}
    for h,n in enumerate(TEST,1):
        text=list(lines(verified(source,f'{h}-hop/vanilla/qa_test.txt',pins),n))
        officials=classes(source,pins,'test',h)
        for j,i in enumerate(load_index(h,'test')):
            q,b=text[i].split('\t')
            truth[h,j]=subject(q),officials[i],frozenset(b.split('|'))
    idx=order(seed,'test')
    caps=defaultdict(Counter);macro=defaultdict(Fraction)
    for h,j in idx:
        root,official,goal=truth[h,j]
        best=max(Fraction(2*len(goal&v),len(goal)+len(v))for v in possible)
        for label in ('all',f'{h}-hop'):
            v=caps[label];v['n']+=1
            v['attainable_set']+=goal in possible
            v['attainable_path_and_set']+=(official,goal)in support
            v['attainable_original_topic']+=root in subjects
            v['attainable_official_path']+=official in codes
            v['attainable_by_other_topic_only']+=goal in possible and root not in subjects
            v['attainable_relaxed_any_of_49_by_any_sampled_topic']+=goal in liberal
            macro[label]+=best
    reports={}
    paired={}
    def get(a,k):
        return [json.loads(row)for row in fixed(*files[a,k]).splitlines()]
    for a in ARMS:
        ans=get(a,'answers');roles=get(a,'relations')
        z=Counter();acc=[]
        for (h,j),out,p in zip(idx,ans,roles,strict=True):
            root,official,gold=truth[h,j]
            v=frozenset(out)
            rset=support[p,v]
            need(bool(rset))
            z['in_support']+=1;z['exact_set']+=gold==v
            z['exact_set_unseen_subject']+=gold==v and root not in subjects
            z['exact_set_correct_path']+=gold==v and p==official
            z['exact_set_does_not_use_true_topic']+=gold==v and root not in rset
            z['topic_possible']+=root in rset
            z['topic_certain_given_mechanism']+=rset=={root}
            z['unidentifiable_topic']+=len(rset)>1
            z['misses_outside_support']+=gold not in possible
            z['misses_despite_feasible_set']+=gold in possible and v!=gold
            acc.append((gold==v,p==official,v,p))
        reports[a]=dict(z);paired[a]=acc
    versus={}
    for b in ARMS[1:]:
        v=Counter()
        for old,new in zip(paired[b],paired['renewal'],strict=True):
            for k,j in [('set',0),('path',1)]:
                v[k+'_gained']+=not old[j]and new[j]
                v[k+'_lost']+=old[j]and not new[j]
                v[k+'_changed']+=old[j+2]!=new[j+2]
        versus[b+'_to_renewal']=dict(v)
    return dict(program=sha(Path(__file__).read_bytes()),support=dict(distinct_pairs=len(support),
                answer_sets=len(possible),topics=len(subjects),paths=len(codes)),
                ceilings={k:dict(v,macro_f1=float(macro[k]/v['n']))for k,v in caps.items()},
                outcomes=reports,paired=versus)
if __name__=='__main__':
    os.umask(0o077);need(len(sys.argv)==8)
    print(json.dumps(bounds(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
