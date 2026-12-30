"""Independent owner-side scoring. Input-only checks precede all gold labels.
Never log protected audio, question text, candidate entities, row IDs or cases.
"""
import json,os,re,sys
from pathlib import Path
from collections import defaultdict,Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from blind384 import pin,sha,need,dump,reconstruct,N,LOCK,RULES
from pilot_project import verified
from pilot_condition import graph,follow,subject,KB
from pilot_relation import classes
from meta_project import lines,TEST
from meta_score import add,finish
LABELS='9c15b4b7d5b0bf4fe035361fa8a8737722c0019ad8296c9c7e57f540c8741661'
TRAIN='618b143fcc651426bab082fd783d2bf8320b5d8067c60fe20c1d6987253485f0'
OWNER='06c2726e39a2407e8d96ddc8a08d217cbb8301707aad7daae951f08dbd0c4ac5'
def valid(record,n):
    need(set(record)in ({'subjects','relations','answers'},{'subjects','relations','answers','top10'}))
    need(all(len(x)==n for x in record.values()))
    for i,s in enumerate(record['subjects']):
        need(type(s)is int and -1<=s<43234)
        p=record['relations'][i]
        need(type(p)is str and re.fullmatch('[ADWGYLTRVadwgyltrv]{0,3}',p)is not None)
        a=record['answers'][i]
        need(type(a)is list and all(type(v)is str and v for v in a)and len(a)==len(set(a)))
        if 'top10'in record:
            top=record['top10'][i]
            need(type(top)is list and len(top)<=10 and all(type(k)is int and 0<=k<43234 for k in top))
            need(len(set(top))==len(top))
            need((not top and s==-1)or(bool(top)and top[0]==s))
def parse(submissions,seal):
    manifest=json.loads(seal.read_bytes())
    need(re.fullmatch('[0-9a-f]{64}',manifest['program'])is not None and manifest['files'])
    arms={}
    for arm,records in manifest['files'].items():
        need(re.fullmatch('[a-zA-Z0-9_-]+',arm)is not None)
        q={}
        for k,link in records.items():
            p=submissions/link['name'];need(p.parent==submissions and p.name==link['name'])
            raw=pin(p,link['sha256'])
            q[k]=[json.loads(line.decode('utf8'))for line in raw.splitlines()]
        valid(q,N);arms[arm]=q
    return arms
def labels(path):
    rows=pin(path,LABELS).decode('utf8').splitlines()
    names=[]
    for j,b in enumerate(rows):
        i,w=b.split('\t');need(int(i)==j and w)
        names.append(w)
    need(len(set(names))==len(names)==43234)
    return names
def grade(counter,index,p,a,k,truth,g,x,db,top):
    original,official,gold=truth
    rname=index==original
    relation=p==official
    answer=set(a)==gold
    replay=follow(db,index,p)if index else ()
    original_assisted=follow(db,original,p)
    relation_assisted=follow(db,index,official)if index else ()
    for key,vals in [('answers',a),('submitted_subject_and_route_graph',replay),
                     ('true_subject_predicted_route',original_assisted),('predicted_subject_true_route',relation_assisted),
                     ('official_fields_graph',x)]:
        add(counter[key],vals,gold)
    c=counter['direct']
    c['n']+=1;c['topic_correct']+=rname;c['topic_refusal']+=index is None
    c['topic_absent_from_dictionary']+=original not in g
    if top is not None:c['topic_top10']+=original in top
    c['path_correct']+=relation;c['path_refusal']+=not p
    c['both_input_fields_correct']+=rname and relation
    c['all_fields_and_answer_correct']+=rname and relation and answer
    c['correct_set_wrong_topic']+=answer and not rname
    c['correct_set_wrong_path']+=answer and not relation
    c['replay_set_matches_submission']+=set(replay)==set(a)
    c['replay_order_matches_submission']+=tuple(a)==replay
    c['top1_empty_with_answer']+=index is None and bool(a)
def evaluate(arms,source,pins,order,overlaps,catalogue,training):
    inv=set(catalogue)
    db=graph(verified(source,'kb.txt',pins).decode('utf8').splitlines())
    need(sha((source/'kb.txt').read_bytes())==KB)
    known={subject(json.loads(v))for v in pin(training,TRAIN).splitlines()}
    need(len(known)==287)
    truth={}
    for h,n in enumerate(TEST,1):
        samples=list(lines(verified(source,f'{h}-hop/vanilla/qa_test.txt',pins),n))
        kind=classes(source,pins,'test',h)
        for g,i in order:
            if g==h:
                t,left=samples[i].split('\t')
                truth[g,i]=subject(t),kind[i],set(left.split('|'))
    need(len(truth)==N)
    totals={a:defaultdict(lambda:defaultdict(Counter))for a in arms}
    extra=Counter();all_subjects=set()
    for i,((h,j),(qcopy,acopy))in enumerate(zip(order,overlaps,strict=True)):
        original,reference,gold=truth[h,j]
        all_subjects.add(original)
        x=follow(db,original,reference)
        extra['n']+=1
        extra['exact_old_question']+=qcopy;extra['exact_old_array']+=acopy
        extra['exact_old_either']+=qcopy or acopy
        extra['not_in_old_by_either']+=not(qcopy or acopy)
        extra['seen_in_old_train_sample']+=original in known
        extra['topic_not_in_entity_dictionary']+=original not in inv
        groups=['all',f'{h}-hop','seen'if original in known else 'unseen']
        if not (qcopy or acopy):groups+=['independent',f'{h}-hop/independent']
        for name,arm in arms.items():
            sid=arm['subjects'][i]
            index=catalogue[sid]if sid>=0 else None
            top=None if 'top10' not in arm else [catalogue[u]for u in arm['top10'][i]]
            p=arm['relations'][i];a=arm['answers'][i]
            for k in groups:grade(totals[name][k],index,p,a,k,truth[h,j],inv,x,db,top)
    extra['unique_topics']=len(all_subjects)
    results={}
    for a,groups in totals.items():
        need(groups['all']['direct']['n']==384 and all(groups[f'{h}-hop']['direct']['n']==128 for h in range(1,4)))
        results[a]={}
        for k in ('all','1-hop','2-hop','3-hop','independent','1-hop/independent',
                  '2-hop/independent','3-hop/independent','seen','unseen'):
            if k not in groups:
                results[a][k]=None;continue
            z=groups[k]
            results[a][k]={m:(finish(c)if m!='direct'else dict(c))for m,c in z.items()}
    return dict(overlaps=dict(extra),arms=results)

def run(source,pinfile,metadata,owner,public,dictionary,training,submissions,seal):
    arms=parse(submissions,seal)
    record=json.loads(pin(owner/'receipt384.json',OWNER))
    need(record['plan']==LOCK and record['rules']==RULES)
    need(sha((HERE/'blind384.py').read_bytes())==record['program'])
    sequence,payload,overlaps,pins=reconstruct(source,pinfile,metadata,owner)
    need(sha(dump(sequence))==record['order_commitment'])
    need(pin(public/'test.npz',record['projection'])==payload)
    scores=evaluate(arms,source,pins,sequence,overlaps,labels(dictionary),training)
    return dict(score_sha256=sha(Path(__file__).read_bytes()),protocol=LOCK,rules=RULES,owner_receipt=OWNER,
                implementation_as_declared=json.loads(seal.read_bytes())['program'],seal_sha256=sha(seal.read_bytes()),**scores)
def synthetic():
    r={'subjects':[1,-1],'relations':['A',''],'answers':[['a'],[]],'top10':[[1,2],[]]}
    valid(r,2)
    failures=0
    for key,value in [('top10',[[2],[]]),('top10',[[1,1],[]]),('subjects',[True,-1]),('subjects',[43234,-1]),
                      ('subjects',[0,-1]),('relations',['bad!','']),('answers',[['a','a'],[]])]:
        changed={**r,key:value}
        try:valid(changed,2)
        except ValueError:failures+=1
    need(failures==7)
    c=defaultdict(Counter)
    lookup={('A','x'):{'a'}}
    grade(c,'x','A',['a'],'all',('x','A',{'a'}),{'x'},('a',),lookup,['x'])
    grade(c,None,'',[],'all',('y','A',{'a'}),{'x'},('a',),lookup,[])
    need(c['direct']['n']==2 and c['direct']['topic_correct']==1 and c['direct']['topic_top10']==1)
    need(finish(c['answers'])['macro_f1']==.5 and c['official_fields_graph']['exact_set']==2)
    return dict(invalid_submissions_rejected=failures,assisted_separated=True,all_rows_included=True)
if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1:]==['--synthetic-only']:res=synthetic()
    else:
        need(len(sys.argv)==10)
        res=run(*map(Path,sys.argv[1:]))
    print(json.dumps(res,indent=2,sort_keys=True))
