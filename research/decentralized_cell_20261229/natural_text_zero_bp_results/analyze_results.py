"""Descriptive analysis of the immutable first natural-text experiment.

No training, inference, parameter selection, new hypothesis test, or new alpha.
"""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import statistics
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

METHODS = ('zero_bp_ridge','full_bp_brier','full_bp_ce','bigram_matched_windows')
LABELS = {'zero_bp_ridge':'Zero-BP ridge','full_bp_brier':'BP / Brier',
          'full_bp_ce':'BP / CE','bigram_matched_windows':'Matched bigram',
          'bigram_full_train':'Full-train bigram'}
SEEDS=(2941,2942,2943,2944)
RESULTS_SHA='ac6d74d2495af39cc131191e8f87ce48470a4251c3c59e3cf79dd2ed9f04ebdb'


def descriptive(values):
    return {'values':values,'mean':statistics.mean(values),'median':statistics.median(values),
            'minimum':min(values),'maximum':max(values),'n':len(values)}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',default=str(Path(__file__).resolve().parent))
    args=parser.parse_args();root=Path(args.root);out=root/'analysis';out.mkdir(exist_ok=True)
    raw=(root/'collected/run/RESULTS.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest()==RESULTS_SHA
    result=json.loads(raw);manifest=json.loads((root/'collected/MANIFEST.json').read_bytes())
    verification=json.loads((root/'collected/INDEPENDENT_RETENTION_VERIFICATION.v2.json').read_bytes())
    assert result['completed'] and verification['passed'] and not manifest['failures']
    records=result['runs'];full=result['full_training_bigram']
    rows=[]
    for r in records:
        train_time=(r['training_selection_including_initialization_seconds'] if r['method'] in METHODS[:3]
                    else r['fit_seconds']+r['validation_seconds'])
        rows.append({'seed':r['seed'],'method':r['method'],
                     **{k:r['test'][k] for k in ('brier_per_target','nll_nats_per_byte','bits_per_byte','accuracy')},
                     'fit_validation_seconds':train_time,'test_observation_seconds':r['test_inference_seconds'],
                     'test_npz_write_seconds':r['test_output_write_seconds'],
                     'selected_regularizer':r.get('selected_regularizer'), 'selected_step':r.get('selected_step')})
    rows.append({'seed':None,'method':'bigram_full_train',
                 **{k:full['test'][k] for k in ('brier_per_target','nll_nats_per_byte','bits_per_byte','accuracy')},
                 'fit_validation_seconds':full['fit_seconds']+full['validation_seconds'],
                 'test_observation_seconds':full['test_inference_seconds'],
                 'test_npz_write_seconds':full['test_output_write_seconds'],
                 'selected_regularizer':None,'selected_step':None})
    metrics=('brier_per_target','nll_nats_per_byte','accuracy','fit_validation_seconds','test_observation_seconds')
    grouped={method:{metric:descriptive([r[metric] for r in rows if r['method']==method])
                     for metric in metrics} for method in (*METHODS,'bigram_full_train')}
    paired=[]
    for method in (*METHODS[1:],'bigram_full_train'):
        for metric in ('brier_per_target','nll_nats_per_byte','accuracy'):
            values=[]
            for seed in SEEDS:
                left=next(r for r in rows if r['method']=='zero_bp_ridge' and r['seed']==seed)
                right=next(r for r in rows if r['method']==method and (r['seed']==seed or method=='bigram_full_train'))
                values.append(left[metric]-right[metric])
            paired.append({'control':method,'metric':metric,'convention':'zero-BP minus control',
                           'seeds':list(SEEDS),**descriptive(values)})
    stages={}
    for method in METHODS[:3]:
        subset=[r for r in records if r['method']==method]
        stages[method]={k:descriptive([r[k] for r in subset]) for k in
                        ('initialization_seconds','train_and_selection_seconds','cold_reload_seconds','test_output_write_seconds')}
        if method=='zero_bp_ridge':
            for label,field in [('training_cache','training_hidden_cache'),('validation_cache','validation_hidden_cache'),('test_cache','test_hidden_cache')]:
                stages[method][label+'_wall_seconds']=descriptive([r[field]['wall_seconds'] for r in subset])
                stages[method][label+'_forward_seconds']=descriptive([r[field]['model_forward_seconds'] for r in subset])
            stages[method]['statistics_seconds']=descriptive([r['statistics_seconds'] for r in subset])
            stages[method]['all_five_solves_seconds']=descriptive([sum(c['solve_and_diagnostics_seconds'] for c in r['regularizer_candidates']) for r in subset])
            stages[method]['all_five_validation_probability_score_seconds']=descriptive([sum(c['probability_and_score_seconds'] for c in r['regularizer_candidates']) for r in subset])
        else:
            for key in ('forward_objective_seconds','backward_seconds','clip_optimizer_seconds'):
                stages[method][key]=descriptive([r[key] for r in subset])
            stages[method]['all_three_validation_evaluations_seconds']=descriptive([sum(c['evaluation_seconds'] for c in r['validation_history']) for r in subset])
    analysis={'schema':'hepta.natural-text-first-run-descriptive-analysis.v1','source_results_sha256':RESULTS_SHA,
              'archive_bytes':8595331,'archive_sha256':'08f9763ef352b8782e097a82e6073fc975c79ab9102916e1d13d325b890fbd85',
              'exploratory_existing_test':True,'paired_unit':'initialization/window seed on the SAME book',
              'new_alpha':0,'adoption_changed':False,'confidence_intervals_or_pvalues_reported':False,
              'full_training_bigram_fits':1,'full_training_bigram_not_four_independent_replicates':True,
              'rows':rows,'descriptive_by_method':grouped,'paired_differences':paired,'stage_times':stages,
              'timing_scope':{'fit_validation':'neural includes model initialization, caches, all prescribed selection candidates and own checkpoint writes; count baselines include fit and validation',
                              'shared_stream_generation':'recorded separately, not included in each arm total',
                              'test_observation':'forward/probability/metric observation; excludes separately recorded NPZ serialization and cold reload; not product serving latency',
                              'fixed_order':'no timing randomization or benchmark warmup; all observed outliers retained',
                              'main_seconds':result['main_elapsed_seconds'],
                              'child_seconds':manifest['training_process']['elapsed_seconds'],
                              'wrapper_before_final_packaging_seconds':manifest['elapsed_seconds'],
                              'cloud_execute_control_seconds':213.2264225559993},
              'verification':{'checks':len(verification['checks']),'passed':verification['passed'],
                              'maximum_metric_difference':max(c['evidence']['maximum_metric_absolute_difference'] for c in verification['checks'] if c['name'].startswith('per_target/')),
                              'v1_failed_oracle_retained':True,'neural_forward_reexecuted':False}}
    (out/'NATURAL_TEXT_ANALYSIS.json').write_text(json.dumps(analysis,indent=2,allow_nan=False)+'\n')
    with (out/'metrics.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)

    colors=('#2563eb','#16a34a','#ea580c','#9333ea')
    fig,axes=plt.subplots(1,2,figsize=(11.5,4.6),constrained_layout=True)
    for ax,metric,label in zip(axes,('brier_per_target','nll_nats_per_byte'),('Test Brier (lower is better)','Test NLL, nats/byte (lower is better)')):
        for seed,color in zip(SEEDS,colors):
            vals=[next(r[metric] for r in rows if r['method']==m and r['seed']==seed) for m in METHODS]
            ax.plot(range(4),vals,'o-',color=color,alpha=.78,lw=1,label=str(seed))
        ax.axhline(full['test'][metric],color='#111827',ls='--',lw=1.2,label='Full bigram: one fit')
        ax.set_xticks(range(4),[LABELS[m] for m in METHODS],rotation=18,ha='right')
        ax.set_ylabel(label);ax.grid(axis='y',alpha=.22)
    axes[0].legend(fontsize=8,ncol=2)
    fig.suptitle('First frozen run: four paired seeds, one already-seen book test',fontsize=12)
    for suffix in ('svg','png'):fig.savefig(out/f'test_quality.{suffix}',dpi=180)
    plt.close(fig)

    fig,axes=plt.subplots(1,2,figsize=(10.8,4.4),constrained_layout=True)
    for ax,metric,label in zip(axes,('fit_validation_seconds','test_observation_seconds'),('Recorded fit + validation seconds','Recorded test observation seconds')):
        for seed,color in zip(SEEDS,colors):
            vals=[next(r[metric] for r in rows if r['method']==m and r['seed']==seed) for m in METHODS[:3]]
            ax.plot(range(3),vals,'o-',color=color,alpha=.8,lw=1,label=str(seed))
        ax.set_xticks(range(3),[LABELS[m] for m in METHODS[:3]])
        ax.set_ylabel(label);ax.set_ylim(bottom=0);ax.grid(axis='y',alpha=.22)
    axes[0].legend(title='Seed',fontsize=8,ncol=2)
    fig.suptitle('Actual study timings; no serving-latency or equal-time performance claim',fontsize=11)
    for suffix in ('svg','png'):fig.savefig(out/f'observed_costs.{suffix}',dpi=180)
    plt.close(fig)

    table='\n'.join(f"| {LABELS[m]} | {grouped[m]['brier_per_target']['mean']:.6f} | {grouped[m]['nll_nats_per_byte']['mean']:.6f} | {100*grouped[m]['accuracy']['mean']:.3f}% | {grouped[m]['fit_validation_seconds']['mean']:.6f} | {grouped[m]['test_observation_seconds']['mean']:.6f} |" for m in (*METHODS,'bigram_full_train'))
    per_seed='\n'.join(f"| {seed} | "+' | '.join(f"{next(x['brier_per_target'] for x in rows if x['seed']==seed and x['method']==m):.6f}" for m in METHODS)+' |' for seed in SEEDS)
    report=f'''# 首次真实文本零反传对照：完整结果与证据核验

## 结论

固定四组 seed 的首次运行完整完成。**随机冻结 HCSN 编码器加解析 ridge 读出，在每一组的测试 Brier、NLL 和 accuracy 上都落后于两种完整 BP 以及匹配窗口的 bigram。** 零反传臂的训练与验证选择用时较短；这个结果支持便宜的固定特征读出存在计算成本优势，同时显示当前固定表征/读出方案尚不足以替代该任务中的表示学习。它没有证明其他权重编辑方法或所有无反传算法必然失败。

测试集是同一部已在先前 pilot 中使用的书的第 XI–XII 章，属于探索比较。四组 seed 是初始化和训练窗口流的配对单位，**不是四部语料、四个用户或新的独立盲测**。本分析不改变 alpha、生产准入或 useful-work 奖励。

## 完成范围与固定条件

科学主过程用时 **{result['main_elapsed_seconds']:.6f} 秒**，训练子进程用时 **{manifest['training_process']['elapsed_seconds']:.6f} 秒**；wrapper manifest 的 **{manifest['elapsed_seconds']:.6f} 秒** 在最终文件清单与 ZIP 打包前采样，不能视作完整端到端时间。实际控制面 execute 为 213.226423 秒，另有独立 plan/inspect/collect 时间。源包、模型与数据均未因测试分数重选，未补跑更换 seed。

- 冻结研究提交：`428200f5e990abfddf3dda73795091ed79646dfd`；模型/语料工具来源：`489409ae14c07c2c8cded4b9ecb9719625cb45ad`。
- CPU、2 线程、width 32、2 层、每 seed 100 个 batch、batch 8、length 64；每个神经臂实际看到相同的 51,200 个 next-byte target updates。
- Seed 2941–2944 对应唯一原文 target offsets 为 40,784 / 40,709 / 40,150 / 39,782；重复窗口和书内重复短语未假装去重。
- 所有神经臂在各 seed 的初始张量 hash 完全一致。零 BP 臂四次均为 0 backward，25,088 个编码器状态元素保持原初始化；解析读出有 8,448 个系数，另有 64 个特征标准化量。
- BP-Brier 与 BP-CE 各完成 100 次 backward，输入嵌入、循环主体和输出层均记录到梯度与参数变化。所有 8 个 BP 臂都由验证 Brier 选择 step 100；所有 4 个 ridge 臂都从五个预定 λ 中选择 `1e-6`。
- 所有四 seed 的选择完成后才构建测试批次及测试 hidden。仅加载本次任务自己保存的模型，实际冷加载校验通过。
- 七项实际云端 NumPy 单测通过；训练无异常、无超时或 partial。manifest failures 为空。

## 全部方法的结果

下表为四 seed 均值；full-train bigram 是一次拟合和一次测试的共享值，不是四次独立重复。训练/验证时间包含神经臂初始化、缓存、所有候选选择及自己的 checkpoint 写入；bigram 为拟合和验证之和。共同窗口生成另行记录。测试观测包含 forward、概率处理与指标计算，NPZ 写入和冷加载另行计时，不能解释为产品在线延迟。

| 方法 | 测试 Brier ↓ | NLL nats/byte ↓ | Accuracy ↑ | 拟合+验证秒 | 测试观测秒 |
|---|---:|---:|---:|---:|---:|
{table}

Full-train bigram 使用训练章全部 104,061 个相邻转移；matched bigram 使用与神经臂相同的 51,200 个窗口转移。后者也优于零 BP，因此观察到的差距不能仅归因于 full-train bigram 使用更多数据。

| Seed | Zero-BP Brier | BP-Brier | BP-CE | Matched bigram |
|---:|---:|---:|---:|---:|
{per_seed}

相对 BP-Brier，零 BP 的配对 Brier 差为 +0.031828、+0.038538、+0.034118、+0.028266，均值 +0.033187；NLL 平均多 0.249218 nats/byte。相对 BP-CE，Brier 平均多 0.020537、NLL 平均多 0.441664。相对 matched bigram，Brier 平均多 0.024112、NLL 平均多 0.556545。完整逐 seed 差值、均值、中位数、范围均在 JSON 中保留；没有添加显著性检验或置信区间。

![四组配对测试结果](analysis/test_quality.svg)

BP-Brier 的 Brier 最好，full-train bigram 的 NLL 最好；指标排序不同，不能只抽取一个指标宣称所有能力都更好。这里没有 agent 任务成功率、跨模型融合或真实用户训练收益的证据。

## 实际成本与边界

零 BP 的解析求解很小，但完整成本包括真实 HCSN forward、train/validation hidden 缓存、统计构建、五个 λ 的概率投影与验证选择。只报告 32×32 solve 时间会漏掉主要成本。`NATURAL_TEXT_ANALYSIS.json` 保存这些阶段的四次原始值、均值、中位数与范围。

所有候选复用了各自 train/validation hidden 缓存，没有对每个 λ 重跑编码器。统计只来自 train；标准化、λ 或 checkpoint 的选择只使用 validation。全 BP 和 ridge 使用不同函数族、概率参数化和数值精度，比较按训练窗口暴露匹配，未按相同 wall time 匹配。

测试观测中，seed 2942 的零 BP 用时 2.756504 秒，其余三次约 0.73–0.75 秒。该值完整保留，没有剔除、替换或为了时间结果而重跑。执行顺序未随机化，也没有专门的性能 warmup；本图只是本次实际研究运行的成本记录。

![实际神经臂耗时](analysis/observed_costs.svg)

manifest 记录工作文件 9,990,928 B（不含随后写入的 manifest），完整 ZIP 为 8,595,331 B，均低于既定 1 GiB 工作文件与 32 MiB 产物限额。主进程最大 RSS 为 374,792 KiB；工作文件预算不是内存预算。

## 独立核验与保留的失败

最终独立核验 **64/64 通过**：90 个 ZIP 成员与 89 个 manifest 文件记录一致；十个科学源码 pin 精确匹配；17 个 test NPZ 的 target、prediction、Brier、NLL、correct 和 chunk lengths 全部检查。每个测试原文 `(chapter, target_offset)` 恰好一次，共 23,638 个，48 个指标块为 46×512、33、53。原逐块 loss digest 精确相同，独立 `math.fsum` 重算与原聚合最大差为 1.776357e-15。

四组共 3,200 个训练窗口独立重建 PCG64 draws 与原文 bytes；五个 bigram 通过独立 `bincount` 重建并逐 target 比对概率导出的 loss/prediction。28 个自己保存的 checkpoint 用只允许 CPU numeric storage、OrderedDict 和 tensor rebuild 的受限读取器复核张量 hash，均为 25,088 个状态元素；没有安装或导入 Torch、没有执行神经 forward 或重训。

四组 ridge 的保留统计与所存解析解的最大正规方程相对残差为 4.963247e-16。这验证保留统计和解一致，**不等于独立重新计算未保存的 hidden features**。原运行的 cold-load 与 gradient 标志按固定源码和实际 payload 身份检查，它们与后处理的独立数组/张量核验属于不同证据。

核验器 v1 曾 **42/64 通过、22 项失败**：它错误地假定测试按自然章节顺序拼接；冻结 `corpus.py` 实际先发出两章全部完整 64-target 行，再发出两个 tail。v2 仅纠正独立 oracle 的顺序，并增加唯一 source-position 覆盖及精确块长度检查。同一原 ZIP、实验源码、loss 与参数都未改动。v1 的源码、失败报告、日志及修复 diff 全部保留；另一代理已对照实际冻结 corpus 源码复核该局部修正。

## 控制面与原包身份

最初“恰好一个 ready 账户”的前置条件因出现三个 ready 账户而停止，尚未 plan。原已授权账户随后普通 plan 返回 `NO_READY_ACCOUNT / EXISTING_RUNTIME_REQUIRES_EXPLICIT_BINDING`；inspect 仍为 `REQUEST_NOT_FOUND`，没有接管其已有 runtime。已授权候选按固定顺序重新即时检查：首个未匹配就绪资格而未 plan，第二个正常准入。最终同一 request ID 仅发生一次 execute，实际 `COLLECTED`、`release.phase=released`、`effects.release.status=confirmed`。

完整原包：`natural-text-zero-bp-evidence.zip`，8,595,331 B，SHA-256 `08f9763ef352b8782e097a82e6073fc975c79ab9102916e1d13d325b890fbd85`。原结果 SHA-256：`{RESULTS_SHA}`。原 ZIP 保留在 ROG 项目目录中；里面是公共书籍语料与本任务自己的权重，没有原始 CLI 账户回执。原始控制回执仍私有保存。

本地可审核材料：`collected/run/RESULTS.json`、`collected/MANIFEST.json`、`collected/INDEPENDENT_RETENTION_VERIFICATION.v1.json`、`collected/INDEPENDENT_RETENTION_VERIFICATION.v2.json`、两个核验器源码、`VERIFIER_V2_ORDER_FIX.diff`、本分析脚本以及 `analysis/metrics.csv`、`analysis/NATURAL_TEXT_ANALYSIS.json`。

复现本后处理：`python3 analyze_results.py --root <该目录>`。复现原包核验：`python3 verify_retained_v2.py --archive <原ZIP> --output <新的核验报告.json>`。二者都不启动训练、不重新挑选模型、不改变首次实验结果。
'''
    (root/'NATURAL_TEXT_RESULTS_ZH.md').write_text(report)
    index={str(p.relative_to(root)):{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
           for p in [root/'NATURAL_TEXT_RESULTS_ZH.md',*sorted(out.iterdir())] if p.is_file()}
    (root/'ANALYSIS_ARTIFACT_INDEX.json').write_text(json.dumps(index,indent=2)+'\n')
    print(json.dumps({'results_sha256':RESULTS_SHA,'outputs':len(index),'verification_checks':len(verification['checks']),
                      'training_repeated':False,'zero_bp_losses_all_four_seeds':True}))


if __name__=='__main__':
    main()
