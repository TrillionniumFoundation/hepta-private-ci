"""Public-only report for immutable raw audit and separate exact dual analysis."""
import argparse
import csv
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
import zipfile
import audit_head_margin as math_audit

AUDIT_SHA = 'bdca032141daace367431f90d80f444ab104edf59e4a7f39cbd5d8c0f5310a08'
REFINEMENT_SHA = '360d7a4b638998e89b9924ee83115ce0f7d20b881a9fe691a4592059df18b042'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def put(path, text):
    content = text.encode('utf-8')
    if path.exists() and path.read_bytes() != content:
        raise ValueError('preserve different prior derived output: '+path.name)
    path.write_bytes(content)


def interval(value):
    return '['+value['lower_decimal']+', '+value['upper_decimal']+']'


def public_check(value):
    if isinstance(value, dict):
        if {'numerator', 'denominator'} <= set(value):
            raise ValueError('private rational witness in public artifact')
        for item in value.values():
            public_check(item)
    elif isinstance(value, list):
        for item in value:
            public_check(item)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    root, results = args.root, args.root/'results'
    audit_path = results/'HEAD_MARGIN_INDEPENDENT_AUDIT.json'
    refinement_path = root/'dual_refinement/HEAD_MARGIN_DUAL_REFINEMENT.json'
    if sha(audit_path) != AUDIT_SHA or sha(refinement_path) != REFINEMENT_SHA:
        raise ValueError('immutable public input identity mismatch')
    audit, refinement = [json.loads(p.read_text()) for p in (audit_path, refinement_path)]
    public_check(audit); public_check(refinement)
    record = audit['record']; solve, accept = record['primal_dual_problems']
    ray_solve, ray_accept = [x['analytic_ray'] for x in refinement['records']]
    rows = []
    for item in record['constraints']:
        row = {k: item[k] for k in ['constraint', 'group', 'target_slot', 'competitor_slot']}
        for name in ['exact_stored_margin', 'native_margin']:
            for end in ['lower', 'upper']:
                row[name+'_'+end] = item[name][end+'_decimal']
        for key in ['stored_ge_solve_margin', 'stored_ge_accept_margin', 'native_ge_solve_margin', 'native_ge_accept_margin']:
            row[key] = item[key]
        rows.append(row)
    if len(rows) != 36:
        raise ValueError('fixed 36-constraint coverage mismatch')
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader(); writer.writerows(rows)
    put(results/'HEAD_MARGIN_ALL_36_CONSTRAINTS.csv', stream.getvalue())
    prior_hi = Fraction(record['original_exact_physical_head_squared_norm']['upper_decimal'])
    lower_bounds = {}
    for name, bounds in [('original_raw', accept['valid_dual_lower_bound']), ('new_analytic_ray', ray_accept['valid_dual_lower_bound'])]:
        lo = Fraction(bounds['lower_decimal'])
        lower_bounds[name] = {
            'dual_lower_decimal': bounds['lower_decimal'],
            'enclosure_of_conservative_absolute_required_norm_lower_bound': math_audit.outward(math_audit.sqrt_bounds(2*lo)),
            'enclosure_of_conservative_normalized_required_norm_lower_bound': math_audit.outward(math_audit.sqrt_bounds(2*lo/prior_hi)),
            'normalized_radius_0_1_ball_infeasible': 2*lo > Fraction(1, 100)*prior_hi,
        }
    corollary = {
        'schema': 'hepta.margin.public_norm_corollary.v1', 'audit_sha256': AUDIT_SHA,
        'refinement_sha256': REFINEMENT_SHA, 'only_public_outward_bounds_used': True,
        'threshold': '1/1024', 'prior_squared_norm_upper_decimal': str(record['original_exact_physical_head_squared_norm']['upper_decimal']),
        'comparison': '2 * dual_lower_decimal > (1/10)^2 * prior_squared_norm_upper_decimal',
        'bounds': lower_bounds,
        'scope': 'Fixed captured-H3 exact real physical-head problem. Does not cover changed body features or all possible native rounding outputs.',
        'new_optimization_or_forward': False,
    }
    put(results/'HEAD_MARGIN_ACCEPT_NORM_LOWER_BOUND.json', json.dumps(corollary, indent=2)+'\n')
    lines = [
        '# 共享评分头 margin 构造：独立精确审计与对偶补充', '',
        '**唯一固定候选在 6 个历史组上全部得到唯一正确答案，36 条精确存储间隔与 36 条原生 F32 间隔均达到预设验收值 1/1024。** '
        '更严格的求解值 1/512 仍有失败：精确存储仅 29/36 条达到，原生输出仅 33/36 条达到。两种门均按执行前冻结的协议报告。', '',
        '本轮只替换共享评分头 A3，固定原 B3、完整主体及其他参数。使用原捕获 H3、已有参数和已知目标槽；'
        '6 个组来自 3 个已暴露训练样本的两种选项顺序，没有独立留出。它是有内部特征和原始权重条件下的局部构造，'
        '不构成仅凭初始输入和最终答案恢复未知全模型权重的证据。', '',
        '## 固定候选与原生结果', '',
        '| 项目 | 结果 |', '|---|---|',
        '| 数值求解 / 实际候选 | 一次 SLSQP / 一个 F32 A3 候选 |',
        '| 原求解状态 | success，'+str(record['original_solver_status']['solver_iterations'])+' 步 |',
        '| 求解间隔 / 验收间隔 | 1/512 / 1/1024 |',
        '| 达到验收间隔 | 精确存储 36/36；原生 F32 36/36 |',
        '| 达到求解间隔 | 精确存储 29/36；原生 F32 33/36 |',
        '| 最小精确存储间隔 | '+interval(record['minimum_exact_stored_margin'])+' |',
        '| 最小原生间隔 | '+interval(record['minimum_exact_native_margin'])+' |',
        '| 实际存储更新范数 | '+interval(record['actual_stored_update_norm'])+' |',
        '| 更新范数 / 原精确物理头范数 | '+interval(record['relative_update_to_original_physical_head'])+' |',
        '| 原生与精确存储间隔最大差 | '+interval(record['maximum_abs_native_vs_stored_margin'])+' |',
        '| 半径约束 | 无 |', '',
        '新目标是离散答案的严格分数优势。原生目标概率约为 0.1432；0.9 概率从未作为本协议的验收门，'
        '因此不能把该 6/6 表述为高置信度目标完成。前一概率构造的 12/24 项低于 0.9 继续保留。', '',
        '## 各历史组', '',
        '间隔通过原生 F32 bits 的精确有理数差直接验证。以下概率仅为原执行的描述性浮点值。', '',
        '| 组 | 目标槽 | 精确存储最小间隔向外下端 | 原生最小间隔向外下端 | 目标概率（约） |',
        '|---|---:|---:|---:|---:|',
    ]
    metrics = record['original_native_descriptive_metrics']
    for group in range(6):
        members = [x for x in record['constraints'] if x['group'] == group]
        stored = min(Fraction(x['exact_stored_margin']['lower_decimal']) for x in members)
        native = min(Fraction(x['native_margin']['lower_decimal']) for x in members)
        lines.append('| '+str(group)+' | '+str(members[0]['target_slot'])+' | '+math_audit.display(stored)['lower_decimal']+
                     ' | '+math_audit.display(native)['lower_decimal']+' | '+format(metrics['target_probabilities'][group], '.12f')+' |')
    lines += [
        '', '完整 36 行的目标槽、竞争槽、严格区间和两个阈值的通过标志保存在 `HEAD_MARGIN_ALL_36_CONSTRAINTS.csv`。', '',
        '## 原始独立原、对偶界', '',
        '对阈值 t，原问题最小化 P=||δ||²/2，满足 D(w₀+δ)≥t。w₀ 和 δ 由原始/候选 F32 因子精确合成，'
        'D 由捕获 F32 H3 的目标与竞争行之差组成。原样归档的 α 逐项非负；独立精确下界是 '
        'L(t)=αᵀ(t−Dw₀)−||Dᵀα||²/2。没有裁剪原乘子。', '',
        '| 问题 | 存储可行性 | 有效原始对偶下界区间 | 有效原问题上界区间 |',
        '|---|---|---|---|',
        '| 1/512 | 不可行，29/36 | '+interval(solve['valid_dual_lower_bound'])+' | 不提供 |',
        '| 1/1024 | 可行，36/36 | '+interval(accept['valid_dual_lower_bound'])+' | '+interval(accept['valid_primal_upper_bound'])+' |', '',
        '原 SLSQP 浮点 primal−dual 为 '+format(record['original_solver_status']['floating_primal_minus_dual'], '.16g')+'。'
        '精确 1/512 对偶值也略大于当前存储代价；因候选对该阈值不可行，代价不能作其上界，这不违反弱对偶。', '',
        '原 1/1024 有效间隙为 '+interval(accept['primal_dual_gap'])+'，占存储 P 约 85.579569%。'
        '该原始审计不被补充分析覆盖，也不因 success 或接近零的浮点诊断获得最优性结论。', '',
    ]
    lines += [
        '## 新解析对偶 witness 与固定支持 KKT', '',
        '这是一项在原结果之后单独冻结的数学补充。令 q=||Dᵀα||²、c=αᵀ(t−Dw₀)，'
        '在非负射线 sα 上解析取 s=max(c,0)/q，得到 L_ray=max(c,0)²/(2q)。'
        '新 witness 仅用于证明下界，原 α、候选权重及原生输出均未变。', '',
        '| 问题 | 射线缩放 s 的严格区间 | 新有效对偶下界区间 | 存储上界 |',
        '|---|---|---|---|',
        '| 1/512 | '+interval(ray_solve['scale'])+' | '+interval(ray_solve['valid_dual_lower_bound'])+' | 不提供，仍不可行 |',
        '| 1/1024 | '+interval(ray_accept['scale'])+' | '+interval(ray_accept['valid_dual_lower_bound'])+' | '+interval(ray_accept['stored_primal_upper_bound'])+' |', '',
        '验收问题的新有效 gap 为 '+interval(ray_accept['valid_primal_dual_gap'])+'，约为存储 P 的 67.269912%。'
        '存储范数/真正最小范数之比至多 '+ray_accept['stored_norm_over_optimum_norm_upper']['upper_decimal']+'。'
        '下界得到改进，但仍不能称为接近全局最优。', '',
        '另对原 α 严格正的 '+str(refinement['original_raw_positive_support_size'])+' 个索引，两个阈值各只解一次精确 Gram 线性系统。'
        '整数 Bareiss 消元和有理回代均通过精确等式核对；随后检查所有乘子符号及全部 36 条松弛。', '',
        '| 阈值 | 负乘子数 | 负原约束松弛数 | 最小松弛的严格区间 | 最优性证明 |',
        '|---|---:|---:|---|---|',
    ]
    for entry in refinement['records']:
        check = entry['original_support_kkt']
        lines.append('| '+entry['threshold']+' | '+str(check['negative_multiplier_count'])+' | '+
                     str(check['negative_primal_slack_count'])+' | '+interval(check['minimum_primal_slack'])+' | 未成立 |')
    required = lower_bounds['new_analytic_ray']['enclosure_of_conservative_normalized_required_norm_lower_bound']['lower_decimal']
    lines += [
        '', '两项 KKT 检查均失败。没有裁剪负乘子、调整支持集或继续搜索，也没有把这些解存成新模型权重。'
        '等式和互补条件成立不等于完整 KKT 成立；符号和原约束可行性失败足以阻止最优性结论。', '',
        '## 可证明的半径下界及范围', '',
        '仅用公开向外端点，验收问题的任何精确实数解，其物理更新范数相对原精确物理头范数至少为 '
        +required+'。因而该固定 captured-H3 线性头问题的归一半径 0.1 球不可行。'
        '这来自 2L_lower > (1/10)²·||w₀||²_upper 的有理不等式；原始 raw 下界及新射线下界的完整推论都在 '
        '`HEAD_MARGIN_ACCEPT_NORM_LOWER_BOUND.json` 中。', '',
        '**该半径结论不覆盖修改主体后的新特征，也不自动覆盖所有可能的原生 F32 舍入输出。** '
        '原生严格证明仅对已归档的固定候选成立。没有新的原生候选或模型前向。', '',
        '## 身份、保留和失败记录', '',
        '核验绑定协议、输入、源码清单、构造封存、A3 原值与候选字节、存储转换、固定 36 条约束顺序、'
        '原有精确 witness、原生 baseline logits 及候选 logits。原执行中 H1/Z/H3/logits baseline 全部逐位一致，'
        '候选 H1/Z/H3 和其余固定字段保持不变。', '',
        '完整执行后隐藏状态和权重缓冲区没有另行全部归档；这部分保留证据由封存源码与原运行逐字节检查支撑，'
        '不能称作独立读取了所有执行后完整权重。', '',
        '执行前独立审查发现非有限 baseline 描述性指标会让最终 JSON 写入失败。v2 只加入 finite→null 门，'
        '保留原源码，协议、数值核心和原生图不变。NaN/±Inf 负控制及全部 12 项合成资格通过后才执行真实候选。', '',
        '旧小半径 12 候选的负结果及 68/70 严格逐步比较总 false 保持原样；旧单行概率审计的 '
        '12 项 ≥9/10 和 12 项 <9/10 也保持原样。新目标和新对偶 witness 均不改变这些记录。', '',
        '## 审计资源和可复核文件', '',
        '原独立审计 import 后 '+format(audit['cost']['wall_seconds_after_import'], '.6f')+' 秒，CPU '
        +format(audit['cost']['process_cpu_seconds'], '.6f')+' 秒，峰值 RSS '+str(audit['cost']['peak_rss_kib'])+' KiB。'
        '新数学补充 import 后 '+format(refinement['cost']['wall_seconds_after_import'], '.6f')+' 秒，CPU '
        +format(refinement['cost']['process_cpu_seconds'], '.6f')+' 秒，峰值 RSS '+str(refinement['cost']['peak_rss_kib'])+' KiB。'
        '两者均没有数值优化器调用、模型前向或候选修改；补充包含两次解析射线计算和两次固定支持精确线性求解。', '',
        '- `HEAD_MARGIN_INDEPENDENT_AUDIT.json`：原始完整审计，SHA-256 `'+AUDIT_SHA+'`。',
        '- `HEAD_MARGIN_DUAL_REFINEMENT.json`：新对偶 witness 和全部失败 KKT 条件，SHA-256 `'+REFINEMENT_SHA+'`。',
        '- `HEAD_MARGIN_ALL_36_CONSTRAINTS.csv`：全部约束与两个阈值的通过标志。',
        '- `HEAD_MARGIN_ACCEPT_NORM_LOWER_BOUND.json`：公开端点可复算的半径推论。',
        '- 原始审计 private witness SHA-256 `'+audit['private_witness_sha256']+'`；新补充 private witness SHA-256 `'+refinement['private_witness_sha256']+'`。二者独立私有保存。',
        '', '公开包采用明确文件名单，不包含原始模型数组、原生分数数组、私有有理数 witness、本机绝对路径或账户标识。', '',
    ]
    put(results/'HEAD_MARGIN_INDEPENDENT_AUDIT_ZH.md', '\n'.join(lines))
    paths = [root/'README.md', root/'MARGIN_HEAD_SOURCE_REVIEW.json',
             root/'HEAD_MARGIN_DUAL_REFINEMENT_PROTOCOL.json',
             root/'controls/HEAD_MARGIN_INDEPENDENT_CONTROLS.json',
             root/'dual_refinement_controls/HEAD_MARGIN_DUAL_REFINEMENT_CONTROLS.json',
             root/'source/audit_head_margin.py', root/'source/refine_head_margin_dual.py', Path(__file__).resolve(),
             audit_path, refinement_path, results/'HEAD_MARGIN_ALL_36_CONSTRAINTS.csv',
             results/'HEAD_MARGIN_ACCEPT_NORM_LOWER_BOUND.json', results/'HEAD_MARGIN_INDEPENDENT_AUDIT_ZH.md']
    entries = []
    for path in paths:
        name = path.relative_to(root).as_posix()
        if '.private.' in name:
            raise ValueError('private witness in public allowlist')
        content = path.read_text()
        if any('/'+part+'/' in content for part in ['workspace', 'tmp', 'home']):
            raise ValueError('local absolute path in public output: '+name)
        if path.suffix == '.json':
            public_check(json.loads(content))
        entries.append({'path': name, 'bytes': path.stat().st_size, 'sha256': sha(path)})
    manifest_path = root/'HEAD_MARGIN_INDEPENDENT_PUBLIC_MANIFEST.json'
    put(manifest_path, json.dumps({'schema': 'hepta.margin.independent_public_manifest.v1',
                                 'original_audit_sha256': AUDIT_SHA, 'refinement_sha256': REFINEMENT_SHA,
                                 'private_arrays_or_witnesses_included': False, 'files': entries}, indent=2)+'\n')
    memory = io.BytesIO()
    with zipfile.ZipFile(memory, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for path in paths+[manifest_path]:
            entry = zipfile.ZipInfo(path.relative_to(root).as_posix(), date_time=(2026, 12, 30, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o644 << 16
            archive.writestr(entry, path.read_bytes())
    destination = root/'HEAD_MARGIN_INDEPENDENT_PUBLIC_EVIDENCE.zip'
    if destination.exists() and destination.read_bytes() != memory.getvalue():
        raise ValueError('preserve different prior public package')
    destination.write_bytes(memory.getvalue())
    print(json.dumps({'manifest_sha256': sha(manifest_path), 'archive_sha256': sha(destination),
                      'archive_bytes': destination.stat().st_size, 'public_files': len(paths)+1}))


if __name__ == '__main__':
    main()
