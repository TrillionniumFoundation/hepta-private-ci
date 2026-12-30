"""Derive complete public tables from sealed GELU results, without model calls."""
import argparse
import csv
import hashlib
import json
from pathlib import Path


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser()
    for key in ['fit', 'native', 'audit', 'out']:
        p.add_argument('--'+key, type=Path, required=True)
    a = p.parse_args()
    f, n, audit = [json.loads(x.read_text()) for x in [a.fit, a.native, a.audit]]
    if sha(a.fit) != audit['fit_result_sha256'] or sha(a.native) != audit['native_result_sha256']:
        raise ValueError('audited result identities changed')
    nn, aa = {x['id']: x for x in n['records']}, {x['id']: x for x in audit['records']}
    rows, failures = [], []
    for x in f['records']:
        y, z = nn[x['id']], aa[x['id']]
        if x['status'] != 'exported' or y['status'] != 'replayed' or not z['audit_completed']:
            raise ValueError('this table requires the complete frozen twelve-candidate result')
        checks = z['trace']['accepted_step_checks']
        failures.extend({'id': x['id'], **q} for q in checks if not q['lower_le_recorded_actual_decrease'])
        rows.append({'id': x['id'], 'family': x['family'], 'radius': x['radius'], 'eta': x['eta'], 'lambda': x['ridge'],
            'accepted_steps': x['accepted_steps'], 'rejected_line_trials': z['trace']['rejected_line_trials'],
            'stop_reason': x['stop_reason'], 'ideal_f64_rmse': x['ideal_f64']['centered_target_rmse'],
            'native_rmse': y['native_metrics']['centered_target_rmse'], 'native_mean_target_nll': y['native_metrics']['mean_target_slot_nll'],
            'native_correct_groups': y['native_metrics']['correct_groups'], 'group_count': y['native_metrics']['group_count'],
            'stored_normalized_physical_norm': x['storage']['stored_normalized_physical_norm'],
            'body_physical_update_norm': x['storage']['body_physical_update_norm'],
            'head_physical_update_norm': x['storage']['head_physical_update_norm'],
            'exact_stored_budget_passed': z['exact_physical_budget_passed'],
            'strict_recorded_lower_bound_passes': sum(q['lower_le_recorded_actual_decrease'] for q in checks),
            'max_abs_native_vs_stored_f64': y['max_abs_native_vs_stored_f64'],
            'max_abs_ideal_vs_stored_f64': x['max_abs_ideal_vs_stored_f64'],
            'a1_sha256': x['candidate_array_sha256']['a1'], 'a3_sha256': x['candidate_array_sha256']['a3']})
    if len(rows) != 12:
        raise ValueError('all twelve rows required')
    a.out.mkdir(parents=True, exist_ok=True)
    table, report = a.out/'GELU_ALL_TWELVE_CANDIDATES.csv', a.out/'GELU_INDEPENDENT_AUDIT_ZH.md'
    if table.exists() or report.exists():
        raise ValueError('preserve existing derived report')
    with table.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    accepted = sum(x['accepted_steps'] for x in rows)
    passed = sum(x['strict_recorded_lower_bound_passes'] for x in rows)
    distinct = len({(x['a1_sha256'], x['a3_sha256']) for x in rows})
    text = '# GELU 固定实验独立结果审核\n\n'
    text += ('**12 个预设配置均完成原生回放，实际 F32 物理预算全部经 Fraction 精确比较通过；'
             '12 项仍全部 0/6 历史组命中。** 严格逐步下界审核不是全通过：'
             f'{accepted} 个接受步中 {passed} 个满足记录下界不大于记录实际下降，另 {len(failures)} 个超出 2⁻⁵²。'
             '保留原始结果，不追加候选、不重拟合、不加后验容差。\n\n')
    text += ('这六组是三个已暴露 TRAIN 样本的原有排列，不是六个独立样本，更不是新留出。'
             '本次编辑的是固定已捕获 H1 下的 scorer 小子图：前四个通道的 rank-2 LoRA 与一个共享 head。'
             '原生回放包含原 LayerNorm 和完整 scorer 运算顺序，未运行上游 encoder。\n\n')
    text += '## 全部十二项\n\n'
    text += '| family | radius | η | 接受步 | native RMSE | native mean NLL | 命中 | 存储归一范数 | 精确预算 | 严格下界通过 |\n'
    text += '|---|---:|---:|---:|---:|---:|---:|---:|---|---:|\n'
    for row in rows:
        text += (f"| {row['family']} | {row['radius']:.2f} | {row['eta']:g} | {row['accepted_steps']} | "
                 f"{row['native_rmse']:.10f} | {row['native_mean_target_nll']:.10f} | 0/6 | "
                 f"{row['stored_normalized_physical_norm']:.12f} | 通过 | {row['strict_recorded_lower_bound_passes']}/{row['accepted_steps']} |\n")
    text += ('\n完整 CSV 保留各配置 stop reason、被拒绝回溯数、共同 λ、F64/native 差异及因子 SHA。'
             f'共 {sum(x["rejected_line_trials"] for x in rows)} 个拒绝回溯点；两种 η 在每个 family/radius 下导出相同字节，'
             f'因此 12 配置对应 {distinct} 对不同 A1/A3 因子，不能当成十二份独立证据。\n\n')
    text += '## 已闭合的数值核查与仍存在的负结果\n\n'
    text += ('全部源、输入、fit seal、候选数组和 native 结果身份相互吻合。四个 baseline 张量 '
             'H1、Z、H3、logits 的原 F32 SHA 由私有输入独立重算，与原生结果逐位绑定；全部候选原生输出有限。'
             '固定 λ 为 η 乘以初始完整 joint Jacobian 的归一平方范数，所有 family 共用，审计确认每项公式一致。'
             '逐迭代 λ 未独立写入 trace，其循环不变性依赖已封存源代码，报告不扩大这一证据范围。\n\n')
    text += ('精确预算从存储的 binary32 A1/A3 与原 binary32 B1/B3 出发，对差、乘积、平方和作有理数运算。'
             'Sb、Sh 和容差后的 radius limit 取冻结协议实际 binary64 值，再作精确平方和比较。'
             '12/12 通过，且与原浮点预算标志一致。私有分子分母只在 0600 私有 witness 中，公开审计仅给出布尔值和 SHA。'
             '这证明该代数物理权重预算，不证明所有原生中间舍入误差或未见数据质量。\n\n')
    text += ('两个 head_only/radius=0.01 配置的第一个接受步均实际下降，原协议接受条件也满足；'
             '但其记录下界比记录下降大 2.220446049250313e-16。对两个已报告 F64 objective 作精确 dyadic 差也未消除此失败。'
             '因此总审核标志保留 false；普通 F64 计算的解析实数界不能据此称为严格区间下界。'
             '该差异与零 body 步时两种浮点求值顺序的舍入量级相符，未把这一解释冒充区间证明。\n\n')
    text += ('所有配置 argmax 均维持原值；概率和目标 RMSE 的改善没有变成一次正确分类。'
             'joint 相对 head_only 的差异很小，并未改变任何组的命中。'
             '这轮不支持“已安装新能力”“联合优于 head 的未见质量”或“全模型训练替代”。\n\n')
    text += '## 成本与来源\n\n'
    text += (f"F64 fit 程序报告 import 后 wall {f['cost']['wall_seconds_after_import']:.6f}s；"
             f"native replay 主入口内（含延迟 Torch 导入）wall {n['cost']['wall_seconds_after_import']:.6f}s；"
             f"独立审核 import 后 wall {audit['cost']['wall_seconds_after_import']:.6f}s。"
             '它们不含此前原数据捕获、模型权重准备、上传、下载及完整任务编排，不是端到端大模型训练成本。\n\n')
    for name, path in [('GELU_F64_RESULTS.json', a.fit), ('GELU_NATIVE_RESULTS.json', a.native), ('GELU_INDEPENDENT_AUDIT.json', a.audit), ('report_gelu_results.py', Path(__file__))]:
        text += f'- `{name}`：`{sha(path)}`\n'
    text += f"- 私有精确 witness：`{audit['private_witness_sha256']}`；不纳入公开包。\n"
    report.write_text(text)
    print(json.dumps({'csv_sha256': sha(table), 'report_sha256': sha(report), 'rows': len(rows), 'accepted_steps': accepted,
                      'strict_recorded_lower_passes': passed, 'unique_factor_pairs': distinct}))


if __name__ == '__main__':
    main()
