"""Recompute descriptive aggregates from fixed original root values.

No model, optimizer, graph evaluator or experiment package is imported. State
counts are checked against per-world aggregates; their raw arrays are a separate
evidence tier and are not claimed to have been re-evaluated here.
"""
from pathlib import Path
from fractions import Fraction
import hashlib,json,time

START=time.monotonic()
BASE=Path(__file__).resolve().parents[1]/'bp4_pair_fresh128_20261218_v1'
OUT=Path(__file__).resolve().parent
checks=0
def need(ok,label):
    global checks
    checks+=1
    if not ok: raise AssertionError(label)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def q(pair):return Fraction(int(pair[0],16),int(pair[1],16))
def load(p):return json.loads(p.read_text())
rp=BASE/'actual_originals/run/RESULT.json'
wp=BASE/'actual_originals/run/WORLD_AGGREGATES.private.json'
result=load(rp);worlds=load(wp)
need(digest(rp)=='92644320a5613975a897ba6803cab08ca4e64ad954871d6b26b9d7a317c97770','original result identity')
need(result['protocol_sha256']=='c10cc650012f76e430616e2de360b1eea0c11d52ab9a8ad4141fce657330ddaf','pre-entropy protocol')
need(len(worlds)==len(result['world_archives'])==128,'complete128')
need(sum(w['states'] for w in worlds)==result['complete_states']==56392,'complete states')
need(result['new_actor_calls']==5*56392==281960,'five original Actor arms')
need(result['value_cost']['fresh_value_passes']==5*2*128==1280,'all two-law value passes')
need(result['value_cost']['fresh_value_updates']==5*2*56392==563920,'all value updates')
need(result['new_entropy_calls']==1,'single entropy draw')
need(result['selection_or_weight_adjustment_on_holdout'] is False,'no endpoint adjustment')
need(result['statistical_status']['new_alpha_allocated']=='0','no confirmatory alpha')
need(len({w['signature_sha256'] for w in worlds})==128,'observed128 unique physical signatures')
labels=[]
for i,w in enumerate(worlds):
    need(w['index']==i%64 and w['split']==('iid' if i<64 else 'ood'),'original per-domain index order')
    labels.append(Path(result['world_archives'][i]['path']).name.removesuffix('.tar.gz'))
    need(labels[-1]==w['split']+'_'+format(w['index'],'02d'),'original archive and domain order')
    for pair,rec in w['pairwise'].items():
        for law in result['laws']:
            actual=q(w['arms'][rec['first']]['laws'][law]['root_value_exact'])-q(w['arms'][rec['second']]['laws'][law]['root_value_exact'])
            need(actual==q(rec['laws'][law]['root_delta_exact']),'root pair '+pair)
    for arm,rec in w['fixed_endpoint_root_floors'].items():
        for law in result['laws']:
            floor=max(q(w['arms'][a]['laws'][law]['root_value_exact']) for a in ('parent','robust_f32'))
            margin=q(w['arms'][arm]['laws'][law]['root_value_exact'])-floor
            need(q(rec[law]['floor_exact'])==floor,'independent baseline max')
            need(q(rec[law]['margin_exact'])==margin and rec[law]['below_floor']==(margin<0),'actual floor deficit')
    for law in result['laws']:
        for metric in ('expected_brier_uniform_states','expected_logloss_uniform_states','logloss_infinite'):
            need(len({w['arms'][a]['laws'][law][metric] for a in ('matched_bp4_f32','new_direct_f32','new_autograd_f32')})==1,'fixed B secondary metric')

def check_stats(values,saved):
    n=len(values);mean=sum(values,Fraction())/n
    variance=sum((x-mean)**2 for x in values)/(n-1)
    expected={'n':n,'positive_roots':sum(x>0 for x in values),'zero_roots':sum(x==0 for x in values),'negative_roots':sum(x<0 for x in values)}
    for k,v in expected.items():need(saved[k]==v,'recomputed '+k)
    for key,value in (('mean',mean),('minimum',min(values)),('maximum',max(values)),('sample_variance',variance)):
        need(q(saved[key+'_exact'])==value,'exact '+key)
        if key in saved:need(saved[key]==float(value),'reported '+key)
    return dict(expected,mean=float(mean),minimum=float(min(values)),maximum=float(max(values)))

computed={}
for group in ('all','iid','ood'):
    selected=[w for w in worlds if group=='all' or w['split']==group]
    summary=result['summary'][group]
    need(len(selected)==summary['worlds'] and 2*len(selected)==summary['world_law_pairs'],'group sample unit')
    pairs={}
    for pair,rec in summary['planned_pairwise'].items():
        laws={}
        for law,stats in rec['laws'].items():
            vals=[q(w['arms'][rec['first']]['laws'][law]['root_value_exact'])-q(w['arms'][rec['second']]['laws'][law]['root_value_exact']) for w in selected]
            laws[law]=check_stats(vals,stats)
            for field,local in (('all_state_negative_count','negative_states'),('all_state_positive_count','positive_states')):
                v=sum(w['pairwise'][pair]['laws'][law][local] for w in selected)
                need(v==stats[field],'sum per-world '+field);laws[law][field]=v
            bad=sum(w['pairwise'][pair]['laws'][law]['negative_states']>0 for w in selected)
            need(bad==stats['any_negative_state_worlds'],'per-world harm union');laws[law]['any_negative_state_worlds']=bad
        pairs[pair]=laws
    floors={}
    for arm,rec in summary['fixed_endpoint_root_floors'].items():
        laws={}
        for law,stats in rec['laws'].items():
            vals=[q(w['arms'][arm]['laws'][law]['root_value_exact'])-max(q(w['arms'][b]['laws'][law]['root_value_exact']) for b in ('parent','robust_f32')) for w in selected]
            laws[law]=check_stats(vals,stats)
        union=sum(any(w['fixed_endpoint_root_floors'][arm][law]['below_floor'] for law in result['laws']) for w in selected)
        need(union==rec['below_floor_any_law_worlds'],'two dependent laws floor union')
        floors[arm]={'laws':laws,'below_floor_any_law_worlds':union}
    computed[group]={'pairs':pairs,'floors':floors}

nonzero={};state_harm={}
for pair in ('direct_minus_BP4','autograd_minus_BP4','direct_minus_autograd'):
    nonzero[pair]=[];state_harm[pair]=[]
    for label,w in zip(labels,worlds):
        ds={law:q(w['pairwise'][pair]['laws'][law]['root_delta_exact']) for law in result['laws']}
        if any(ds.values()):nonzero[pair].append({'world':label,**{k:float(v) for k,v in ds.items()}})
        if any(w['pairwise'][pair]['laws'][law]['negative_states'] for law in result['laws']):
            state_harm[pair].append({'world':label,'laws':{law:{k:w['pairwise'][pair]['laws'][law][k] for k in ('negative_states','positive_states','minimum_state_delta','maximum_state_delta')} for law in result['laws']}})
output={'schema':'hepta.fresh5.root-independent-aggregate-review.v1','passed':True,'checks':checks,'result_sha256':digest(rp),'world_aggregates_sha256':digest(wp),'source_sha256':digest(Path(__file__)),'computed':computed,'nonzero_root_differences':nonzero,'per_world_state_harm_summaries':state_harm,'scope':'Exact paired roots, moments, floors and aggregate consistency. Per-state counts are summed from original world aggregates, not recomputed from raw state values in this review.','new_Actor':0,'new_optimizer':0,'new_DP':0,'new_worlds':0,'new_entropy':0,'wall_seconds':time.monotonic()-START}
(OUT/'RESULT.json').write_text(json.dumps(output,indent=2,ensure_ascii=False)+'\n')
print(json.dumps({'passed':True,'checks':checks,'wall_seconds':output['wall_seconds'],'pairs':{k:computed['all']['pairs'][k] for k in ('direct_minus_BP4','autograd_minus_BP4','direct_minus_autograd')},'nonzero_root_differences':nonzero},ensure_ascii=False))
