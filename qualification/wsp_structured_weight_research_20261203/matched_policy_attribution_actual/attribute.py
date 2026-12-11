"""Fixed six-by-sixteen exact stored-policy performance-difference attribution.
No study-module import, neural/RN evaluation, optimization, value-policy DP,
new candidate, random draw, or process creation. Occupancy forward passes are
new measured arithmetic and are explicitly counted.
"""
import time
ENTRY = time.monotonic()
import argparse
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import resource
import struct
import sys
import zipfile

LABELS=tuple(d+'_'+f'{i:03}' for d in ('IID','OOD') for i in range(8))
NS=(803,510,399,334,557,819,801,503,508,409,381,684,394,422,239,925)
TEACHERS=('FULL_RAW','FIXED_B_RAW','FIXED_B_CALIBRATED')
SOLVERS=('DIRECT_KKT','PGD_FIXED')
ARMS=tuple(t+'__'+s for t in TEACHERS for s in SOLVERS)
TERMINAL=(0,4,5)
CATEGORIES=('UNCHANGED','TERMINAL_TO_CONTINUATION','CONTINUATION_TO_TERMINAL',
            'DIFFERENT_CONTINUATION','DIFFERENT_TERMINAL')
KEEP_SHA='cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b'

def need(ok,message):
    if not ok:raise RuntimeError(message)

def rawpin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def pin(path):return {'path':str(path),**rawpin(Path(path).read_bytes())}
def read(spec):
    need(type(spec) is dict and set(spec)=={'path','bytes','sha256'},'full file specification')
    raw=Path(spec['path']).read_bytes()
    need(rawpin(raw)=={k:spec[k] for k in ('bytes','sha256')},'complete file bytes '+spec['path'])
    return raw

def canonical(x):return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def write(path,x,compressed=False):
    raw=canonical(x)
    if compressed:raw=gzip.compress(raw,compresslevel=6,mtime=0)
    with path.open('xb') as f:f.write(raw)
    return pin(path)

def pack(x):return {'numerator_hex':format(x.numerator,'x'),'denominator_hex':format(x.denominator,'x')}
def unpack(x):
    need(type(x) is dict and set(x)=={'numerator_hex','denominator_hex'},'exact fraction record')
    need(all(type(v) is str and len(v)<=8192 for v in x.values()),'bounded fraction text')
    n,d=int(x['numerator_hex'],16),int(x['denominator_hex'],16)
    need(d>0,'positive denominator')
    f=F(n,d);need(pack(f)==x,'canonical exact fraction');return f

def finite(x):
    need(type(x) in (int,float) and math.isfinite(x),'finite original scalar')
    return F(x)

def first(scores,mask):
    need(len(scores)==len(mask)==6 and any(mask),'complete legal action set')
    need(all(type(v) is float and math.isfinite(v) for v in scores),'finite stored selection scores')
    return min((a for a in range(6) if mask[a]),key=lambda a:(-scores[a],a))

def costs():
    r=resource.getrusage(resource.RUSAGE_SELF)
    return {'whole_child_CPU_seconds':r.ru_utime+r.ru_stime,
            'child_entry_wall_seconds':time.monotonic()-ENTRY,'maxrss_KiB':r.ru_maxrss}

def load_inputs(p,work,check):
    b=p['validation_binding'];vr=json.loads(read(b['result']));vc=json.loads(read(b['complete_cost']))
    vo=json.loads(read(b['external_owner']));vp_raw=read(b['protocol']);vp=json.loads(vp_raw)
    need(vr['status']==vc['status']=='COMPLETE_FIXED_SIX_ARM_SEEN16_VALIDATION' and
         vo['status']=='COMPLETE_WITHIN_BUDGET' and vo['accepted_complete'] is True,'actual complete validation')
    need(vr['protocol_sha256']==vc['protocol_sha256']==vo['protocol_sha256']==rawpin(vp_raw)['sha256'] and
         vc['result']==vo['result']==b['result'] and vo['complete_cost']==b['complete_cost'] and
         vr['work']==vc['work'] and vr['RN_work']==vc['RN_work'],'complete validation provenance')
    need(vr['source']==vp['sources']['validate'] and vr['helper']==vp['sources']['common'] and
         vo['scientific_source']==vp['sources']['validate'] and vo['source']==vp['sources']['owner'],
         'actual validation sources')
    need(len(vr['artifacts'])==392 and tuple(a['arm'] for a in vr['arms'])==ARMS and
         all(v is True for v in vo['checks'].values()),'all fixed six original validation outputs')
    need(vp['exact_KEEP']==p['exact_KEEP'] and vp['original_manifest']==p['original_manifest'] and
         vp['original_model']['sha256']==KEEP_SHA,'same complete original parent and exact KEEP')
    for spec in vr['artifacts'].values():read(spec)
    for arm in vr['arms']:
        need(arm['model']==p['models'][arm['arm']],'fixed emitted model identity');read(arm['model'])
    original=json.loads(read(p['original_manifest']));specs={s['member']:s for s in original['files']}
    keep=json.loads(read(p['exact_KEEP']))
    need(tuple(keep['world_state_counts'])==NS and len(keep['keep_actions'])==len(keep['keep_values'])==8688,
         'complete original KEEP vectors')
    worlds=[];offset=0
    for wi,(label,n) in enumerate(zip(LABELS,NS)):
        check();member=f'original/{wi+9:02}_{label}.zip';spec=p['world_archives'][wi]
        need({k:spec[k] for k in ('bytes','sha256')}=={k:specs[member][k] for k in ('bytes','sha256')},'archive/export pin')
        with zipfile.ZipFile(io.BytesIO(read(spec))) as z:
            need(len(set(z.namelist()))==len(z.namelist()),'unique original zip members')
            parts={name:z.read(name) for name in z.namelist()}
        member_pins=json.loads(parts['MEMBER_SHA256.json'])
        need(set(parts)==set(member_pins)|{'MEMBER_SHA256.json'},'complete original member catalogue')
        for name,s in member_pins.items():
            need(rawpin(parts[name])=={k:s[k] for k in ('bytes','sha256')},'original member pin');work['original_archive_member_hashes']+=1
        graph=json.loads(parts['GRAPH.json']);binding=json.loads(parts['BINDINGS.json'])
        need(binding['label']==label and binding['metadata']['ORIGINAL/KEEP']['model_file']['sha256']==KEEP_SHA,'original graph parent')
        need(len(graph['states'])==n and sorted(graph['order'])==list(range(n)) and
             all(type(s) is int for s in graph['order']),'complete topological state permutation')
        root=graph['initial'];need(type(root) is int and 0<=root<n,'root index')
        pos={s:i for i,s in enumerate(graph['order'])};mask=graph['masks']
        need(len(mask)==n and all(len(m)==6 and all(type(v) is bool for v in m) and all(m[a] for a in TERMINAL) for m in mask),'typed actual masks')
        terminal=[[finite(v) for v in row] for row in graph['terminal']]
        need(len(terminal)==n and all(len(row)==6 for row in terminal),'full original terminal table')
        edges=[]
        need(len(graph['edges'])==n,'full original transition table')
        for s,rows in enumerate(graph['edges']):
            need(len(rows)==3,'three continuation rows');rr=[]
            for j,row in enumerate(rows):
                ee=[]
                for probability,child,fee in row:
                    prob,cost=finite(probability),finite(fee)
                    need(prob>=0 and cost>=0 and type(child) is int and 0<=child<n and pos[child]>pos[s],
                         'finite nonnegative forward DAG edge')
                    ee.append((prob,child,cost))
                need(bool(ee)==mask[s][j+1],'legal iff nonempty continuation');rr.append(ee)
            edges.append(rr)
        need(len(parts['ORIGINAL_KEEP_scores.f64le'])==n*48 and len(parts['ORIGINAL_KEEP_actions.i64le'])==n*8,'complete baseline words')
        scores=list(struct.iter_unpack('<6d',parts['ORIGINAL_KEEP_scores.f64le']))
        ka=[x[0] for x in struct.iter_unpack('<q',parts['ORIGINAL_KEEP_actions.i64le'])]
        kv=[unpack(x) for x in keep['keep_values'][offset:offset+n]]
        need(ka==keep['keep_actions'][offset:offset+n] and [first(sc,m) for sc,m in zip(scores,mask)]==ka,'baseline action identity and tie')
        offset+=n
        meta=binding['metadata']['ORIGINAL/KEEP']['exact_metadata']['exact']
        def decimal(x):
            need(set(x)=={'numerator','denominator'},'exact baseline root decomposition')
            return F(int(x['numerator']),int(x['denominator']))
        kg,kc=decimal(meta['expected_terminal_reward']),decimal(meta['expected_total_fees'])
        need(kg-kc==kv[root],'baseline exact root G-C')
        world={'world':label,'n':n,'root':root,'order':graph['order'],'mask':mask,'terminal':terminal,'edges':edges,
               'scores':scores,'ka':ka,'kv':kv,'keep_root_gross':kg,'keep_root_fees':kc,'archive':spec,'members':member_pins}
        for s,a in enumerate(ka):
            if s%64==0:check()
            val=terminal[s][a] if a in TERMINAL else sum((pp*(kv[t]-fee) for pp,t,fee in edges[s][a-1]),F())
            need(val==kv[s],'every stored KEEP Bellman equation');work['KEEP_Bellman_equalities']+=1
        worlds.append(world);work['states_loaded']+=n
    need(offset==8688,'all original states loaded')
    return vr,worlds

def category(a,b):
    if a==b:return 'UNCHANGED'
    if a in TERMINAL:return 'DIFFERENT_TERMINAL' if b in TERMINAL else 'TERMINAL_TO_CONTINUATION'
    return 'CONTINUATION_TO_TERMINAL' if b in TERMINAL else 'DIFFERENT_CONTINUATION'

def empty_class():
    return {'states':0,'root_reachable_states':0,'action_changes':0,'local_positive_states':0,'local_zero_states':0,'local_negative_states':0,
            'positive_contribution_states':0,'negative_contribution_states':0,'zero_contribution_states':0,
            'sum_occupancy':F(),'positive_contribution':F(),'negative_contribution':F(),'net_contribution':F()}

def packed_class(x):return {k:pack(v) if type(v) is F else v for k,v in x.items()}

def attribute(world,arm,wr,vr,work,check):
    label,n,root=world['world'],world['n'],world['root'];aid=arm['arm'];prefix=aid+'_'+label
    a=vr['artifacts'];vv=json.loads(gzip.decompress(read(a[prefix+'_VALUES'])))
    need(vv['world']==label and vv['arm']==aid and vv['model']==arm['model'] and vv['archive']==world['archive'] and
         vv['Q_words']==a[prefix+'_Q'],'stored full policy vector binding')
    need(all(len(vv[k])==n for k in ('actions','values','gross','fees','deltas_from_KEEP')),'complete stored policy vectors')
    values=[unpack(x) for x in vv['values']];gross=[unpack(x) for x in vv['gross']];fees=[unpack(x) for x in vv['fees']]
    delta=[unpack(x) for x in vv['deltas_from_KEEP']];actions=vv['actions'];kv=world['kv']
    araw,qraw=read(a[prefix+'_ACTIONS']),read(a[prefix+'_Q'])
    need(len(araw)==n*8 and len(qraw)==n*24 and actions==[x[0] for x in struct.iter_unpack('<q',araw)],'complete stored action words')
    qrows=list(struct.iter_unpack('<3d',qraw));adv=[];fee0=[];reward0=[];down0=[];classes=[]
    for s,act in enumerate(actions):
        if s%32==0:check()
        need(type(act) is int and 0<=act<6 and world['mask'][s][act],'legal chosen action')
        scores=list(world['scores'][s]);scores[1:4]=qrows[s]
        need(first(scores,world['mask'][s])==act,'stored RN scores select the stored action');work['stored_score_action_checks']+=1
        if act in TERMINAL:
            vg=world['terminal'][s][act];ec=F();v=vg;old_cont=F();reward=vg;expense=F()
        else:
            ee=world['edges'][s][act-1]
            v=sum((prob*(values[t]-fee) for prob,t,fee in ee),F())
            vg=sum((prob*gross[t] for prob,t,fee in ee),F())
            ec=sum((prob*(fees[t]+fee) for prob,t,fee in ee),F())
            old_cont=sum((prob*kv[t] for prob,t,fee in ee),F())
            expense=sum((prob*fee for prob,t,fee in ee),F());reward=F()
            work['stored_candidate_equation_edge_terms']+=len(ee)
        need(values[s]==v and gross[s]==vg and fees[s]==ec and gross[s]-fees[s]==values[s],
             'stored candidate V/G/C Bellman and G-C equalities; no value solve')
        need(delta[s]==values[s]-kv[s],'stored complete delta from KEEP')
        work['candidate_value_Bellman_equalities']+=1;work['candidate_gross_Bellman_equalities']+=1
        work['candidate_fee_Bellman_equalities']+=1;work['candidate_G_minus_C_equalities']+=1
        aa=reward+old_cont-expense-kv[s]
        cc=category(world['ka'][s],act)
        if cc=='UNCHANGED':need(aa==0,'unchanged policy action has zero exact KEEP residual')
        need(cc!='DIFFERENT_TERMINAL','fixed terminal scores and masks forbid a different terminal winner')
        adv.append(aa);fee0.append(expense);reward0.append(reward);down0.append(old_cont);classes.append(cc)
    # New occupancy computation, not a new policy-value solve. No division by
    # row mass: probabilities retain their exact supplied dyadic words.
    d=[F() for _ in range(n)];d[root]=F(1)
    for s in world['order']:
        if s%64==0:check()
        act=actions[s]
        if act not in TERMINAL:
            for prob,t,fee in world['edges'][s][act-1]:
                d[t]+=d[s]*prob;work['occupancy_propagated_edge_terms']+=1
        work['occupancy_state_visits']+=1
    work['occupancy_forward_passes']+=1
    need(all(x>=0 for x in d) and d[root]==1,'nonnegative finite root path weights')
    summary={c:empty_class() for c in CATEGORIES};details=[];reach=[];positive=F();negative=F()
    for s in range(n):
        contribution=d[s]*adv[s];cc=classes[s];row=summary[cc]
        row['states']+=1;row['root_reachable_states']+=int(d[s]>0);row['action_changes']+=int(actions[s]!=world['ka'][s])
        row['local_positive_states']+=int(adv[s]>0);row['local_zero_states']+=int(adv[s]==0);row['local_negative_states']+=int(adv[s]<0)
        row['positive_contribution_states']+=int(contribution>0);row['negative_contribution_states']+=int(contribution<0);row['zero_contribution_states']+=int(contribution==0)
        row['sum_occupancy']+=d[s];row['net_contribution']+=contribution
        if contribution>0:row['positive_contribution']+=contribution;positive+=contribution
        if contribution<0:row['negative_contribution']+=contribution;negative+=contribution
        rec={'state':s,'KEEP_action':world['ka'][s],'candidate_action':actions[s],'category':cc,
             'occupancy':pack(d[s]),'KEEP_advantage':pack(adv[s]),'weighted_contribution':pack(contribution),
             'immediate_terminal_reward':pack(reward0[s]),'expected_current_fee':pack(fee0[s]),
             'continuation_KEEP_value':pack(down0[s]),'KEEP_value':pack(kv[s]),'stored_value_change':pack(delta[s])}
        details.append(rec)
        if d[s]>0 and actions[s]!=world['ka'][s]:reach.append(rec)
        work['attributed_states']+=1
    total=positive+negative
    need(total==delta[root] and total==sum((v['net_contribution'] for v in summary.values()),F()),
         'exact full performance-difference identity')
    need(pack(values[root])==wr['root_value'] and pack(kv[root])==wr['KEEP_root_value'] and
         pack(total)==wr['root_gain'] and pack(gross[root])==wr['root_gross'] and pack(fees[root])==wr['root_fees'] and
         pack(gross[root]-world['keep_root_gross'])==wr['root_gross_change'] and
         pack(fees[root]-world['keep_root_fees'])==wr['root_fee_change'],'complete original root report')
    need(sum(x<0 for x in delta)==wr['negative_states'] and sum(x>0 for x in delta)==wr['positive_states'] and
         sum(x==0 for x in delta)==wr['equal_states'] and
         sum(a!=b for a,b in zip(actions,world['ka']))==wr['action_changes'],'original all-state quality counts')
    work['root_performance_difference_equalities']+=1
    out={'world':label,'arm':aid,'states':n,'root':root,'model':arm['model'],'original_archive':world['archive'],
         'input_value_file':a[prefix+'_VALUES'],'input_Q_file':a[prefix+'_Q'],'input_actions_file':a[prefix+'_ACTIONS'],
         'root_gain':pack(total),'positive_contributions':pack(positive),'negative_contributions':pack(negative),
         'root_gross_change':wr['root_gross_change'],'root_fee_change':wr['root_fee_change'],
         'classes':{k:packed_class(v) for k,v in summary.items()},'max_occupancy':pack(max(d)),
         'all_root_reachable_action_changes':reach,'negative_states':wr['negative_states'],
         'identity_exact':True,'no_policy_repair_inferred_from_deleting_contributions':True}
    return out,details

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--protocol',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args();raw=Path(args.protocol).read_bytes();p=json.loads(raw)
    need(sys.flags.optimize==0 and p['review_status']=='APPROVED_FIXED_METHOD' and p['phase']=='ATTRIBUTE_FIXED_SIX','approved ordinary fixed phase')
    need(pin(__file__)==p['sources']['program'],'executed complete source identity')
    need(p['budgets']=={'child_CPU_hard':18,'child_CPU_soft':17,'child_internal_CPU_seconds':16,
         'child_internal_wall_seconds':23,'child_wait_wall_seconds':24,'cleanup_wall_seconds':5,
         'complete_CPU_seconds':20,'complete_wall_seconds':30},'fixed total and internal budgets')
    def check():
        c=costs();need(c['whole_child_CPU_seconds']<=16 and c['child_entry_wall_seconds']<=23,'fixed internal arithmetic/retention margin')
    out=Path(args.output);out.mkdir(exist_ok=False)
    work={k:0 for k in ('original_archive_member_hashes','states_loaded','KEEP_Bellman_equalities','stored_score_action_checks',
         'candidate_value_Bellman_equalities','candidate_gross_Bellman_equalities','candidate_fee_Bellman_equalities',
         'candidate_G_minus_C_equalities','stored_candidate_equation_edge_terms','occupancy_forward_passes',
         'occupancy_state_visits','occupancy_propagated_edge_terms','attributed_states','root_performance_difference_equalities',
         'new_neural_forward','new_RN_rows','new_policy_value_DP','new_optimizer_steps','new_candidate_proposals','new_worlds','entropy_draws')}
    artifacts={};arms=[];phase='BINDING';status='FAILED_OR_INCOMPLETE';error=None
    try:
        vr,worlds=load_inputs(p,work,check)
        artifacts['CLAIM']=write(out/'CLAIM.json',{'source':p['sources']['program'],'protocol_sha256':rawpin(raw)['sha256'],
            'validation_binding':p['validation_binding'],'fixed_models':p['models'],'all_fixed_arms':list(ARMS),
            'all_previously_seen_worlds':list(LABELS),'nonunit_stored_transition_masses_not_normalized':True})
        for arm in vr['arms']:
            aid=arm['arm'];phase='ATTRIBUTION_'+aid;directory=out/aid;directory.mkdir(exist_ok=False);rows=[]
            need(tuple(w['world'] for w in arm['worlds'])==LABELS,'all original sixteen statesets')
            for world,wr in zip(worlds,arm['worlds']):
                check();row,details=attribute(world,arm,wr,vr,work,check)
                prefix=aid+'_'+world['world'];private=write(directory/(world['world']+'.ATTRIBUTION_PRIVATE.json.gz'),
                    {'summary':row,'all_states':details},compressed=True)
                artifacts[prefix+'_ATTRIBUTION']=private;row['full_attribution']=private
                artifacts[prefix+'_RESULT']=write(directory/(world['world']+'.RESULT.json'),row);rows.append(row)
            entry={'arm':aid,'model':arm['model'],'worlds':rows,'all_six_preserved_no_selection':True}
            artifacts[aid+'_RESULT']=write(directory/'ARM_RESULT.json',entry);arms.append(entry)
        check()
        need(len(arms)==6 and len(artifacts)==199 and work['root_performance_difference_equalities']==96 and
             work['KEEP_Bellman_equalities']==8688 and work['attributed_states']==work['occupancy_state_visits']==52128 and
             work['occupancy_forward_passes']==96 and work['original_archive_member_hashes']==544,'complete fixed96 accounting')
        need(all(work[k]==52128 for k in ('stored_score_action_checks','candidate_value_Bellman_equalities',
            'candidate_gross_Bellman_equalities','candidate_fee_Bellman_equalities','candidate_G_minus_C_equalities')),'every original state equation')
        status='COMPLETE_FIXED96_EXACT_PERFORMANCE_DIFFERENCE'
    except BaseException as exc:error={'type':type(exc).__name__,'message':str(exc),'phase':phase,'retry':False}
    result={'schema':'hepta-six-arm-exact-performance-difference-v1','status':status,'error':error,
        'source':p['sources']['program'],'protocol_sha256':rawpin(raw)['sha256'],'validation_binding':p['validation_binding'],
        'work':work,'arms':arms,'artifacts':artifacts,'cost_before_result_write':costs(),
        'scope':'All fixed96 stored-policy comparisons; nonnegative exact path weights need no probability normalization. Attribution is descriptive, not a new model/repair or causal deletion prescription. No new policy-value DP/RN/optimizer.',
        'all_worlds_previously_seen':True,'no_subset_model_or_threshold_selection':True}
    rspec=write(out/'RESULT.json',result)
    write(out/'COMPLETE_COST.json',{'status':status,'source':p['sources']['program'],'protocol_sha256':rawpin(raw)['sha256'],
        'result':rspec,'work':work,**costs(),'scope':'Full child through RESULT; external owner includes hashing/archive/retention.'})
    print(json.dumps({'status':status,'result':rspec,'error':error,'work':work}),flush=True)
    if status!='COMPLETE_FIXED96_EXACT_PERFORMANCE_DIFFERENCE':raise SystemExit(2)

if __name__=='__main__':main()
