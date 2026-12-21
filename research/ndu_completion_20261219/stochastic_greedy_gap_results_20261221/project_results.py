"""Public projection of the fixed saved gap analysis; no model or analysis rerun."""
import csv
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path('/workspace/scratch/282018167c22')
RUN = ROOT / 'stochastic_greedy_gap_run_20261221'
EXECUTION = ROOT / 'stochastic_greedy_gap_execution_20261221'
OUTPUT = ROOT / 'hepta-private-ci/research/ndu_completion_20261219/stochastic_greedy_gap_results_20261221'
RUN_SHA = 'd6586f5e537a5cca3a5e29bc760acbe6d2966af9c5a2917818ab2734746b2c3b'
EXECUTION_SHA = 'a9436c7c283c71d99182848e25ac805549e3b1b262fadced5794ccd85be592d6'


def identity(path):
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def closed(folder, expected):
    assert identity(folder / 'MANIFEST.json')['sha256'] == expected
    manifest = json.loads((folder / 'MANIFEST.json').read_text())
    actual = {p.relative_to(folder).as_posix(): identity(p) for p in sorted(folder.rglob('*'))
              if p.is_file() and p != folder / 'MANIFEST.json'}
    assert actual == manifest
    return manifest


def save(name, value):
    with (OUTPUT / name).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n')


def table(name, rows):
    fields = list(rows[0])
    assert all(list(row) == fields for row in rows)
    with (OUTPUT / name).open('x', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def main():
    before = dict(run=closed(RUN, RUN_SHA), execution=closed(EXECUTION, EXECUTION_SHA))
    result = json.loads((RUN / 'RESULT.json').read_text())
    receipt = json.loads((EXECUTION / 'EXIT_RECEIPT.json').read_text())
    assert result['passed'] is True and result['exit_code'] == receipt['actual_exit_code'] == 0
    assert all(receipt[k] is True for k in ('output_complete', 'output_durable', 'exit_confirmed'))
    policies = json.loads((RUN / 'policy_bounds.json').read_text())
    comparisons = json.loads((RUN / 'comparison_bounds.json').read_text())
    assert len(policies) == 12 and len(comparisons) == 16
    OUTPUT.mkdir(exist_ok=False)
    policy_rows, metric_rows, comparison_rows = [], [], []
    for row in policies:
        item = dict(seed=row['seed'], policy=row['policy'])
        item.update({'tv_' + k: v for k, v in row['tv'].items()})
        item.update({k: row[k] for k in ('max_mass_residual', 'max_support_excess', 'max_tv_leak_difference')})
        policy_rows.append(item)
        for metric, values in row['metrics'].items():
            entry = dict(seed=row['seed'], policy=row['policy'], metric=metric)
            for part in ('delta', 'bound'):
                entry.update({part + '_' + k: v for k, v in values[part].items()})
            entry['maximum_numeric_excess'] = values['maximum_numeric_excess']
            metric_rows.append(entry)
    for row in comparisons:
        entry = dict(seed=row['seed'], comparator=row['comparator'])
        for part in ('delta_stochastic', 'delta_greedy', 'radius', 'lower', 'upper'):
            entry.update({part + '_' + k: v for k, v in row[part].items()})
        comparison_rows.append(entry)
    counts = dict(tv_policies=table('tv_policies.csv', policy_rows),
                  metric_bounds=table('metric_bounds.csv', metric_rows),
                  comparison_bounds=table('comparison_bounds.csv', comparison_rows))
    assert counts == dict(tv_policies=12, metric_bounds=60, comparison_bounds=16)
    pooled = [r for r in comparisons if r['seed'] == 'pooled']
    assert len(pooled) == 4
    summary = dict(schema='hepta.stochastic-greedy-gap.public-results.v1',
        source_publication=result['source_publication'], source_freeze_sha256=result['source_freeze_sha256'],
        raw_run_manifest=identity(RUN / 'MANIFEST.json'), raw_execution_manifest=identity(EXECUTION / 'MANIFEST.json'),
        actual_exit=receipt, table_rows=counts, policy_count=12, law_batches=72,
        distinct_development_inputs=359, bounded_metric_pairs=21540, pooled_comparisons=pooled,
        maximum_mass_residual=max(r['max_mass_residual'] for r in policies),
        maximum_tv_leak_difference=max(r['max_tv_leak_difference'] for r in policies),
        all_four_pooled_lower_means_negative=all(r['lower']['mean'] < 0 for r in pooled),
        posthoc=True, target_blind_claimed=False, new_holdout_claimed=False,
        model_executed=False, new_training=False, deployment_modes_selected=False,
        elapsed_times_are_not_inference_latency=True)
    save('SUMMARY.json', summary)
    for source, name in [(RUN / 'RESULT.json', 'ANALYSIS_RESULT.json'),
        (RUN / 'MANIFEST.json', 'RAW_RUN_MANIFEST.json'),
        (EXECUTION / 'MANIFEST.json', 'RAW_EXECUTION_MANIFEST.json'),
        (EXECUTION / 'EXIT_RECEIPT.json', 'ACTUAL_EXIT_RECEIPT.json')]:
        shutil.copyfile(source, OUTPUT / name)
    lines = ['# 随机训练目标与贪心部署目标的差界诊断', '',
        '固定源码预先发布后唯一执行实际退出 0：12 个动态策略、72 批完整概率律、359 个重复使用的开发验证输入，检查 21,540 个指标对。主程序 1.631758470 秒、外层 Popen 等待 1.870507338 秒；这些是保存结果分析时间。', '',
        '## 数学结论与实际比较', '',
        '同一生成器、费用、菜单与终端回报下，随机完整历史律 P 与贪心完整历史律 Q 满足 |E_P R − E_Q R| ≤ span(R) TV(P,Q)。沿所有控制动作（含显式 STOP）匹配贪心选择的事件 A，有 TV(P,Q)=1−P(A)。本例完整 320 叶保留路线和 token 历史，支持该等式；合并为终端输出后一般只能保留不等式。仿射回报的 span 为 1.04208。', '',
        '比较两组不同参数时，先分别界定各自随机到贪心的偏差，再将两个半径相加。因此 ΔJ_greedy 位于 ΔJ_stochastic ± radius。表中三 seed 对每个输入先平均再配对，四个比较全部保留。', '',
        '| joint 减去 | 随机 ΔJ | 贪心 ΔJ | 平均半径 | 平均下界 | 平均上界 | 逐输入下界正 / 上界负 |',
        '|---|---:|---:|---:|---:|---:|---:|']
    for row in pooled:
        values = [row[p]['mean'] for p in ('delta_stochastic','delta_greedy','radius','lower','upper')]
        lines.append('| ' + row['comparator'] + ' | ' + ' | '.join(format(x, '.12f') for x in values)
                     + f" | {row['lower']['positive']} / {row['upper']['negative']} |")
    lines += ['', 'joint 相对 generator_only 的随机平均增益约 0.000191，贪心平均差约 −0.00009266，通用差界平均半径约 0.05340。四个 pooled 比较的平均下界都为负，所以这组界不足以推出总体贪心改善。界较保守与实际贪心比较有正有负两件事同时成立；不能将未证明改善解读为证明全部策略无效。', '',
        '解析三动作反例也完整保留：回报 (1, 0.9, 0)，随机概率从 (0.4, 0.35, 0.25) 变为 (0.39, 0.4, 0.21)，随机回报从 143/200 升到 3/4，而贪心回报从 1 降到 9/10。随机目标上升本身不保证改变部署规则后仍上升。', '',
        '## 实验解释', '',
        '这是看到原联合评估结果后开展的明确事后诊断。读取的是已保存概率律与含既有标签的评分数组；没有重新运行模型、重新打开原目标文件、更新参数、重新评分或选择模式。原 359 条验证数据此前已经使用，不能作为新留出集。', '',
        '所有数值比较使用预声明 2e−12 容差和浮点概率归一化；最大概率质量残差与 TV 等式残差在 SUMMARY.json 中完整记录。这是有限 F64 数值核对，数学证明来自独立推导，不能把有限断言视为覆盖所有模型的形式化证明。', '',
        '当前差界针对固定有限菜单和仿射终端 NDU。一般递归效用、神经 critic 校准、单轨迹训练方差、真实四模态数据及原生推理速度仍需各自研究。后续训练必须先固定实际部署模式与费用，保留完整路径导数和抽样 score，并分别报告随机及贪心质量。', '',
        '## 可核验来源', '',
        f"- 科学源码：[固定 commit {result['source_publication']}](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/{result['source_publication']}/research/ndu_completion_20261219/stochastic_greedy_gap_20261221)。",
        '- `ACTUAL_EXIT_RECEIPT.json` 绑定实际 Popen 退出与保存的工具最终回包；两个 RAW_MANIFEST 给出全部原件身份。',
        '- `tv_policies.csv` 12 行、`metric_bounds.csv` 60 行、`comparison_bounds.csv` 16 行，包含全部 seed、五种指标和所有比较。', '']
    with (OUTPUT / 'RESULTS_ZH.md').open('x', encoding='utf-8') as stream:
        stream.write('\n'.join(lines))
    shutil.copyfile(Path(__file__), OUTPUT / 'project_results.py')
    assert before == dict(run=closed(RUN, RUN_SHA), execution=closed(EXECUTION, EXECUTION_SHA))
    save('PUBLIC_MANIFEST.json', {p.name: identity(p) for p in sorted(OUTPUT.iterdir()) if p.is_file()})
    print(json.dumps(dict(output=str(OUTPUT), manifest=identity(OUTPUT / 'PUBLIC_MANIFEST.json'), rows=counts)))


if __name__ == '__main__':
    main()
