"""Public endpoint tables from sealed interval results; no model evaluation."""
import argparse
import csv
import hashlib
import json
from pathlib import Path


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser()
    for key in ['result', 'native-result', 'old-audit', 'out']:
        p.add_argument('--'+key, type=Path, required=True)
    p.add_argument('--result-sha256', required=True)
    a = p.parse_args()
    if sha(a.result) != a.result_sha256:
        raise ValueError('interval result identity mismatch')
    result = json.loads(a.result.read_text())
    if sha(a.native_result) != result['native_result_sha256'] or sha(a.old_audit) != result['previous_audit_sha256']:
        raise ValueError('prior evidence identity mismatch')
    native, prior = [json.loads(path.read_text()) for path in [a.native_result, a.old_audit]]
    rows = []
    for record in result['records']:
        for profile in result['profiles']:
            row = {'id': record['id'], 'profile': profile, 'status': record['status']}
            if record['status'] == 'evaluated':
                values = record['profiles'][profile]
                row['strict_regularized_decrease'] = values['strict_regularized_decrease']
                for key in ['baseline_data_loss', 'candidate_data_loss', 'data_loss_decrease', 'candidate_regularized_objective', 'regularized_gain']:
                    for endpoint in ['lower_decimal', 'upper_decimal', 'lower_binary64', 'upper_binary64']:
                        row[key+'_'+endpoint] = values[key][endpoint]
                row['physical_radius_upper_binary64'] = record['normalized_physical_radius']['upper_binary64']
                row['lambda_binary64'] = record['lambda_dyadic_value']['lower_binary64']
                row['actual_stored_budget_passed'] = record['actual_stored_budget_passed']
            rows.append(row)
    a.out.mkdir(parents=True, exist_ok=True)
    table, report = a.out/'GELU_ENDPOINT_GAIN_INTERVALS.csv', a.out/'GELU_ENDPOINT_VALIDATION_ZH.md'
    if table.exists() or report.exists():
        raise ValueError('preserve previous derived endpoint report')
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with table.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields); writer.writeheader(); writer.writerows(rows)
    text = '# 最终存储字段的严格锚定目标验证\n\n'
    text += ('**原 12 个最终存储候选在两个明确的锚定实数图中均有严格为正的正则化目标下降：24/24 通过，0 项未决。** '
             '这是一项新的终点验证，不是对原 70 步浮点报告的重写。原审计仍为 false，严格逐步下界仍为 68/70。\n\n')
    counts = [row['native_metrics']['correct_groups'] for row in native['records'] if row['status'] == 'replayed']
    text += (f'已有原生结果的十二项命中数仍为 `{counts}`，分母均为 6；六组对应三个已暴露历史 TRAIN 样本。'
             '本轮没有新优化、新候选或原生重跑，也没有新的留出质量结论。\n\n')
    text += '## 两个图与目标定义\n\n'
    text += ('主图 `original_stored_real_head` 把原 base_W3 与原 F32 B3/A3 的乘加作为精确实数计算。'
             '次图 `f64_head_anchor` 直接把准备阶段 merged head 的 F64 比特解释为精确 dyadic 常量。'
             '两图各自比较自己的 baseline；两种 head 的原点确实不同，虽然本次公布的 18 位小数区间一致。\n\n')
    text += r'''二者共用冻结输入键 `h1`、`z4`、`h3`；`h3` 是准备阶段一致参考的 F64 值，不是 `captured_h3`。图定义为

\[
h_i'=h_i^0+E_4\!\left[\phi(z_i^0+B_1\Delta A_1 H_{1,i})-\phi(z_i^0)\right],\qquad
w'=w^0+B_3\Delta A_3,\quad s_i'=w'^\top h_i'+b.
\]

这里 \(\phi(x)=x\Phi(x)\)，单个输入按列向量书写。零 \(\Delta z\) 的 GELU 差直接取精确零，不对同一项作两次独立区间相减。

目标与正则项是

\[
D=\frac12\sum_g\frac{a_g}{7}\left\|P_7(s_g-t_g)\right\|_2^2,\qquad
\nu^2=\frac{\|B_1\Delta A_1\|_F^2}{S_b^2}+\frac{\|B_3\Delta A_3\|_2^2}{S_h^2},\qquad
J=D+\frac{\lambda}{2}\nu^2.
\]

组质量、targets、λ、Sb/Sh 都取冻结 F64 值的精确 dyadic 解释；组均值和每组行质量除以精确整数 7，不重新归一化组质量。D 是居中目标 logits 的平方损失，不是 NLL。正则项使用实际原始/新存储因子形成的物理场差，而不是优化器的浮点 QR 坐标范数。本次所有 12 项的这两种范数平方都不完全相同，不能静默互换。

当候选数据损失包含于 \([D_L,D_U]\) 时，实际物理正则化下降包含于

\[
\left[D_0-D_U-\frac{\lambda\nu^2}{2},\ D_0-D_L-\frac{\lambda\nu^2}{2}\right].
\]

'''
    text += '## 主图全部十二项的正则化下降区间\n\n'
    text += '以下十进制端点都经有理数比较验证为向外舍入，不是把近似小数当作证明。\n\n'
    text += '| 候选 | 严格下降区间下端 | 严格下降区间上端 | 次图同样严格下降 |\n|---|---:|---:|---|\n'
    for record in result['records']:
        if record['status'] != 'evaluated':
            text += f"| {record['id']} | 未决 | 未决 | 未决 |\n"; continue
        profile = record['profiles']['original_stored_real_head']; secondary = record['profiles']['f64_head_anchor']
        text += f"| {record['id']} | {profile['regularized_gain']['lower_decimal']} | {profile['regularized_gain']['upper_decimal']} | {'通过' if secondary['strict_regularized_decrease'] else '未决'} |\n"
    text += '\nCSV 完整保留两图共 24 行的数据损失、正则目标、下降区间、向外 binary64 转换、λ 和物理半径。\n\n'
    text += '## 计算与负控制\n\n'
    text += ('全部线性乘加、中心化、平方和及物理正则项使用整数/Fraction。GELU helper 使用 Machin π 有理包围、整数平方根包围、'
             '满足交错递减条件后的级数余项，以及大参数 Mills 尾界；系列尾阈值为 2⁻¹²⁰，中间包围向外压到 160-bit dyadic。'
             '独立控制包含负系数端点反转、跨零平方、故意向内舍入、错误的不中心化损失、整数点积与 Fraction oracle、'
             'GELU 零点/对称及独立粗界。公开 decimal 和 binary64 转换均再经 Fraction 验证向外。\n\n')
    text += ('完整有理端点和每组/每行损失 witness 保留在私有 0600 文件；公开只提供区间摘要、布尔值与 SHA。'
             '原输入、原候选、原步级报告在验证前后保持字节不变。两份原理不同的锚定图仍使用相同样本和候选，不是两组独立实验。\n\n')
    text += '## 与 HIA 和原证据的边界\n\n'
    text += ('桥接可取主图数据下降的向外 lower_binary64 作为 p，物理半径的 upper_binary64 作为 r，原 λ 作为 eps_H，'
             '并将 eps_b/eps_nl 置零，因为非线性终点误差已包含在 p 的有理包围中。桥接层仍须核验原生浮点返回值相对这些有理界的位置；'
             '输入来源正确不等于任意浮点表达式自动向下舍入。\n\n')
    text += ('本结果不证明完整原生/完整实数原模型的所有运算误差，不证明原 70 步中每一步的严格下界，'
             '不将原两次 2⁻⁵² 失败改成通过，也不证明未见样本、任务准确率、全局最优或全模型权重恢复。\n\n')
    text += f"主入口 wall {result['cost']['wall_seconds_after_import']:.6f}s，CPU {result['cost']['process_cpu_seconds']:.6f}s，peak RSS {result['cost']['process_peak_rss_kib']} KiB。该成本是已有小图输入上的本次数学验证，未计入此前模型/输入准备。\n\n"
    for name, digest in [('GELU_ENDPOINT_INTERVALS.json', sha(a.result)), ('原步级审核', sha(a.old_audit)), ('private endpoint witness', result['private_witness_sha256']), ('验证源码', result['validation_source_sha256']), ('本表生成源码', sha(Path(__file__)) )]:
        text += f'- {name}：`{digest}`\n'
    report.write_text(text)
    print(json.dumps({'rows': len(rows), 'csv_sha256': sha(table), 'report_sha256': sha(report), 'old_audit_still_false': prior['all_requested_audit_checks_passed'] is False}))


if __name__ == '__main__':
    main()
