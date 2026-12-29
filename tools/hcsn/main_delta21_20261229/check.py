"""Cross-check the two public summaries and record the limit of historical source recovery."""
import sys,json
from pathlib import Path
from ..main_delta13_20261229.check import identity,read
from ..main_delta11_20261229.check import check
from ..main_delta16_20261229.check import inventory
from ..main_delta20_20261229.check import HEAD as BASE
HEAD="c723cb5ca5a3332da5dcca52129198a59507875b"
DOC=Path(__file__).resolve().parents[3]/"research/hcsn_main_delta21_20261229"
REL="research/ndu_portfolio_continuation_20261229/useful_memory"
AUDIT="research/cell_system_review_20261229/validation"

def run(root):
    total=inventory(root,read(DOC/'SOURCES.json'),BASE,HEAD,7,27)
    mem=root/REL
    release=read(mem/'PUBLICATION_MANIFEST.json')
    check(len(release['files'])==18,'release')
    for record in release['files']:
        f=root/record['path']
        check(f.stat().st_size==record['bytes'] and identity(f)==record['sha256'],record['path'])
    src=read(mem/'SOURCE_FREEZE.json')
    check(len(src['scientific_sources'])==12 and all(identity(root/k)==h for k,h in
        src['scientific_sources'].items()),'freeze')
    r=read(mem/'results_rog_v1/RESULT_SUMMARY.json')
    v=read(mem/'results_rog_v1/INDEPENDENT_REVIEW.json')
    check(v['review_passed'] and r['completed'] and r['all_checkpoints_sealed_before_confirmation']
        and r['source_freeze_sha256']==identity(mem/'SOURCE_FREEZE.json'),'claims')
    actual=read(DOC.with_name('hcsn_byte_memory_20261229')/'RESULT.json')
    z=r['confirmation_bigram']
    check(z['target_bytes']==actual['book']['n']==173278 and
          abs(z['nll_nats_per_byte']-actual['book']['bigram'])<1e-12,'independent reference')
    cases={}
    batch={}
    for t,c,w in zip(r['training'],r['confirmation'],v['models'],strict=True):
        arm,seed=t['arm'],t['seed']
        check(arm==c['arm']==w['arm'] and seed==c['seed']==w['seed'] and
            t['training_steps']==100 and t['target_updates']==204800 and
            t['checkpoint_sha256']==c['checkpoint_sha256'] and
            t['selected_step']==w['selected_step']>0,'checkpoint')
        check(batch.setdefault(seed,t['batch_stream_sha256'])==t['batch_stream_sha256'],'training stream')
        metrics=c['book_metrics']
        nll=metrics['nll_nats_per_byte']
        check(metrics['chunks']==682 and metrics['target_bytes']==173278 and
              nll==w['nll_nats_per_byte']>z['nll_nats_per_byte'],'loss')
        info={}
        for a,b in zip(c['prefix_utility'],w['lags'],strict=True):
            check(a['lag']==b['lag'],'lag')
            for k in ('wrong_minus_correct','absent_minus_correct'):
                row=b[k]
                check(sum(row[i] for i in ('positive','negative','equal'))==128 and
                    abs(a[k+'_mean']-row['mean'])<1e-12,'prefix')
            info[str(a['lag'])]=[a[k+'_minus_correct_mean'] for k in ['wrong','absent']]
        check(set(info)=={'0','32','128','256'},'lags')
        cases.setdefault(str(seed),{})[arm]=dict(nll=nll,lag=info)
    check(len(cases)==3 and all(len(t)==4 for t in cases.values()),'grid')
    for seed,items in cases.items():
        h=items['hybrid_fast_slow']
        check(h['nll']-items['fast_baseline']['nll']>.01 and
              not all(min(h['lag'][j])>0 for j in ('128','256')),'failure')
    recovered=read(root/AUDIT/'CONDITIONAL_SOURCE_RECOVERY.json')
    pending={k["path"]:k["git_blob_sha1"] for k in recovered['files']}
    check(len(pending)==5 and all(k['source_sha256']==k['expected_sha256']==k['restored_sha256']
          for k in recovered['files']),'declared restoration')
    return dict(commit=HEAD,changes=27,bytes=total,manifest=18,scientific_files=12,
                versioned_actors=cases,bigram=z['nll_nats_per_byte'],
                local_counter=actual['book']['bigram'],published_lag_rows=48,upstream_weights_loaded=False,
                pending_at_this_revision=pending)

if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]).resolve()),indent=2,allow_nan=False))
