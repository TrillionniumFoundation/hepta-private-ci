"""Post-hoc graph-record diagnostics. All rule controls operate on the
unaltered KB alone and are evaluated across all fourth-panel rows.
Forced answers and matching-block oracles are aggregate diagnostics only.
"""
from pathlib import Path
import sys,os,re,json
from collections import Counter,defaultdict
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fourth_attribution import prepare,sha,pin,need,CODES,follow,selected,panel,PINS,SCORE
def partition(raw):
    runs=defaultdict(list)
    prior=None
    for row in raw:
        name,key,value=row.split('|')
        if name!=prior:
            runs[name].append(defaultdict(set))
            prior=name
        runs[name][-1][CODES[key]].add(value)
    return runs
def choose(rows,mode):
    if mode=='first':return rows[0]
    if mode=='last':return rows[-1]
    if mode in ('earliest','latest'):
        keyed=[(min([int(y)for y in row.get('Y',())if y.isdigit()]or [10000]),j) for j,row in enumerate(rows)]
        return rows[(min if mode=='earliest'else max)(keyed)[1]]
    if mode=='richest':
        return max(rows,key=lambda row:sum(map(len,row.values())))
    if mode=='fewest':
        return min(rows,key=lambda row:sum(map(len,row.values())))
    raise ValueError
def question_flags(source,pins,meta,prev,third,owner):
    order=panel.table(meta,prev,third,owner)[1]
    marks={}
    for h in (1,2,3):
        ids={j for g,j in order if g==h}
        for j,line in selected(source,pins,f'{h}-hop/vanilla/qa_test.txt',ids).items():
            q=line.partition('\t')[0]
            placeholder=re.sub(r'\[[^\[\]]+\]','[]',q)
            marks[h,j]=bool(re.search(r'(?<!\d)\d{4}(?!\d)',placeholder))
    return [marks[k]for k in order]
def measure(source,pinfile,meta,prev,third,owner,names,folder,seal):
    db,data,labels,roles=prepare(source,pinfile,meta,prev,third,owner,names,folder,seal)
    pins=json.loads(pin(pinfile,PINS));text=pin(source/'kb.txt',pins['kb.txt'][1]).decode()
    runs=partition(text.splitlines())
    flags=question_flags(source,pins,meta,prev,third,owner)
    num=Counter();support=defaultdict(Counter);methods=defaultdict(Counter);codes=Counter()
    keys=defaultdict(Counter);exact=Counter()
    for root,blocks in runs.items():
        dates=db.get((root,'Y'),())
        num['movie_keys']+=1;num['multiple_kb_runs']+=len(blocks)>1
        num['multiple_year_values']+=len(dates)>1
        num['multiple_runs_and_years']+=len(dates)>1 and len(blocks)>1
        num['each_run_one_year_for_multiyear']+=len(dates)>1 and all(len(b.get('Y',()))==1 for b in blocks)
        num['runs_with_multiple_years']+=sum(len(b.get('Y',()))>1 for b in blocks)
        num['runs_with_no_years']+=sum(len(b.get('Y',()))==0 for b in blocks)
    for (s,p,raw,guess,q,ans),has_year in zip(data,flags,strict=True):
        gold=frozenset(raw);standard=follow(db,s,p)
        keys[s,p][gold]+=1
        bad=standard!=gold
        if len(p)!=1 or p not in set(CODES.values()):continue
        blocks=runs[s]
        years=db.get((s,'Y'),())
        union=frozenset().union(*(r.get(p,set())for r in blocks))-{s}
        need(union==standard)
        found=[b for b in blocks if set(b.get(p,()))-{s}==gold]
        if len(years)>1:
            scope=support['multiyear_one_hop']
            scope['n']+=1;scope['mismatches']+=bad
            scope['union_is_reference']+=not bad
        if bad:
            codes[p]+=1
            for k in ('all',p):
                z=support[k];z['n']+=1
                z['single_matching_run']+=len(found)==1
                z['several_matching_runs']+=len(found)>1
                z['no_matching_run']+=len(found)==0
                z['all_runs_one_year_each']+=all(len(b.get('Y',()))==1 for b in blocks)
                z['separate_kb_runs']+=len(blocks)>1
                z['explicit_four_digit_context']+=has_year
                z['different_run_answers']+=len({frozenset(b.get(p,()))for b in blocks})>1
                z['source_order_first']+=set(blocks[0].get(p,()))-{s}==gold
                z['source_order_last']+=set(blocks[-1].get(p,()))-{s}==gold
        for mode in ('first','last','earliest','latest','richest','fewest'):
            candidates=choose(blocks,mode)
            value=set(candidates.get(p,()))-{s}
            for rule in ('any_run','multiple_years','multiple_years_or_keep_if_empty'):
                use=rule=='any_run'or(len(years)>1 and (rule=='multiple_years'or value))
                pred=value if use else standard
                z=methods[rule+'_'+mode]
                z['fixed']+=bad and pred==gold
                z['broken']+=not bad and pred!=gold
                z['changed']+=pred!=standard
                z['new_empty']+=bool(standard)and not pred
    need(sum(codes.values())==21)
    for z in methods.values():z['all_exact']=747+z['fixed']-z['broken']
    y=json.loads((HERE/'fourth_attribution.json').read_bytes())
    return dict(post_hoc=True,program=sha(Path(__file__).read_bytes()),source_scores=SCORE,counts=dict(num),
        records={k:dict(v)for k,v in support.items()},single_hop_movie_controls={k:dict(v)for k,v in methods.items()},
        same_topic_and_program=dict(unique_keys=len(keys),ambiguous_keys=sum(len(v)>1 for v in keys.values()),
            irreducible_answer_errors=sum(sum(v.values())-max(v.values())for v in keys.values())),
        pruning_controls={k:v for k,v in y['alternatives'].items()if k in
             ('free','drop','keep_first','typed','final','Y_first','Y_last','Y_min','Y_max')})
if __name__=='__main__':
    os.umask(0o077);need(len(sys.argv)==10)
    print(json.dumps(measure(*map(Path,sys.argv[1:9]),sys.argv[9]),sort_keys=True,indent=2))
