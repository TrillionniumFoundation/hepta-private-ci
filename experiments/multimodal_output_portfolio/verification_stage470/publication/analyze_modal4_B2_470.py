"""Independent, read-only analysis of the complete saved public B2 result.

No model, codec, policy sampling, original objective function or native worker
is imported. The fixed-table upper bound is not a new optimized checkpoint.
"""
from pathlib import Path
from fractions import Fraction as F
from decimal import Decimal, localcontext
import hashlib, json, math, struct

B = Path(__file__).resolve().parent
P = B/'root_modal4_B_actual_v2r2'


def fraction(x):
    return F(int(x['numerator']), int(x['denominator']))


def array(x):
    raw = bytes.fromhex(x['data_hex'])
    assert x['dtype'] == '<f8' and len(raw) == x['bytes']
    assert hashlib.sha256(raw).hexdigest() == x['sha256']
    assert math.prod(x['shape'])*8 == len(raw)
    values = list(struct.unpack('<'+'d'*(len(raw)//8), raw))
    assert all(math.isfinite(v) for v in values)
    return values


def ce(values):
    with localcontext() as c:
        c.prec = 80
        v = [Decimal(x.numerator)/Decimal(x.denominator) if isinstance(x, F)
             else Decimal.from_float(x) for x in values]
        result = -(sum((-4*x).exp() for x in v)/len(v)).ln()/4
        return str(result)


def main():
    raw = (P/'RESULT.original.json').read_bytes()
    assert len(raw) == 1311551 and hashlib.sha256(raw).hexdigest() == '1087489704c9458949bfd828160d1c575c705ce95582bd3bec87ab4aa653604a'
    result = json.loads(raw); s = result['study']; sel = s['selection']
    arrays = []
    def walk(v, path):
        if isinstance(v, dict):
            if v.get('schema') == 'ndu.modal4.public-array-words.v1':
                values = array(v)
                arrays.append({'path': path, 'elements': len(values), 'sha256': v['sha256']})
            for k, x in v.items(): walk(x, path+'/'+k)
        elif isinstance(v, list):
            for i, x in enumerate(v): walk(x, path+'/'+str(i))
    walk(result, '')
    assert len(arrays) == 76
    menu = sel['menu']; assert len(menu) == 50
    margin = fraction(sel['adoption_threshold'])
    eligible, rows = [], []
    for i, row in enumerate(menu):
        phase, offset = ('baseline', i) if i <= 16 else ('shared', i-17) if i <= 33 else ('direct', i-34)
        assert row['phase'] == phase and row['mask'] == (None if offset == 16 else offset)
        assert row['mode'] == ('visible_five_action_policy' if offset == 16 else 'constant_static_subset')
        risk = F.from_float(row['external_CE']) >= F.from_float(menu[0]['external_CE'])
        gain = F.from_float(row['NDU']) > F.from_float(menu[0]['NDU'])+margin
        gate = i == 0 or risk and gain
        assert sel['gates'][i] == {'index': i, 'actual_hard_CE_not_below_original_static': risk,
            'observed_net_NDU_gain_exceeds_frozen_margin': gain, 'eligible': gate}
        if gate: eligible.append(i)
        rows.append({'index': i, **row})
    assert eligible == sel['eligible']
    best = max(eligible, key=lambda i: (F.from_float(menu[i]['NDU']), -i))
    assert best == sel['selected_index'] == 26 and sel['selected'] == menu[26]
    assert max(range(17, 33), key=lambda i: (F.from_float(menu[i]['NDU']), -i)) == 26
    assert max(range(34, 50), key=lambda i: (F.from_float(menu[i]['NDU']), -i)) == 43
    quality_rows = []; outputs = {}
    for arm in ('baseline', 'shared', 'direct'):
        outputs[arm] = []
        for i, row in enumerate(s[arm]['rows']):
            by_key = {}
            for entry in row['outputs']:
                q = entry['quality']; per = tuple(map(fraction, q['per_modality'])); joint = fraction(q['joint'])
                assert len(per) == 4 and all(0 <= v <= 1 for v in per)
                assert joint == sum(per, F())/8+min(per)/2
                assert q['quality_is_exact_rational'] is True and q['soft_gradient_claimed'] is False
                assert len(entry['payloads']) == 4
                by_key[tuple(entry['key'])] = {'joint': joint, 'per': per, 'original': entry}
                quality_rows.append({'arm': arm, 'context': i, 'key': entry['key'],
                                     'joint': str(joint), 'per_modality': list(map(str, per))})
            assert len(by_key) == (16 if arm == 'direct' else 24)
            outputs[arm].append(by_key)
    assert len(quality_rows) == 128
    for i in range(2):
        reference = outputs['baseline'][i]['static', 0]['original']
        for arm in ('shared', 'direct'):
            other = outputs[arm][i]['static', 0]['original']
            assert reference['quality'] == other['quality'] and reference['payloads'] == other['payloads']
    diagnostics = {}
    for arm in ('baseline', 'shared'):
        local = []
        for i, obj in enumerate(s[arm]['local_objectives']):
            q = array(obj['action_values']); logs = array(obj['routing_log_words'])
            critic = fraction(obj['fees']['critic'])
            argmax = max(range(5), key=lambda j: (F.from_float(q[j]), -j))
            assert argmax == 0 and F.from_float(q[0]) > max(map(F.from_float, q[1:]))
            net_static = []
            for mask in range(16):
                net = outputs[arm][i]['static', mask]['joint']-fraction(obj['fees']['static_total'][mask])
                assert float(net) == obj['static_values'][mask]
                net_static.append(net)
            assert q[0] == obj['static_values'][15]
            bound = F.from_float(q[0])-critic
            bestmask = s[arm]['global_objectives']['best_static_development_diagnostic']
            comparator = F.from_float(obj['static_values'][bestmask])
            assert comparator > bound
            local.append({'context': i, 'action_values_saved_F64': q,
                'action_values_exact_word_fractions': list(map(lambda x: str(F.from_float(x)), q)),
                'routing_log_words': logs, 'routing_probability_exp_approx': list(map(math.exp, logs)),
                'sum_exp_log_words_approx': sum(map(math.exp, logs)),
                'strict_argmax_action': 0, 'Stop_minus_best_continuation_exact_words': str(F.from_float(q[0])-max(map(F.from_float, q[1:]))),
                'policy_upper_bound_exact_words_minus_exact_fee': str(bound),
                'same_owner_best_static_mask': bestmask,
                'same_owner_static_pointwise_margin_exact_words': str(comparator-bound),
                'exact_quality_and_static_fee_net': list(map(str, net_static)),
                'actual_recursive_NDU': obj['recursive_ndu']})
        cap = ce([F(v['policy_upper_bound_exact_words_minus_exact_fee']) for v in local])
        diagnostics[arm] = {'rows': local, 'normalized_policy_frozen_word_upper_CE_decimal80': cap,
            'all_continuations_strictly_dominated_by_Stop_in_saved_action_table': True,
            'same_owner_best_static_strictly_dominates_policy_upper_bound_pointwise': True,
            'actual_recursive_NDU': s[arm]['global_objectives']['recursive_NDU'],
            'actual_external_CE': s[arm]['global_objectives']['external_CE'],
            'actual_same_owner_best_static_NDU': s[arm]['global_objectives']['static_comparators'][s[arm]['global_objectives']['best_static_development_diagnostic']]['value']}
    report = {'schema': 'ndu.modal4.B2.saved-public-independent-analysis.v1', 'passed': True,
        'source': {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()},
        'scope': 'Complete public JSON identities, exact rational score combinations, complete fixed50 selection, and fixed-action-table analysis; full typed/archives independently admitted by the separate exporter',
        'new_model_codec_native_target_reads': 0, 'array_word_records': arrays,
        'exact_hard_quality_records': quality_rows, 'selection_complete50': rows,
        'selected_index': best, 'selected_modalities': ['text', 'video'],
        'development_two_contexts_not_new_unseen_data': True,
        'shared_minus_independent_Direct': menu[26]['NDU']-menu[43]['NDU'],
        'shared_minus_original_static': menu[26]['NDU']-menu[0]['NDU'],
        'diagnostics': diagnostics,
        'bound_semantics': 'All policies on the five saved actions, normalized as a real simplex; q words treated as exact reals and critic fee exact. Numeric CE decimal is an approximation, not a floating point interval. Monotonicity and pointwise positive margins are proved separately.',
        'optimized_or_deployed_new_policy': False, 'new_full_network_global_optimum_claim': False}
    (P/'ROOT_PUBLIC_RESULT_ANALYSIS.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
    md = ['# B2 完整保存结果的独立分析', '',
        '实际 normal `1a2b7257444-d253-3d0eb` 成功。完整 public RESULT 为 1,311,551 字节，SHA256 `'+report['source']['sha256']+'`。本分析不重跑任何模型、编码器、codec、native C0 或目标读取。全 typed 图和两份完整归档由独立导出桥继续准入。', '',
        '## 固定菜单的实际结果', '', '| 模式 | NDU | 外部 CE |', '|---|---:|---:|']
    for index in (0,16,26,33,43):
        r=menu[index];md.append('| '+r['phase']+' / '+r['mode']+' / '+str(r['mask'])+' | '+repr(r['NDU'])+' | '+repr(r['external_CE'])+' |')
    md += ['', '50 项完整菜单、全部准入门和固定并列规则独立复算一致。选中 shared mask9，即文字与视频执行器；四模态输出仍完整生成。shared 最佳静态比独立 Direct 的观察差值只有 '+repr(report['shared_minus_independent_Direct'])+'，该开发结果不能作为总体优势或动态控制收益。76 个公开数组记录的完整字节、形状、SHA 与有限值通过；128 个硬质量组合按精确分数核对；原 mask0 的 payload 元数据和质量跨三组相同。', '',
        '## 固定动作表揭示的结构限制', '',
        '对固定动作值 q 和归一化策略 p，CE(p,q)=−log(Σ pₐ exp(−4qₐ))/4 ≤ max qₐ；证明只需 exp(−4qₐ)≥exp(−4 max q)。确定选最大动作达到上界。外层上下文 CE 单调，所以逐行上界可向外层传播。这一结论固定生成器、动作表、事件分布与费用，不能扩展为全网络全局最优。', '',
        '实际 baseline 和 shared 的两个上下文均为 Stop 严格最大。shared 的 Stop 概率仍仅约 0.256，继续生成动作占约 0.744。固定表上的 normalized-policy 上界约 '+diagnostics['shared']['normalized_policy_frozen_word_upper_CE_decimal80']+'，而实际动态 NDU 为 '+repr(menu[33]['NDU'])+'。', '',
        '即使策略在这个动作表上最优，其 Stop 使用 mask15 的四块公共前缀并付 critic；本轮最佳 mask9 静态在两行上都严格支配该上界，精确保存字差值见 JSON。因而后续只训练同一五动作 critic，无法在这份冻结动作表上超过最佳静态组合。', '',
        '下一版方法需显式纳入适当的静态退出/子集动作，按实际执行前缀收费，再训练或验证 target-free 的价值选择。不能用评估目标计算的逐行最大值冒充实际推理策略；当前七视频冻结四臂和费用均保持不变。', '',
        '本次上界数字使用 80 位 Decimal 近似指数和对数；严格的支配判断来自有限保存 F64 字的精确分数比较。原始 log-policy 字不被自动视作实数和恰为一的概率律。该诊断没有产出、部署或选择一个新模型。', '']
    (P/'RESULT_ANALYSIS_ZH.md').write_text('\n'.join(md))
    print(json.dumps({'passed': True, 'selected': best, 'arrays': len(arrays), 'hard_scores': len(quality_rows),
                      'shared_fixed_table_upper': diagnostics['shared']['normalized_policy_frozen_word_upper_CE_decimal80']}))


if __name__ == '__main__': main()
