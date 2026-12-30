"""Owner-only inductive transfer panel, fixed program. References are
decoded only for this panel after all predictions are committed.
"""
from pathlib import Path
import sys,os,json,mmap
from collections import Counter,defaultdict
from fractions import Fraction
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
for key in ('METAPILOT_HOME','META_SECOND_HOME','META_THIRD_HOME','META_FOURTH_HOME','META_FIFTH_HOME'):
    if key in os.environ:sys.path.insert(0,os.environ[key])
import sixth_sample as panel
import pilot_project as pilot
import fourth_blocks
import fourth_score
from fourth_sample import sha,pin,need
from fourth_score import read_proposals,grade_rows,contrast
from observer_third import GROUPS,declared
from observer_audit import PILOT,CURRENT,OLD,MID,TRAIN,TEXT,DICTIONARY,PINS
from owner_overlaps import items,metrics
from pilot_condition import graph,subject,CODES,follow
from pilot_relation import path as relation
from verify_seven import REL,topic,route
from score384 import labels
from cover521 import form
RECEIPT='5861ef04136f01e4bbb619e175f332e8d1e61da5423ac829abfd4a5488de1cdb'
BLOCK_CODE='dff3686d0c0402bd1d66a795d09cb194a270183804fbeb3bcb935ecf7a670ccb'
CODE='fa01e14e3a19425668fda2d53895113138e9fe0cac2c0c1269016bdd572c33bf'
F4='1f1dc2f738135b36d6b5cb8e256959cef003e3a7b978692f2c15d42365b18a4a'
F5='d92fdf04e7452c5b39b4c0710323b48de37b20a3236686914cdda32ff34eb2d8'
def selective(root,pm,key,chosen,questions=False):
    n,digest=pm[key]
    where=root/key
    need(where.is_file()and not where.is_symlink())
    out={}
    with where.open('rb')as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)as view:
        need(len(view)==n and sha(view)==digest)
        j=offset=0
        while offset<n:
            end=view.find(b'\n',offset)
            if end<0:end=n
            if j in chosen:
                hi=view.find(b'\t',offset,end)if questions else end
                need(hi>offset);out[j]=view[offset:hi].rstrip(b'\r')
            offset=end+1;j+=1
    need(set(out)==chosen)
    return out
def graph_and_records(root,pm):
    data=pin(root/'kb.txt',pm['kb.txt'][1]).decode().splitlines()
    db=defaultdict(set);runs=defaultdict(list);last=None
    for line in data:
        movie,k,value=line.split('|')
        p=REL[k];db[movie,p].add(value);db[value,p.lower()].add(movie)
        if movie!=last:
            runs[movie].append(defaultdict(set));last=movie
        runs[movie][-1][p].add(value)
    return db,graph(data),runs
def overlap(source,pins,meta,prev,third,four,five,training,public,projection,order):
    pm=json.loads(pin(pins,PINS))
    panels=panel.prior_coordinates(meta,prev,third,four,five)
    full=set().union(*map(set,panels))
    need(len(full)==3360 and full.isdisjoint(order))
    panels[0]=[(h,pilot.load_index(h,'test')[j])for h,j in pilot.order((PILOT/'mix.bin').read_bytes(),'test')]
    prior_questions=set().union(*map(set,panels[:4]))
    need(len(prior_questions)==1824 and prior_questions.isdisjoint(panels[4]))
    originals={}
    for h in (1,2,3):
        chosen={i for g,i in prior_questions if g==h}
        values=selective(source,pm,f'{h}-hop/vanilla/qa_test.txt',chosen,True)
        originals.update({(h,j):v for j,v in values.items()})
    qbank={};kbank={}
    for h in (1,2,3):
        chosen={j for g,j in order if h==g}
        need(len(chosen)==256)
        qbank[h]=selective(source,pm,f'{h}-hop/vanilla/qa_test.txt',chosen)
        kbank[h]=selective(source,pm,f'{h}-hop/qa_test_qtype.txt',chosen)
    current=items(public/'test.npz',projection,[qbank[h][j].partition(b'\t')[0]for h,j in order])
    trainq=[json.loads(row).encode('utf8')for row in pin(training/'train_questions.jsonl',TEXT).splitlines()]
    arm=items(training/'train.npz',TRAIN,trainq)
    pieces=dict(old_train=arm[:288],add_train=arm[288:],full_train=arm)
    previous_text=set(originals.values());previous_x=set()
    out={k:metrics(current,v)for k,v in pieces.items()}
    files=[PILOT/'isolated',prev/'blind_input',third/'third_blind',four/'public',five/'public']
    for name,k,signature,schedule in zip(('first','second','third','fourth','fifth'),files,
                                       [OLD,MID,CURRENT,F4,F5],panels,strict=True):
        # No panel-five texts, subject labels, partitions or candidates enter.
        questions=[originals[z]for z in schedule]if name!='fifth'else [None]*1536
        prior=items(k/'test.npz',signature,questions)
        previous_x.update(x[2]for x in prior)
        shared=metrics(current,prior)
        if name=='fifth':shared={k:v for k,v in shared.items()if k in ('numeric','npy_raw')}
        out[name]=shared
    return pieces,out,current,previous_x,previous_text,qbank,kbank,pm
def strata(order,blocks,meta,names,manual):
    pieces,report,current,previous_x,previous_text,qbank,kbank,pm=meta
    table,old,new=declared(manual,pieces)
    oldpaths={table[t]for t in old};allpaths=set(table.values())
    trainq={v[0]for v in pieces['full_train']}
    trainx={v[2]for v in pieces['full_train']}
    topics={subject(q.decode())for q in trainq};dictionary=set(names)
    groups={k:[]for k in GROUPS};seenq=set();seenx=set();unique=defaultdict(set)
    diagnostics=Counter();truth=[]
    for i,(h,j)in enumerate(order):
        need((h-1)==blocks[i]//16)
        q,ans=qbank[h][j].decode('utf8').split('\t')
        r=kbank[h][j].decode('utf8')
        s=topic(q);p=route(r,h);a=set(ans.split('|'))
        need(subject(q)==s and relation(r,h)==p and a and ''not in a)
        truth.append((s,p,a))
        t=form(q)
        family='old'if t in old else 'additional'if t in new else 'unseen'
        rgroup='route_old'if p in oldpaths else 'route_additional'if p in allpaths else 'route_uncovered'
        tags=['all',f'{h}-hop',family,rgroup,'seen_topic'if s in topics else 'novel_topic']
        text,_,x=current[i]
        need(text==q.encode('utf8'))
        if text not in previous_text and x not in previous_x:tags.append('not_prior')
        if text not in trainq and x not in trainx:tags.append('not_train')
        if text not in trainq and text not in previous_text:tags.append('without_text_overlap')
        if x not in trainx and x not in previous_x:tags.append('without_mfcc_overlap')
        if 'not_prior'in tags and 'not_train'in tags:
            tags.append('not_prior_or_train')
            if text not in seenq and x not in seenx:tags.append('deduplicated')
        seenx.add(x);seenq.add(text)
        for key in tags:groups[key].append(i)
        diagnostics['dictionary_absent']+=s not in dictionary
        diagnostics['manual_mismatch']+=table.get(t)!=p
        unique['topics'].add(s);unique['official_routes'].add(p);unique['templates'].add(t)
        unique[family+'_templates'].add(t);unique[rgroup+'_types'].add(p)
    need(len(truth)==768)
    return truth,groups,dict(counts={k:len(v)for k,v in groups.items()},
              other=dict(diagnostics),unique={k:len(v)for k,v in unique.items()},
              caveat='Question-text overlap omits panel five, MFCC overlap includes all five.')
def ambiguity(db,runs,truth,names,arms):
    """Independent record-level diagnostic, never changes submitted answers."""
    methods=('first','last','earliest','latest')
    output={}
    for name in ['__reference__',*arms]:
        ctr=Counter();rules=defaultdict(Counter)
        for j,(s,p,gold)in enumerate(truth):
            if name=='__reference__':root,r=s,p
            else:
                k=arms[name]['subjects'][j]
                root=names[k]if k>=0 else None
                r=arms[name]['relations'][j]
            baseline=set(follow(db,root,r))if root is not None else set()
            ctr['n']+=1;ctr['union_exact']+=baseline==gold
            movie=bool(root is not None and len(r)==1 and r in CODES.values())
            multi=movie and len(db.get(('Y',root),()))>1
            ctr['one_hop_movie']+=movie;ctr['multiple_years']+=multi
            options=[]
            if movie:
                for t,block in enumerate(runs.get(root,())):
                    yy=[int(a)for a in block.get('Y',())if a.isdigit()]
                    values=set(block.get(r,()))-{root}
                    if yy and values:options.append((min(yy),t,values))
            choices={frozenset(x[2])for x in options}
            ctr['multiple_eligible_records']+=len(options)>1
            ctr['multiple_distinct_nonempty_sets']+=len(choices)>1
            ctr['mismatch_with_multiple_years']+=multi and baseline!=gold
            ctr['reference_is_proper_subset_of_union']+=gold<baseline
            ctr['mismatch_with_exact_record']+=multi and baseline!=gold and frozenset(gold)in choices
            for mode in methods:
                actual=baseline
                if multi and options:
                    chosen={'first':options[0],'last':options[-1],
                            'earliest':min(options),'latest':max(options)}[mode]
                    actual=chosen[2]
                z=rules[mode];z['exact']+=actual==gold;z['changed']+=actual!=baseline
                z['fixed']+=baseline!=gold and actual==gold
                z['broken']+=baseline==gold and actual!=gold
                shift=Fraction(2*len(actual&gold),len(actual)+len(gold))-Fraction(2*len(baseline&gold),len(baseline)+len(gold))
                z['f1_up']+=shift>0;z['f1_down']+=shift<0;z['sum']+=shift
        for z in rules.values():z['macro_f1_difference']=float(z.pop('sum')/len(truth))
        output[name]=dict(union=dict(ctr),controls={k:dict(v)for k,v in rules.items()})
    return output
def score(source,pins,meta,prev,third,four,five,training,public,owner,dictionary,manual,submissions,seal,program,bases):
    pin(Path(fourth_score.__file__),CODE);pin(Path(fourth_blocks.__file__),BLOCK_CODE)
    receipt=json.loads(pin(owner/'receipt_sixth.json',RECEIPT))
    arms=read_proposals(submissions,seal,program,receipt['projection'])
    need(panel.project(meta,prev,third,four,five,owner,public,'check')==receipt)
    _,order,blocks,_=panel.table(meta,prev,third,four,five,owner)
    comparisons=set()
    for item in bases.split(','):
        if '/'in item:
            a,b=item.split('/')
            need({a,b}<=arms.keys()and a!=b);comparisons.add((a,b))
        else:
            need(item in arms);comparisons.update((a,item)for a in arms if a!=item)
    names=labels(dictionary)
    parts=overlap(source,pins,meta,prev,third,four,five,training,public,receipt['projection'],order)
    truth,examples,coverage=strata(order,blocks,parts,names,manual)
    db,other,runs=graph_and_records(source,parts[-1])
    outcomes={};stats={};pairs={};tails={};deferred={}
    for name,record in arms.items():
        rows,stats[name]=grade_rows(record,db,other,truth,names,examples)
        outcomes[name]=rows
        kept=[x for x in rows if not x['refused_topic']and not x['refused_route']]
        deferred[name]=dict(accepted=len(kept),n=768,accepted_joint=sum(z['joint']for z in kept),
               accepted_exact=sum(z['exact']for z in kept),accepted_triple=sum(z['triple']for z in kept))
    for a,b in sorted(comparisons):
        key=a+'_vs_'+b
        pairs[key],tails[key]=contrast(outcomes[a],outcomes[b],blocks,examples)
    controls=ambiguity(other,runs,truth,names,arms)
    return dict(program=program,seal=seal,score=sha(Path(__file__).read_bytes()),projection=receipt['projection'],
                sampling=panel.RULE,block_implementation=BLOCK_CODE,receipt=RECEIPT,arms=stats,comparisons=pairs,
                checks=tails,overlaps=parts[1],coverage=coverage,diagnostic_only=controls,nonrefusal=deferred,
                compared=bases,paired=['before','after','gains','losses'],f1=['improved','declined','mean_delta'])
def controls():
    old=fourth_score.synthetic()
    db={('A','x'):{'v','w'},('Y','x'):{'2000','2010'}}
    runs={'x':[{'A':{'v'},'Y':{'2010'}},{'A':{'w'},'Y':{'2000'}}]}
    trial=[('x','A',{'v'}),('x','A',{'w'}),('x','A',{'w','v'})]
    stats=ambiguity(db,runs,trial,[],{})['__reference__']
    need(stats['union']['union_exact']==1 and stats['union']['multiple_distinct_nonempty_sets']==3)
    for k,v in stats['controls'].items():
        need(v['broken']==v['fixed']==1 and v['exact']==1)
    return dict(controls=True,ambiguity_synthetic_tradeoff=True,previous_tests=old['blocks'],
                program=sha(Path(__file__).read_bytes()))
if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1:]==['--synthetic-only']:v=controls()
    else:
        need(len(sys.argv)==17)
        v=score(*map(Path,sys.argv[1:14]),*sys.argv[14:])
    print(json.dumps(v,sort_keys=True,separators=(',',':')))
