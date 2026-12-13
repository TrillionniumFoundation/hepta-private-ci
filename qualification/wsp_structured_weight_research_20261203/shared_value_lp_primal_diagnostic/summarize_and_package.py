"""Publish saved diagnostic aggregates and immutable evidence; no science replay."""
from pathlib import Path
from fractions import Fraction
import hashlib
import json
import shutil
import zipfile

ROOT = Path('/tmp/wsp-20a6-neuron/stored_primal_diagnostic_v1')
SAFE = Path('/tmp/wsp-20a6-neuron/publication_stored_primal_diagnostic_v1')


def pin(path):
    raw = Path(path).read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def display(value):
    if type(value) is dict:
        if set(value) == {'numerator_hex', 'denominator_hex'}:
            return float(Fraction(int(value['numerator_hex'], 16), int(value['denominator_hex'], 16)))
        return {key: display(x) for key, x in value.items()}
    if type(value) is list:
        return [display(x) for x in value]
    return value


def save(path, value):
    with Path(path).open('x') as stream:
        json.dump(value, stream, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write('\n')


result_path = ROOT/'actual_v1/RESULT.json'
cost_path = ROOT/'owner_v1/EXTERNAL_COST.json'
assert pin(result_path)['sha256'] == '122274ebf819d1a5d175fa65419d415e6a8f4fa7816c5dea481c7de4252d2115'
assert pin(cost_path)['sha256'] == '88dc89c7e7a6cfe310a72c7a4d2ec581a95ae05e21f0b63f5f9a54f3c97f3cd0'
r = json.loads(result_path.read_bytes())
c = json.loads(cost_path.read_bytes())
assert c['status'] == 'COMPLETE_WITHIN_BUDGET' and c['exit_code'] == 0 and c['child_reaped'] is True
assert r['source']['sha256'] == 'abd94ff754555c74449af8231727814239e70f971b028beae8b22422d85cba29'
assert r['protocol_sha256'] == 'b9a9d9a37b6e41bf825f1d8ce37d2c240c8606b0855604c009802988cd45abab'
sb, sp, rows = [display(r[key]) for key in ('sphere_and_boxes', 'selectors_and_products', 'original_rows')]
summary = {'status': 'COMPLETE_FIXED_POINT_DIAGNOSTIC_MULTIPLE_RELAXATION_GAPS_NO_MODEL_CLAIM',
           'executed_result': pin(result_path), 'executed_owner_cost': pin(cost_path),
           'source': r['source'], 'protocol_sha256': r['protocol_sha256'],
           'point': r['point'], 'B_result': r['B_result'],
           'all_decisions_exact_Fraction_display_only_is_rounded': True,
           'sphere_and_boxes': sb, 'selectors_and_products': sp, 'original_rows': rows,
           'work': r['work'], 'waited_child_CPU_seconds': c['waited_child_CPU_seconds'],
           'owner_CPU_seconds': c['owner_CPU_seconds'], 'combined_CPU_seconds': c['combined_CPU_seconds'],
           'wall_seconds': c['wall_seconds'], 'child_maxrss_KiB': c['child_maxrss_KiB'],
           'profile': c['process_accounting_profile'], 'unknown_descendant_family_runtime_verification': False,
           'limitations': r['interpretation'], 'all_original16_seen_dev': True,
           'new_model_or_global_no_go': False, 'no_point_repair_or_extra_optimizer': True}
save(ROOT/'PUBLIC_RESULT.json', summary)
report = f'''# 固定 LP 点的精确诊断：球外、分数选择与乘积缺口并存

本次一次只读执行完成了全部预注册项目。B 返回的 epsilon=0 数值点不能作为原权重球内可行模型：它的权重修改平方范数达到原预算的 **{sb['delta_squared_over_R0_squared']:.9f} 倍**，同时存在显著分数动作与真实乘积偏差。这些观察只描述这一个已保存的数值点，不排除其他原球内解，也不构成新的候选或部署结果。

## 完整检查结果

| 检查 | 本次结果 | 含义 |
|---|---:|---|
| 原 delta147 平方范数 | {sb['delta_squared']:.12f} | 只读取保存变量，没有生成 q0+delta checkpoint |
| 原 R0 平方 | {sb['original_R0_squared']:.12f} | 原 cce6 中心和预算未改变 |
| 平方范数 / 原预算 | {sb['delta_squared_over_R0_squared']:.9f} | 该点明确在原球外 |
| 全 4882 个 z 中非精确 0/1 | {sp['selector_classification']['neither_zero_nor_one']} | 不把近端点数强制四舍五入成动作 |
| 预声明 2^-20 区间内的显著分数 z | {sp['selector_classification']['interior_by_fixed_2powminus20']} | 分数混合远超机器边界误差 |
| 全 1169 个真实乘积中非零残差 | {sp['product_residual_y_minus_z_u']['negative'] + sp['product_residual_y_minus_z_u']['positive']} | McCormick 包络未给出 y=z*T_a(v) |
| 最大真实乘积偏差 | {sp['product_residual_y_minus_z_u']['max_abs']:.12f} | 量级约 0.096，而不是数值舍入尾差 |
| 最大真实分数 Bellman 残差 | {sp['true_fractional_Bellman_residual']['max_abs']:.12f} | 即使允许动作混合，该保存 v 也未满足真实递推 |
| 全 8634 变量盒的精确越界数 | {sb['box_violations']} | 最大 {sb['max_box_violation']:.12g}，完整保留 |
| 全 24891 原有理行的精确负 slack 数 | {rows['all_original_rows']['negative']} | 不能把浮点容差接受转换成精确 LP 可行 |
| 原行最差 slack | {rows['all_original_rows']['most_negative']:.12g} | 预声明归一化 2^-20 阈值之外为 0 行；阈值不消除负数 |

所有判定由原 F64 字的精确 dyadic/Fraction 完成；表中小数只是近似显示。原始 epsilon 字为正零，并未加入原约束补偿误差。全部 2130 个 sum-z 等式、2130 个残差分解、3713 个常量 product 和 12780 个消元恒等式都已检查。全部 2730 个单例 score 子系统仍与 A 的原行/H 字节身份相符。

盒违反细分为 140 个 value、3 个 selector 和 1 个 product；delta 坐标盒和绝对值辅助盒没有违反。原 score 行有 541 个精确负 slack，最差约 -8.618e-15。它们都是本点的真实精确缺口，未被更大的描述阈值改写成通过。

## 科学解释

本点同时利用了球的多面体外包以及分数动作/乘积包络。仅将权重投影回球或将 selector 逐项取整，都没有本次协议的合法性或效果保证；本次没有做这些修补。多个缺口同时出现，也不能证明“只收紧其中某一项就能解决问题”。

该诊断给出了下一步选择数值提案方法的具体依据：必须处理真实球约束和共享 Bellman 乘积，不能再用 epsilon=0 当模型质量证据。另附的最小 delta 范数弱对偶推导只是一项后续理论备选；未选求解器、未执行新优化，也没有扩大原 floor 或范数预算。

## 成本、代码与前件

唯一执行的完整成本为 child {c['waited_child_CPU_seconds']:.6f} + owner {c['owner_CPU_seconds']:.6f} = **{c['combined_CPU_seconds']:.6f} CPU 秒**，墙钟 **{c['wall_seconds']:.6f} 秒**，低于固定 30CPU/45wall 上限。所有五份完整私有残差输出的 SHA 和 extent 核对均计入。没有新的 LP、模型/隐层前向、source49 RN 重算、策略/上界 DP、神经反向、新世界或参数候选。

执行源为 `abd94ff754555c74449af8231727814239e70f971b028beae8b22422d85cba29`，批准协议为 `b9a9d9a37b6e41bf825f1d8ce37d2c240c8606b0855604c009802988cd45abab`。科学源码在执行后没有改变。owner 使用经过独立静态 peer 的固定单 child 可移植口径；它完整等待这个 child，不宣称可在当前环境验证任意未知后代进程族。未执行的 procfs owner 草稿和最初待审稿均保留。

仍限原 16 个反复使用的开发图、cce6 fit11 原 Q147/R0、固定 H49/B49、M134/0cc floor 与 A 的目标条件 WAIT7 切削。fresh128 未用于本方法或本诊断。score 是必要 OUTER，研究图固定终止通道不被当成真实金融 Put 或完整生产 NDU。

证据：本目录 `EXECUTED_RESULT_AGGREGATES.json` 保留执行输出原字节及所有有理聚合；`EXTERNAL_COST.json` 保留完整原 owner 收据；`PUBLIC_RESULT.json` 供阅读的近似显示。完整点/图/H/逐项残差在单独私有证据包中，安全发布子集不包含这些原件。
'''
with (ROOT/'REPORT_ZH.md').open('x') as stream:
    stream.write(report)
SAFE.mkdir(exist_ok=False)
safe_copies = {'diagnose.py': ROOT/'diagnose.py', 'run_once.py': ROOT/'run_once.py',
    'METHOD_ZH.md': ROOT/'METHOD_ZH.md', 'PROTOCOL_FROZEN.json': ROOT/'PROTOCOL_FROZEN.json',
    'SOURCE_AUDITED_SINGLE_CHILD_SCOPE.json': ROOT/'SOURCE_AUDITED_SINGLE_CHILD_SCOPE.json',
    'ROOT_AND_PEER_APPROVAL_RECORD.json': ROOT/'ROOT_AND_PEER_APPROVAL_RECORD.json',
    'PORTABLE_OWNER_FIX.diff': ROOT/'PORTABLE_OWNER_FIX.diff', 'REPORT_ZH.md': ROOT/'REPORT_ZH.md',
    'PUBLIC_RESULT.json': ROOT/'PUBLIC_RESULT.json', 'EXECUTED_RESULT_AGGREGATES.json': result_path,
    'EXTERNAL_COST.json': cost_path, 'CHILD_COMPLETE_COST.json': ROOT/'actual_v1/COMPLETE_COST.json',
    'INPUT_DEPENDENCY_LOCATOR.json': ROOT/'INPUT_DEPENDENCY_LOCATOR.json',
    'NEXT_METHOD_MINIMUM_DELTA_NORM_THEORY_ZH.md': ROOT/'NEXT_METHOD_MINIMUM_DELTA_NORM_THEORY_ZH.md',
    'summarize_and_package.py': ROOT/'summarize_and_package.py'}
for name, path in safe_copies.items():
    shutil.copyfile(path, SAFE/name)
private = {name: value for name, value in r['private_evidence'].items()}
save(SAFE/'PRIVATE_EVIDENCE_PINS_ONLY.json', private)
safe_manifest = {path.name: pin(path) for path in sorted(SAFE.iterdir()) if path.is_file()}
save(SAFE/'MEMBER_SHA256.json', safe_manifest)
safe_zip = ROOT/'STORED_PRIMAL_DIAGNOSTIC_SAFE_PUBLICATION.zip'
with zipfile.ZipFile(safe_zip, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
    for path in sorted(SAFE.iterdir()):
        archive.write(path, path.name)
original_container = Path('/tmp/wsp-20a6-neuron/shared_value_lp_v1/SHARED_VALUE_LP_COMPLETE_PRIVATE.zip')
assert pin(original_container)['sha256'] == 'ff67d28b8398fb90072736bbbb06d1f333d92ff6d7e2accd6489bf652c297380'
full_zip = ROOT/'STORED_PRIMAL_DIAGNOSTIC_COMPLETE_PRIVATE.zip'
members = []
with zipfile.ZipFile(full_zip, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
    for path in sorted(ROOT.rglob('*')):
        if not path.is_file() or path.suffix == '.zip' or '__pycache__' in path.parts:
            continue
        name = path.relative_to(ROOT).as_posix()
        archive.write(path, name)
        members.append({'member': name, **pin(path)})
    archive.write(original_container, 'complete_original_B_inputs/SHARED_VALUE_LP_COMPLETE_PRIVATE.zip', compress_type=zipfile.ZIP_STORED)
    members.append({'member': 'complete_original_B_inputs/SHARED_VALUE_LP_COMPLETE_PRIVATE.zip', **pin(original_container)})
    for path in sorted(SAFE.iterdir()):
        archive.write(path, 'safe_publication/'+path.name)
    archive.writestr('FULL_MEMBER_SHA256.json', json.dumps(members, sort_keys=True, indent=2)+'\n')
receipt = {'safe_directory': str(SAFE), 'safe_archive': pin(safe_zip), 'complete_archive': pin(full_zip),
           'executed_result': pin(result_path), 'executed_cost': pin(cost_path),
           'publication_summary_only_no_scientific_replay': True, 'original_executed_bytes_preserved': True}
save(ROOT/'PUBLICATION_PACKAGING_RECEIPT.json', receipt)
print(json.dumps(receipt, sort_keys=True))
