"""Post-hoc attribution confined to the fourth signed panel. Only the selected
rows are decoded from the monolithic author archives. No per-row output.
"""
from collections import defaultdict,Counter
from pathlib import Path
from itertools import product
from decimal import Decimal, InvalidOperation
from functools import lru_cache
import mmap,json,sys,os
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
for k in ('METAPILOT_HOME','META_THIRD_HOME'):
    if k in os.environ:sys.path.insert(0,os.environ[k])
import fourth_sample as panel
from observer_audit import pin,sha,need,PINS,identity,DICTIONARY
from pilot_relation import path
from pilot_condition import CODES
SCORE='d523762f8c310446b62cd5e360fea62265c13b6cb4c73ffbf7554019a9efaba7'
RECEIPT='e3f020ed6f8a82ba6748ea1955dd5ea1e0cb1cbb9809a36db02de2f108af9534'
def selected(root,pins,key,ids):
    n,s=pins[key];p=root/key
    need(p.is_file()and not p.is_symlink())
    out={}
    with p.open('rb')as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)as b:
        need(len(b)==n and sha(b)==s)
        i=offset=0
        while offset<n:
            end=b.find(b'\n',offset)
            if end<0:end=n
            if i in ids:out[i]=b[offset:end].rstrip(b'\r').decode()
            i+=1;offset=end+1
    need(set(out)==set(ids))
    return out
def prepare(source,pinfile,meta,prev,third,owner,names,submissions,seal):
    frozen=json.loads(pin(HERE/'fourth_scores.json',SCORE))
    need(frozen['seal']==seal and frozen['arms']['spanlocal']['all']['joint']==696)
    receipt=json.loads(pin(owner/'receipt_fourth.json',RECEIPT))
    _,order,_,_=panel.table(meta,prev,third,owner)
    need(sha((json.dumps(order,separators=(',',':'))+'\n').encode())==receipt['order_commitment'])
    need(len(set(order))==len(order)==768)
    ids=set(order)
    if (HERE/'excluded_fifth_proof.json').exists():
        # Optional external count only. The original extraction already
        # excludes all official coordinates in this committed roster.
        need(json.loads((HERE/'excluded_fifth_proof.json').read_bytes())['intersection']==0)
    pins=json.loads(pin(pinfile,PINS))
    arms=json.loads(pin(submissions/'seal.json',seal))
    need(arms['test']==receipt['projection'])
    def rows(key):
        x=arms['files']['spanlocal'][key]
        need(Path(x['name']).name==x['name'])
        data=[json.loads(b)for b in pin(submissions/x['name'],x['sha256']).splitlines()]
        need(len(data)==768)
        return data
    labels={int(i):t for i,t in (line.split('\t')for line in pin(names,DICTIONARY).decode().splitlines())}
    who,programs,replies=map(rows,('subjects','relations','answers'))
    truth={}
    for h in range(1,4):
        subset={j for g,j in ids if g==h}
        q=selected(source,pins,f'{h}-hop/vanilla/qa_test.txt',subset)
        r=selected(source,pins,f'{h}-hop/qa_test_qtype.txt',subset)
        for j,row in q.items():
            t,left=row.split('\t');root,_=identity(t)
            truth[h,j]=(root,path(r[j],h),tuple(left.split('|')))
    db=defaultdict(dict);incoming=defaultdict(set);roles=defaultdict(set)
    for line in pin(source/'kb.txt',pins['kb.txt'][1]).decode().splitlines():
        x,k,y=line.split('|');p=CODES[k]
        db[x,p][y]=None;db[y,p.lower()][x]=None
        roles[x].add('movie');roles[y].add(p)
    final={key:tuple(values) for key,values in db.items()}
    data=[(*truth[k],labels.get(who[i]),programs[i],tuple(replies[i]))for i,k in enumerate(order)]
    return final,data,set(labels.values()),roles
def step(db,front,p):
    return {y for x in front for y in db.get((x,p),())}
def follow(db,root,program,mode='drop'):
    nodes={root}
    for j,symbol in enumerate(program):
        nodes=step(db,nodes,symbol)
        if mode=='drop' or (mode=='final'and j==len(program)-1) or (mode=='keep_first'and j>0)or(
            mode=='typed'and j%2==1):nodes.discard(root)
        if not nodes:break
    return frozenset(nodes)
def collapse(db,root,program,steps,method):
    front=(root,)
    for symbol in program:
        nxt={}
        for x in front:
            values=db.get((x,symbol),())
            if symbol in steps and len(values)>1:
                if method=='first':values=values[:1]
                elif method=='last':values=values[-1:]
                elif method=='lexmin':values=(min(values),)
                elif method=='lexmax':values=(max(values),)
                elif method in ('min','max'):
                    try:values=((min if method=='min'else max)(values,key=Decimal),)
                    except InvalidOperation:pass
                else:raise ValueError
            nxt.update(dict.fromkeys(values))
        nxt.pop(root,None)
        front=tuple(nxt)
    return frozenset(front)
def run(db,data,labels,roles):
    controls=defaultdict(Counter);evidence=defaultdict(Counter);bad=[]
    diagnostics=Counter();vocab=set(CODES.values())
    for s,p,raw,guess,q,answer in data:
        gold=frozenset(raw);ref=follow(db,s,p);failure=ref!=gold
        hit=guess==s and q==p
        need(follow(db,guess,q)==set(answer))
        diagnostics['n']+=1
        diagnostics['mismatch']+=failure
        diagnostics['spanlocal_joint']+=hit
        diagnostics['spanlocal_joint_and_set']+=hit and set(answer)==gold
        diagnostics['author_set_equal_wrong_list_order']+=ref==gold and tuple(sorted(ref))!=raw
        diagnostics['mismatch_when_submitted_fields_correct']+=failure and hit
        if failure:
            bad.append((s,p,gold))
            for key in ('overall',f'{len(p)}-hop','last_'+p[-1]):
                z=evidence[key]
                z['mismatch']+=1
                z['reference_subset_only']+=gold<ref;z['reference_superset_only']+=gold>ref
                z['incomparable']+=not (gold<ref or gold>ref)
                z['single_author_answer']+=len(gold)==1
                z['single_graph_answer']+=len(ref)==1
                z['disjoint']+=ref.isdisjoint(gold)
                z['contains_entity_outside_dictionary']+=not gold<=labels
                z['subject_multiple_roles']+=len(roles[s])>1
                z['subject_multiple_years']+=len(db.get((s,'Y'),()))>1
                z['author_includes_root']+=s in gold
                z['duplicate_reference_values']+=len(gold)!=len(raw)
                z['root_is_movie']+='movie'in roles[s]
                z['all_values_reachable_without_any_deletion']+=gold<=follow(db,s,p,'free')
        def control(k,ans):
            c=controls[k]
            right=ans==gold
            c['success']+=right;c['fixed']+=failure and right;c['broken']+=not failure and not right
        for mode in ('free','final','keep_first','typed'):
            control(mode,follow(db,s,p,mode))
        for k,path2 in [('reverse_direction',p.swapcase()),('reverse_order',p[::-1]),('inverse_program',p[::-1].swapcase())]:
            control(k,follow(db,s,path2))
        for symbols in ('Y','R','V','YRV','L'):
            for method in ('first','last','min','max','lexmin','lexmax'):
                if symbols=='L'and method in ('min','max'):continue
                control(symbols+'_'+method,collapse(db,s,p,symbols,method))
    need(diagnostics['n']==768 and diagnostics['mismatch']==21 and diagnostics['spanlocal_joint']==696)
    need(diagnostics['mismatch_when_submitted_fields_correct']==21)
    return diagnostics,evidence,controls,bad
def interventions(db,labels,bad):
    # Typed paths of length one through three. A movie step can emit
    # any attribute; a value step can only traverse that attribute back.
    attrs=sorted(CODES.values())
    options=[[a]for a in attrs]+[[a.lower()]for a in attrs]
    legal=[]
    for _ in range(3):
        legal.extend(''.join(x)for x in options)
        options=[v+[a]for v in options for a in ([v[-1].lower()]if v[-1].isupper()else attrs)]
    stats=Counter()
    for s,p,g in bad:
        # For a fixed route, every valid alternate topic must be a
        # reverse-traversal predecessor of every reference value.
        candidates=None
        for end in g:
            reach=follow(db,end,p[::-1].swapcase(),'free')
            candidates=reach if candidates is None else candidates & reach
        candidates=(candidates & labels)-{s}
        possible=sum(follow(db,t,p)==g for t in candidates)
        change=[t for t in legal if t!=p and follow(db,s,t)==g]
        stats['n']+=1
        stats['alternate_topic_for_same_route']+=possible>0
        stats['single_alternate_topic_for_same_route']+=possible==1
        stats['multiple_alternate_topics_for_same_route']+=possible>1
        stats['alternate_route_for_same_topic']+=bool(change)
        stats['alternate_route_same_hops']+=any(len(t)==len(p)for t in change)
        stats['alternate_route_same_end_and_origin_types']+=any(
            t[-1]==p[-1]and (t[0]==p[0]or t[0].isupper()and p[0].isupper())for t in change)
        stats['no_single_substitution']+=not (change or possible)
    return dict(typed_paths=len(legal),**stats)
def evaluate(source,pinfile,meta,prev,third,owner,names,folder,seal):
    db,data,dictionary,roles=prepare(source,pinfile,meta,prev,third,owner,names,folder,seal)
    d,e,c,bad=run(db,data,dictionary,roles)
    substitutions=interventions(db,dictionary,bad)
    return dict(post_hoc=True,score=SCORE,code=sha(Path(__file__).read_bytes()),direct=dict(d),
                failure={k:dict(z)for k,z in e.items()},alternatives={k:dict(z)for k,z in c.items()},
                oracle_substitutions=substitutions)
if __name__=='__main__':
    os.umask(0o077);need(len(sys.argv)==10)
    print(json.dumps(evaluate(*map(Path,sys.argv[1:9]),sys.argv[9]),indent=2,sort_keys=True))
