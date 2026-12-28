"""Read terminal artifacts once and audit them without constructing a model.

This is a post-run artifact verifier. It reads only the pinned output-head bytes
from safetensors; it never imports torch/transformers or runs a backbone.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import time

import numpy as np


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda: stream.read(1048576), b''):
            digest.update(data)
    return digest.hexdigest()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def close(actual, expected, message, rtol=1e-10, atol=1e-10):
    check(np.allclose(actual, expected, rtol=rtol, atol=atol), message)


def pinned_head(path):
    with path.open('rb') as stream:
        header_size = struct.unpack('<Q', stream.read(8))[0]
        header = json.loads(stream.read(header_size))
        entry = header['embed_out.weight']
        check(entry['dtype'] == 'F16', 'unexpected pinned output-head storage dtype')
        check(entry['shape'] == [50304, 128], 'unexpected pinned output-head shape')
        begin, end = entry['data_offsets']
        check(end - begin == 50304 * 128 * 2, 'invalid output-head byte range')
        stream.seek(8 + header_size + begin)
        data = stream.read(end - begin)
        check(len(data) == end - begin, 'truncated output-head bytes')
    values = np.frombuffer(data, dtype='<f2').reshape(entry['shape']).astype(np.float32)
    check(np.isfinite(values).all(), 'nonfinite source output-head value')
    return values


def full_margins(logits, targets):
    values = []
    for row, target in zip(logits, targets):
        other = row.copy()
        other[int(target)] = -np.inf
        values.append(float(row[int(target)] - np.max(other)))
    return values


def panel_summary(panel, count, vocabulary):
    check(panel['rows'] == count, 'incorrect panel denominator')
    arrays = ['nll_changes', 'parent_top1', 'candidate_top1',
              'row_max_logit_drift', 'forward_kl']
    for name in arrays:
        check(len(panel[name]) == count, f'panel {name} denominator differs')
        check(np.isfinite(panel[name]).all(), f'nonfinite panel {name}')
    old, new = np.asarray(panel['parent_top1']), np.asarray(panel['candidate_top1'])
    check(np.issubdtype(old.dtype, np.integer) and np.issubdtype(new.dtype, np.integer),
          'noninteger top1 token')
    check(np.all((old >= 0) & (old < vocabulary)) and
          np.all((new >= 0) & (new < vocabulary)), 'top1 outside vocabulary')
    check(panel['top1_changes'] == int(np.count_nonzero(old != new)), 'top1 count differs')
    changes = np.asarray(panel['nll_changes'], dtype=np.float64)
    drift, kl = np.asarray(panel['row_max_logit_drift']), np.asarray(panel['forward_kl'])
    close(panel['mean_nll_change'], changes.mean(), 'mean NLL change differs')
    close(panel['candidate_mean_nll'] - panel['parent_mean_nll'], changes.mean(),
          'parent/candidate NLL means differ from paired changes')
    close(panel['max_abs_nll_change'], np.abs(changes).max(), 'max NLL change differs')
    close(panel['max_logit_drift'], drift.max(), 'max logit drift differs')
    close(panel['mean_forward_kl'], kl.mean(), 'mean KL differs')
    check(np.min(drift) >= 0 and np.min(kl) >= -1e-9, 'invalid drift or KL values')
    return {'rows': count, 'top1_changes': panel['top1_changes'],
            'mean_nll_change': panel['mean_nll_change'],
            'max_abs_nll_change': panel['max_abs_nll_change'],
            'max_logit_drift': panel['max_logit_drift']}


def counts(backbone=0, head=0, design=0, prompts=0, tokens=0):
    return {'backbone_calls': backbone, 'head_calls': head,
            'design_f64_full_head_products': design, 'prompts': prompts, 'input_tokens': tokens}


def add_counts(total, increment):
    for key in total:
        total[key] += increment[key]


def panel_counts(inputs):
    contexts = [inputs['protection_contexts'], inputs['holdout_contexts']]
    batches = sum((len(value) + 15) // 16 for value in contexts)
    return counts(batches, batches, 0, sum(len(value) for value in contexts),
                  sum(value.size for value in contexts))


def owner_gram_check(hidden, protection, desired, proposal):
    """Offline parameter-column identity on the actual equality matrices."""
    a = np.vstack([hidden, protection.astype(np.float64)])
    b = np.vstack([desired, np.zeros((len(protection), desired.shape[1]))])
    split = a.shape[1] // 2
    blocks = [a[:, :split], a[:, split:]]
    gram = a @ a.T
    local_grams = [block @ block.T for block in blocks]
    summed = local_grams[0] + local_grams[1]
    multiplier = np.linalg.solve(summed, b)
    reconstructed = np.vstack([block.T @ multiplier for block in blocks])
    difference = float(np.linalg.norm(reconstructed - proposal))
    residual = float(np.linalg.norm(a @ reconstructed - b))
    reference_residual = float(np.linalg.norm(a @ proposal - b))
    spectrum = np.linalg.eigvalsh(summed)
    return {'original_parameter_columns': a.shape[1], 'column_ranges': [[0, split], [split, a.shape[1]]],
            'gram_dimension': len(gram), 'local_gram_sum_max_abs_difference': float(np.max(np.abs(summed-gram))),
            'local_gram_sum_relative_frobenius_difference': float(np.linalg.norm(summed-gram) / max(1.0, np.linalg.norm(gram))),
            'reconstructed_update_frobenius_difference': difference,
            'reconstructed_update_relative_difference': difference / max(1.0, float(np.linalg.norm(proposal))),
            'reconstructed_equality_residual': residual, 'saved_equality_residual': reference_residual,
            'equality_residual_threshold': float(1e-8 * max(1.0, np.linalg.norm(b))),
            'reconstructed_residual_passed': bool(residual <= 1e-8 * max(1.0, np.linalg.norm(b))),
            'summed_gram_condition': float(spectrum[-1] / spectrum[0]),
            'new_physical_owner_jobs': 0, 'new_model_forwards': 0,
            'claim': 'offline equality Gram and pullback equivalence only; no physical execution or speedup'}


def candidate_check(path, arm, targets, writable, head32, head64):
    with np.load(path, allow_pickle=False) as saved:
        arrays = {name: saved[name].copy() for name in saved.files}
    required = {'update', 'parent_rows', 'installed_rows', 'hidden', 'protection_hidden',
                'writable', 'targets'}
    check(set(arrays) == required, 'candidate array keys differ')
    h, p, u = arrays['hidden'], arrays['protection_hidden'], arrays['update']
    check(np.array_equal(arrays['targets'], targets), 'candidate targets differ')
    check(np.array_equal(arrays['writable'], writable), 'candidate writable tokens differ')
    check(h.shape == (len(targets), 128) and p.shape == (16, 128), 'candidate hidden shapes differ')
    check(h.dtype == np.float64 and p.dtype == np.float32, 'candidate hidden dtypes differ')
    check(u.shape == (128, len(writable)) and u.dtype == np.float64, 'candidate update shape/dtype differs')
    check(all(np.isfinite(value).all() for value in arrays.values()), 'nonfinite candidate array')
    parent_rows, installed = arrays['parent_rows'], arrays['installed_rows']
    check(parent_rows.dtype == installed.dtype == np.float32, 'installed row dtype differs')
    check(np.array_equal(parent_rows.view(np.uint32), head32[writable].view(np.uint32)),
          'saved parent rows do not match the pinned safetensors head')
    expected = (parent_rows.astype(np.float64) + u.T).astype(np.float32)
    check(np.array_equal(installed.view(np.uint32), expected.view(np.uint32)),
          'RN64/RN32 installed words differ')
    z = h @ head64.T
    ideal = z.copy()
    ideal[:, writable] += h @ u
    margins = full_margins(ideal, targets)
    energy = float(0.5 * np.sum(u * u))
    preservation = float(np.max(np.abs(p.astype(np.float64) @ u), initial=0.0))
    solve = arm['solver']
    close(solve['energy'], energy, 'reported proposal energy differs')
    close(solve['margins'], margins, 'original-coordinate full-vocabulary margins differ', atol=2e-8)
    close(solve['protection_residual_max'], preservation, 'protection residual differs', atol=1e-10)
    if arm['method'] == 'margin_qp':
        check(min(margins) >= 1.0 - 1e-7, 'accepted QP proposal fails full-vocabulary margin')
        check(preservation <= 1e-8, 'accepted QP proposal fails original P U check')
    effective = (installed.astype(np.float64) - parent_rows.astype(np.float64)).T
    installation_error = float(np.linalg.norm(effective - u))
    close(arm['installation_error_frobenius'], installation_error, 'installation-error norm differs')
    installed_ideal = z.copy()
    installed_ideal[:, writable] += h @ effective
    result = {'artifact_sha256': sha(path), 'energy': energy,
              'reconstructed_parent_teacher_exact': bool(np.array_equal(z.argmax(1), targets)),
              'original_coordinate_minimum_margin': min(margins),
              'original_P_U_max_abs': preservation, 'installed_word_mismatch_count': 0,
              'installation_error_frobenius': installation_error,
              'installed_math_minimum_margin': min(full_margins(installed_ideal, targets)),
              'installed_math_P_U_max_abs': float(np.max(np.abs(p.astype(np.float64) @ effective), initial=0.0)),
              'installed_update_energy': float(0.5 * np.sum(effective * effective))}
    if arm['method'] == 'equalities':
        desired = np.zeros((len(targets), len(writable)))
        lookup = {int(token): column for column, token in enumerate(writable)}
        for row, target in enumerate(targets):
            desired[row, lookup[int(target)]] = np.max(z[row]) + 1.0 - z[row, target]
        a = np.vstack([h, p.astype(np.float64)])
        b = np.vstack([desired, np.zeros((len(p), len(writable)))])
        residual = float(np.linalg.norm(a @ u - b))
        close(solve['equality_residual'], residual, 'equality residual differs', atol=1e-8)
        check(residual <= 1e-8 * max(1.0, np.linalg.norm(b)),
              'accepted equality proposal fails its registered relative-residual gate')
        result['original_coordinate_equality_residual'] = residual
        result['offline_parameter_owner_gram'] = owner_gram_check(h, p, desired, u)
    return result, arrays


def actual_tokens(arm, targets, vocabulary):
    generated = arm['generated_tokens']
    n = len(generated)
    check(0 < n <= len(targets), 'invalid actual decoded length')
    check(all(isinstance(token, int) and 0 <= token < vocabulary for token in generated),
          'invalid actual decoded token')
    for step in range(n - 1):
        check(generated[step] == int(targets[step]) and generated[step] != 0,
              'generation continued after its first error or EOS')
    if n < len(targets):
        check(generated[-1] != int(targets[n-1]) or generated[-1] == 0,
              'generation stopped without a registered reason')
    margins, pairs = arm['actual_margins'], arm['target_and_rival_logits']
    check(len(margins) == len(pairs) == n, 'actual-margin denominator differs')
    check(np.asarray(pairs).shape == (n, 2), 'actual target/rival shape differs')
    check(np.isfinite(margins).all() and np.isfinite(pairs).all(), 'nonfinite actual logits')
    close(margins, np.asarray(pairs)[:, 0] - np.asarray(pairs)[:, 1], 'actual margin arithmetic differs')
    passed = generated == targets.tolist() and min(margins) >= 0.5
    check(bool(arm['target_passed']) == passed, 'target-pass classification differs')
    for step, token in enumerate(generated):
        check(margins[step] >= 0 if token == targets[step] else margins[step] <= 0,
              'argmax/target margin sign inconsistent')
    return n, passed


def markdown(report):
    lines = ['# 首次真实执行：独立结果核查', '', '本核查没有加载模型或运行 backbone，只读取终态证据和固定 safetensors 的输出头。', '',
             f"一致性核查：**{report['audit_status']}**。真实模型运行 returncode={report.get('returncode')}，complete={report.get('run_complete')}。", '']
    if report.get('error'):
        lines += ['## 核查中发现的问题', '', report['error'], '']
    if report.get('arms'):
        lines += ['## 固定全部候选', '', '| case | 目标长度 | 方法 | solver | 数值能量 | 实际长度 | 目标 | 硬保护 | 保留 top1 变化 | 保留 NLL 变化 |',
                  '|---|---:|---|---|---:|---:|---|---|---:|---:|']
        for arm in report['arms']:
            energy = '-' if arm.get('energy') is None else f"{arm['energy']:.9g}"
            retention = arm.get('retention')
            keep = '-' if retention is None else f"{retention['top1_changes']}/{retention['rows']}"
            delta = '-' if retention is None else f"{retention['mean_nll_change']:.9g}"
            lines.append(f"| {arm['case']} | {arm['target_length']} | {arm['method']} | {arm['solver_status']} | {energy} | {arm.get('decoded_length','-')} | {arm.get('target_passed','-')} | {arm.get('protection_passed','-')} | {keep} | {delta} |")
        lines += ['', '全部目标、硬保护和保留观察分母均按注册输入检查；拒绝求解未被当成成功或零能量。', '']
        failed = [arm for arm in report['arms'] if arm.get('failure_details')]
        if failed:
            lines += ['### 未通过的具体条件', '']
            for arm in failed:
                detail = '; '.join(arm['failure_details'])
                lines.append(f"- {arm['case']} / {arm['method']}: {detail}")
            lines += ['']
    if report.get('energy_comparisons'):
        lines += ['## 同一问题的能量比较', '', '| case | 等式能量 | QP 能量 | 相对下降 | 连续最优值方向检查 |', '|---|---:|---:|---:|---|']
        for row in report['energy_comparisons']:
            ratio = '-' if row['relative_energy_reduction'] is None else f"{100*row['relative_energy_reduction']:.6f}%"
            lines.append(f"| {row['case']} | {row['equality_energy']:.9g} | {row['qp_energy']:.9g} | {ratio} | {row['dominance_passed']} |")
        lines += ['']
    if report.get('verified_model_counts'):
        lines += ['## 成本与来源', '', '逐 arm、逐 case、共享面板与总体计数的独立重建一致：', '',
                  '```json', json.dumps(report['verified_model_counts'], indent=2), '```', '',
                  f"外层进程墙钟 {report['outer_wall_seconds']:.6f} 秒；runner 科学流程 {report['scientific_wall_seconds']:.6f} 秒。离线核查成本另计。", '']
    if report.get('verified_completed_work_counts'):
        lines += ['## 未完成执行的成本归属', '',
                  '执行没有完成全部注册候选。已完成且证据齐全的工作可以独立重建，剩余调用保留为中断阶段调用，不归类为成功候选。', '',
                  '```json', json.dumps({key: report[key] for key in
                      ['verified_completed_work_counts', 'recorded_total_counts', 'unassigned_interrupted_work_counts']}, indent=2),
                  '```', '']
    owner_rows = [arm for arm in report.get('arms', []) if arm.get('offline_parameter_owner_gram')]
    if owner_rows:
        maximum = max(row['offline_parameter_owner_gram']['local_gram_sum_max_abs_difference'] for row in owner_rows)
        residuals = sum(row['offline_parameter_owner_gram']['reconstructed_residual_passed'] for row in owner_rows)
        lines += ['## 原参数列分片的离线核对', '',
                  f"对 {len(owner_rows)} 个实际等式候选，将原 128 个参数特征列分为两组，各形成局部 Gram，再求和及回拉。Gram 最大逐元素差为 {maximum:.9g}；重建等式残差通过 {residuals}/{len(owner_rows)}。完整数值在 JSON 中。", '',
                  '这是相同实际 H/P 上的离线代数重放。新物理 owner、新云任务、新模型前向均为 0；不证明两物理节点执行、通信收益或去中心化训练速度。', '']
    lines += ['## 证据边界', '',
              '独立重算包括原坐标完整词表理想 margin、P U、提议能量、F32 安装字值、固定全部分母、输出首错停止规则、结果分类和调用计数。实际 F32 greedy/保护/保留 logits 没有再次前向；其完整观测依赖冻结 runner，本核查检查保存的标量、token 和面板记录相互一致。', '',
              'F64 安装后数学读出与真实 F32 前向不同，JSON 将两者分开。更低连续参数能量不推出保留面板 NLL 改善，也不证明历史权重辨识、从零训练或一般非线性 FBSDE 的可解性。', '']
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--model', type=Path, required=True)
    parser.add_argument('--output-prefix', type=Path, required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    check((args.run / 'RESULTS.json').is_file() and (args.run / 'EXECUTION_RECEIPT.json').is_file(),
          'terminal results and execution receipt must both exist before reading the run')
    json_out = args.output_prefix.with_suffix('.json')
    md_out = args.output_prefix.parent / (args.output_prefix.name + '_ZH.md')
    check(not json_out.exists() and not md_out.exists(), 'independent review output already exists')
    started = time.monotonic()
    report = {'schema': 'pft.margin-actual-independent-review.v1', 'audit_status': 'INCOMPLETE',
              'real_model_loads': 0, 'real_model_forwards': 0, 'new_physical_owner_jobs': 0,
              'arms': [], 'energy_comparisons': [], 'review_script_sha256': sha(Path(__file__))}
    try:
        freeze = json.loads((source / 'SOURCE_FREEZE.json').read_text())
        protocol = json.loads((source / 'PROTOCOL.json').read_text())
        manifest = json.loads((source / 'INPUTS.json').read_text())
        for name, expected in freeze['files'].items():
            check(sha(source / name) == expected, f'frozen source differs: {name}')
        for name, expected in freeze['model'].items():
            check(sha(args.model / name) == expected, f'frozen model bytes differ: {name}')
        # No actual-run file is read before the terminal gate above.
        results = json.loads((args.run / 'RESULTS.json').read_text())
        receipt = json.loads((args.run / 'EXECUTION_RECEIPT.json').read_text())
        start_record = json.loads((args.run / 'STARTED.json').read_text())
        freeze_hash = sha(source / 'SOURCE_FREEZE.json')
        check(receipt['source_freeze_sha256'] == start_record['source_freeze_sha256'] == freeze_hash,
              'source freeze identity differs')
        for name, identity in receipt['logs'].items():
            path = args.run.parent / name
            check(path.stat().st_size == identity['bytes'] and sha(path) == identity['sha256'],
                  f'execution log identity differs: {name}')
        report.update(returncode=receipt['returncode'], run_complete=results['complete'],
                      source_commit=receipt['source_commit'], source_freeze_sha256=freeze_hash,
                      execution_receipt_sha256=sha(args.run / 'EXECUTION_RECEIPT.json'),
                      results_sha256=sha(args.run / 'RESULTS.json'),
                      outer_wall_seconds=receipt['wall_seconds'], scientific_wall_seconds=results['wall_seconds'])
        execution_complete = bool(receipt['returncode'] == 0 and not receipt['timed_out'] and results['complete'])
        report['scientific_execution_complete'] = execution_complete
        if results['complete']:
            check(execution_complete, 'completion flag conflicts with outer execution receipt')
        check(results['final_parent_restored'] and results['sources_unchanged'], 'final restoration/source gate failed')
        check(results['protocol'] == start_record['protocol'] == protocol['id'], 'protocol identity differs')
        check(results['new_reverse_ad_calls'] == results['physical_owner_jobs'] ==
              results['hia_native_executions'] == results['cloud_jobs'] == 0, 'unexpected execution class')
        check(results['wall_seconds'] <= receipt['wall_seconds'] + 0.1, 'inner wall exceeds outer process wall')
        head32 = pinned_head(args.model / 'model.safetensors')
        head64 = head32.astype(np.float64)
        with np.load(source / 'INPUTS.npz', allow_pickle=False) as archive:
            inputs = {name: archive[name].copy() for name in archive.files}
        check(len(inputs['protection_contexts']) == 16 and len(inputs['holdout_contexts']) == 64,
              'registered panel sizes differ')
        for name, value in inputs.items():
            check(hashlib.sha256(value.tobytes()).hexdigest() == manifest['arrays'][name]['sha256'],
                  f'input array differs: {name}')
        shared = panel_counts(inputs)
        check(results['shared_parent_panel_counts'] == shared, 'shared parent counts differ')
        expected_total = shared.copy()
        check(len(manifest['cases']) == protocol['case_count'] == 10, 'registered case denominator differs')
        check(len(results['cases']) <= 10, 'recorded cases exceed registration')
        if execution_complete:
            check(len(results['cases']) == 10, 'completed run omitted registered cases')
        report['registered_cases'] = 10
        report['recorded_cases'] = len(results['cases'])
        expected_candidates = set()
        parent_panel_identities = {}
        protection_hidden_digest = None
        for case_index, (record, item) in enumerate(zip(results['cases'], manifest['cases'])):
            name = item['id']
            prompt, targets = inputs[name + '_prompt'], inputs[name + '_target']
            writable = np.unique(targets)
            check(record['id'] == name and record['role'] == item['role'], 'case identity differs')
            check(record['target_tokens'] == targets.tolist() and record['writable_tokens'] == writable.tolist(),
                  'recorded target/writable differs')
            feature = counts(1, 0, 1, 1, len(prompt) + len(targets) - 1)
            check(record['feature_counts'] == feature, 'case feature counts differ')
            add_counts(expected_total, feature)
            order = ['equalities', 'margin_qp'] if case_index % 2 == 0 else ['margin_qp', 'equalities']
            recorded_order = [arm['method'] for arm in record['arms']]
            check(recorded_order == order[:len(recorded_order)] and len(recorded_order) <= 2,
                  'fixed method order differs')
            if execution_complete:
                check(len(recorded_order) == 2, 'completed case omitted a registered arm')
            case_arrays, case_energies = {}, {}
            for arm in record['arms']:
                method = arm['method']
                row = {'case': name, 'target_length': len(targets), 'method': method,
                       'solver_status': arm['solver']['status'],
                       'solver_accepted': arm['solver']['accepted'], 'evaluated': arm['evaluated'],
                       'energy': arm['solver'].get('energy')}
                report['arms'].append(row)
                candidate_path = args.run / f'{name}_{method}_candidate.npz'
                if not arm['solver']['accepted']:
                    check(not arm['evaluated'] and not candidate_path.exists(), 'rejected solver produced an evaluated candidate')
                    row['failure_details'] = [f"numerical solver rejected: {arm['solver']['status']}"]
                    continue
                fully_recorded = (arm['evaluated'] and arm.get('parent_restored', False)
                                  and 'model_counts' in arm and candidate_path.is_file()
                                  and (args.run / f'{name}_{method}.json').is_file())
                if not execution_complete and not fully_recorded:
                    row['failure_details'] = ['execution ended before the accepted proposal had a complete candidate/evaluation record']
                    continue
                check(arm['evaluated'] and arm['parent_restored'], 'accepted proposal lacks evaluation/restoration')
                check(json.loads((args.run / f'{name}_{method}.json').read_text()) == arm, 'per-arm JSON differs')
                verification, arrays = candidate_check(candidate_path, arm, targets, writable, head32, head64)
                check(record['parent_teacher_exact'] == verification['reconstructed_parent_teacher_exact'],
                      'parent teacher readout classification differs')
                this_protection_digest = hashlib.sha256(arrays['protection_hidden'].tobytes()).hexdigest()
                if protection_hidden_digest is not None:
                    check(this_protection_digest == protection_hidden_digest, 'protection hidden matrix changed across cases')
                protection_hidden_digest = this_protection_digest
                expected_candidates.add(candidate_path.name)
                row.update(verification)
                case_arrays[method], case_energies[method] = arrays, verification['energy']
                n, target_pass = actual_tokens(arm, targets, len(head32))
                protection = panel_summary(arm['protection'], 16, len(head32))
                retention = panel_summary(arm['retention'], 64, len(head32))
                protection_pass = (protection['top1_changes'] == 0 and protection['max_logit_drift'] <= 1e-5
                                   and protection['max_abs_nll_change'] <= 2e-5)
                check(arm['protection_passed'] == protection_pass and
                      arm['joint_boundary_passed'] == (target_pass and protection_pass),
                      'protection/joint classification differs')
                row.update(decoded_length=n, target_passed=target_pass, protection_passed=protection_pass,
                           joint_boundary_passed=arm['joint_boundary_passed'], protection=protection, retention=retention)
                failure_details = []
                if arm['generated_tokens'] != targets.tolist():
                    mismatch = next((i for i, token in enumerate(arm['generated_tokens'])
                                     if token != targets[i]), n)
                    failure_details.append(f'actual sequence differs at index {mismatch}; decoded {n}/{len(targets)}')
                if min(arm['actual_margins']) < 0.5:
                    failure_details.append(f"actual minimum margin {min(arm['actual_margins']):.17g} < 0.5")
                if protection['top1_changes']:
                    failure_details.append(f"protection top1 changes {protection['top1_changes']}/16 > 0")
                if protection['max_logit_drift'] > 1e-5:
                    failure_details.append(f"protection max logit drift {protection['max_logit_drift']:.17g} > 1e-5")
                if protection['max_abs_nll_change'] > 2e-5:
                    failure_details.append(f"protection max absolute NLL change {protection['max_abs_nll_change']:.17g} > 2e-5")
                row['failure_details'] = failure_details
                expected_arm = shared.copy()
                add_counts(expected_arm, counts(n, n, 0, n, sum(len(prompt) + i for i in range(n))))
                check(arm['model_counts'] == expected_arm, 'actual per-arm counts differ')
                add_counts(expected_total, expected_arm)
                for kind in ['protection', 'retention']:
                    identity = (arm[kind]['parent_top1'], arm[kind]['parent_mean_nll'])
                    if kind in parent_panel_identities:
                        check(identity == parent_panel_identities[kind], 'parent panel changed between arms')
                    parent_panel_identities[kind] = identity
            if len(case_energies) == 2:
                for key in ['hidden', 'protection_hidden', 'parent_rows', 'writable', 'targets']:
                    check(np.array_equal(case_arrays['equalities'][key], case_arrays['margin_qp'][key]),
                          'energy comparison uses different original problems')
                old, new = case_energies['equalities'], case_energies['margin_qp']
                dominance = new <= old + 1e-7 * max(1.0, old, new)
                check(dominance, 'QP numerical energy exceeds the same-case equality candidate')
                report['energy_comparisons'].append({'case': name, 'equality_energy': old, 'qp_energy': new,
                    'relative_energy_reduction': None if old == 0 else 1.0 - new/old,
                    'dominance_passed': dominance})
        found_candidates = {path.name for path in args.run.glob('*_candidate.npz')}
        if execution_complete:
            check(found_candidates == expected_candidates, 'candidate artifact set differs from fixed evaluated arms')
            check(results['model_counts'] == expected_total, 'overall independently reconstructed counts differ')
            report['verified_model_counts'] = expected_total
        else:
            check(expected_candidates.issubset(found_candidates), 'a fully verified candidate artifact is absent')
            unassigned = {key: results['model_counts'][key] - expected_total[key] for key in expected_total}
            check(all(value >= 0 for value in unassigned.values()), 'partial run counts are below verified completed work')
            report['verified_completed_work_counts'] = expected_total
            report['recorded_total_counts'] = results['model_counts']
            report['unassigned_interrupted_work_counts'] = unassigned
            report['unverified_interrupted_candidate_files'] = sorted(found_candidates - expected_candidates)
        report['method_summary'] = {}
        for method in ['equalities', 'margin_qp']:
            selected = [row for row in report['arms'] if row['method'] == method]
            report['method_summary'][method] = {
                'registered_cases': 10, 'recorded_cases': len(selected),
                'solver_accepted': sum(row['solver_accepted'] for row in selected),
                'actual_evaluated_cases': sum(row['evaluated'] for row in selected),
                'independently_verified_evaluated_cases': sum('artifact_sha256' in row for row in selected),
                'actual_target_passed': sum(row.get('target_passed', False) for row in selected),
                'hard_protection_passed': sum(row.get('protection_passed', False) for row in selected),
                'joint_boundary_passed': sum(row.get('joint_boundary_passed', False) for row in selected)}
        report['audit_status'] = 'PASS' if execution_complete else 'INCOMPLETE_EXECUTION_EVIDENCE_CONSISTENT'
    except Exception as error:
        report['audit_status'] = 'FAIL'
        report['error'] = repr(error)
    report['offline_review_wall_seconds'] = time.monotonic() - started
    with json_out.open('x') as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write('\n')
    md_out.write_text(markdown(report))
    print(json.dumps({'audit_status': report['audit_status'], 'json': str(json_out),
                      'markdown': str(md_out), 'error': report.get('error')}))
    raise SystemExit(0 if report['audit_status'] == 'PASS' else
                     2 if report['audit_status'] == 'INCOMPLETE_EXECUTION_EVIDENCE_CONSISTENT' else 1)


if __name__ == '__main__':
    main()
