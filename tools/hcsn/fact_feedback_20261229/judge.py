"""Judge a sealed sequence. Neither the score function nor the labels are imported by lineage.py."""
import json,sys,tempfile
from collections import defaultdict
from pathlib import Path
from time import perf_counter as now
from ..multihop_20261229.facts import records,number,direct,check
from ..multihop_20261229.english import Parser,program
from .source import bind,support,first_unanswered,choose
from .lineage import initial,measure,ROOT,INPUT,Writer
from .write import append


def rederive(active,x,extra,amb,chain):
    # This reconstruction has no model access. It must reproduce the sealed first misses.
    db=dict(active)
    history=[]
    for i,row in enumerate(chain['rounds']):
        probes=[q for q in x if q[0]%10==i]
        paths=direct(db,probes)
        misses=first_unanswered(probes,paths)
        adds,info=choose(misses,db,extra,amb)
        check(row['group']==i and bind(paths)==row['feedback']['paths'] and info==row['support'],'feedback')
        if not row['gate']['passed']:adds={}
        check(row['insert_sha256']==bind(sorted(adds.items())),'new facts')
        db.update(adds)
        history.append(adds)
    check(len(history)==4,'sealed rounds')
    return history


def oracle(known,extra,queries):
    result=[]
    for q,relations in queries:
        answer=[]
        for rel in relations:
            key=(q,rel)
            q=known[key] if key in known else extra.get(key,0)
            if q==0:break
            answer.append(q)
        result.append(tuple(answer))
    return result


def grade(queries,table,labels):
    return [0 if q is None or len(table[q])<len(q[1]) else
            (1 if table[q][-1]==label else -1) for q,label in zip(queries,labels)]


def counts(y,old,subjects):
    diff=[a-b for a,b in zip(y,old)]
    group=defaultdict(int)
    for k,g in zip(subjects,diff):group[k]+=g
    change=list(group.values())
    n=len(y)
    return dict(n=n,correct=y.count(1),wrong=y.count(-1),unanswered=y.count(0),
          net=sum(y),net_delta=sum(diff),improved=sum(i>0 for i in diff),
          worse=sum(i<0 for i in diff),correct_lost=sum(a<1 and b==1 for a,b in zip(y,old)),
          gained_correct=sum(a==1 and b<1 for a,b in zip(y,old)),
          subjects=len(group),subjects_up=sum(i>0 for i in change),subjects_down=sum(i<0 for i in change),
          verdicts_sha256=bind(y))


def judge(kit,source,chain,writer):
    start=now()
    m,keys,db,x=initial(kit,source,writer)
    check(m.digest()==chain['start'],'parent')
    extra,amb,ref=support(source,x)
    check(ref==chain['source'],'support')
    history=rederive(db,x,extra,amb,chain)
    frozen=dict(db)
    merged={}
    rows=records(source,INPUT)
    parser=Parser.from_folder(source)
    english=[[program(parser.parse(q)) for q in row['questions']] for row in rows]
    check(all(len(k)==3 for k in english),'triples of questions')
    requests=sorted(set(x)|{q for line in english for q in line if q is not None})
    check(len({q[0] for q in x if q[0]%10>=6} & {q[0] for q in x if q[0]%10<6})==0,'partition')
    seq=[]
    by_arm=[]
    # A dense forward per sealed version. Materialize and check all physical outputs before grading.
    for i,edits in enumerate([{}]+history):
        t=now()
        if edits:append(m,edits,writer)
        db.update(edits)
        merged.update(edits)
        expected=chain['rounds'][i-1]['checkpoint'] if i else chain['start']
        check(m.digest()==expected,'sealed checkpoint')
        loaded=now()
        outputs,perf=measure(m,requests)
        b=now()
        control=direct(db,requests)
        c=now()
        readonly=oracle(frozen,merged,requests)
        d=now()
        check(outputs==control==readonly,'implementation disagreement')
        seq.append(dict(generation=i,checkpoint=expected,inserted=len(edits),physical=perf,
            direct=bind(control),readonly=bind(readonly),
            seconds=dict(edit_and_verify=loaded-t,table=c-b,read_only=d-c)))
        by_arm.append(dict(zip(requests,outputs)))
        print('sealed',i,'paths',len(requests),file=sys.stderr,flush=True)
    t=now()
    bound=oracle(frozen,extra,requests)
    upper=dict(seconds=now()-t,paths=bind(bound),optional_keys=len(extra.keys()-frozen.keys()))
    by_arm.append(dict(zip(requests,bound)))
    gold=[number(r['orig']['new_triples'][-1][2],'Q') for r in rows]
    panels={}
    for name,partition in [('proposal',range(4)),('retention',[4,5]),('transfer',range(6,10)),('all',range(10))]:
        idx=[i for i,q in enumerate(x) if q[0]%10 in partition]
        panels[name]={}
        for mode in ('structured','english','english_after_200'):
            which=[i for i in idx if mode!='english_after_200' or i>=200]
            items=[(i,k) for i in which for k in ([x[i]] if mode=='structured' else english[i])]
            args=[q for i,q in items]
            y=[gold[i] for i,q in items]
            subjects=[x[i][0] for i,q in items]
            verdicts=[grade(args,table,y) for table in by_arm]
            panels[name][mode]=[counts(v,verdicts[0],subjects) for v in verdicts]
    return dict(round_seal=chain['seal'],n=len(x),programs=len(requests),same_table_and_external=True,
                arms=['frozen','g1','g2','g3','g4','extra_all_reference'],seals=seq,
                all_extra=upper,panels=panels,total_seconds=now()-start)


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        loc=ROOT/'hcsn_fact_feedback_20261229'/'LINEAGE.json'
        print(json.dumps(judge(Path(sys.argv[1]),Path(sys.argv[2]),json.loads(loc.read_bytes()),Writer(tmp)),indent=2))
