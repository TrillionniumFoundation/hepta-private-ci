"""Post-test reports only; no fitting, selection, raw-data reads, or downloads.

This derived reporting script is outside the pre-test scientific source manifest.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
EXPECTED = {
    'PROTOCOL.json': 'd9820dcb7a3fc6529ed7be9becf4468f494d86683e8faa9262ff2a573adbeddb',
    'SOURCE_MANIFEST.json': '9e1723e8cf0b9577628a62ae020973d51189bce1190c78797cbc428466f6b151',
    'results/stage1/SELECTION_MANIFEST.json': 'b1441ee6952b1d9e9e54edc47cc04fa9edec8b3357f865906f5425ad68f7d120',
    'results/stage2/TEST_RESULTS.json': '776120e82c68ac014b013045e0195d0dbff3f6f23c210d533a075ffa0c7d0be7',
}
CASES = ['Original', 'Changed body / same head', 'Exact 32', 'Selected 32', 'Selected 400', 'Supervised refit']
COLORS = ['#617180', '#D5942E', '#C44545', '#008F83', '#2C67AF', '#8A5AA1']


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text())


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n')


def write_csv(path, rows):
    with Path(path).open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def fixed_rows():
    for name, expected in EXPECTED.items():
        if sha(HERE / name) != expected:
            raise ValueError('Sealed report input differs: ' + name)
    protocol = read_json(HERE / 'PROTOCOL.json')
    test = read_json(HERE / 'results/stage2/TEST_RESULTS.json')
    sealed = read_json(HERE / 'results/stage1/SELECTION_MANIFEST.json')
    if not test['complete'] or test['post_test_tuning_permitted']:
        raise ValueError('Incomplete or mutable test protocol')
    all_rows, main_rows, comparisons, equalities, counts, spectra = [], [], [], [], [], []
    for run, identity in zip(test['runs'], sealed['seeds'], strict=True):
        seed = run['seed']
        report_path = HERE / 'results/stage1' / identity['report']
        checkpoint = HERE / 'results/stage1' / identity['checkpoint']
        if sha(report_path) != identity['report_sha256'] or sha(checkpoint) != identity['checkpoint_sha256']:
            raise ValueError('A sealed stage1 file differs')
        stage1 = read_json(report_path)
        if stage1['selected_ids'] != run['selected_ids_frozen_in_stage1']:
            raise ValueError('Selection changed after the seal')
        specs = {row['id']: row for row in stage1['candidates']}
        metrics = {row['id']: row for row in run['candidates']}
        for candidate in protocol['candidates']:
            name = candidate['id']
            before, after = specs[name], metrics[name]
            if before['status'] != 'ok' or after['status'] != 'ok':
                raise ValueError('Expected all 63 completed candidates, not filtered results')
            if before['head_sha256'] != after['head_sha256']:
                raise ValueError('Candidate identity differs')
            m, s = after['test'], before['solver']
            all_rows.append({
                'seed': seed, 'candidate_id': name, 'status': after['status'], 'body': before['body'],
                'method': before['method'], 'anchors': before.get('anchors', 0),
                'ridge_multiplier': before.get('ridge_multiplier'), 'ridge_lambda': before['ridge_used'],
                'radius_fraction': before.get('radius_fraction'), 'radius': before['radius_used'],
                'trust_multiplier': s.get('trust_multiplier'),
                'budget_active': s.get('trust_multiplier', 0) not in (0, None),
                'selected_for': ';'.join(after['selected_before_test_for']),
                'calibration_score': before['calibration']['selection_score'],
                'calibration_mean_kl': before['calibration']['mean_forward_kl'],
                'calibration_upper20_kl': before['calibration']['upper20_forward_kl'],
                'test_rows': m['rows'], 'correct': m['correct'], 'accuracy': m['accuracy'],
                'accuracy_percent': 100 * m['accuracy'], 'mean_nll': m['mean_nll'],
                'mean_delta_nll': m['mean_delta_nll'], 'upper20_delta_nll': m['upper20_delta_nll'],
                'mean_forward_kl': m['mean_forward_kl'], 'upper20_forward_kl': m['upper20_forward_kl'],
                'prediction_disagreement': m['prediction_disagreement'],
                'centered_update_norm': before['centered_update_norm'],
                'update_to_base_centered_norm_ratio': before['update_to_base_centered_norm_ratio'],
                'all400_protection_max_abs': before['all400_protection_max_abs'],
                'all400_protection_rms': before['all400_protection_rms'],
                'common_training_label_dependency': before['information']['common_training_label_dependency'],
                'additional_supervised_label_uses': before['information']['additional_supervised_label_uses'],
                'calibration_input_pairs': before['information']['calibration_input_pairs'],
                'true_protection_or_calibration_labels_used': 0,
                'solve_wall_seconds': before['solve_wall_seconds'], 'head_sha256': before['head_sha256'],
            })
        selected = stage1['selected_ids']
        ids = ['base', 'changed_body_unchanged_head', 'anchors_32_unregularized', selected['anchors_32'],
               selected['anchors_400'], 'supervised_refit_same_2000_labels']
        rows_by_id = {row['candidate_id']: row for row in all_rows if row['seed'] == seed}
        for label, name in zip(CASES, ids, strict=True):
            main_rows.append({'display_case': label, **rows_by_id[name]})
        for family, baseline in [('anchors_32', 'anchors_32_unregularized'),
                                 ('anchors_400', 'anchors_400_unregularized'),
                                 ('global', 'changed_body_unchanged_head'),
                                 ('global_vs_supervised_refit', 'supervised_refit_same_2000_labels')]:
            chosen = selected[family if family != 'global_vs_supervised_refit' else 'global']
            a, b = rows_by_id[chosen], rows_by_id[baseline]
            comparison = {'seed': seed, 'comparison': family, 'selected_id': chosen, 'comparator_id': baseline}
            for key in ['accuracy_percent', 'mean_delta_nll', 'upper20_delta_nll', 'mean_forward_kl', 'centered_update_norm']:
                comparison['selected_minus_comparator_' + key] = a[key] - b[key]
            comparisons.append(comparison)
        with np.load(checkpoint, allow_pickle=False) as values:
            base = {key: values[key] for key in values.files if key.startswith('base__')}
            changed_entries = sum(int(np.count_nonzero(array != values[key.replace('base__', 'changed__')]))
                                  for key, array in base.items())
            counts.append({'seed': seed, 'body_parameters': sum(a.size for a in base.values()),
                'head_parameters': values['head__base'].size, 'changed_body_entries': changed_entries,
                'checkpoint_parameter_array_bytes': sum(values[key].nbytes for key in values.files),
                'checkpoint_file_bytes': checkpoint.stat().st_size})
            for family in ['anchors_32', 'anchors_400']:
                winner = specs[selected[family]]
                ridge_only = specs[family + '_ridge_' + str(winner['ridge_multiplier'])]
                equal = winner['head_sha256'] == ridge_only['head_sha256']
                array_equal = np.array_equal(values[winner['head_key']], values[ridge_only['head_key']])
                if not equal or not array_equal or winner['solver']['trust_multiplier'] != 0:
                    raise ValueError('Winner interpretation requires revision')
                equalities.append({'seed': seed, 'family': family, 'selected_id': winner['id'],
                    'ridge_only_id': ridge_only['id'], 'head_sha256': winner['head_sha256'],
                    'identical_sha256': equal, 'identical_arrays': array_equal,
                    'ridge_lambda': winner['ridge_used'], 'radius': winner['radius_used'],
                    'trust_multiplier': 0., 'update_to_base_norm_ratio': winner['update_to_base_centered_norm_ratio']})
        spectra.append({'seed': seed, 'anchors32_condition': stage1['spectral']['32']['condition'],
            'anchors400_condition': stage1['spectral']['400']['condition'],
            'anchors32_normalized_smallest_singular': stage1['spectral']['32']['normalized_smallest_singular'],
            'anchors400_normalized_smallest_singular': stage1['spectral']['400']['normalized_smallest_singular']})
    if len(all_rows) != 63 or len(main_rows) != 18 or len(comparisons) != 12:
        raise ValueError('Incomplete fixed candidate accounting')
    return protocol, test, all_rows, main_rows, comparisons, equalities, counts, spectra


def resource_ledger(counts):
    ledger = {'scope': 'Measured scientific wrappers, including frozen preflight and child imports; excluding allocation, orchestration, agent work, prior module development and later QR qualification.',
              'provider': 'Task-owned HeptaRuntime Colab CPU', 'blas_threads': 1,
              'stages': [], 'model_counts_per_seed': counts}
    for stage in [1, 2]:
        cloud = read_json(HERE / f'results/cloud_stage{stage}_summary.json')
        receipt = read_json(HERE / f'results/stage{stage}/stage{stage}_receipt.json')
        cost = cloud['controller_and_child_cost']
        ledger['stages'].append({'stage': stage, 'wrapper_wall_seconds': cloud['elapsed_seconds'],
            'wrapper_and_child_cpu_seconds': cost['user_seconds'] + cost['system_seconds'],
            'peak_rss_kib': cost['max_rss_kib'], 'main_stage_wall_seconds': receipt['cost']['wall_seconds'],
            'main_child_cpu_seconds': receipt['cost']['cpu_user_seconds'] + receipt['cost']['cpu_system_seconds'],
            'started_at_utc': cloud['started_at_utc'], 'finished_at_utc': cloud['finished_at_utc'],
            'versions': receipt['versions'], 'profile_seconds': cloud['science_profile_seconds']})
    data = read_json(HERE / 'INPUT_MANIFEST.json')
    ledger.update({'summed_wrapper_wall_seconds': sum(s['wrapper_wall_seconds'] for s in ledger['stages']),
        'summed_wrapper_and_child_cpu_seconds': sum(s['wrapper_and_child_cpu_seconds'] for s in ledger['stages']),
        'maximum_stage_peak_rss_kib': max(s['peak_rss_kib'] for s in ledger['stages']),
        'compressed_dataset_download_bytes': sum(row['compressed_bytes'] for row in data['files']),
        'compressed_training_download_bytes': sum(row['compressed_bytes'] for row in data['files'] if row['role'].startswith('train')),
        'compressed_test_download_bytes': sum(row['compressed_bytes'] for row in data['files'] if row['role'].startswith('test')),
        'body_forward_rows_stage1': 20400, 'body_forward_rows_stage2': 60000,
        'body_forward_rows_total': 80400, 'body_forward_calls_at_frozen_batch512': 162,
        'distinct_fit_labels': 2000, 'base_and_refit_label_use_events_across_three_seeds': 12000,
        'distinct_protect_inputs': 400, 'distinct_calibration_inputs': 1000,
        'distinct_test_rows_and_labels': 10000, 'test_candidate_scoring_rows': 630000,
        'test_labels_used_for_fit_or_selection': 0, 'raw_training_labels_decoded': 60000,
        'training_labels_supplied_to_fit': 2000, 'training_labels_supplied_to_protect_or_selection': 0,
        'body_pretraining_or_gradient_training_performed': False, 'model_api_calls': 0,
        'checkpoint_parameter_array_bytes_total': sum(row['checkpoint_parameter_array_bytes'] for row in counts),
        'checkpoint_file_bytes_total': sum(row['checkpoint_file_bytes'] for row in counts),
        'teacher_and_label_budgets_interchangeable': False,
        'network_distributed_training_performed': False})
    return ledger


def draw_figure(rows, target):
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10.5,
        'axes.labelcolor': '#25364A', 'text.color': '#25364A', 'axes.edgecolor': '#CBD3DC',
        'xtick.color': '#526173', 'ytick.color': '#25364A', 'figure.facecolor': 'white',
        'savefig.facecolor': 'white', 'svg.fonttype': 'none', 'pdf.fonttype': 42})
    fig, axes = plt.subplots(3, 3, figsize=(17, 11), sharex='col', sharey=True)
    fig.subplots_adjust(left=.205, right=.96, top=.845, bottom=.19, wspace=.14, hspace=.35)
    specs = [('accuracy_percent', 'Test accuracy (%)', (0, 101), [0, 25, 50, 75, 100]),
             ('mean_delta_nll', 'Mean paired ΔNLL (nats)', (-.17, 4.55), [0, 1, 2, 3, 4]),
             ('upper20_delta_nll', 'Upper 20% paired ΔNLL (nats)', (-.35, 14.8), [0, 3, 6, 9, 12])]
    for i, seed in enumerate([8201, 8202, 8203]):
        selected = [row for row in rows if row['seed'] == seed]
        for j, (key, title, limits, ticks) in enumerate(specs):
            ax = axes[i, j]
            ax.axvline(0, color='#8B98A7', lw=1, zorder=0)
            ax.set_axisbelow(True)
            ax.grid(axis='x', color='#E5EAF0', lw=.8)
            for k, (row, color) in enumerate(zip(selected, COLORS, strict=True)):
                value = row[key]
                ax.hlines(k, 0, value, color=color, alpha=.33, lw=3)
                ax.scatter([value], [k], s=62 if k in (3, 4) else 47, color=color,
                           edgecolor='white', linewidth=.6, marker='D' if k in (3, 4) else 'o', zorder=3)
                label = f'{value:.2f}' if key == 'accuracy_percent' else f'{value:+.3f}' if value else '0.000'
                ax.annotate(label, (value, k), xytext=(7, 0), textcoords='offset points',
                            va='center', ha='left', color=color, fontsize=10,
                            fontweight='bold' if k in (3, 4) else 'normal')
            ax.set_xlim(*limits)
            ax.set_xticks(ticks)
            ax.set_ylim(5.55, -.55)
            ax.set_yticks(range(6), CASES)
            ax.tick_params(axis='y', length=0, pad=9)
            ax.tick_params(axis='x', length=0, pad=5)
            for edge in ['left', 'right', 'top']:
                ax.spines[edge].set_visible(False)
            if i == 0:
                ax.set_title(title, fontsize=12, fontweight='bold', pad=18)
            if j == 0:
                ax.text(-.63, 1.12, f'SEED {seed}', transform=ax.transAxes,
                        fontsize=11, fontweight='bold', color='#33485F')
    fig.text(.055, .951, 'Regularization mitigates unstable 32-anchor repair', fontsize=22, fontweight='bold')
    fig.text(.055, .912, 'All selected repairs still have positive mean and tail ΔNLL relative to the original model.', fontsize=13)
    fig.text(.055, .88, 'Frozen Fashion-MNIST  •  Untrained HCSN body + fitted readout  •  3 seeds on the same 10,000 test rows', fontsize=11, color='#586A7D')
    notes = [
        'Original uses 2,000 fit labels. Exact/selected transport uses 32 or 400 paired teacher anchors; selection uses 1,000 unlabeled calibration inputs.',
        'Supervised refit reuses those 2,000 labels on changed features. Every selected head is byte-identical to its ridge-only candidate; its hard radius is inactive.',
        'ΔNLL = candidate − original; Upper 20% = mean of the 2,000 largest paired ΔNLL values. Lower is better. Accuracy: higher is better.',
        'No post-test tuning. Test rows are shared across seeds and candidates: 10,000 distinct examples, not 30,000 independent examples.',
    ]
    for i, line in enumerate(notes):
        fig.text(.055, .122 - .022 * i, line, fontsize=9.5, color='#526173')
    fig.savefig(target / 'Fashion_MNIST_Stable_Transport_20261230.png', dpi=260)
    fig.savefig(target / 'Fashion_MNIST_Stable_Transport_20261230.pdf')
    plt.close(fig)


def table(headers, data):
    return '\n'.join(['| ' + ' | '.join(headers) + ' |', '| ' + ' | '.join(['---'] * len(headers)) + ' |'] +
                     ['| ' + ' | '.join(str(x) for x in row) + ' |' for row in data])


def render_report(summary):
    main, rows, comparisons = summary['six_cases'], summary['all_candidates'], summary['predeclared_comparisons']
    ledger = summary['resource_ledger']
    text = ['# Fashion-MNIST：固定主体变化下的稳定读出修复\n',
        '## 结果与边界\n',
        '冻结的 21 候选 × 3 种子全部完成，先用训练拆分中的无标签校准输入封存选择，再读取官方 10,000 行测试集。所选 32 锚点修复相对无正则 exact32 的准确率提高 **20.46、20.52、35.69 个百分点**，且三种子的平均和最差 20% 配对 ΔNLL 均大幅降低。',
        '但所有 selected32 / selected400 的测试平均 ΔNLL 和 upper20 ΔNLL 仍大于零，准确率也均低于各自 original。**严格保留原模型能力的 blocker 没有闭合。** 这里检验固定已变化主体下的保留修复，没有安装新能力，也没有训练主体或恢复全模型权重。',
        '六个 family 获选字段的硬预算乘子均为零，且已核对数组与 SHA256：它们与对应 ridge-only 字段逐字节相同。预设字典序规则选出了 joint 标识；本轮获选方案的改善应归因于正则化，不能归因于激活的硬预算。36 个带预算候选中 19 个实际激活，全部保留在完整表中。\n',
        '## 六组主要结果\n',
        '准确率以百分比表示；NLL、配对 ΔNLL 和 KL 均为自然对数单位。ΔNLL = candidate NLL − original NLL；upper20 是每个候选 10,000 个配对差值中最大的 2,000 项之均值，并非两个模型各自尾部均值之差。\n',
        table(['种子', '方案', '正确/10000', '准确率 %', '平均 NLL', '平均 ΔNLL', 'upper20 ΔNLL', 'mean KL', '更新/原头范数'],
              [[r['seed'], r['display_case'], r['correct'], f"{r['accuracy_percent']:.2f}", f"{r['mean_nll']:.6f}",
                f"{r['mean_delta_nll']:+.6f}", f"{r['upper20_delta_nll']:+.6f}", f"{r['mean_forward_kl']:.6f}",
                f"{r['update_to_base_centered_norm_ratio']:.6f}"] for r in main]),
        '\n所有种子和候选使用同一批 10,000 测试样本；不能把三种子视为 30,000 独立样本。没有根据测试结果重选候选或修改网格。图中保留 exact32 的大幅恶化、selected 的残余损失，以及 supervised refit 在种子 8203 的正平均 ΔNLL。\n',
        '## 冻结的比较与选择规则\n',
        '用 1,000 条训练来源的校准输入计算 forward KL(base || candidate)，目标为均值 + 0.25 × 最大 200 项均值。按 (round(score,12), round(centered update norm,12), candidate id) 排序。32、400 和全局分别选择；changed-body unchanged-head 是可行回退项。原主体 base 违反固定变化主体的约束，被排除；supervised refit 信息不同，另作对照。\n',
        table(['种子', '预定比较', '准确率差 pp', '平均 ΔNLL 差', 'upper20 差', 'mean KL 差'],
            [[r['seed'], r['comparison'], f"{r['selected_minus_comparator_accuracy_percent']:+.4f}",
              f"{r['selected_minus_comparator_mean_delta_nll']:+.6f}", f"{r['selected_minus_comparator_upper20_delta_nll']:+.6f}",
              f"{r['selected_minus_comparator_mean_forward_kl']:+.6f}"] for r in comparisons]),
        '\n32/400 比较对象分别是同锚点数的无正则解；global 比较对象是变化主体加原头；最后一组与额外复用真标签的 supervised refit 比较。400 锚点的正则化相对 unregularized400 只有很小的 KL / NLL 改善，且种子 8203 准确率反而低 0.08 个百分点。全局选择在三个种子均为 selected400。',
        'supervised refit 的平均 NLL 在两个种子优于 original，第三个变差；三种子的 upper20 ΔNLL 都为正。不同信息预算不能用于宣称无标签修复胜过监督训练。\n',
        '### 获选参数与预算是否激活\n',
        table(['种子', 'family', '选中 ID', 'λ', 'radius', 'μ', '与 ridge-only 数组/哈希相同'],
            [[r['seed'], r['family'], '`'+r['selected_id']+'`', f"{r['ridge_lambda']:.10g}", f"{r['radius']:.8f}", '0', '是']
             for r in summary['winner_ridge_identity']]),
        '\nλ = eta × ||H1||²_F / (n × 33)，eta ∈ {0.0001, 0.01}；radius = rho × ||center(W0)||F，rho ∈ {0.25, 1}。目标采用每行 1/n 的均方权重、单位特征度量、float64 计算与存储。类公共 logit 分量保持不变；这不赋予未观测输入保留保证。\n',
        '## 数据、模型与信息预算\n',
        '数据为 [Zalando Research 官方 Fashion-MNIST](https://github.com/zalandoresearch/fashion-mnist/tree/b2617bb6d3ffa2e429640350f613e3291e10b141)，原 gzip IDX 与固定提交、长度、MD5、SHA256 均核对。数据选择和数值协议在本工作流读取任何 Fashion-MNIST 图像/标签前冻结；这不表示数据集此前从未公开或从未被他人使用。[原论文](https://arxiv.org/abs/1708.07747)介绍该服饰图像基准。原图 28×28，预处理固定为补零至 32×32、4×4 块平均成 8×8、除以 255；无拟合统计或数据增强。',
        '官方 60,000 训练行以固定 PCG64 种子 20261230 排列：fit 2,000、protect 400、calibration 1,000、unused 56,600，三者不交叉。阶段一只下载训练文件；选择/全部字段/检查点封存核对后，阶段二才下载官方 10,000 测试行。训练标签文件的 60,000 项确实被解码并做值域检查；只有选定 2,000 项传入拟合，protect / calibration 真标签没有用于拟合或选择。',
        '每个种子的 HCSN 主体是固定随机初始化，宽度 32、两层、8,736 参数；平均池化并加截距得到 33 维，读出为 10×33=330 参数，总计 9,066。规定扰动实际改变 2,110 个主体参数。主体未做梯度训练。original 读出用 2,000 个真标签做带正则的中心化 log-probability 最小二乘；监督 refit 在变化特征上复用同一批 2,000 标签。\n',
        table(['方法/阶段', '真标签使用', '教师/特征信息', '说明'], [
            ['Original', '2,000 个 fit 标签', '原主体的 2,000 行特征', '共同起点；主体没有训练'],
            ['Exact32 / 32 family', '新增保护标签 0', '32 对 old/new 特征及完整教师 logits', '仍继承 original 的 2,000 标签信息'],
            ['400 family', '新增保护标签 0', '400 对 old/new 特征及完整教师 logits', '比 32 family 多 368 对教师观测'],
            ['选择', '校准标签 0', '额外 1,000 对输入及教师/候选概率', '三类 selector 共用；不只用 32 个样本'],
            ['Supervised refit', '再次使用相同 2,000 标签', '变化主体的 fit 特征', '新增标签数量 0；新增监督 label-use 2,000/seed'],
            ['最终测试', '10,000 标签，仅评分', '原/变化主体各 10,000 前向/seed', '63 候选共用；不拟合、不选择']]),
        '\n实际研究复用计算，一次提取每个种子的 3,400 行 old/new 训练特征；21 候选共享。所有候选保留完整 400 行保护残差诊断，但该诊断不参与选择。不能把 32-anchor 算法输入行数等同于整个实验仅访问 32 个样本。标签、教师 logits、校准前向与计算时间不是可以互换的预算。\n',
        '## 数值病态与修复范围\n',
        table(['种子', '32 锚点 condition', '400 锚点 condition', '32 归一化最小奇异值', '400 归一化最小奇异值'],
            [[r['seed'], f"{r['anchors32_condition']:.3f}", f"{r['anchors400_condition']:.3f}",
              f"{r['anchors32_normalized_smallest_singular']:.8f}", f"{r['anchors400_normalized_smallest_singular']:.8f}"]
             for r in summary['spectral_diagnostics']]),
        '\nexact32 更新范数为原中心化读出范数的 3.84 / 2.96 / 6.47 倍；selected32 降至 0.227 / 0.263 / 0.288 倍。小奇异方向的无正则放大与本轮观察一致，正则项对这些方向收缩。有限锚点等式或平均损失、教师 KL 较小，均不能推出每个未观测样本真标签 NLL 不变。\n',
    ]
    text.extend(render_accounting(ledger))
    text.extend(['## 全部 63 候选\n',
        '所有数值未经测试后筛选。选中列为测试前封存的 family；同一 ID 可同时为 400/global。CSV 另含完整 λ、radius、μ、校准分数、信息预算、保护残差和字段 SHA256；本表保留每个候选的测试结局。\n'])
    for seed in [8201, 8202, 8203]:
        text.extend([f'### 种子 {seed}\n', table(['候选 ID', '选中', '准确率 %', '平均 ΔNLL', 'upper20 ΔNLL', 'mean KL', '更新比', '预算激活'],
            [['`'+r['candidate_id']+'`', r['selected_for'] or '—', f"{r['accuracy_percent']:.2f}",
              f"{r['mean_delta_nll']:+.6f}", f"{r['upper20_delta_nll']:+.6f}", f"{r['mean_forward_kl']:.6f}",
              f"{r['update_to_base_centered_norm_ratio']:.6f}", '是' if r['budget_active'] else '否']
             for r in rows if r['seed'] == seed]), ''])
    text.extend(['## 可核对的封存身份\n',
        table(['对象', 'SHA256'], [[name, '`'+digest+'`'] for name, digest in EXPECTED.items()]),
        '\nFINAL_SUMMARY.json、ALL_CANDIDATES.csv、SIX_CASES.csv、FROZEN_COMPARISONS.csv 由只读后处理脚本 summarize_results.py 从这些封存结果生成；后处理脚本不是测试前科学源码，不重新训练或选择。图表重绘只读取结果与检查点，不读取原图像/标签。\n'])
    return '\n\n'.join(text)


def render_accounting(ledger):
    return ['## 实际资源计账\n',
        table(['阶段', 'wrapper 墙钟 s', 'wrapper+child CPU s', '峰值 RSS KiB', '主科学阶段墙钟 s'],
            [[r['stage'], f"{r['wrapper_wall_seconds']:.9f}", f"{r['wrapper_and_child_cpu_seconds']:.6f}", r['peak_rss_kib'],
              f"{r['main_stage_wall_seconds']:.9f}"] for r in ledger['stages']]),
        f"\n两阶段 wrapper 合计 {ledger['summed_wrapper_wall_seconds']:.9f} 秒；累计 CPU {ledger['summed_wrapper_and_child_cpu_seconds']:.6f} 秒；阶段峰值最大 {ledger['maximum_stage_peak_rss_kib']:,} KiB。主阶段时间是 wrapper 的子集，不能再次相加。阶段一 wrapper 包含冻结的协议与 21 候选合成资格检查；不使用 Fashion 数据的检查也计入成本。实际执行使用任务专属 HeptaRuntime Colab CPU，单 BLAS 线程；Python 3.13.18、NumPy 2.4.6、SciPy 1.16.3。",
        f"训练压缩下载 {ledger['compressed_training_download_bytes']:,} 字节，测试 {ledger['compressed_test_download_bytes']:,} 字节，总计 {ledger['compressed_dataset_download_bytes']:,} 字节。三种子训练阶段主体前向行数 20,400，测试 60,000，合计 80,400；固定 batch512 共 162 次主体调用。63 候选的测试线性头评分合计 630,000 行，不是 630,000 个独立样本。",
        f"共 2,000 个不同训练标签，original+refit 三种子累计 12,000 次 label-use；10,000 个不同测试标签仅用于固定候选评分。三个检查点参数数组合计 {ledger['checkpoint_parameter_array_bytes_total']:,} 字节，实际 NPZ 文件合计 {ledger['checkpoint_file_bytes_total']:,} 字节。无模型 API、无主体预训练成本。",
        '计账不包含账户分配、任务编排、代理推导、早期模块开发和后续单独的 QR 资格检查；这些不能被混入 22.33 秒科学执行时间。这里没有测量分布式网络通信、去中心化训练加速或大型语言模型训练替代。\n']


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--deliverables', type=Path, required=True)
    args = parser.parse_args()
    args.deliverables.mkdir(parents=True, exist_ok=True)
    protocol, test, rows, primary, comparisons, equalities, counts, spectra = fixed_rows()
    summary = {'schema': 'pft-fashion-final-report-v1', 'derived_after_test': True,
        'fitting_selection_or_data_download_performed': False, 'source_identities': EXPECTED,
        'all_63_candidates_retained': True, 'distinct_test_rows': 10000, 'test_rows_shared_across_seeds': True,
        'candidate_failures': 0, 'all_selected_repairs_positive_mean_and_upper20_delta_nll': all(
            r['mean_delta_nll'] > 0 and r['upper20_delta_nll'] > 0 for r in primary if r['display_case'] in ['Selected 32', 'Selected 400']),
        'hard_budget_candidate_count': sum(r['radius'] is not None for r in rows),
        'hard_budget_active_count': sum(r['budget_active'] for r in rows),
        'winner_ridge_identity': equalities, 'six_cases': primary, 'all_candidates': rows,
        'predeclared_comparisons': comparisons, 'spectral_diagnostics': spectra,
        'resource_ledger': resource_ledger(counts), 'scientific_scope': protocol['scope'],
        'completed_test_at_utc': test['completed_at_utc']}
    out = HERE / 'results'
    write_json(out / 'FINAL_SUMMARY.json', summary)
    write_csv(out / 'ALL_CANDIDATES.csv', rows)
    write_csv(out / 'SIX_CASES.csv', primary)
    write_csv(out / 'FROZEN_COMPARISONS.csv', comparisons)
    (out / 'RESULTS_ZH.md').write_text(render_report(summary))
    for source, name in [(out / 'RESULTS_ZH.md', 'Fashion_MNIST_Stable_Transport_Report_ZH_20261230.md'),
        (out / 'ALL_CANDIDATES.csv', 'Fashion_MNIST_All_63_Candidates_20261230.csv'),
        (out / 'SIX_CASES.csv', 'Fashion_MNIST_Six_Cases_20261230.csv'),
        (out / 'FROZEN_COMPARISONS.csv', 'Fashion_MNIST_Frozen_Comparisons_20261230.csv'),
        (out / 'FINAL_SUMMARY.json', 'Fashion_MNIST_Final_Summary_20261230.json')]:
        shutil.copyfile(source, args.deliverables / name)
    draw_figure(primary, args.deliverables)
    manifest = {'schema': 'pft-fashion-report-deliverables-v1', 'postprocessing_script_sha256': sha(__file__),
        'no_fit_selection_or_raw_data_read': True, 'matplotlib_version': matplotlib.__version__, 'files': [
            {'file': p.name, 'bytes': p.stat().st_size, 'sha256': sha(p)}
            for p in sorted(args.deliverables.iterdir()) if p.is_file() and p.name != 'DELIVERABLE_MANIFEST.json']}
    write_json(args.deliverables / 'DELIVERABLE_MANIFEST.json', manifest)
    write_json(out / 'DELIVERABLE_MANIFEST.json', manifest)
    print(json.dumps({'complete': True, 'all_candidates': len(rows), 'main_cases': len(primary),
        'predeclared_comparisons': len(comparisons), 'deliverables': str(args.deliverables),
        'summed_wrapper_wall_seconds': summary['resource_ledger']['summed_wrapper_wall_seconds']}))


if __name__ == '__main__':
    main()
