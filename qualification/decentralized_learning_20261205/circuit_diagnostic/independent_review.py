"""Independent fixed-message replay and artifact review; never fits a model."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import os
import sys
import time
import numpy as np

P=Path(__file__).resolve().parent
ROOT=Path('/tmp/hcsn-input-67ad8f')
BASE=ROOT/'qualification/hcsn_continuation_20261205/dynamic_network'
ORIGINAL=BASE/'standardized_fp32_readout/fp32_run'
SEEDS=(65201,65203,65209)
CONDITIONS=('original','zero_cross','mean_cross','permuted_cross')
START=time.perf_counter()
COUNTS={}
MAXERR={}

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def check(name,ok):
    if not ok:
        raise AssertionError(name)
    COUNTS[name]=COUNTS.get(name,0)+1

def bits(name,a,b):
    check(name,a.shape==b.shape and a.dtype==b.dtype and a.tobytes(order='C')==b.tobytes(order='C'))

def exact(name,a,b):
    error=abs(float(a)-float(b))
    MAXERR[name]=max(error,MAXERR.get(name,0.))
    check(name,error==0.)

for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS'):
    check('review_thread_limit',os.environ.get(key)=='1')
seal=json.loads((P/'SOURCE_SEAL.json').read_text())
result=json.loads((P/'RESULT.json').read_text())
receipt=json.loads((P/'EXECUTION_RECEIPT.json').read_text())
check('source_commit',seal['source_commit']=='951e6f06b6b5a0595a3714df7767426f8e71c546')
for row in seal['files']:
    path=Path(row['path'])
    check('source_input_seal',path.stat().st_size==row['bytes'] and sha(path)==row['sha256'])
check('seal_digest_links',result['source_seal_sha256']==receipt['source_seal_sha256']==sha(P/'SOURCE_SEAL.json'))
check('execution_log_seal',receipt['log_sha256']==sha(P/'run.log'))
check('declared_run_success',receipt['returncode']==0 and result['status']=='passed')
check('recorded_phase_order',datetime.fromisoformat(seal['frozen_at_utc']) < datetime.fromisoformat(receipt['started_at_utc']) < datetime.fromisoformat(result['finished_at_utc']) < datetime.fromisoformat(receipt['finished_at_utc']))
for row in result['artifacts']:
    check('preprocessing_gate_artifact_seal',sha(P/row['path'])==row['sha256'])
for row in result['records']:
    check('condition_artifact_seal',sha(P/row['artifact'])==row['artifact_sha256'])
check('condition_matrix_complete',len(result['records'])==12 and {(r['seed'],r['condition']) for r in result['records']}=={(s,c) for s in SEEDS for c in CONDITIONS})
check('all_observed_threadpools_single',all(t['num_threads']==1 for t in result['runtime']['threadpools_after_upstream_imports']))

sys.path[:0]=[str(BASE),str(BASE/'deployment_precision')]
from backend import Network32

def replay(model,params,x,condition,mean=None,permutations=None):
    """Build each receiver's supplied features explicitly sender by sender."""
    state=model.initial(len(x))
    sent=[]
    trace=[]
    for t in range(x.shape[1]):
        messages=(state@model.features).reshape(len(x),24)
        sent.append(messages.copy())
        recurrence=np.empty((len(x),8),dtype=np.float32)
        for receiver in range(8):
            supplied=np.empty_like(messages)
            for sender in range(8):
                cols=slice(3*sender,3*sender+3)
                if sender==receiver or condition=='original':
                    supplied[:,cols]=messages[:,cols]
                elif condition=='zero_cross':
                    supplied[:,cols]=np.float32(0)
                elif condition=='mean_cross':
                    supplied[:,cols]=mean[cols]
                elif condition=='permuted_cross':
                    supplied[:,cols]=messages[permutations[sender],cols]
                else:
                    raise AssertionError(condition)
            # Same GEMM shape as the pinned experiment avoids a reduction-order confound.
            recurrence[:,receiver]=(supplied@params['recurrent'].T)[:,receiver]
        raw=x[:,t]@params['input'].T+params['bias']+recurrence
        drive=np.float32(30)*np.tanh(raw/np.float32(30))
        state=model.step32(state,drive)
        check('replayed_state_dtype_finite',state.dtype==np.float32 and np.isfinite(state).all())
        drift=float(np.max(abs(state.sum(-1)-np.float32(1))))
        floor=float(state.min())
        check('replayed_probability_invariants',drift<=1e-4 and floor>=-1e-7)
        trace.append((drift,floor))
    features=(state@model.features).reshape(len(x),24)
    return features,state,np.asarray(sent),np.asarray(trace)

rows=[]
for seed in SEEDS:
    with np.load(ORIGINAL/f'{seed}_hcsn_standardized_fp32.npz',allow_pickle=False) as source:
        candidate={k:source[k].copy() for k in source.files}
    with np.load(BASE/f'task_run/data_{seed}.npz',allow_pickle=False) as data:
        tx=data['train_x'].astype(np.float32)
        vx=data['validation_x'].astype(np.float32)
        y=data['validation_y'].copy()
    params={k:candidate[k] for k in ('input','bias','recurrent')}
    params.update(readout=np.zeros(24,dtype=np.float32),offset=np.zeros(1,dtype=np.float32))
    model=Network32('hcsn')
    tf,ts,tm,ti=replay(model,params,tx,'original')
    with np.load(P/f'{seed}_preprocessing.npz',allow_pickle=False) as saved:
        bits('train_message_replay_bitwise',tm,saved['train_messages32'])
        bits('train_final_feature_replay_bitwise',tf,saved['train_final_features32'])
        bits('train_invariant_trace_bitwise',ti,saved['train_invariant_trace'])
        mean64=tm.astype(np.float64).mean(axis=(0,1))
        mean32=mean64.astype(np.float32)
        bits('train_mean64_bitwise',mean64,saved['train_mean64'])
        bits('train_mean32_bitwise',mean32,saved['train_mean32'])
        permutations=saved['permutations'].copy()
        for sender in range(8):
            cycle=np.random.default_rng(seed+772000+sender).permutation(64)
            recomputed=np.empty(64,dtype=np.int64)
            recomputed[cycle]=np.roll(cycle,1)
            bits('permutation_seed_rule_bitwise',recomputed,permutations[sender])
            check('permutation_bijection',np.array_equal(np.sort(permutations[sender]),np.arange(64)))
            check('permutation_no_fixed_points',np.all(permutations[sender]!=np.arange(64)))
            visited=set();i=0
            for _ in range(64):
                visited.add(i);i=int(permutations[sender,i])
            check('permutation_single_64_cycle',len(visited)==64 and i==0)
    with np.load(P/f'{seed}_train_gate_arrays.npz',allow_pickle=False) as gate:
        bits('train_gate_observed_bitwise',tf,gate['observed_features32'])
        bits('train_gate_expected_bitwise',tf,gate['expected_features32'])
        bits('train_gate_trace_bitwise',ti,gate['invariant_trace'])
    baseline_source=model.forward(params,vx)
    with np.load(ORIGINAL/f'{seed}_hcsn_fit_arrays.npz',allow_pickle=False) as old:
        index=int(old['selected_grid_index'])
        weights=np.concatenate((candidate['readout'],candidate['offset']))
        bits('original_selected_head_bitwise',weights,old['grid_weights32'][index])
        bits('original_center_bitwise',candidate['center32'],old['center32'])
        bits('original_scale_bitwise',candidate['scale32'],old['scale32'])
        bits('original_train_feature_bitwise',tf,old['raw_train_features32'])
        bits('original_validation_feature_bitwise',baseline_source['features'],old['raw_validation_features32'])
        baseline_z=(baseline_source['features']-candidate['center32'])/candidate['scale32']
        baseline_pred=baseline_z@weights[:-1]+weights[-1]
        bits('original_validation_normalized_bitwise',baseline_z,old['normalized_validation_features32'])
        bits('original_selected_prediction_bitwise',baseline_pred,old['grid_validation_prediction32'][index])
    with np.load(P/f'{seed}_baseline_gate_arrays.npz',allow_pickle=False) as gate:
        for key in ('observed_train_features32','expected_train_features32'):
            bits('baseline_gate_train_bitwise',tf,gate[key])
        for key in ('reference_features32','observed_features32','expected_features32'):
            bits('baseline_gate_validation_bitwise',baseline_source['features'],gate[key])
        for key in ('observed_normalized32','expected_normalized32'):
            bits('baseline_gate_normalized_bitwise',baseline_z,gate[key])
        for key in ('observed_prediction32','expected_prediction32'):
            bits('baseline_gate_prediction_bitwise',baseline_pred,gate[key])
    for condition in CONDITIONS:
        features,state,_,trace=replay(model,params,vx,condition,mean32,permutations)
        z=(features-candidate['center32'])/candidate['scale32']
        prediction=z@weights[:-1]+weights[-1]
        check('replayed_fp32_prediction',prediction.dtype==np.float32 and np.isfinite(prediction).all())
        record=next(r for r in result['records'] if r['seed']==seed and r['condition']==condition)
        with np.load(P/record['artifact'],allow_pickle=False) as a:
            bits('condition_target_original_bitwise',y,a['target64'])
            bits('condition_final_state_bitwise',state,a['final_state32'])
            bits('condition_raw_features_bitwise',features,a['raw_features32'])
            bits('condition_normalized_features_bitwise',z,a['normalized_features32'])
            bits('condition_prediction_bitwise',prediction,a['prediction32'])
            bits('condition_invariant_trace_bitwise',trace,a['invariant_trace'])
            residual=a['prediction32'].astype(np.float64)-a['target64']
            base_residual=baseline_pred.astype(np.float64)-y
            paired=residual**2-base_residual**2
            bits('paired_squared_error_vector_bitwise',paired,a['paired_squared_error_difference'])
            exact('condition_mse_exact',np.mean(residual**2),record['mse'])
            exact('condition_paired_mse_exact',np.mean(paired),record['paired_mse_change'])
            exact('condition_prediction_delta_exact',np.max(abs(a['prediction32'].astype(np.float64)-baseline_pred)),record['prediction_difference_linf'])
            exact('condition_mass_error_exact',trace[:,0].max(),record['mass_error'])
            exact('condition_minimum_state_exact',min(0.,trace[:,1].min()),record['minimum_state'])
        rows.append({'seed':seed,'condition':condition,'mse':record['mse'],'paired_mse_change':record['paired_mse_change'],
                     'head_l2_norm':float(np.linalg.norm(weights[:-1].astype(np.float64))),
                     'normalized_feature_difference_l2':float(np.linalg.norm((z.astype(np.float64)-baseline_z).ravel())),
                     'maximum_abs_normalized_feature':float(np.max(abs(z)))})

aggregate={c:float(np.mean([r['mse'] for r in rows if r['condition']==c])) for c in CONDITIONS}
review={'status':'passed','reviewed_at_utc':datetime.now(timezone.utc).isoformat(),
        'source_seal_sha256':sha(P/'SOURCE_SEAL.json'),'result_sha256':sha(P/'RESULT.json'),
        'execution_receipt_sha256':sha(P/'EXECUTION_RECEIPT.json'),'counts':COUNTS,
        'maximum_absolute_numeric_discrepancies':MAXERR,'rows':rows,'mean_mse_over_three_seeds':aggregate,
        'review_wall_seconds':time.perf_counter()-START,
        'interpretation':'The frozen HCSN systems depend on the intervened cross-cell message channels on already-used validation episodes. This does not identify learned topology, superiority to retrained isolated cells, cross-user transfer or foundation-model learning.',
        'permutation_scope':'Episode indices are permuted within each sender identity; cell identities and recurrent weights are unchanged. Permutations act on current intervened trajectories, coupling examples across steps.'}
(P/'INDEPENDENT_REVIEW.json').write_text(json.dumps(review,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
lines=['# 通信干预诊断：独立复核','',
       '**复核通过。12 个条件的预测、特征、最终状态、逐步不变量和全部评分均独立复现；没有发现把截距、标准化或自身反馈误改成通信干预的实现问题。结果支持这三个固定 HCSN 模型在已使用验证集上依赖当前 cross-cell 消息，不能扩大为已学习拓扑、优于重新训练的无通信模型或 foundation model 的证据。**','',
       '## 复核方法与结果','',
       '独立脚本不导入原诊断的反馈、forward、readout 或评分函数；按 receiver 与 sender 重新构造消息矩阵，仅使用已封印的原 Network32 状态更新定义。重放三个训练序列和全部 12 个验证条件，另外调用原始未修改 forward 检查 baseline。未训练、未修改原制品、未读取 test 数组或 train labels。','',
       f"- {COUNTS['source_input_seal']} 个源码/输入文件、9 个预处理及 gate 制品、12 个条件制品 hash 均一致；execution receipt 的日志及 source seal 链一致。",
       '- 三组 baseline 的原始训练特征、验证特征、标准化特征、已选择读出权重和最终预测，均与 pinned source 的原始制品逐 bit 相同。',
       '- 三组 train messages 的 40×128×24 个 FP32 数值逐 bit 重放；FP64 跨 episode/time 均值及其 FP32 转换逐 bit 一致。',
       '- 24 个 sender permutation 均符合固定 seed 规则、双射、无不动点且恰为一个 64-cycle。',
       '- 12 个条件的 final state、raw/normalized features、prediction、target、invariant trace 和逐样本 paired squared-error difference 均逐 bit 一致。MSE、paired MSE、prediction delta、mass error、minimum state 与 JSON 完全相同，最大差异 0。',
       '', '## 保存分数的独立重算','',
       '| Seed | Original | Zero cross | Train-mean cross | Episode-permuted cross |',
       '|---|---:|---:|---:|---:|']
for seed in SEEDS:
    values=[next(r['mse'] for r in rows if r['seed']==seed and r['condition']==c) for c in CONDITIONS]
    lines.append('| '+str(seed)+' | '+' | '.join(f'{v:.12g}' for v in values)+' |')
lines.append('| 三 seed 描述均值 | '+' | '.join(f'{aggregate[c]:.12g}' for c in CONDITIONS)+' |')
lines += ['', '## 干预的因果含义','',
          '每个条件保留同一输入、同一权重、同一非线性状态更新、同一自身三维反馈、同一标准化与最终头。只替换非自身 sender 的消息。所有条件使用相同矩阵乘法形状和归约路径，baseline 又逐 bit 对上原实现，因此这些观察值确实反映该干预对完整冻结系统的总效应。', '',
          'mean_cross 用全部训练轨迹的时间平均，而非每个 timestep 单独的均值；它会同时改变动态变化与阶段性的消息偏置。permuted_cross 置换的是 episode 索引，不是 cell 节点或边；sender 身份与 recurrent 权重始终未变。每一步使用当时被干预轨迹的消息，随后各验证 episode 会通过这些消息相互耦合。它是离线跨 episode 干预，不能把 64 个误差看成互不干涉的独立因果重复，也不是随机拓扑对照。', '',
          '大幅 MSE 上升包含隐藏轨迹/联合特征分布改变及冻结读出头对变化的响应，不能把其全部幅度解释成通信的普遍收益、信息量或必要带宽。特征单坐标范围相近也不保证联合分布不变。本次没有重训 head 或无通信模型，因而没有比较这些模型在适应新特征后能达到的性能。', '',
          '当前数据是先前用于选择读出头的原 64 个 validation episodes，属于事后诊断。结果证明当前固定模型的计算依赖，不证明未见任务泛化、跨用户迁移、自动电路生长、稀疏拓扑发现或独立 cell 协同形成新 foundation model。', '',
          '## 证据边界与完整性','',
          '源码封印在执行前的时间记录与 execution receipt 顺序一致，但这些是本地可复现记录，不是外部认证时间戳。全部原始文件保持不变；本复核另记录 SOURCE_SEAL、RESULT 和 EXECUTION_RECEIPT 的 SHA-256，以固定本次所检视的结果。', '',
          f"独立复核耗时 {review['review_wall_seconds']:.4f} 秒，单 CPU 数值线程。源实验外层进程耗时 {receipt['whole_child_process_wall_seconds']:.4f} 秒；这是小型诊断成本，不是训练或实际网络通信基准。", '',
          '可运行 `independent_review.py` 复核；完整计数与绑定 hash 在 `INDEPENDENT_REVIEW.json`。', '']
(P/'INDEPENDENT_REVIEW.md').write_text('\n'.join(lines))
print(json.dumps({'status':'passed','counts':COUNTS,'max_discrepancies':MAXERR,'aggregate':aggregate,'review_wall_seconds':review['review_wall_seconds']},indent=2))
