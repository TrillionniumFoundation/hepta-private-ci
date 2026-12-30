"""Independent sealed-observer scoring for the third public acoustic panel.
Only the aggregate JSON is publishable. No prediction/training code is run.
"""
from pathlib import Path
import os,sys,re,json
from collections import Counter,defaultdict
from fractions import Fraction
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
for k in ('METAPILOT_HOME','META_SECOND_HOME'):
    if os.environ.get(k):sys.path.insert(0,os.environ[k])
from owner_overlaps import pin,sha,need,form,groups,schedule,review,SOURCE,THIRD_LOCK,TRAIN_LOCK
from verify_seven import readbank,walk,route,topic,measure
from score384 import valid,labels,evaluate
PROTOCOL='5b2a67b4d0271148f4db540e564f2f973b69bef6219657e44093af3f7db8cb0a'
PROJECTION='8e687e59d61cea53e6b4360bc8b255a979b749e73474fcc02ae81809f5ad5029'
OBSERVER='7c9f218e052e968834628b60b84d4ef49ef474cf08313b5f10fc6ae7a94998db'
WEIGHTS='4c0a870b2239aac6156fb657871d4b09ac1b27c4edc99dff5d9ee7604abfd0f2'
SCORE='95a0bf833eafe1183ede534a6e71f658f90231b3e23556d48334b6250668070c'
METRICS=('topic','top10','route','joint','triple','exact','first','nonempty','graph_set','graph_order')
GROUPS=('all','1-hop','2-hop','3-hop','old','additional','unseen','not_prior','not_train',
        'not_prior_or_train','deduplicated','seen_topic','novel_topic','route_old','route_additional',
        'route_uncovered','without_text_overlap','without_mfcc_overlap')
DIAG=('official','topic_given','route_given','graph_only')
def distinct(pairs):
    result=dict(pairs)
    need(len(pairs)==len(result))
    return result
def submissions(folder,seal,program):
    manifest=json.loads(pin(folder/'seal.json',seal),object_pairs_hook=distinct)
    need(re.fullmatch('[0-9a-f]{64}',program) and manifest['program']==program and manifest['test']==PROJECTION)
    all_data=manifest['files']
    need(type(all_data)is dict and all_data)
    out={}
    for arm,files in all_data.items():
        need(re.fullmatch('[a-z0-9]+',arm) and set(files)=={'subjects','relations','answers','top10'})
        result={}
        for key,entry in files.items():
            f=folder/entry['name']
            need(f.name==entry['name'] and f.parent==folder)
            raw=pin(f,entry['sha256'])
            result[key]=[json.loads(row.decode('utf8')) for row in raw.splitlines()]
        valid(result,384);out[arm]=result
    return out
def declared(table,pieces):
    routes=[]
    for line in pin(table,WEIGHTS).decode('utf8').splitlines():
        i,*current=line.split()
        need(int(i)==len(routes))
        routes.extend(current)
    old={form(x[0].decode('utf8'))for x in pieces['old_train']}
    extra={form(x[0].decode('utf8'))for x in pieces['add_train']}
    need(len(old)==211 and len(extra)==310 and old.isdisjoint(extra))
    table=dict(zip(sorted(old|extra),routes,strict=True))
    need(len(table)==521 and len(set(routes))==49)
    return table,old,extra
def masks(pieces):
    rows=pieces['third384']
    prior=pieces['first288']+pieces['second384']
    train=pieces['full_train']
    q,v=({r[i]for r in prior}for i in (0,2))
    qt,vt=({r[i]for r in train}for i in (0,2))
    seenq=set();seenv=set()
    for a,_,b in rows:
        y=(a in q,b in v);z=(a in qt,b in vt)
        clean=not any(y+z) and a not in seenq and b not in seenv
        seenq.add(a);seenv.add(b)
        yield y,z,clean
def facts(pieces,order,db,bank,table,old,extra,names):
    previous_routes={table[t]for t in old};new_routes={table[t]for t in extra}-previous_routes
    topics={topic(x[0].decode('utf8'))for x in pieces['full_train']}
    scope=set(names);stats=Counter();seen=defaultdict(set);rows=[]
    for i,((h,j),(prior,train,clean))in enumerate(zip(order,masks(pieces),strict=True)):
        q,ans=bank[h][0][j].split('\t')
        need(q.encode('utf8')==pieces['third384'][i][0])
        s=topic(q);r=route(bank[h][1][j],h);a=frozenset(ans.split('|'));need(''not in a and a)
        t=form(q);sup='old'if t in old else 'additional'if t in extra else 'unseen'
        rc='route_old'if r in previous_routes else 'route_additional'if r in new_routes else 'route_uncovered'
        strata=['all',f'{h}-hop',sup,rc,'seen_topic'if s in topics else 'novel_topic']
        if not any(prior):strata.append('not_prior')
        if not any(train):strata.append('not_train')
        if not any(prior+train):strata.append('not_prior_or_train')
        if not(prior[0]or train[0]):strata.append('without_text_overlap')
        if not(prior[1]or train[1]):strata.append('without_mfcc_overlap')
        if clean:strata.append('deduplicated')
        for g in strata:stats[g]+=1
        seen['templates'].add(t);seen['topics'].add(s);seen['official_routes'].add(r)
        seen[rc+'_routes'].add(r);seen[sup+'_templates'].add(t)
        stats['manual_mismatch']+=table.get(t)!=r
        stats['dictionary_absent']+=s not in scope
        stats['author_route_graph_correct']+=set(walk(db,s,r))==a
        rows.append((strata,s,r,a,prior))
    for k in GROUPS:stats[k]+=0
    need(len(rows)==384 and all(stats[f'{h}-hop']==128 for h in (1,2,3)))
    return rows,dict(counts=dict(stats),unique={k:len(seen[k])for k in (
        'templates','topics','official_routes','route_old_routes','route_additional_routes',
        'route_uncovered_routes','old_templates','additional_templates','unseen_templates')},
        manual_route_inventory=dict(old=len(previous_routes),additional=len(new_routes),total=49))
def evaluate_row(db,s,r,g,name,p,a,top):
    ideal=walk(db,s,r);pred=walk(db,name,p)
    guessed=measure(a,g)
    match=s==name;right=p==r;exact=guessed['exact_set']
    facts=(match,s in top,right,match and right,match and right and exact,exact,
           guessed['top1'],bool(a),set(a)==set(pred),a==pred)
    row={k:int(b) for k,b in zip(METRICS,facts,strict=True)}
    row.update(f1=guessed['fraction'],num=2*guessed['intersection'],
               den=guessed['predicted_items']+guessed['target_items'],
               refused_topic=int(name is None),refused_route=int(not p),empty=int(not a),
               right_set_bad_topic=int(exact and not match),right_set_bad_path=int(exact and not right),
               right_set_both_fields_wrong=int(exact and not match and not right))
    for k,v in zip(DIAG,(ideal,walk(db,s,p),walk(db,name,r),pred),strict=True):
        z=measure(v,g);row[k+'_exact']=z['exact_set'];row[k+'_f1']=z['fraction']
    return row
def aggregate(seq):
    if not seq:return None
    v=Counter()
    for row in seq:v.update(row)
    n=len(seq)
    result={k:v[k]for k in (*METRICS,'refused_topic','refused_route','empty','right_set_bad_topic','right_set_bad_path','right_set_both_fields_wrong')}
    result.update(n=n,macro_f1=float(v['f1']/n),micro_f1=v['num']/v['den'])
    result['controls']={k:[v[k+'_exact'],float(v[k+'_f1']/n)]for k in DIAG}
    return result
def compare(seq,ref):
    need(len(seq)==len(ref));n=len(seq)
    if not n:return None
    deltas=[row['f1']-base['f1']for row,base in zip(seq,ref,strict=True)]
    answer={'n':n,'f1':[sum(x>0 for x in deltas),sum(x<0 for x in deltas),float(sum(deltas)/n)]}
    for key in METRICS:
        before=sum(v[key]for v in ref);after=sum(v[key]for v in seq)
        fixed=sum(v[key]and not b[key]for v,b in zip(seq,ref,strict=True))
        lost=sum(b[key]and not v[key]for v,b in zip(seq,ref,strict=True))
        need(after-before==fixed-lost)
        answer[key]=[before,after,fixed,lost]
    return answer
def score_arms(rows,arms,db,names):
    cohort={g:[i for i,row in enumerate(rows)if g in row[0]]for g in GROUPS}
    scored={};totals={}
    for arm,fields in arms.items():
        record=[]
        for i,(_,s,r,g,_)in enumerate(rows):
            sid=fields['subjects'][i]
            name=names[sid]if sid>=0 else None
            top=tuple(names[u]for u in fields['top10'][i])
            record.append(evaluate_row(db,s,r,g,name,fields['relations'][i],fields['answers'][i],top))
        scored[arm]=record
        totals[arm]={group:aggregate([record[i]for i in subset])for group,subset in cohort.items()}
        for group,subset in cohort.items():
            if not subset:continue
            refs={rows[i][2]for i in subset}
            emitted={fields['relations'][i]for i in subset}-{''}
            hits={rows[i][2]for i in subset if fields['relations'][i]==rows[i][2]}
            totals[arm][group]['route_summary']=dict(reference_types=len(refs),emitted_types=len(emitted),
                never_emitted=len(refs-emitted),never_right=len(refs-hits),wrong_scope=len(emitted-refs))
    pairs=set()
    for name in arms:
        for b in ('parent','open4','guard4','raw4'):
            if b in arms and b!=name:pairs.add((name,b))
        for stem in ('open','guard'):
            for i in range(1,5):
                base='parent'if i==1 else stem+str(i-1)
                if base in arms and name==stem+str(i):pairs.add((name,base))
    improvements={}
    for arm,ref in sorted(pairs):
        groups={}
        for group in ('all','1-hop','2-hop','3-hop','old','additional','unseen',
                      'not_prior','not_prior_or_train','deduplicated'):
            ix=cohort[group]
            item=compare([scored[arm][i]for i in ix],[scored[ref][i]for i in ix])
            groups[group]=item
        improvements[arm+'_vs_'+ref]=groups
    return totals,improvements
def cross_check(prior,totals):
    fields=dict(topic='topic_correct',top10='topic_top10',route='path_correct',joint='both_input_fields_correct',
                triple='all_fields_and_answer_correct',graph_order='replay_order_matches_submission',
                graph_set='replay_set_matches_submission',refused_topic='topic_refusal',refused_route='path_refusal')
    checks=0
    for a,scores in totals.items():
        for g in ('all','1-hop','2-hop','3-hop','not_prior'):
            v=scores[g]
            other=prior['arms'][a]['independent'if g=='not_prior'else g]
            if v is None:need(other is None);continue
            need(v['n']==other['direct']['n'] and all(v[k]==other['direct'][f]for k,f in fields.items()))
            orig=other['answers']
            need(v['exact']==orig['exact_set'] and v['first']==orig['top1'] and v['empty']==orig['empty'])
            for k in ('macro_f1','micro_f1'):need(abs(orig[k]-v[k])<1e-12)
            for key,role in zip(DIAG,('official_fields_graph','true_subject_predicted_route',
                              'predicted_subject_true_route','submitted_subject_and_route_graph'),strict=True):
                score=other[role];pair=v['controls'][key]
                need(pair[0]==score['exact_set']and abs(pair[1]-score['macro_f1'])<1e-12)
            checks+=1
    return checks
def score(source,pinfile,meta,prev,training,public,owner,dictionary,manual,folder,seal,program):
    # Never consult references until every arm and all registered inputs pass.
    protocol=json.loads(pin(HERE/'observer_protocol.json',PROTOCOL))
    need(THIRD_LOCK==protocol['projection_receipt'])
    import score384 as independent
    from owner_overlaps import PILOT
    pin(Path(independent.__file__),SCORE)
    pin(HERE/'owner_overlaps.py',OBSERVER)
    arms=submissions(folder,seal,program)
    import pilot_project
    pilot_project.init(pinfile,(PILOT/'mix.bin').read_bytes())
    parts=groups(source,pinfile,meta,prev,training,public,owner)
    observed=review(parts)
    need(observed==json.loads((owner/'held_overlap.json').read_bytes()))
    order=schedule(meta,owner,prev/'blind_owner')[0]
    table,old,extra=declared(manual,parts)
    names=labels(dictionary)
    db,bank=readbank(source,pinfile)
    rows,coverage=facts(parts,order,db,bank,table,old,extra,names)
    totals,comparisons=score_arms(rows,arms,db,names)
    prior=evaluate(arms,source,json.loads(pin(pinfile,SOURCE)),order,[r[4]for r in rows],names,
                   PILOT/'isolated/train_questions.jsonl')
    checks=cross_check(prior,totals)
    return dict(protocol=PROTOCOL,training=TRAIN_LOCK,projection=PROJECTION,
       submissions=seal,implementation=program,score=sha(Path(__file__).read_bytes()),
       cross_check=dict(previous_code=SCORE,matching_groups=checks,old_observer=True),
       overlaps=observed,coverage=coverage,arms=totals,comparisons=comparisons,
       fields=dict(binary=['before','after','gain','loss'],f1=['increase_count','decrease_count','macro_delta'],
                   controls=['exact','macro_f1']))
def synthetic():
    from score384 import synthetic as prior
    old=prior()
    # Distinct paths reach the same node. A set match alone must not count as a joint match.
    db=defaultdict(set,{('subject0','A'):{'x','y'},('subject1','D'):{'x','y'},
                       ('subject0','D'):{'x'},('x','a'):{'subject0','subject1'}})
    target=frozenset(('x','y'))
    good=evaluate_row(db,'subject0','A',target,'subject0','A',['x','y'],['subject0'])
    bad=evaluate_row(db,'subject0','A',target,'subject1','D',['x','y'],['subject1','subject0'])
    partial=evaluate_row(db,'subject0','A',target,'subject0','D',['x'],['subject0'])
    empty=evaluate_row(db,'subject0','A',target,None,'',[],[])
    need(good['triple']==1 and bad['triple']==0 and bad['exact']==bad['top10']==1 and not bad['joint'])
    need(bad['right_set_both_fields_wrong']==1 and good['right_set_both_fields_wrong']==0)
    need(partial['f1']==Fraction(2,3) and empty['f1']==0 and empty['graph_set']==1)
    need(walk(db,'subject0','Aa')==['subject1'])
    swap=compare([good,bad,partial,empty],[bad,good,empty,partial])
    need(swap['joint']==[1,1,1,1] and swap['f1']==[1,1,0.])
    names=['subject0','subject1']
    gs=['all','1-hop','old','not_prior']
    trial=[(gs,'subject0','A',target,(False,False))]*4
    r=dict(subjects=[0,1,0,-1],relations=['A','D','D',''],answers=[['x','y'],['x','y'],['x'],[]],
           top10=[[0],[1,0],[0],[]])
    valid(r,4)
    sequences={k:r for k in ('parent','raw4','rawopen','free','typeonly','jointonly','fullpath',
                             'open1','open2','open3','open4','guard1','guard2','guard3','guard4')}
    out,pairs=score_arms(trial,sequences,db,names)
    need(len(out)==15 and len(pairs)==62 and 'guard4_vs_guard3'in pairs and 'open1_vs_parent'in pairs)
    need(all(q['all']['joint']==[1,1,0,0]and q['all']['f1']==[0,0,0.]for q in pairs.values()))
    sample=dict(full_train=[(b'v',b'k',b'v1')],first288=[(b'a',b'k',b'v2')],second384=[],
                third384=[(b'v',b'k',b'v3'),(b'q',b'k',b'v2'),(b'w',b'k',b'v5'),(b'z',b'n',b'v5')])
    need([v[2]for v in masks(sample)]==[False,False,True,False])
    return dict(program=sha(Path(__file__).read_bytes()),protocol=PROTOCOL,
                arms=15,pairs=len(pairs),overlap_masks=True,simultaneous_gain_loss=True,
                graph_excludes_origin=True,wrong_topic_and_path_can_pass_set=True,previous=old)
if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1:]==['--synthetic-only']:res=synthetic()
    else:
        need(len(sys.argv)==13)
        res=score(*map(Path,sys.argv[1:11]),*sys.argv[11:])
    print(json.dumps(res,sort_keys=True,separators=(',',':')))
