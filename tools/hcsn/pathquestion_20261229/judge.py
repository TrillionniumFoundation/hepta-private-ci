"""Independent scorer. Load answers only after each physical output has a public digest."""
import json,sys
from pathlib import Path
from collections import Counter,defaultdict
from .source import REPORT,check,PAIR,load,bind,pinned


def gold(lines):
    out=[]
    for raw in lines:
        answer=raw.split('\t')[1]
        # The release stores selected(member1/member2/). Names may themselves contain parentheses.
        check(answer.endswith('/)'),'answer set terminator')
        opening=[i for i,c in enumerate(answer) if c=='(' and answer[:i] in answer[i+1:-2].split('/')]
        check(len(opening)==1,'answer delimiter')
        elements=answer[opening[0]+1:-2].split('/')
        check(all(elements),'empty answer')
        values=set(elements)
        out.append(values)
    return out


def grade(samples,truth,reverse,index):
    result=[]
    for i,h,s,relations in samples:
        path=index.get((s,relations),())
        if len(path)<len(relations):result.append(0)
        else:result.append(1 if reverse[path[-1]] in truth[i-1] else -1)
    return result


def summarize(y,old,samples):
    check(len(y)==len(old)==len(samples),'aligned')
    roots=defaultdict(int)
    for v,b,(_,h,_,_) in zip(y,old,samples):roots[h]+=v-b
    return dict(n=len(y),correct=y.count(1),wrong=y.count(-1),abstain=y.count(0),net=sum(y),
          mean=sum(y)/len(y),delta=sum(y)-sum(old),root_count=len(roots),
          improved_roots=sum(x>0 for x in roots.values()),worse_roots=sum(x<0 for x in roots.values()),
          previous_correct_lost=sum(a<1 and b==1 for a,b in zip(y,old)),
          newly_right=sum(a==1 and b<1 for a,b in zip(y,old)),scores=bind(y))


def verify(name,folder):
    ref=json.loads((REPORT/(name+'.json')).read_bytes())
    paths=json.loads((folder/(name+'.paths')).read_bytes())
    check(bind(paths)==ref['answers_seal'],'sealed outputs')
    check(all(bind(paths[str(j)])==m['transfer']['paths'] for j,m in enumerate(ref['transfer'])),'arms')
    check(bind(paths['full'])==ref['max_direct'],'ceiling')
    return ref,paths


def judge(source,name,ref,paths):
    sym,_,_,_,groups,samples,data=load(source,name)
    check(data==ref['source'],'pair')
    subjects=[r for r in samples if r[1]%2==1]
    check(len(subjects)==data['inputs']['rows'][1],'sample')
    labels=gold(pinned(source,name))
    reverse={v:k for k,v in sym.items()}
    arms=['0','1','2','3','4','5','full']
    verdicts=[grade(subjects,labels,reverse,dict(zip(groups[1],paths[i]))) for i in arms]
    stats=[summarize(y,verdicts[0],subjects) for y in verdicts]
    hits=Counter(len(y) for y in labels)
    return dict(transfer=stats,relative_to_frozen=summarize(verdicts[4],verdicts[1],subjects),
            relative_to_same_writes=summarize(verdicts[4],verdicts[5],subjects),
            answer_cardinality=dict(hits),all_labels_seen=sum(t in sym for line in labels for t in line),
            all_label_terms=sum(map(len,labels)),bound=ref['answers_seal'])


def main(source,folder):
    sealed={name:verify(name,folder) for name in PAIR}
    results={name:judge(source,name,*sealed[name]) for name in PAIR}
    return dict(arms=['initial','first_or_frozen','second','third','fourth','same_write_count','all_single'],
                results=results,mean_by_graph=[sum(v['transfer'][j]['mean'] for v in results.values())/4
                                             for j in range(7)])


if __name__=='__main__':
    print(json.dumps(main(Path(sys.argv[1]),Path(sys.argv[2])),indent=2))
