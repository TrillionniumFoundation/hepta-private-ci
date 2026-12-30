"""Fourth owner-only scorer. Aggregate results, no predictions generated."""
from pathlib import Path
import os,sys,re,json
from collections import Counter,defaultdict
from fractions import Fraction
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
for key in ('METAPILOT_HOME','META_SECOND_HOME','META_THIRD_HOME'):
    if key in os.environ:sys.path.insert(0,os.environ[key])
import fourth_sample as panel
from fourth_sample import sha,pin,need
import fourth_blocks
from owner_overlaps import groups as prior_groups,items,metrics,source_rows,SOURCE
from observer_third import declared,evaluate_row,aggregate,compare,GROUPS
from score384 import valid,labels,grade,finish
from verify_seven import readbank,topic,route
from pilot_condition import graph as graph2,follow as follow2,subject as subject2
from pilot_relation import classes as classes2
from cover521 import form
RECEIPT='e3f020ed6f8a82ba6748ea1955dd5ea1e0cb1cbb9809a36db02de2f108af9534'
OLD_SCORER='2683cebd95b3bea3fd1aaa18ddeb99002a5015f39246f7374096ab02493c20d5'
BLOCK_CODE='dff3686d0c0402bd1d66a795d09cb194a270183804fbeb3bcb935ecf7a670ccb'
def unique(pairs):
    v=dict(pairs);need(len(v)==len(pairs))
    return v
def read_proposals(submissions,seal,program,projection):
    m=json.loads(pin(submissions/'seal.json',seal),object_pairs_hook=unique)
    need(m['program']==program and re.fullmatch('[a-f0-9]{64}',program)and m['test']==projection)
    proposals={}
    for arm,files in m['files'].items():
        need(re.fullmatch('[a-z0-9]+',arm)and set(files)=={'subjects','top10','relations','answers'})
        values={}
        for key,v in files.items():
            p=submissions/v['name']
            need(p.name==v['name']and p.parent==submissions)
            values[key]=[json.loads(b)for b in pin(p,v['sha256']).splitlines()]
        valid(values,768);proposals[arm]=values
    need(proposals)
    return proposals
def strata(parts,table,old,new,order,blocks,source,pinfile,names):
    db,bank=readbank(source,pinfile)
    pm=json.loads(pin(pinfile,SOURCE))
    refdb=graph2(pin(source/'kb.txt',pm['kb.txt'][1]).decode('utf8').splitlines())
    pathref={h:classes2(source,pm,'test',h)for h in (1,2,3)}
    prior=parts['first288']+parts['second384']+parts['third384']
    past_text={z[0]for z in prior};past_x={z[2]for z in prior}
    train=parts['full_train'];train_text={z[0]for z in train};train_x={z[2]for z in train}
    train_topics={topic(q.decode())for q in train_text}
    oldpaths={table[t]for t in old};paths=set(table.values())
    truth=[];seen_x=set();seen_text=set();unique=defaultdict(set)
    examples={k:[] for k in GROUPS}
    dictionary=set(names)
    stats=Counter()
    for i,(h,j)in enumerate(order):
        need(h==1+blocks[i]//16)
        q,g=bank[h][0][j].split('\t')
        s=topic(q);rel=route(bank[h][1][j],h)
        need(s==subject2(q)and rel==pathref[h][j])
        truth.append((s,rel,set(g.split('|'))))
        t=form(q);category='old'if t in old else 'additional'if t in new else 'unseen'
        rgroup='route_old'if rel in oldpaths else 'route_additional'if rel in paths else 'route_uncovered'
        a,_,x=parts['fourth768'][i]
        need(q.encode('utf8')==a)
        tags=['all',f'{h}-hop',category,rgroup,'seen_topic'if s in train_topics else 'novel_topic']
        if a not in past_text and x not in past_x:tags.append('not_prior')
        if a not in train_text and x not in train_x:tags.append('not_train')
        if a not in past_text and a not in train_text:tags.append('without_text_overlap')
        if x not in past_x and x not in train_x:tags.append('without_mfcc_overlap')
        if 'not_prior'in tags and 'not_train'in tags:
            tags.append('not_prior_or_train')
            if a not in seen_text and x not in seen_x:tags.append('deduplicated')
        seen_x.add(x);seen_text.add(a)
        for key in tags:examples[key].append(i)
        unique['templates'].add(t);unique['topics'].add(s);unique['official_routes'].add(rel)
        unique[category+'_templates'].add(t);unique[rgroup+'_types'].add(rel)
        stats['dictionary_absent']+=s not in dictionary;stats['manual_mismatch']+=table.get(t)!=rel
    need(len(truth)==768 and all(len(examples[f'{h}-hop'])==256 for h in (1,2,3)))
    return db,refdb,truth,examples,dict(counts={k:len(x)for k,x in examples.items()},other=dict(stats),
        unique={k:len(v)for k,v in unique.items()})
def grade_rows(fields,db,refdb,truth,names,examples):
    secondary=defaultdict(Counter);direct=[];vocab=set(names)
    for i,(s,p,g)in enumerate(truth):
        j=fields['subjects'][i]
        name=names[j]if j>=0 else None
        top=tuple(names[id]for id in fields['top10'][i])
        rel=fields['relations'][i];answer=fields['answers'][i]
        row=evaluate_row(db,s,p,g,name,rel,answer,top)
        grade(secondary,name,rel,answer,'all',(s,p,g),vocab,follow2(refdb,s,p),refdb,top)
        direct.append(row)
    output={}
    for k,idx in examples.items():
        output[k]=aggregate([direct[j]for j in idx])
        if not idx:continue
        refs={truth[j][1]for j in idx}
        predictions={fields['relations'][j]for j in idx}-{''}
        hits={truth[j][1]for j in idx if direct[j]['route']}
        output[k]['route_summary']=dict(reference_types=len(refs),predicted_types=len(predictions),
            never_emitted=len(refs-predictions),never_right=len(refs-hits),wrong_scope=len(predictions-refs))
    a=output['all'];d=secondary['direct'];v=finish(secondary['answers'])
    for k,j in [('topic','topic_correct'),('top10','topic_top10'),('route','path_correct'),('joint','both_input_fields_correct'),
                ('triple','all_fields_and_answer_correct'),('graph_order','replay_order_matches_submission')]:
        need(a[k]==d[j])
    need(a['exact']==v['exact_set'] and abs(a['macro_f1']-v['macro_f1'])<1e-12)
    for k,key in [('graph_only','submitted_subject_and_route_graph'),('official','official_fields_graph'),
                  ('topic_given','true_subject_predicted_route'),('route_given','predicted_subject_true_route')]:
        ref=finish(secondary[key])
        need(a['controls'][k][0]==ref['exact_set'] and abs(a['controls'][k][1]-ref['macro_f1'])<1e-12)
    return direct,output
def contrast(first,base,blocks,examples):
    groups={}
    permutations={}
    for k in ('all','1-hop','2-hop','3-hop','old','additional','not_prior','not_prior_or_train','deduplicated'):
        ix=examples[k]
        groups[k]=compare([first[i]for i in ix],[base[i]for i in ix])
        if k in ('all','1-hop','2-hop','3-hop','old','additional'):
            permutations[k]=fourth_blocks.paired(first,base,blocks,ix)
            if not ix:continue
            for key,res in permutations[k].items():
                item=groups[k][key]
                delta=item[2]if key=='f1'else (item[1]-item[0])/len(ix)
                need(abs(res['delta']-delta)<1e-13)
    return groups,permutations
def run(source,pins,meta,previous,third,training,public,owner,dictionary,manual,submissions,seal,program,bases):
    import observer_third
    pin(Path(observer_third.__file__),OLD_SCORER);pin(Path(fourth_blocks.__file__),BLOCK_CODE)
    receipt=json.loads(pin(owner/'receipt_fourth.json',RECEIPT))
    arms=read_proposals(submissions,seal,program,receipt['projection'])
    need(panel.project(meta,previous,third,owner,public,'check')==receipt)
    _,order,blocks,_=panel.table(meta,previous,third,owner)
    targets=set()
    for base in bases.split(','):
        if '/'in base:
            a,b=base.split('/')
            need(a!=b and {a,b}<=arms.keys());targets.add((a,b))
        else:
            need(base in arms)
            targets.update((a,base)for a in arms if a!=base)
    pieces=prior_groups(source,pins,meta,previous,training,third/'third_blind',third/'owner')
    table,old,new=declared(manual,pieces)
    pm=json.loads(pin(pins,SOURCE))
    corpus={h:source_rows(source,pm,h)for h in (1,2,3)}
    fresh=items(public/'test.npz',receipt['projection'],[corpus[h][j]for h,j in order])
    overlaps={k:metrics(fresh,v)for k,v in pieces.items()}
    pieces['fourth768']=fresh
    names=labels(dictionary)
    db,refdb,truth,examples,coverage=strata(pieces,table,old,new,order,blocks,source,pins,names)
    scores={};rows={}
    for name,fields in arms.items():rows[name],scores[name]=grade_rows(fields,db,refdb,truth,names,examples)
    comparisons={};tests={}
    for a,b in sorted(targets):
        name=a+'_vs_'+b
        comparisons[name],tests[name]=contrast(rows[a],rows[b],blocks,examples)
    return dict(program=program,seal=seal,score=sha(Path(__file__).read_bytes()),projection=receipt['projection'],
                sampling=panel.RULE,block_implementation=BLOCK_CODE,receipt=RECEIPT,arms=scores,
                comparisons=comparisons,checks=tests,overlaps=overlaps,coverage=coverage,
                compared=bases,paired=['before','after','gains','losses'],f1=['improved','declined','mean_delta'])
def synthetic():
    d=defaultdict(set,{('r','A'):{'x'},('r','D'):{'x','y'}})
    ref=defaultdict(set,{(y,x):z for (x,y),z in d.items()})
    truth=[('r','A',{'x'})]*768
    blocks=[j%48 for j in range(768)]
    ix={'all':list(range(768)),'old':list(range(370)),'additional':list(range(370,768))}
    for i in range(3):ix[f'{i+1}-hop']=[j for j,b in enumerate(blocks)if b//16==i]
    for k in ('not_prior','not_prior_or_train','deduplicated'):ix[k]=ix['all']
    fields=dict(subjects=[0]*768,relations=['A']*768,answers=[['x']for _ in blocks],top10=[[0]for _ in blocks])
    a,x=grade_rows(fields,d,ref,truth,['r'],ix)
    fields['relations']=['D'if j<32 else 'A'for j in blocks]
    fields['answers']=[['x','y']if j<32 else ['x']for j in blocks]
    b,y=grade_rows(fields,d,ref,truth,['r'],ix)
    groups,tests=contrast(a,b,blocks,ix)
    need(groups['all']['joint']==[256,768,512,0])
    need(tests['all']['joint']['two_sided_p']==2**(-31))
    need(tests['all']['f1']['method']=='mc_add1'and tests['3-hop']['route']['two_sided_p']==1)
    return dict(test_only=True,arms=2,n=768,paired=groups['all'],blocks=tests['all']['joint'],
                script=sha(Path(__file__).read_bytes()))
if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1:]==['--synthetic-only']:result=synthetic()
    else:
        need(len(sys.argv)==15)
        result=run(*map(Path,sys.argv[1:12]),*sys.argv[12:])
    print(json.dumps(result,sort_keys=True,separators=(',',':')))
