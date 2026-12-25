"""Read-only audit of the robustness follow-up; no generation or training.

Verifies archived features, all FP32 grid predictions, validation selection,
hidden-parameter identity, evidence hashes, final predictions and clocks.
It does not rerun hidden inference or solve a new learning problem.
"""
import argparse
from datetime import datetime, timezone
import hashlib,json,os,time
from pathlib import Path
import numpy as np

ARMS=('hcsn','financial_polynomial','generic_financial','generic_polynomial',
      'affine_financial','affine_polynomial','quadratic_financial','quadratic_polynomial','tanh')
SEEDS=(860201,860203,860209,860213,860221,860239)
POPS=(860701,860703)
CONDS=('id','amplitude','timing','distractor','half_step','quarter_step','eighth_step')
LAMBDAS=(0.,1e-12,1e-10,1e-8,1e-6,1e-4,1e-2,1.)
OLD_HASH='e74efef58e73601f8ca6f4b683f33230547539faccff448070cf45a9f371c9ed'

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p): return json.loads(p.read_text())
def check(ok,msg):
    if not ok: raise AssertionError(msg)
def close(a,b,msg):
    check(np.allclose(a,b,rtol=2e-12,atol=2e-12),msg)

def verify(out,root,original):
    began=time.perf_counter()
    check(all(os.environ.get(n)=='1' for n in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS',
          'MKL_NUM_THREADS','NUMEXPR_NUM_THREADS')),'single numerical thread launch')
    seal,source,fit,result,start=[read(out/n) for n in ('CANDIDATES_SEAL.json','SOURCE_SEAL.json',
                                'FIT.json','EVALUATION.json','EVALUATION_STARTED.json')]
    for n,h in seal['sha256'].items():
        check(sha(out/n)==h,'candidate evidence hash: '+n)
    for n,h in source['sha256'].items():
        check(sha(root/n)==h,'source hash: '+n)
    for n,h in result['artifacts'].items():
        check(sha(out/n)==h,'evaluation archive hash: '+n)
    check(sha(original/'candidates.npz')==OLD_HASH==source['parent_candidate_sha256'],'parent candidates')
    check(sha(out/'CANDIDATES_SEAL.json')==result['candidate_seal_sha256']==start['candidate_seal_sha256'],'seal linkage')
    check(datetime.fromisoformat(start['created_at_utc'])>=datetime.fromisoformat(seal['created_at_utc']),'seal before evaluation')
    check(seal['evaluation_generated'] is False and result['evaluation_used_for_selection'] is False,'no test selection declaration')
    check(len(fit['rows'])==seal['candidate_count']==54,'54 candidates')
    check({(r['seed'],r['arm']) for r in fit['rows']}=={(s,a) for s in SEEDS for a in ARMS},'fit coverage')
    check(fit['latent_train_count']==256 and fit['latent_validation_count']==128,'latent budget')
    check(fit['training_trajectories']==1536 and fit['validation_trajectories']==768,'view budget')
    check(fit['label_views_independent'] is False,'correlated views declaration')
    check(len(result['rows'])==result['inference_count']==756,'756 evaluation rows')
    records={(r['population_seed'],r['seed'],r['condition'],r['arm']):r for r in result['rows']}
    check(set(records)=={(p,s,c,a) for p in POPS for s in SEEDS for c in CONDS for a in ARMS},'evaluation coverage')

    cand=np.load(out/'candidates.npz',allow_pickle=False)
    old=np.load(original/'candidates.npz',allow_pickle=False)
    arr=np.load(out/'fit_arrays.npz',allow_pickle=False)
    yt,yv=arr['train_targets'],arr['validation_targets']
    check(yt.shape==(6,256) and yv.shape==(6,128),'target view shapes')
    check(len(cand.files)==180,'candidate field count')
    for s in SEEDS:
        for n,shape in (('input',(8,5)),('bias',(8,)),('recurrent',(8,24))):
            v=cand[f'{s}__hidden__{n}']
            check(v.shape==shape and v.dtype==np.float32,'hidden shape and dtype')
            check(np.array_equal(v,old[f'{s}__hidden__{n}']),'unchanged hidden bytes')
    for name,targets in (('training_data',yt),('validation_data',yv)):
        raw=np.load(out/f'{name}.npz',allow_pickle=False)
        for ci,c in enumerate(CONDS[:6]):
            check(np.array_equal(targets[ci],raw[('id' if ci>=4 else c)+'__y']),'stored training view targets')

    head_checks=[]
    for row in fit['rows']:
        key=f"{row['seed']}_{row['arm']}"
        tr,va=arr[key+'__train_features'],arr[key+'__validation_features']
        check(tr.shape==(6,256,24) and va.shape==(6,128,24),'feature shapes')
        check(tr.dtype==va.dtype==np.float32,'actual feature FP32')
        ft,fv=tr.reshape(-1,24),va.reshape(-1,24)
        center=ft.astype(np.float64).mean(0).astype(np.float32)
        sd=ft.astype(np.float64).std(0)
        scale=np.where(sd==0,1.,sd).astype(np.float32)
        check(np.array_equal(cand[key+'__center'],center),'training-only center')
        check(np.array_equal(cand[key+'__scale'],scale),'training-only scale')
        zt,zv=(ft-center)/scale,(fv-center)/scale
        weights=arr[key+'__grid_weights']
        saved_prediction=arr[key+'__grid_validation_predictions']
        check(weights.shape==(8,25) and weights.dtype==np.float32,'eight stored FP32 heads')
        check(saved_prediction.shape==(8,6,128) and saved_prediction.dtype==np.float32,'grid validation shape')
        denominator=np.mean(yv**2,axis=1)
        close(denominator,row['validation_zero_mse'],'validation-only NMSE denominators')
        scores=[]
        for j,lam in enumerate(LAMBDAS):
            r=row['grid'][j]
            check(r['lambda']==lam,'predeclared ridge grid')
            pt=zt@weights[j,:-1]+weights[j,-1]
            pv=(zv@weights[j,:-1]+weights[j,-1]).reshape(6,128)
            check(np.array_equal(pv,saved_prediction[j]),'grid validation bitwise replay')
            mse=np.mean((pv.astype(np.float64)-yv)**2,axis=1)
            nmse=mse/denominator
            close(mse,r['validation_condition_mse'],'grid condition validation MSE')
            close(nmse,r['validation_condition_nmse'],'grid condition validation NMSE')
            score=float(nmse.max())
            close(score,r['worst_validation_nmse'],'worst-condition validation score')
            close(float(np.mean((pt.astype(np.float64)-yt.reshape(-1))**2)),r['training_mse'],'grid training MSE')
            close(float(np.linalg.norm(weights[j,:-1].astype(np.float64))),r['normalized_weight_norm'],'head norm')
            close(float(np.linalg.norm(weights[j,:-1].astype(np.float64)/scale)),r['raw_feature_weight_norm'],'effective head norm')
            scores.append(score)
        selected=int(np.argmin(scores))
        check(selected==row['selected_index'],'first strict minimum selection')
        check(np.array_equal(cand[key+'__weights'],weights[selected]),'selected head identity')
        check(row['hidden_optimizer_steps']==0 and row['hidden_scalars']==240 and
              row['head_scalars']==25 and row['normalization_scalars']==48,'parameter accounting')
        head_checks.append({'seed':row['seed'],'arm':row['arm'],'lambda':LAMBDAS[selected],
            'validation_score':scores[selected],'effective_head_norm':row['grid'][selected]['raw_feature_weight_norm']})

    clock_map={(r['population_seed'],r['seed'],r['arm'],r['from'],r['to']):r for r in result['clock_refinement']}
    check(len(clock_map)==324,'324 clock rows')
    loss,nmse,clocks={},{},[]
    max_head_error=0.
    for p in POPS:
        raw=np.load(out/f'population_{p}.npz',allow_pickle=False)
        for s in SEEDS:
            archive=np.load(out/f'predictions_{p}_{s}.npz',allow_pickle=False)
            pred,y,features=archive['predictions'],archive['targets'],archive['id_features']
            check(pred.shape==(7,9,512) and y.shape==(7,512) and features.shape==(9,512,24),'evaluation array shapes')
            check(pred.dtype==features.dtype==np.float32 and np.isfinite(pred).all(),'finite FP32 outputs')
            for ci,c in enumerate(CONDS):
                check(np.array_equal(y[ci],raw[('id' if ci>=4 else c)+'__y']),'evaluation targets')
                zero=float(np.mean(y[ci]**2))
                for ai,a in enumerate(ARMS):
                    k=p,s,c,a
                    value=float(np.mean((pred[ci,ai].astype(np.float64)-y[ci])**2))
                    close(value,records[k]['mse'],'raw MSE')
                    close(zero,records[k]['zero_predictor_mse'],'zero reference')
                    close(value/zero,records[k]['nmse'],'raw NMSE')
                    expected_state=224 if a=='tanh' or ci<4 else (240,272,336)[ci-4]
                    check(records[k]['stored_state_scalars']==expected_state,'physical-clock state storage')
                    if a!='tanh':
                        check(records[k]['mass_error']<=1e-4 and records[k]['minimum_state']>=-1e-7,'reported probability tolerances')
                    loss[k],nmse[k]=value,value/zero
            for ai,a in enumerate(ARMS):
                key=f'{s}_{a}'
                w,center,scale=[cand[key+'__'+n] for n in ('weights','center','scale')]
                replay=((features[ai]-center)/scale)@w[:-1]+w[-1]
                max_head_error=max(max_head_error,float(abs(replay-pred[0,ai]).max()))
                check(np.array_equal(replay,pred[0,ai]),'ID head bitwise replay')
                for left,right in ((0,4),(4,5),(5,6)):
                    value=float(np.sqrt(np.mean((pred[left,ai].astype(np.float64)-pred[right,ai])**2)))
                    close(value,clock_map[p,s,a,CONDS[left],CONDS[right]]['output_rms_difference'],'clock RMS')
                    clocks.append({'arm':a,'from':CONDS[left],'to':CONDS[right],'rms':value})
    summary=[]
    published={(r['condition'],r['arm']):r for r in result['summary']}
    for c in CONDS:
        for a in ARMS:
            values=[loss[p,s,c,a] for p in POPS for s in SEEDS]
            normalized=[nmse[p,s,c,a] for p in POPS for s in SEEDS]
            close(float(np.mean(values)),published[c,a]['mean_mse'],'summary MSE')
            close(float(np.mean(normalized)),published[c,a]['mean_nmse'],'summary NMSE')
            by_seed=[float(np.mean([loss[p,s,c,a] for p in POPS])) for s in SEEDS]
            summary.append({'condition':c,'arm':a,'mean_mse':float(np.mean(values)),
                'mean_nmse':float(np.mean(normalized)),'min_seed_mean_mse':min(by_seed),'max_seed_mean_mse':max(by_seed)})
    paired=[]
    for c in CONDS:
        for a in ARMS[1:]:
            gaps=[float(np.mean([loss[p,s,c,'hcsn']-loss[p,s,c,a] for p in POPS])) for s in SEEDS]
            paired.append({'condition':c,'control':a,'mean_hcsn_minus_control_mse':float(np.mean(gaps)),
                'hcsn_winning_initializations_out_of_6':sum(x<0 for x in gaps),'per_seed_mean_gaps':gaps})
    clock_summary=[]
    for a in ARMS:
        for left,right in ((0,4),(4,5),(5,6)):
            values=[r['rms'] for r in clocks if (r['arm'],r['from'],r['to'])==(a,CONDS[left],CONDS[right])]
            clock_summary.append({'arm':a,'from':CONDS[left],'to':CONDS[right],
                'mean_rms':float(np.mean(values)),'max_rms':max(values)})
    return {'passed':True,'created_at_utc':datetime.now(timezone.utc).isoformat(),
        'verifier_sha256':sha(Path(__file__)),'candidate_seal_sha256':sha(out/'CANDIDATES_SEAL.json'),
        'evaluation_sha256':sha(out/'EVALUATION.json'),'candidate_count':54,'grid_heads':432,
        'inference_rows':756,'clock_rows':324,'maximum_ID_head_replay_error':max_head_error,
        'hidden_parameters_bitwise_unchanged':True,'all_grid_validation_predictions_bitwise_replayed':True,
        'new_training_or_population_generation_performed':False,'hidden_encoder_independently_replayed':False,
        'selection_uses_train_normalization_and_validation_only':True,
        'head_checks':head_checks,'summary':summary,'paired_summary':paired,'clock_summary':clock_summary,
        'audit_seconds_after_imports':time.perf_counter()-began,
        'scope':'Artifact consistency and head selection only; correlated views and populations are not independent replicate counts.'}

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('results',type=Path)
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--original',type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(verify(a.results,a.root,a.original),indent=2,allow_nan=False))
