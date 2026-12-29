"""Offline arithmetic on a frozen, path-free projection. Python standard library only."""
import hashlib, json, math
from pathlib import Path
def check(v,tag):
    if not v: raise ValueError(tag)
def tally(xs):
    return [sum(v>0 for v in xs),sum(v<0 for v in xs),sum(v==0 for v in xs)]
def rounded(x): return round(x,12)
def average(xs): return rounded(math.fsum(xs)/len(xs))
raw=Path(__file__).with_name('projection464.json').read_bytes()
check(hashlib.sha256(raw).hexdigest()=='8bb5297b516c2f94646cca413335b1b68a35b21e5863116a51eb3c3bd43d810d','projection')
p=json.loads(raw)
review=p['reported_review']
check(len(p['evidence'])==21 and len(p['source_hashes'])==review['source_files_verified']==12,'evidence scope')
z=p['freeze']
seeds=z['seeds'];arms=z['arms']
check(seeds==[2963,2965,2967] and arms==['fast_baseline','duration_spectrum','hybrid_fast_slow','gru29'],'matrix')
fast,spectrum,hybrid,gru=arms
rows=p['rows']
models={(r['seed'],r['arm']):r for r in rows}
check(len(rows)==12 and set(models)=={(k,a) for k in seeds for a in arms},'matrix keys')
for col in ('checkpoint_sha256','identity_sha256'):
    check(len({r[col] for r in rows})==review['checkpoints_private_and_verified']==12,col)
streams=[]
for k in seeds:
    streams.append({models[k,a]['batch_stream_sha256'] for a in arms})
check(all(len(x)==1 for x in streams) and len(set.union(*streams))==3,'paired stream')
check(p['training_bytes']==174311 and p['confirmation_bytes']==196534 and z['training_source_sha256']!=z['confirmation_source_sha256'],'source separation')
n=review['selected_case_count'];lags=[0,32,128,256]
check(n==128 and p['candidates']==445 and n*len(lags)*len(rows)==review['model_lag_cases'],'counts')
positions=[set(range(65+i,65+i+64)) for i in lags]
target_union=set.union(*positions)
check(max(target_union)==384 and len(target_union)==224,'range')
N=173278;C=682;L=256;B=p['bigram']['nll_nats_per_byte']
check(p['bigram']['target_bytes']==N and math.isclose(B/math.log(2),p['bigram']['bits_per_byte'],abs_tol=1e-13,rel_tol=0),'bigram')
def nll(r):return r['metrics']['nll_nats_per_byte']
def byarm(a):return [models[k,a] for k in seeds]
def contrast(r,i):return r['lags'][lags.index(i)]
def bothlong(r,field):return all(contrast(r,i)[field]>0 for i in [128,256])
# Bound maximum loss contributed by short chunks using only the reported risk.
# Conditional on agreement of byte-weighted chunk scores with the aggregate.
unused=C*L-N;max_tail=12*L-unused;slack=.001
tail_bounds=[]
for r in rows:
    m=r['metrics']
    check(r['parameters']==(25544 if r['arm']==gru else 25088),'parameters')
    check(r['training_steps']==r['selected_step']==100 and r['target_updates']==100*8*256,'updates')
    check(m['target_bytes']==N and m['chunks']==C and math.isclose(nll(r)/math.log(2),m['bits_per_byte'],abs_tol=1e-13,rel_tol=0),'book')
    risk=m['chunk_entropic_risk_nats']
    check(0<=m['chunk_mean_nll_nats']<=risk and 0<=m['chunk_p90_nll_nats']<=risk+.5*math.log(C),'risk')
    upper=max_tail*(risk+.5*math.log(255*C/max_tail))
    tail_bounds.append([r['arm'],r['seed'],round(upper,5),round(N*(nll(r)-B-slack)-upper,5)])
    check([d[0] for d in r['lags']]==lags,'lags')
    for d in r['lags']:
        for i in (2,6):
            plus,minus,zero=d[i+1:i+4]
            check(plus+minus+zero==n and min(plus,minus,zero)>=0,'sign counts')
            check((not d[i] or (plus if d[i]>0 else minus)>0) and d[1]+d[i]>=0,'contrast')
    check(bothlong(r,2)==r['goal'],'long-lag definition')
goals=[]
for obs,k in zip(p['hybrid'],seeds):
    diff=nll(models[k,hybrid])-nll(models[k,fast])
    beneficial=bothlong(models[k,hybrid],2)
    check(obs==dict(seed=k,hybrid_minus_fast_nll=diff,nll_degradation_at_most_point_01=(diff<=.01),long_lag_mean_benefit_positive=beneficial),'hybrid result')
    goals.append([k,rounded(diff),rounded(diff-.01),diff<=.01,beneficial,diff<=.01 and beneficial])
check(len(goals)==3,'goals')
arms_summary={}
for a in arms:
    g=byarm(a)
    out_lag={}
    for lag in lags:
        cells=[contrast(r,lag) for r in g]
        stats={}
        for j,code in [(2,'wrong'),(6,'absent')]:
            values=[d[j] for d in cells]
            stats[code]=dict(seed_signs=tally(values),mean=average(values),case_signs=[sum(d[t] for d in cells) for t in range(j+1,j+4)])
        stats['both_positive_case_bounds']=[sum(max(0,d[3]+d[7]-n) for d in cells),sum(min(d[3],d[7]) for d in cells)]
        out_lag[str(lag)]=stats
    elapsed=[r['elapsed_seconds'] for r in g]
    arms_summary[a]=dict(mean_nll=average(list(map(nll,g))),nll_by_seed=[rounded(nll(r)) for r in g],mean_minus_bigram=average([nll(r)-B for r in g]),
      paired_wins_vs_fast=sum(nll(r)<nll(models[r['seed'],fast]) for r in g),mean_chunk_p90=average([r['metrics']['chunk_p90_nll_nats'] for r in g]),
      mean_chunk_risk=average([r['metrics']['chunk_entropic_risk_nats'] for r in g]),mean_training_record_seconds=average(elapsed),lag=out_lag)
old=p['older'];oldp=old['p456']
oldrows={(arm,k,lr):value for arm,k,lr,step,value in old['p456_rows'] if step==400}
check(len(oldrows)==12 and oldp['test_targets']==23638 and old['p423_pairs']==1,'prior')
older_wins=sum(oldrows['HCSN',k,lr]<oldrows['GRU',k,lr] for k in [2931,2932,2933] for lr in (3,10))
t=sum(r['elapsed_seconds'] for r in rows)
check(t<review['science_seconds']<review['child_seconds']<z['resources']['scientific_timeout_seconds']<p['limits']['outer_seconds']<z['resources']['cloud_contract_seconds'],'timing scope')
results=dict(commit=p['commit'],review_commit=p['review_commit'],projection_sha256=hashlib.sha256(raw).hexdigest(),
  checked_metadata=dict(blob_files=len(p['evidence']),source_sha256=len(p['source_hashes']),models=len(rows),seed_streams=len(streams),lag_cells=len(rows)*len(lags),upstream_review_reruns=review['scientific_reruns'],raw_windows_read_here=0,models_executed_here=0),
  training=dict(updates=100,batch=8,length=L,paired_stream_targets=100*8*L*len(seeds),model_target_presentations=100*8*L*len(rows),per_model=100*8*L,regime_400x64_per_model=400*8*64,
    selected_at_last_step=sum(r['selected_step']==100 for r in rows),gru_parameter_excess_pct=rounded((25544-25088)*100/25088),training_record_sum_seconds=rounded(t),
    science_seconds=review['science_seconds'],child_seconds=review['child_seconds'],peak_rss_KiB=review['child_peak_rss_kib'],cpu_affinity=p['limits']['affinity_count']),
  scoring=dict(book_targets=N,chapter_body_bytes=N+12,chunks=C,short_chunks_range=[math.ceil(unused/255),12],short_target_bytes_range=[math.ceil(unused/255)*L-unused,max_tail],candidate_windows=p['candidates'],
    distinct_windows=n,per_window_prefix=64,per_window_common=320,scored_per_lag_per_model=n*64,scored_slots_per_model_per_control=n*4*64,distinct_scored_positions_per_model=n*len(target_union),repeated_slots=n*(4*64-len(target_union)),
    sign_rows_per_control=n*4*len(rows),sign_rows_per_arm_lag_per_control=n*len(seeds),sign_order=['positive','negative','zero']),
  bigram=B,neural_better_than_bigram=sum(nll(r)<B for r in rows),both_long_wrong=sum(bothlong(r,2) for r in rows),both_long_absent=sum(bothlong(r,6) for r in rows),
  both_long_and_both_controls=sum(bothlong(r,6) and bothlong(r,2) for r in rows),hybrid_fields=['seed','minus_fast','over_limit','nll_pass','long_pass','both_pass'],hybrid=goals,
  by_arm=arms_summary,conditional_tail_check=dict(assumed_total_weighted_discrepancy_nats_per_byte=slack,all_positive=sum(k[3]>0 for k in tail_bounds),fields=['arm','seed','tail_max_nats','lower_full_excess_vs_all_bigram_nats'],rows=tail_bounds),
  prior=dict(one_pair_duration_lag256_logits=old['p423']['duration_spectrum']['delta_logits'],same_book_targets=oldp['test_targets'],hcsn_vs_gru32=[older_wins,6],hcsn_vs_bigram=[sum(v<oldp['bigram'] for (a,k,lr),v in oldrows.items() if a=='HCSN'),6],new_blind_clusters=oldp['novel_blind_clusters']))
print(json.dumps(results,indent=2,sort_keys=True,allow_nan=False))
