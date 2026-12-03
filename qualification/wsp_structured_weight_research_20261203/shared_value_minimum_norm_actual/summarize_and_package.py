"""Read immutable completed PDHG evidence; no numerical trajectory or models."""
import hashlib
import json
from fractions import Fraction
from pathlib import Path
import shutil
import time
import zipfile

START_CPU, START_WALL = time.process_time(), time.monotonic()
ROOT = Path('/tmp/wsp-20a6-neuron/shared_value_minimum_norm_v1')
SAFE = Path('/tmp/wsp-20a6-neuron/publication_shared_value_minimum_norm_v1')

def pin(path):
    raw = path.read_bytes()
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def read(path, expected=None):
    value = pin(path)
    if expected is not None:
        assert value['sha256'] == expected
    return json.loads(path.read_bytes())

def save(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n')

def approximate(value):
    if isinstance(value, dict):
        if set(value) == {'numerator_hex', 'denominator_hex'}:
            return float(Fraction(int(value['numerator_hex'], 16), int(value['denominator_hex'], 16)))
        return {key: approximate(item) for key, item in value.items()}
    if isinstance(value, list):
        return [approximate(item) for item in value]
    return value

r = read(ROOT/'actual_v1/RESULT.json', '999b952269510eab202d68f718cdbcf568d19b1a8a41a25ceac54ced2739101e')
p = read(ROOT/'PROTOCOL_FROZEN.json', '09ecfc6b825c60aa8252f9e95538477c6e6ef6b37e3c81dbb19d86d6b8798342')
c = read(ROOT/'owner_v1/EXTERNAL_COST.json')
assert c['status'] == 'COMPLETE_WITHIN_BUDGET'
assert c['child_result'] == pin(ROOT/'actual_v1/RESULT.json')
assert r['source'] == p['source'] and r['protocol_sha256'] == c['protocol_sha256']
assert r['numeric_iterations'] == 8192 and r['strict_original_ball_goal_exclusion'] is False
for spec in r['artifacts'].values():
    assert pin(Path(spec['path'])) == spec
certificate = approximate(r['certificate_aggregates'])
terminal = approximate(r['terminal_diagnostic_aggregates'])
trajectory = read(Path(r['numeric_trajectory']['path']))
public = dict(schema='hepta-minimum-norm-PDHG-postrun-safe-summary-v1',
    scope='One bounded mathematical convex proposal on original16 seen-dev; no checkpoint, no neural training, no global goal resolution.',
    status='COMPLETE_WITHIN_BUDGET_EXACT_DIRECTION_INCONCLUSIVE',
    result=pin(ROOT/'actual_v1/RESULT.json'), cost=pin(ROOT/'owner_v1/EXTERNAL_COST.json'),
    source=r['source'], protocol=pin(ROOT/'PROTOCOL_FROZEN.json'),
    numerical_iterations=r['numeric_iterations'], numeric_phase_CPU_seconds=trajectory['phase_CPU_seconds'],
    numeric_phase_wall_seconds=trajectory['phase_wall_seconds'],
    certificate_decimal_approximations=certificate, terminal_decimal_approximations=terminal,
    exact_aggregate_authority='Unchanged ORIGINAL_RESULT.json contains every Fraction aggregate; decimal values here are presentation only.',
    raw_field_scope_note='terminal_diagnostic_aggregates.exact_primal_in_original_ball means the point passes exact polyhedron feasibility AND the sphere. The nested sphere_and_boxes.inside_original_ball alone is true; the full point is infeasible.',
    cost_seconds={k:c[k] for k in ('waited_child_CPU_seconds','owner_CPU_seconds','combined_CPU_seconds','wall_seconds')},
    original_point_norm_squared_ratio=4.016217126726655,
    work=r['work'], no_earlier_direction_selected=True, no_retry=True,
    no_larger_neural_ball_extrapolation=True,
    remains_unresolved=['Original-ball all-state floor plus all16 root-optimality goal.',
       'Exact feasibility of this relaxed convex system.',
       'Whether sphere, selectors or product relaxation alone accounts for prior LP feasibility.'])
save(SAFE/'PUBLIC_RESULT.json', public)
for name in ('program.py','run_once.py','PROTOCOL_FOR_REVIEW.json','PROTOCOL_FROZEN.json','METHOD_ZH.md',
             'ROOT_REVIEW_APPROVAL.json','SOURCE_AUDITED_SINGLE_CHILD_SCOPE.json','NUMERIC_PROFILE.json',
             'INPUT_DEPENDENCY_LOCATOR.json','PREPARATION_RECEIPT.json','summarize_and_package.py'):
    assert not (SAFE/name).exists()
    shutil.copyfile(ROOT/name, SAFE/name)
for source, destination in [('actual_v1/RESULT.json','ORIGINAL_RESULT.json'),
                            ('actual_v1/COMPLETE_COST.json','COMPLETE_COST.json'),
                            ('owner_v1/EXTERNAL_COST.json','EXTERNAL_COST.json')]:
    shutil.copyfile(ROOT/source, SAFE/destination)
save(SAFE/'PRIVATE_ARTIFACT_MANIFEST.json', {'private_numeric_artifacts':r['artifacts'],
    'exclusion':'No original H/model/graph/CSR/primal/dual vector/certificate coordinate payload copied into safe subset.'})

report = '''# 原 L2 权重预算下的最小范数必要松弛：一次 PDHG 结果

本次完成了固定 8192 次数学优化更新，完整成本为 26.027907 CPU 秒、25.982266 墙钟秒。终点精确证书没有排除原球，研究目标仍未定。没有新神经前向、神经反向、梯度训练、RN 重放、策略 DP 或 checkpoint 创建。

## 问题与结论范围

目标沿用原 cce6-fit11、Q147 原球、固定 H49/B49 和 16 个已见开发图。价值地板仍为 M134 上的精确固定 B 最优值 U，其他状态为 0cc 候选的精确值。所解问题为在 24891 条原始必要线性约束和全部辅助变量有限盒中最小化 1/2 ||δ||²；分数动作和 McCormick 乘积松弛完整保留。A 阶段的 WAIT7 切削仅属于该固定目标。

一次轨迹从原 B 的完整数学变量点开始，双变量为零；采用预先固定的对角 PDHG 更新，保存 0、256、1024、4096、8192 的轨迹，但只检验 8192 终点乘子。没有挑选较好中间点。数值阶段耗时 9.879591 CPU 秒，其余成本包括原始系数重建、算术绑定、精确证书和完整终点诊断。总成本由唯一已等待 child 与 owner 全部 RUSAGE_SELF 合计，明确不是未知后代族的运行时证明。

## 原始系数上的精确终点检查

8486 个非零非负乘子按原行尺度恢复后，得到 T = 0.21939052979720786，||g||² = 0.2141701650900046；原 R0² = 0.383809025076494。严格判据 T > 0 且 T² > R0² ||g||² 未成立，平方差为 -0.0340682376989669。

同一方向给出固定线性必要系统的范数平方下界 0.2247381400881494，及弱对偶目标下界 0.1123690700440747。它们低于原球判定阈值，不构成 no-go。Big-M 与误差上界使用固定 R0，不由这些数值外推更大权重球。

## 终点为什么不能变成模型

终点 δ² = 0.21092666470892377，约为原球平方的 0.5495615030597198，单独的 δ 确实在球内。但全部 24891 条原始精确行仍有 4092 条负残差，最小为 -0.006570092841446254；33 个 value 盒存在约 1.015e-16 的精确越界。终点不是原凸系统的精确可行点，因此没有合法 primal upper bound，也没有 primal-dual gap。

4882 个 selector 中，4158 个既非 0 也非 1，3897 个明显位于区间内部。1169 个真实乘积关系中有 1062 个非零残差，最大绝对值 0.09571431900160698；真实分数 Bellman 残差最大绝对值 0.1446112218587842。数值目标下降或 δ 进入球内，都不证明存在满足地板的实际权重程序。

原结果字段 `exact_primal_in_original_ball=false` 是“精确多面体可行且球内”的合取，不能被解读为 δ 自身在球外；下层 `sphere_and_boxes.inside_original_ball=true` 记录单独的球判断。原始结果字节保持不变，这里说明字段范围。

## 对下一步的约束

前一 LP 点在球外，本点 δ 在球内但违反必要行且仍有显著分数与乘积松弛。两者不能证明某一项松弛单独足以解释可行性。此次结果既没有证明目标不可达，也没有构造可部署参数。全部原始行、辅助盒、乘子和完整轨迹保留；不得延长当前轨迹、换早期点、把终点序列化成候选或抹掉未定结果。

该方法是带明确 prox、稀疏矩阵乘和非负投影的数学优化；只能说 0 神经反向与 0 神经优化器训练，不能说“全程零梯度”。完整精确分数以原始 RESULT 和私有证书为准，本文小数仅供阅读。
'''
with (SAFE/'REPORT_ZH.md').open('x') as stream:
    stream.write(report)

full_files = [f for f in ROOT.rglob('*') if f.is_file() and f.suffix != '.zip']
prior = Path(read(ROOT/'INPUT_DEPENDENCY_LOCATOR.json')['complete_prior_diagnostic_container']['path'])
assert pin(prior) == read(ROOT/'INPUT_DEPENDENCY_LOCATOR.json')['complete_prior_diagnostic_container']
full = ROOT/'MINIMUM_NORM_PDHG_COMPLETE_PRIVATE.zip'
with zipfile.ZipFile(full, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
    for path in sorted(full_files):
        archive.write(path, 'study/'+str(path.relative_to(ROOT)))
    for path in sorted(SAFE.iterdir()):
        archive.write(path, 'safe/'+path.name)
    archive.write(prior, 'inputs/'+prior.name, compress_type=zipfile.ZIP_STORED)
safe_archive = ROOT/'MINIMUM_NORM_PDHG_SAFE_PUBLICATION.zip'
with zipfile.ZipFile(safe_archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
    for path in sorted(SAFE.iterdir()):
        archive.write(path, path.name)
receipt = {'full':pin(full),'safe':pin(safe_archive),'report':pin(SAFE/'REPORT_ZH.md'),
           'public_result':pin(SAFE/'PUBLIC_RESULT.json'),'new_scientific_work':0,
           'packaging_CPU_seconds_so_far':time.process_time()-START_CPU,
           'packaging_wall_seconds_so_far':time.monotonic()-START_WALL}
save(ROOT/'PUBLICATION_RECEIPT.json', receipt)
print(json.dumps(receipt))
