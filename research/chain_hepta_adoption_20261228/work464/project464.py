"""Read named metadata and hash frozen files only. Never import reviewed source."""
from pathlib import Path
import json, hashlib

base=Path(__file__).resolve().parent.parent
local=base/'local464'
u=local/'research/ndu_portfolio_continuation_20261229/useful_memory'
v=local/'research/cell_system_review_20261229/validation/USEFUL_MEMORY_INCREMENT.json'
f=u/'results_rog_v1'
def check(truth, tag):
    if not truth: raise ValueError(tag)
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p): return json.loads(p.read_bytes())
def record(p): return {'bytes':p.stat().st_size,'sha256':sha(p)}
def subset(d,*fields): return {k:d[k] for k in fields}
def keyed(rows):
    by={(i['seed'],i['arm']):i for i in rows}
    check(len(by)==len(rows)==12,'rows')
    return by
def pin(p,d):
    check(sha(p)==d,p.name)
    return read(p)
idx=pin(local/'index.json','a49b3b331fdfc248ad6ca9d20eeefd29afc2e8d8010c629d6e0ce72dfdf6ae0c')
old=pin(base/'work423/results423.json','779ebc2278b881e4014275df6b8df06c038e4d05f0b22e298b1c49d97a9b05df')
match=pin(base/'work456/results456.json','d2cd893ab938c82bbe58d82c355ddd70343345667f3322db426acd33a9aee922')
check(len(idx)==32,'delta')
catalog={}
for item in idx:
    p=local/item['path']
    if u in p.parents or p in [v,v.with_suffix('.md')]:
        b=p.read_bytes()
        check(item['size']==len(b) and item['sha']==hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest(),p.name)
        catalog[p.name]=record(p)
check(len(catalog)==21,'scope')
pub=read(u/'PUBLICATION_MANIFEST.json')
check(pub['all_scientific_execution_complete'] and not pub['quality_goals_passed'] and not pub['private_tensor_bytes_published'],'publication scope')
check({p['path'] for p in pub['files']}=={str(p.relative_to(local)) for p in u.rglob('*') if p.is_file() and p.name!='PUBLICATION_MANIFEST.json'},'publication files')
for part in pub['files']:
    check(record(local/part['path'])==subset(part,'sha256','bytes'),'manifest')
z=read(u/'SOURCE_FREEZE.json')
source={}
for k,d in z['scientific_sources'].items():
    tree=local if '/useful_memory/' in k else base/('local396' if '/natural_inputs/' in k else 'local359')
    check(sha(tree/k)==d,k)
    source[Path(k).name]=d
fp=sha(u/'SOURCE_FREEZE.json')
load=lambda name:read(f/(name+'.json'))
s=load('RESULT_SUMMARY')
r=load('INDEPENDENT_REVIEW')
receipt=load('RUN_RECEIPT')
run=load('RUNNER_FREEZE')
prep=load('PREPARATION')
priv=load('RETAINED_PRIVATE_ARTIFACTS')['files']
res=load('RESOURCE_LIMITS')
x=read(v)
check(x['all_byte_identities_match'] and [x[k] for k in ['public_directory_files','manifest_entries_checked','scientific_sources_checked']]==[19,18,12],'review scope')
check(fp==run['scientific_source_freeze']==r['scientific_source_freeze'] and all(i['source_freeze_sha256']==fp for i in [pub,prep,s,receipt,x]),'freeze')
check(record(f/'ACTUAL_RUNNER.py')==subset(run,'sha256','bytes') and run['sha256']==receipt['runner_sha256'],'runner')
check(sha(f/'PREPARATION.json')==receipt['preparation_sha256'],'preparation')
check(receipt['private_result_files']==priv and priv['RESULT.json']==r['original_result'] and s['training_seal_sha256']==priv['TRAINING_SEAL.json']['sha256'],'private metadata')
check(r['original_receipt']==record(f/'RUN_RECEIPT.json'),'receipt')
check(r['review_passed'] and r['scientific_reruns']==0 and receipt['execution_passed'] and receipt['exit_code']==0 and not receipt['timed_out'],'execution')
check(receipt['checkpoint_hashes_unchanged'] and receipt['source_unchanged'] and receipt['training_seal_unchanged'] and s['completed'] and s['all_checkpoints_sealed_before_confirmation'] and r['all_sealed_before_confirmation'],'sealed')
check(not any([run['confirmation_read_by_wrapper'],receipt['confirmation_body_read_by_wrapper'],prep['confirmation_source']['body_read']]),'wrapper')
check(z['training_source_sha256']==prep['training_source']['sha256'] and z['confirmation_source_sha256']==s['confirmation_selection']['source_sha256']==prep['confirmation_source']['expected_sha256'],'books')
for log in ('stdout','stderr'):
    check(sha(f/('training.'+log+'.log'))==receipt[log+'_sha256'],log)
events=[json.loads(line) for line in (f/'training.stdout.log').read_bytes().splitlines()]
check(events[-1]['event']=='completed' and events[-1]['runs']==12 and all(i['event']=='trained' for i in events[:-1]),'events')
check(receipt['resource_enforcement']==res and res['address_space_limit']==[2**31]*2 and set(res['threads'].values())=={'2'},'resources')
check(r['science_seconds']==s['elapsed_seconds'] and r['child_seconds']==receipt['scientific_child_seconds'] and r['child_peak_rss_kib']==receipt['child_peak_rss_kib'],'clocks')
check(receipt['timeout_seconds']==run['scientific_timeout_seconds']==z['resources']['scientific_timeout_seconds'],'timer')
check(s['hybrid_comparisons']==r['hybrid_comparisons']==receipt['hybrid_comparisons']==x['hybrid_comparisons']==events[-1]['comparisons'],'goals')
check(s['confirmation_bigram']==r['confirmation_bigram'] and s['confirmation_selection']['repeated_prefix_pairs']==r['repeated_prefix_pairs'] and s['exact_confirmation_window_matches_in_training_chapters']==r['exact_window_training_matches'],'confirmation')
t,c,w,y,e=map(keyed,[s['training'],s['confirmation'],r['models'],x['models'],events[:-1]])
check(t.keys()==c.keys()==w.keys()==y.keys()==e.keys(),'keys')
rows=[]
for key,a in t.items():
    b,h,j=c[key],w[key],y[key]
    m=a['metadata']
    ident=m['identity']
    check(hashlib.sha256(json.dumps(ident,sort_keys=True,separators=(',',':')).encode()).hexdigest()==m['identity_sha256'],'identity')
    check(key==(ident['seed'],ident['arm']) and ident['all_parameters_trainable'] and not ident['kernel_modified'] and ident['upstream_sha256']==subset(source,'model.py','config.py'),'config')
    check(a['checkpoint_sha256']==b['checkpoint_sha256']==j['checkpoint_sha256']==priv[a['checkpoint']]['sha256'],'checkpoint')
    check(a['selected_on']=='Alice chapters IX-X mean NLL only' and a['selected_trained'] and a['selected_step']==h['selected_step']==j['selected_step'] and a['elapsed_seconds']==j['training_seconds'],'selected')
    metrics=b['book_metrics']
    check(metrics['nll_nats_per_byte']==h['nll_nats_per_byte']==j['nll'],'book nll')
    check(metrics['risk_beta']==2 and metrics['tail_chunks_in_risk_have_equal_weight'] and metrics['state_reset']=='each nonoverlapping chunk','chapter weighting')
    check(len(b['prefix_utility'])==len(h['lags'])==len(j['lags'])==4,'lags')
    lags=[]
    for l,o,k in zip(b['prefix_utility'],h['lags'],j['lags']):
        check(l['lag']==o['lag']==k['lag'],'lag')
        row=[l['lag'],l['correct_mean_nll']]
        for control in ['wrong','absent']:
            d=control+'_minus_correct'
            check(l[d+'_mean']==o[d]['mean']==k[d+'_mean'],'mean')
            counts=[o[d][i] for i in ['positive','negative','equal']]
            if control=='wrong':
                check(l[d+'_median']==o[d]['median'] and counts==[l[i+'_cases'] for i in ['positive','negative','equal']]==[k[i] for i in ['positive','negative','equal']],'signs')
            row.extend([o[d]['mean'],*counts])
        lags.append(row)
    rows.append(dict(**subset(a,'seed','arm','selected_step','training_steps','target_updates','batch_stream_sha256','checkpoint_sha256','elapsed_seconds'),**subset(m,'parameters','identity_sha256'),metrics=subset(metrics,'nll_nats_per_byte','bits_per_byte','target_bytes','chunks','chunk_mean_nll_nats','chunk_p90_nll_nats','chunk_entropic_risk_nats'),goal=b['long_lag_mean_benefit_positive'],lags=lags))
check([a['selected_step'] for a in rows]==r['all_selected_steps'],'selected steps')
out=dict(commit='8062c188d558b116635b6491d886f3ea558ce719',review_commit=x['fixed_commit'],index_sha256=sha(local/'index.json'),evidence=catalog,source_hashes=source,
    freeze=subset(z,'training_source_sha256','confirmation_source_sha256','seeds','arms','resources'),
    training_bytes=prep['training_source']['bytes'],confirmation_bytes=prep['confirmation_source']['stat_bytes'],
    reported_review=subset(r,'original_result','original_private_files_verified','checkpoints_private_and_verified','source_files_verified','scientific_reruns','selected_case_count','model_lag_cases','exact_window_training_matches','repeated_prefix_pairs','aggregation_max_abs_error','science_seconds','child_seconds','child_peak_rss_kib'),
    limits=dict(affinity_count=len(res['cpu_affinity']),threads=2,address_space=res['address_space_limit'],outer_seconds=run['outer_timeout_seconds'],packages=receipt['package_versions']),
    seal=s['training_seal_sha256'],candidates=s['confirmation_selection']['candidates'],bigram=s['confirmation_bigram'],hybrid=s['hybrid_comparisons'],
    lag_fields=['lag','correct_mean_nll','wrong_delta','wrong_plus','wrong_minus','wrong_equal','absent_delta','absent_plus','absent_minus','absent_equal'],rows=rows,
    older=dict(p423_pairs=old['prefix_pairs'],p423={k:{'delta_logits':a['lag256']['logit_delta'],'state':a['lag256']['state_max'],'test_nll':a['test_nll']} for k,a in old['arms'].items()},
      p456=subset(match,'bigram','test_targets','parameters','novel_blind_clusters'),p456_rows=[[k,a['seed'],a['milli'],a['selected'],a['nll']] for k in ['HCSN','GRU'] for a in match[k]]))
print(json.dumps(out,sort_keys=True,separators=(',',':'),allow_nan=False))
