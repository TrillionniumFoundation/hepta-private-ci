"""Summarize already frozen results. No fit, model forward or candidate selection."""
import hashlib
import json
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parent
OLD=ROOT.parent/'v6_recovered/neuron/pen_experiment/fit_v1'
def load(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
fit=load(ROOT/'fit_r1/RESULT.private.json');test=load(ROOT/'eval_r1/RESULT.private.json')
native=load(ROOT/'native_run_r1/RESULT.private.json');protocol=load(ROOT/'FIT_PROTOCOL.private.json')
native_protocol=load(ROOT/'NATIVE_PROTOCOL.private.json')
old_rows={name:load(OLD/(name+'.lambda_0.result.json')) for name in ['direct','CE','NDU']}
norms={name:float(np.linalg.norm(np.fromfile(OLD/(name+'.lambda_0.theta.f64le'),dtype='<f8'))) for name in old_rows}
names={'parent':'父模型','old_direct':'原固定目标 Direct','old_CE':'原 CE 训练','old_NDU':'原 NDU 训练',
       'margin_projection':'解析间隔投影','balanced_margin_projection':'解析间隔投影＋类别均衡'}
rows=[]
for name in names:
    if name=='parent':tr,va=fit['baseline']['train'],fit['baseline']['validation'];lam=None;norm=0.0
    elif name.startswith('old_'):
        old_name=name[4:];tr,va=old_rows[old_name]['train'],old_rows[old_name]['validation'];lam=old_rows[old_name]['lambda'];norm=norms[old_name]
    else:
        selected=fit['selection'][name]
        rec=next(v for v in fit['families'][name]['rows'] if v['lambda']==selected['lambda'])
        tr,va=rec['train'],rec['validation'];lam=rec['lambda'];norm=rec['theta_norm_F']
    q=test['models'][name]
    rows.append({'method':name,'label':names[name],'selected_lambda':lam,'train_correct':tr['correct'],
                 'validation_correct':va['correct'],'validation_CE':va['mean_CE'],'validation_NDU':va['terminal_NDU'],
                 'theta_norm_F':norm,'historical_test':q})
summary={'schema':'hepta.wsp.analytic-margin-projection.public.r1','status':'COMPLETED_WITH_NATIVE_PLANNER_REFUSAL',
    'question':'Same-support TRAIN-only analytic target replacement, compared with frozen historical fit families.',
    'historical_test_exposed':True,'development_historically_exposed':True,'new_blind_test':False,'production_adoption':False,
    'same_support':[161,10],'actual_parameter_words':69230,'full_checkpoint_tensors':13,'unchanged_other_tensors':11,
    'families':rows,'all_new_grid_results':{k:[{f:v[f] for f in ['lambda','backward_error','theta_norm_F','expanded_increment_norm_F','materialization_max_abs_logit_error','train','validation']} for v in family['rows']] for k,family in fit['families'].items()},
    'paired_historical':test['paired'],'target_diagnostics':fit['diagnostics'],
    'work':{'new_candidate_fits':8,'fits_per_new_family':4,'new_gradient_calls':0,'native_copy_calls':80,
            'actual_native_planning_calls':1,'native_planning_successes':0,'development_full_forwards':9,'historical_full_forwards':6,
            'historical_feature_passes':1,'fit_wall_seconds':fit['wall_seconds'],'fit_cpu_seconds':fit['cpu_seconds'],
            'historical_wall_seconds':test['wall_seconds'],'historical_cpu_seconds':test['cpu_seconds'],
            'native_attempt_wall_seconds':native['wall_seconds'],'native_attempt_cpu_seconds':native['cpu_seconds'],
            'dense_MAC_charge_per_new_family':protocol['fit_dense_MAC_conservative_charge_per_family'],
            'dense_MAC_cap_per_family':2000000000,'old_gradient_MAC_charge_per_family':1661520000,
            'same_budget_ceiling_not_equal_actual_compute':True,'CPU_only_local_one_BLAS_thread':True,
            'in_this_experiment_remote_allocation_attempts':0},
    'native_planning':{'shape':[161,10],'loan_count':6,'view_bytes':[v[2] for v in native_protocol['views']],
        'A_scale':native_protocol['A_scale'],'B_scale':native_protocol['B_scale'],'expected_status':native_protocol['expected_return'],
        'actual_status':native['returned'],'full_owner_match':native['full_owner_reference_match'],'output_unchanged':native['output_unchanged'],
        'read_owners_unchanged':native['read_owners_unchanged'],'original_zero_TRAIN_columns':native_protocol['original_zero_TRAIN_columns'],
        'minimum_pivot':65536,'native_retry_count':0,'FP64_alignment_executed':False},
    'source_sha256':{k:sha(ROOT/k) for k in ['analytic_projection.py','native_selected.py','METHOD_ZH.md','make_report.py']},
    'fit_protocol_sha256':sha(ROOT/'FIT_PROTOCOL.private.json'),'frozen_selection_sha256':sha(ROOT/'fit_r1/FROZEN_SELECTION.private.json'),
    'native_protocol_sha256':sha(ROOT/'NATIVE_PROTOCOL.private.json'),
    'primary_private_receipts_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [ROOT/'fit_r1/RESULT.private.json',ROOT/'eval_r1/RESULT.private.json',ROOT/'native_run_r1/RESULT.private.json']}}
with (ROOT/'RESULT.public.json').open('x') as f:json.dump(summary,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
table='\n'.join('| %s | %d/1000 | %d/495 | %d/3498（%.4f%%） | %.6f | %.6f |'%(r['label'],r['train_correct'],r['validation_correct'],r['historical_test']['correct'],100*r['historical_test']['accuracy'],r['historical_test']['mean_CE'],r['historical_test']['terminal_NDU']) for r in rows)
families='\n'.join('| %s | %.8g | %d | %.6f | %.6f |'%(names[name],r['lambda'],r['validation']['correct'],r['validation']['mean_CE'],r['validation']['terminal_NDU']) for name,items in fit['families'].items() for r in items['rows'])
report=f'''# HCSN 同支持集解析间隔投影：真实权重改进与原生规划拒绝

## 结论

新增解析间隔投影在原 161×10 独立增量支持集上，把已曝光历史测试的正确数从原 Direct 的 2987 提高到 3227，准确率从 85.3917% 提高到 92.2527%。类别均衡变体为 3228/3498。两者仍低于原 CE 的 3353 和原 NDU 的 3354；本实验未闭合“解析编辑替代最佳训练”的质量差距。

全部八个新候选均以真实 F64 HIA 内核写出完整模型，再重载并执行原始特征与前向。原生写入链成功；一次完整 161×10 Q28 HIA 规划尝试按原门槛返回 pivot 拒绝，输出不变。不能把 Python 解析解加 HIA 参数复制称为 HIA 原生规划成功，也不能把离线候选选择称为生产 owner/CAS。

## 方法与可检验假设

原 Direct 用固定平滑目标：真类概率 0.9、九个错类各 0.1/9，再做居中 logits 的岭回归。选中解的缩放后向误差为 1.90e-17，故数值求解未收敛不足以解释其质量差距。固定目标要求同类样本趋于同一错类分数形状，有限仿射修正必须同时抵消父模型已有的非线性模板结构。本实验检验目标形状的影响，没有将它先验认定为全部原因。

新目标是每个 TRAIN 原分数 s 到凸集合 t_y-t_j>=log81 的欧氏投影。先按错类分数降序排列，活动集合 A 满足

\\[
u=\\frac{{s_y+\\sum_{{j\\in A}}(s_j+\\gamma)}}{{1+|A|}},\\quad
t_y=u,\\quad t_j=\\min(s_j,u-\\gamma),\\quad\\gamma=\\log81.
\\]

活动集合通过排序后的有限扫描确定，R=t-s 为拟合残差。它保持已满足间隔的原分数；其余只改动必要分量。约束足以保证投影后的真类概率至少 0.9，但学习到的有限支持仿射增量并不保证在每个样本精确实现该目标。所有 1000 行均验证了投影 KKT 条件；最大 stationarity 和零行和误差均为 7.11e-14，257 行原已满足间隔。目标平均平方增量由 468.6413 降至 9.4635。这是目标定义的几何量，不是实际模型损失或泛化保证。

两个预先固定的家族分别是普通投影岭回归、相同投影的类别均衡岭回归。后者权重为 1000/(10×TRAIN 类计数)，不读取 VAL 类计数拟合。保持原 TRAIN1000/VAL495 划分、TRAIN 标准化、特征生成器、430 探测器映射和原四个 lambda。每个家族只有四次候选拟合，零梯度、零 IRLS、零目标迭代、零 confidence 尺度搜索。两个家族独立报告，不按测试结果挑选赢家。

## 实际结果

| 方法 | TRAIN | VAL | 历史 TEST | TEST CE（低优） | TEST NDU（高优） |
|---|---:|---:|---:|---:|---:|
{table}

两个新家族均由 VAL 选中 lambda=2^-12。保留原规则：正确数不低于父模型，实际 terminal NDU 至少提高 1e-8，再最大化 NDU，同分取更大 lambda。原开发集也有历史曝光，不能据此宣称新的独立总体估计。

| 新家族 | lambda | VAL 正确数 | VAL CE | VAL NDU |
|---|---:|---:|---:|---:|
{families}

普通投影相对原 Direct 修复 349 个历史错例、引入 109 个回归，净增 240；相对父模型修复 365、回归 47。相对原 CE 修复 76、回归 202，仍净少 126。类别均衡相对普通投影只多一个历史正确样本，且历史 NDU 略差，不能宣称类别均衡稳定优于普通投影。目标形状的有限受控改变显著缩小 Direct 差距，仍未等同于优化实际 CE/NDU。

## 权重物化与原生规划证据

每个候选修改实际 mixed_W 的 68,800 个 F64 字和 mixed_b 的 430 个字，原生分块共十次调用。八候选合计 80 次成功调用；全 13 tensor 工件重载逐字核对，其他 11 tensor 保持一致。真实前向与类共享仿射表达式的最大误差不超过 4.69e-13，预定门槛为 1e-10。原工件始终只读，没有调用生产发布接口。

完整规划器 ABI 是六个 loan，不是旧小维度入口的四个：65536、38792、12880、65536、51672、12880 字节，单 view 均不超过现有 64KiB。选中真实 TRAIN 的正常矩阵和 RHS 先固定独立 2 次幂缩放与最近偶数量化，本例 A_scale=2、B_scale=1。独立稠密整数参考在调用前冻结预期状态 5；唯一一次实际 HIA 调用也返回 ABI=0、Core=5，六个完整 owner 与参考一致，三个只读 owner 和完整输出 owner 不变，scratch 的已写部分与参考一致。

拒绝具有明确数值原因：标准化 TRAIN 的第 2、3 列（从零计数）恒为零，正常矩阵对应独立对角就是 lambda=2^-12。A/2 量化后该 pivot 为 32768，而原内核要求至少 65536。这个实际输入与既有数值契约不兼容；没有放宽 pivot、调整 lambda 或重试。此次没有原生解，因此没有执行 FP64 解对齐及原生规划解的全模型物化。80 次复制成功不补足这一规划缺口。

下一项可独立审查的工作是保持原目标的对角合同变换 A'=DAD、B'=DB、theta=Dz，并精确保留变换后的正则度量；它可能处理零列造成的幅度问题，但尚未执行，不能提前认定通过其他 pivot、范围与残差 gate。将非正交变换后正则重新写成 lambda I 会改变研究问题。

## 成本、公平性和证据边界

原比较与新比较均是每族四个候选、20 亿主要稠密乘加上限。新家族每族保守调度计费 79,684,052，原 CE/NDU 每族记录 1,661,520,000；这是同上限而非相同实际计算消耗，且正则目标本身不同。完整物化、验证和文件成本单独计时。原规范没有硬参数半径，不应将 lambda 当成硬半径。

本轮拟合总 wall {fit['wall_seconds']:.6f} 秒、CPU {fit['cpu_seconds']:.6f} 秒；历史六模型回放 wall {test['wall_seconds']:.6f} 秒、CPU {test['cpu_seconds']:.6f} 秒；规划尝试整体 wall {native['wall_seconds']:.6f} 秒。运行使用本地单 BLAS 线程 CPU，此次没有远端资源分配尝试，没有消耗长期 GPU 训练。时间包括本脚本记录范围，不能据此宣称总体研究端到端成本或通用倍速。

本轮新增八次解析拟合、九个开发集完整前向、六个历史测试完整前向、80 次原生复制和一次真实规划拒绝。旧 CE/NDU 权重来自已冻结原实验；本轮重放其质量，没有重复训练，也没有把它们的历史提升重新归功给本轮。3498 行 TEST 在项目历史已曝光；本轮仅在新候选选择冻结后读取，没有测试后重新选择。该结果是 HCSN PenDigits 研究证据，不是 Pocket4 Laya、未见分布或交易收益证据，不是 GPT 自主发现未知电路的证明。

主证据是冻结的 fit 协议、选择清单、八个完整权重工件、native 前后完整 owner、逐候选前向质量和历史回放收据；它们留在私有证据包。本公开摘要不含模型权重、逐样本预测或实际私有路径。源代码及公开 JSON 提供协议与收据 SHA256，便于核验。
'''
with (ROOT/'REPORT.public.zh.md').open('x') as f:f.write(report)
print(json.dumps({'public_report_bytes':(ROOT/'REPORT.public.zh.md').stat().st_size,'public_result_bytes':(ROOT/'RESULT.public.json').stat().st_size,'old_theta_norms':norms,'new_fits':8,'new_diagnostic_fits':0,'new_diagnostic_model_forwards':0},sort_keys=True))
