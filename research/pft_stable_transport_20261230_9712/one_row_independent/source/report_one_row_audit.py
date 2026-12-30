"""Derive public tables and a report from the immutable single-row audit only."""
import argparse
import csv
import hashlib
import json
from decimal import Decimal
from pathlib import Path
import zipfile


AUDIT_SHA = '8b1e2363aa70eebacf24216ff891b324a90b2dad6a03e699e0fae64f03a755bb'
PRIOR_AUDIT_SHA = '3fcbffbe37be4379905030179462de99df5fe34b8354cd16e9572ae73609ceb3'
LABELS = {
    'largest_positive_head_float32': '正头系数行 / F32',
    'largest_positive_head_float16': '正头系数行 / F16→F32',
    'most_negative_head_float32': '负头系数行 / F32',
    'most_negative_head_float16': '负头系数行 / F16→F32',
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def put(path, text):
    encoded = text.encode('utf-8')
    if path.exists() and path.read_bytes() != encoded:
        raise ValueError('refuse to overwrite different derived output: '+path.name)
    path.write_bytes(encoded)


def write_csv(path, rows):
    import io
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    put(path, stream.getvalue())


def interval(value):
    return '['+value['lower_decimal']+', '+value['upper_decimal']+']'


def approx(value, digits=6):
    return format(Decimal(value['lower_decimal']), '.'+str(digits)+'f')


def assert_public(value):
    if isinstance(value, dict):
        if {'numerator', 'denominator'} <= set(value):
            raise ValueError('private rational witness in public material')
        for item in value.values():
            assert_public(item)
    elif isinstance(value, list):
        for item in value:
            assert_public(item)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    root = args.root
    results = root/'results'
    audit_path = results/'ONE_ROW_INDEPENDENT_AUDIT.json'
    if sha(audit_path) != AUDIT_SHA:
        raise ValueError('original independent audit identity changed')
    audit = json.loads(audit_path.read_text())
    assert_public(audit)
    if len(audit['records']) != 4 or audit['probability_threshold_counts'] != {
            'at_least_exact_0_9': 12, 'strictly_below_exact_0_9': 12, 'unresolved': 0}:
        raise ValueError('unexpected fixed audit coverage')
    groups, profiles = [], []
    for record in audit['records']:
        profile = {key: record[key] for key in ['id', 'row_index', 'storage_profile', 'row_bytes']}
        for key in ['update_norm', 'relative_to_original_row', 'relative_to_original_exact_merged_body',
                    'relative_to_previous_four_row_scale', 'max_abs_native_vs_stored_f64']:
            for end in ['lower', 'upper']:
                profile[key+'_'+end] = record[key][end+'_decimal']
        profile.update(record['probability_threshold_counts'])
        profile['unique_target_argmax_groups'] = record['native_target_unique_argmax_groups']
        profile['radius_constraint'] = 'none'
        profiles.append(profile)
        for group in record['groups']:
            item = {key: record[key] for key in ['id', 'row_index', 'storage_profile']}
            item.update({key: group[key] for key in ['group', 'target_slot', 'argmax_slot', 'target_unique_argmax']})
            for key in ['target_probability', 'minimum_target_margin']:
                for end in ['lower', 'upper']:
                    item[key+'_'+end] = group[key][end+'_decimal']
            item['exact_0_9_threshold_status'] = group['exact_0_9_threshold_status']
            groups.append(item)
    write_csv(results/'ONE_ROW_STRICT_PROBABILITIES.csv', groups)
    write_csv(results/'ONE_ROW_FOUR_CANDIDATES.csv', profiles)

    lines = [
        '# 单行构造：四个固定候选的独立审计', '',
        '**四个候选的原生 F32 输出均在全部 6 个历史组上得到唯一正确答案；严格概率核验保留了 12/24 组低于 0.9 的结果。** '
        '这四个候选共同使用 3 个已暴露训练样本的两种选项顺序，没有独立留出。每个候选都被保留，没有按结果择优。', '',
        '本实验开放了原始主体矩阵第 4 行以外的一个基底行，并取消更新半径约束。实际行更新范数约 4023–6384，'
        '相当于原完整主体范数约 205–326 倍。因此它支持这组固定有限样本上的可构造性，不能替代此前小半径、较小支持集下的失败结果。', '',
        '## 四个候选', '',
        '下表范数和倍数为便于阅读的舍入值；CSV 与 JSON 保留严格向外十进制区间。F16 候选存储后以 F32 重载进入原生图。', '',
        '| 固定候选 | 行 | 原生唯一正确 | p ≥ 9/10 | p < 9/10 | 行更新范数（约） | /原完整主体范数（约） | 原生与存储 F64 最大 logit 差 |',
        '|---|---:|---:|---:|---:|---:|---:|---:|',
    ]
    for record in audit['records']:
        counts = record['probability_threshold_counts']
        lines.append('| '+LABELS[record['id']]+' | '+str(record['row_index'])+' | 6/6 | '+
                     str(counts['at_least_exact_0_9'])+'/6 | '+str(counts['strictly_below_exact_0_9'])+'/6 | '+
                     approx(record['update_norm'])+' | '+approx(record['relative_to_original_exact_merged_body'])+' | '+
                     format(record['reported_native_vs_f64_gap'], '.10g')+' |')
    lines += [
        '', '## 24 组严格概率区间', '',
        '概率对象是**归档原生 F32 logits 作为精确二进制有理数时的实数 softmax**。'
        '这里没有把另一次舍入的 Torch softmax 当作同一对象。阈值是精确有理数 9/10，'
        '不是 Python 的二进制浮点字面值 0.9。以下每个端点均向外舍入到 18 位小数，并已用精确有理数核验方向。', '',
        '| 候选 | 历史组 | 目标槽 | 目标概率严格包含区间 | 与精确 9/10 比较 |',
        '|---|---:|---:|---|---|',
    ]
    for record in audit['records']:
        for group in record['groups']:
            comparison = '≥' if group['exact_0_9_threshold_status'] == 'at_least_exact_0_9' else '<'
            lines.append('| '+LABELS[record['id']]+' | '+str(group['group'])+' | '+str(group['target_slot'])+
                         ' | '+interval(group['target_probability'])+' | '+comparison+' |')
    lines += [
        '', '以上 24 组全部具有严格正的最小目标间隔；最小值为 '
        '`3.97640132904052734375`。argmax 证明直接比较归档 F32 bits 的精确有理数差值，不依赖 softmax 或显示精度。', '',
        '## 独立核验的证据范围', '',
        '- 协议、执行源码、输入、候选清单、构造封存和原生结果均按 SHA-256 绑定；四个固定候选、40 个候选数组和 9 个原生数组完整覆盖。',
        '- 行 454 与行 420 分别符合冻结的最大正头系数和最小负头系数规则；用精确原始存储系数合成头重新比较，也得到相同行。',
        '- 对每个候选核对原行快照、存储行、F16/F32 转换和重载字节；从原始主体重建声明的一行替换，逐字节验证其他基底行不变。',
        '- 归档 baseline logits 与原捕获值逐位一致；原执行报告 H1、Z、H3 和 logits baseline 均逐位一致。原生固定因子保留检查与封存执行源码一同绑定。',
        '- **完整原生执行后权重缓冲区没有单独归档。** 其他权重的证据由独立重建、原执行逐字节检查和已绑定源码组成；不能称为独立读取了所有执行后完整权重。',
        '- 更新平方范数用精确 Fraction 求和；完整主体分母包含原始基底及前四行原 LoRA 的精确实数合成。平方根用有理区间包围，区别于原报告的 F64 合成范数。',
        '- 原生 F32 与存储 F64 参考输出的最大差值用精确二进制有理数相减；四项均与原报告值完全相等。', '',
        '## 保留的失败与限定', '',
        '两个构造分支的 `computed_y_ge_one` 都是 false：正头系数行的最小存储 y 为 '
        '`0.9999999999999991`，负头系数行为 `0.9999999999999929`。这些值仍为正，'
        '原浮点二分括区检查通过；没有截断到 1、重新构造或隐藏这些标志。原 64 步 F64 二分的括区残差是浮点诊断，'
        '不被提升为严格实数 GELU 逆函数区间证明。', '',
        '此前 12 个受半径约束候选的原生目标命中仍为 0/6；旧独立逐步审计总标志仍为 false，'
        '70 个接受步中 68 个满足严格记录下界比较，另 2 个各相差 2^-52。独立的终点区间验证另有范围，'
        '本单行实验不修改这些记录。旧审计身份为 `'+PRIOR_AUDIT_SHA+'`。', '',
        '本结果不证明未知原权重可唯一反演、独立样本泛化、无损保留、训练效率优势、半径受限可达性或生产模型修改。'
        '没有新数据选择，没有新的优化调用，也没有为本审计额外执行模型前向。', '',
        '## 严格计算与控制', '',
        '目标概率通过最大 logit 平移后，对非负精确 margin 的 exp(-margin) 作有理区间求和。'
        '有限范围使用有严格尾界的级数；大范围使用由 e>2 推出的保守尾界。目标分子与分母共用项按单调性组合，'
        '避免把同一个目标项作为独立重复项。控制包括均匀 1/7、错误重复目标分母得到 1/8 的负控制、'
        '精确 9/10 上下两侧、非最大目标、共同平移不变性、浮点阈值差异、带符号向外转换和 F16 整数范数对照。'
        '这些控制在读取本轮实际运行结果前执行。', '',
        '本次审计 import 后耗时 '+format(audit['cost']['wall_seconds_after_import'], '.6f')+' 秒，进程 CPU '+
        format(audit['cost']['process_cpu_seconds'], '.6f')+' 秒，峰值 RSS '+str(audit['cost']['peak_rss_kib'])+' KiB。', '',
        '## 可追溯文件', '',
        '- `ONE_ROW_INDEPENDENT_AUDIT.json`：完整公开结构化审计，SHA-256 `'+AUDIT_SHA+'`。',
        '- `ONE_ROW_FOUR_CANDIDATES.csv`：全部四个候选、严格范数及倍数区间。',
        '- `ONE_ROW_STRICT_PROBABILITIES.csv`：全部 24 组概率、margin 和阈值比较。',
        '- `source/audit_one_row.py` 与未修改的 `source/rational_gelu_intervals.py`：独立审计计算。',
        '- `ONE_ROW_PROBABILITY_WITNESSES.private.json`：精确分子分母、原生分数及平方范数，仅私有保存；SHA-256 `'+audit['private_witness_sha256']+'`。',
        '', '公开包采用明确文件名单，不包含原始候选行、logits、私有 witness、本机绝对路径或账户标识。', '',
    ]
    put(results/'ONE_ROW_INDEPENDENT_AUDIT_ZH.md', '\n'.join(lines))
    readme = '''# Independent single-row audit evidence

This package audits the four original fixed candidates without fitting, selection, or model forward execution.
All 24 archived native-F32 score groups have a unique correct argmax. Exactly 12 real-softmax probabilities are
at least the exact rational 9/10, and exactly 12 are strictly below it. The large unbounded single-base-row edit
does not replace earlier constrained-edit failures. Read the Chinese report and all four/24-row tables.

The public result is SHA-bound to the original private inputs, construction archive, executed source manifest,
and native score archive. Private rational witnesses and model arrays are intentionally separate. Full post-native
weight buffers were not archived; preservation evidence includes declared-buffer reconstruction and executed
source/runtime byte checks. Numerical inverse-GELU brackets remain floating diagnostics.

## Reproduce the derived report

Run `python source/report_one_row_audit.py --root .` from this package. It only reads the fixed public audit.
An identical existing derived file may be retained; a different existing file is rejected.

## Reproduce the private audit with authorized original evidence

The audit depends on Python 3 and NumPy, plus the included standard-library rational helper.
Use `python source/audit_one_row.py --help` for explicit paths and required protocol/source/seal/native hashes.
The original frozen construction source tree, original input and input manifest, candidate archive/seal,
and native arrays/results must be supplied from their authorized private evidence set. The output directory
must be new. The auditor creates an exact private witness with mode 0600 and a separate public summary.

This report package is a derived artifact. Its creation does not rerun construction or native replay.
'''
    put(root/'README.md', readme)
    paths = [root/'README.md', root/'ONE_ROW_AUDIT_SYNTHETIC_CONTROLS.json', audit_path,
             results/'ONE_ROW_INDEPENDENT_AUDIT_ZH.md', results/'ONE_ROW_FOUR_CANDIDATES.csv',
             results/'ONE_ROW_STRICT_PROBABILITIES.csv', root/'source/audit_one_row.py',
             root/'source/rational_gelu_intervals.py', Path(__file__).resolve()]
    files = []
    for path in paths:
        relative = path.relative_to(root).as_posix()
        if '.private.' in relative:
            raise ValueError('private file in public allowlist')
        payload = path.read_text()
        if any('/'+name+'/' in payload for name in ['workspace', 'tmp', 'home']):
            raise ValueError('local identity/path in public artifact: '+relative)
        if path.suffix == '.json':
            assert_public(json.loads(payload))
        files.append({'path': relative, 'bytes': path.stat().st_size, 'sha256': sha(path)})
    manifest = {'schema': 'hepta.one_row.audit_public_manifest.v1', 'audit_sha256': AUDIT_SHA,
                'private_arrays_included': False, 'private_rational_witness_included': False,
                'derived_without_model_or_fit': True, 'files': files}
    manifest_path = root/'ONE_ROW_AUDIT_PUBLIC_MANIFEST.json'
    put(manifest_path, json.dumps(manifest, indent=2, ensure_ascii=False)+'\n')
    destination = root/'ONE_ROW_INDEPENDENT_PUBLIC_EVIDENCE.zip'
    import io
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for path in paths+[manifest_path]:
            item = zipfile.ZipInfo(path.relative_to(root).as_posix(), date_time=(2026, 12, 30, 0, 0, 0))
            item.compress_type = zipfile.ZIP_DEFLATED
            item.external_attr = 0o644 << 16
            archive.writestr(item, path.read_bytes())
    if destination.exists() and destination.read_bytes() != stream.getvalue():
        raise ValueError('refuse to overwrite different public archive')
    destination.write_bytes(stream.getvalue())
    print(json.dumps({'manifest_sha256': sha(manifest_path), 'archive_sha256': sha(destination),
                      'archive_bytes': destination.stat().st_size, 'public_files': len(paths)+1,
                      'audit_unchanged': sha(audit_path) == AUDIT_SHA}, indent=2))


if __name__ == '__main__':
    main()
