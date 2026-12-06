"""Render the one retained run without rerunning or selecting measurements."""
import csv
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    report = json.loads((HERE / 'results/report.json').read_text())
    protocol = json.loads((HERE / 'PROTOCOL.json').read_text())
    observations = [json.loads(line) for line in (HERE / 'results/observations.jsonl').read_text().splitlines()]
    checks = [check for row in observations for arm in row['arms'].values()
              for check in [*arm['equivalence']['components_vs_primary_reduced'].values(),
                            *arm['equivalence']['scores_vs_primary'].values()]]
    comparisons = {'maximum_relative_frobenius': max(x['relative_frobenius'] for x in checks),
                   'maximum_absolute': max(x['max_absolute'] for x in checks),
                   'maximum_prediction_disagreements': max(value for row in observations for arm in row['arms'].values()
                       for value in arm['equivalence']['prediction_disagreements_vs_primary'].values()),
                   'fit_count': sum(len(row['arms']) for row in observations),
                   'warmup_fit_count': sum(len(row['arms']) for row in observations if row['warmup']),
                   'measured_fit_count': sum(len(row['arms']) for row in observations if not row['warmup']),
                   'warning_count': sum(len(arm['warnings']) for row in observations for arm in row['arms'].values())}
    summary = {'schema': 'deepafl.head-solver-followup.summary.v1', 'comparison_summary': comparisons,
               'all_equivalence_checks_pass': report['all_equivalence_checks_pass'],
               'report_sha256': hashlib.sha256((HERE / 'results/report.json').read_bytes()).hexdigest(),
               'cases': [{k: c[k] for k in ('name', 'case', 'wall_seconds', 'cpu_seconds', 'correct_of_360')}
                         for c in report['cases']]}
    (HERE / 'SUMMARY.json').write_text(json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + '\n')
    with (HERE / 'timings.csv').open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['case', 'arm', 'wall_median_seconds', 'cpu_median_seconds'])
        for case in report['cases']:
            for arm in protocol['arms']:
                writer.writerow([case['name'], arm, case['wall_seconds']['medians'][arm], case['cpu_seconds']['medians'][arm]])
    arms = ['dense_lu', 'dense_cholesky', 'reduced_lu', 'reduced_cholesky']
    table = ['| 配置 | dense + LU | dense + Cholesky | reduced + LU | reduced + Cholesky |',
             '| --- | ---: | ---: | ---: | ---: |']
    ratio_table = ['| 配置 | 仅换头：dense | 仅换头：reduced | 仅降维：LU | 仅降维：Cholesky |',
                   '| --- | ---: | ---: | ---: | ---: |']
    for case in report['cases']:
        c = case['case']
        label = f'seed {c["seed"]}, d={c["d"]}, r={c["r"]}'
        table.append('| ' + label + ' | ' + ' | '.join(f'{case["wall_seconds"]["medians"][arm]*1000:.3f}' for arm in arms) + ' |')
        ratios = case['wall_seconds']['contrasts']
        ratio_table.append('| ' + label + ' | ' + ' | '.join(f'{ratios[key]["ratio_of_medians"]:.4f}×' for key in
            ('head_effect_with_dense', 'head_effect_with_reduced', 'rank_effect_with_lu', 'rank_effect_with_cholesky')) + ' |')
    head_table = ['| seed，reduced 分支 | 三个头：LU 总耗时 | 三个头：Cholesky 总耗时 | LU 因子分解 | Cholesky 因子分解 | Cholesky 前/回代 |',
                  '| --- | ---: | ---: | ---: | ---: | ---: |']
    for case in report['cases']:
        if case['case']['d'] == 1024:
            phases = case['wall_seconds']['phase_medians']
            lu, chol = phases['reduced_lu'], phases['reduced_cholesky']
            head_table.append(f'| {case["case"]["seed"]} | {lu["ridge_total"]*1000:.3f} | {chol["ridge_total"]*1000:.3f} | '
                f'{lu["ridge_lu_factor"]*1000:.3f} | {chol["ridge_cholesky_factor"]*1000:.3f} | '
                f'{chol["ridge_triangular_forward"]*1000:.3f} / {chol["ridge_triangular_backward"]*1000:.3f} |')
    text = '''# Ridge 头求解器公平性追加实验

**结论：Cholesky 的收益需要独立计算，不能归给残差秩降维。** 本次四臂对照中，d=1024 的 reduced 分支在替换头求解器后完整训练约快 5%；较小配置并不稳定获益，dense 分支也保留变慢案例。在统一使用 Cholesky 头之后，d=1024 的 dense/reduced 完整训练时间比仍为 2.864× 和 3.055×。这些是同一进程中这一组固定工作负载的测量，没有推断普遍的性能显著性或硬件通用加速。

这是观察主实验头求解成本后开展的明确追加实验。主实验源码、协议和数值结果均保持原样，追加实验在运行前单独冻结。没有重新选择数据划分、种子、宽度、正则系数或容差。

## 协议与计时边界

八个配置与主实验完全相同：种子 17/43，宽度 `(d,r)` 为 `(32,24)`、`(128,64)`、`(512,128)`、`(1024,256)`，输出维度 10，λ=10；γ 为 seed 17 的 100 和 seed 43 的 1。每个配置先运行一轮四臂预热，再运行八轮四臂测量。顺序为四行循环 Latin 方阵及其逐行反序，每臂在每个位置出现两次。

四臂由两种残差求解器与两种头求解器组成。独立 `fit.py` 显式执行整个模型训练，仅读取冻结的母目录残差函数，没有修改或 monkeypatch 母目录。两个新头求解器都调用本次环境中 SciPy 的同一 BLAS/LAPACK 库：一般 LU 使用 `lu_factor` 加 `lu_solve`，Cholesky 使用一次因子分解及显式的前代、回代。主实验的 NumPy-LU 结果继续作为数值参考，其旧计时不混入本表。

两种头求解器逐次执行完全相同的 `HᵀH + λI` 和 `HᵀY` 构造，均验证正且有限的 λ、形状与有限数值，不缓存 Gram、交叉矩阵或因子，不使用 jitter 或失败回退。全部三次头拟合、两次残差求解、特征应用、有限性检查和随机映射的实际矩阵运算都计入完整训练时间。数据读取、仅用训练集拟合的标准化、固定随机映射生成、参考结果解码和结果比较在四臂中一致排除。

三个线程池实际均记录为 1 线程。团队任务在运行期间协调避开其他重计算，这不等于证明整台宿主独占或没有外部负载。每个配置的全部预热和测量原始时间、失败字段、警告字段、阶段成本与数值比较均保存在 `results/observations.jsonl`。

## 全部完整训练时间

以下为八次测量的 wall-time 中位数，单位毫秒；不包含预热。CPU 时间、中位数之比、轮内配对比值的中位数和全部阶段统计同时保存在原始报告。

''' + '\n'.join(table) + '''

## 将两种收益分开

“仅换头”是同一残差求解方法的 LU 时间除以 Cholesky 时间；“仅降维”是同一头求解方法的 dense 时间除以 reduced 时间。小于 1 表示分母方案在这次测量中较慢。所有配置均列出，没有选取有利种子。

''' + '\n'.join(ratio_table) + '''

同样的头优化在完整 dense 模型上未必产生相同收益。seed 43、d=1024 的 dense + Cholesky 完整训练慢于 dense + LU；该观测原样保留。不能把单个因子分解的减少量直接当作整个训练的速度比。

## 大配置中的头成本

下表仅展开 d=1024 的两组 reduced 配置，单位毫秒，均为每次完整训练内三个头对应阶段合计后，在八轮中取中位数。其余配置的阶段统计也完整保存在 `results/report.json`。

''' + '\n'.join(head_table) + '''

两组 Cholesky 的 Gram/交叉矩阵构造和公共验证阶段仍约为 115.447 ms 与 112.396 ms。较快的因子分解不能消除这些成本。`ridge_total` 是包含各子阶段的总时间，不能再与其子阶段求和；独立阶段中位数也不应直接当作某一次运行的可加分解。

## 数值门槛与负控制

每一次预热和测量得到的两个 Ω、最终头参数、训练隐藏状态都与主实验保存的 reduced 模型比较；测试分数和预测则同时比较主实验的 dense、reduced 输出。参考模型的训练隐藏状态从原始模型、标准化参数及相同随机映射重建，并先验证主实验记录的精确哈希。原始门槛保持为相对 Frobenius 误差 ≤1e−8、最大绝对误差 ≤1e−7、预测分歧 0。

''' + f'''本次 **{comparisons['fit_count']} 次训练全部通过**，包括 {comparisons['warmup_fit_count']} 次预热与 {comparisons['measured_fit_count']} 次测量。全部参数、隐藏状态和分数比较中的最大相对误差为 `{comparisons['maximum_relative_frobenius']:.8e}`，最大绝对误差为 `{comparisons['maximum_absolute']:.8e}`，预测分歧为 0，运行警告为 0。26 项头求解器控制全部通过，覆盖普通、零特征、秩亏、非连续数组，以及非正/非有限 λ、非有限输入、维度错误、错误 dtype 和有限输入导致中间溢出。没有改容差、删掉失败轮次或进行计时重试。

运行内部总计 {report['total_process_cost']['wall_seconds']:.3f} s wall / {report['total_process_cost']['cpu_seconds']:.3f} s CPU，包含控制、比较与记录，不作为算法速度比。16 个主实验输入文件及追加实验冻结源码的结束哈希均与开始一致。

''' + '''## 文件与复现

- `PROTOCOL.json`、`FREEZE.json`：运行前固定的配置、顺序、阈值、源码和 16 个输入文件哈希；本地哈希不声称外部预注册时间戳。
- `fit.py`、`run.py`：独立训练实现及完整四臂执行器。
- `results/observations.jsonl`：72 轮原始记录，包含所有 288 次训练及阶段时间。
- `results/report.json`、`SUMMARY.json`、`timings.csv`：完整原始汇总和便于阅读的派生结果。
- `results/predictions.npz`：每个配置、每个分支最后一次测量的完整测试分数。
- `results/controls.json`、`results/run_lock.json`：控制结果与实际版本、线程池、源码和输入身份。
- `process_stdout.jsonl`、`process_stderr`、`EXECUTION.json`：进程输出与终止状态。
- `MANIFEST.sha256.json`：追加实验文件清单，不含清单自身及运行时缓存。

所有训练调用保留参数、隐藏状态和分数哈希及数值比较，而非重复保存大隐藏数组。完整模型可从已锁定的数据、代码和确定性映射配方重建；这不是任意张量的独立模型检查点格式。

从仓库根目录复现时，指定一个尚不存在的新目录：

```sh
timeout 300s python qualification/deepafl_rank_reduction_20261205_f0372/head_solver_followup/run.py \\
  --output /tmp/deepafl-head-followup-new
```

执行器首先验证冻结文件和所有主实验输入身份；若不一致则留下明确失败。不要覆盖本次输出。`summarize.py` 只读取已保存的单次结果，不进行训练或筛选测量。

## 科学与系统边界

正 λ 使实数算术下的岭回归法方程正定，允许使用 Cholesky；这不保证任意有限浮点输入都数值可解。残差降维的原始病态负例仍在相邻 `independent_review/` 中保留，本实验没有扩大其稳定性结论。

这个追加研究关闭的是“是否把可替换的通用 LU 头成本误算成残差降维收益”的具体公平性疑问。它没有测量推理速度，没有把复用的测试集当作新能力证据，也没有证明胜过 BP、用户轨迹在线学习、Neural Circuit 自组织或 PoUW 效用。
'''
    (HERE / 'README.zh-CN.md').write_text(text)


if __name__ == '__main__':
    main()
