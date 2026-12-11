"""Exact frozen-head capacity certificates. No training or candidate editing."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import os
import platform
import time

import numpy as np

OUT = Path(__file__).resolve().parent
ROOT = Path('/tmp/hcsn-input-67ad8f')
FROZEN = Path('/tmp/hcsn-federation-v2-run-67ad8f')
PREFIX = Path('qualification/hcsn_continuation_20261205/dynamic_network')
ORIGINAL = ROOT/PREFIX/'standardized_fp32_readout/fp32_run'
COMMIT = '951e6f06b6b5a0595a3714df7767426f8e71c546'
PRIME = (1 << 61)-1
START = time.perf_counter()

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def read(p):
    return json.loads(p.read_text())

def exact_rows(matrix):
    """Binary32 -> exact dyadic -> positive row scaling to integers."""
    integers, shifts = [], []
    for row in matrix:
        ratios = [float(value).as_integer_ratio() for value in row]
        denominator = max(d for _,d in ratios)
        assert denominator > 0 and denominator & (denominator-1) == 0
        integers.append([n*(denominator//d) for n,d in ratios])
        shifts.append(denominator.bit_length()-1)
    return integers, shifts

def selected_rows_mod(matrix, modulus):
    a = [[value % modulus for value in row] for row in matrix]
    ids = list(range(len(a)))
    rank = 0
    for col in range(len(a[0])):
        pivot = next((i for i in range(rank,len(a)) if a[i][col]), None)
        if pivot is None:
            continue
        a[rank],a[pivot] = a[pivot],a[rank]
        ids[rank],ids[pivot] = ids[pivot],ids[rank]
        inverse = pow(a[rank][col],-1,modulus)
        for i in range(rank+1,len(a)):
            multiplier = a[i][col]*inverse % modulus
            for j in range(col,len(a[0])):
                a[i][j] = (a[i][j]-multiplier*a[rank][j]) % modulus
        rank += 1
    return ids[:rank]

def determinant_mod(matrix, modulus):
    a = [[value % modulus for value in row] for row in matrix]
    answer = 1
    for k in range(len(a)):
        pivot = next((i for i in range(k,len(a)) if a[i][k]), None)
        if pivot is None:
            return 0
        if pivot != k:
            a[k],a[pivot] = a[pivot],a[k]
            answer = -answer
        answer = answer*a[k][k] % modulus
        inverse = pow(a[k][k],-1,modulus)
        for i in range(k+1,len(a)):
            multiplier = a[i][k]*inverse % modulus
            for j in range(k+1,len(a)):
                a[i][j] = (a[i][j]-multiplier*a[k][j]) % modulus
            a[i][k] = 0
    return answer % modulus

for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    assert os.environ.get(key) == '1', key
fetch = read(ROOT/'FETCH_RECEIPT.json')
assert fetch['commit'] == COMMIT
input_hashes = {entry['path']:entry['sha256'] for entry in fetch['files']}
seal = read(FROZEN/'CANDIDATES_SEAL.json')
assert sha(FROZEN/'FIT.json') == seal['fit_sha256']
fit = read(FROZEN/'FIT.json')
matrices,records = {},[]
for fitted in fit['rows']:
    seed,arm = fitted['seed'],fitted['arm']
    name = f'{seed}_{arm}'
    original = ORIGINAL/f'{name}_fit_arrays.npz'
    relative = str(original.relative_to(ROOT))
    assert sha(original) == input_hashes[relative]
    candidate = FROZEN/fitted['candidate_file']
    assert sha(candidate) == seal['candidates'][candidate.name]
    with np.load(original,allow_pickle=False) as original_arrays, np.load(candidate,allow_pickle=False) as deployed:
        z = (original_arrays['raw_validation_features32']-deployed['center32'])/deployed['scale32']
        assert np.array_equal(z,original_arrays['normalized_validation_features32'])
        assert z.dtype == np.float32 and z.shape == (64,24) and np.isfinite(z).all()
        k = np.column_stack((z,np.ones(64,dtype=np.float32)))
    integers,shifts = exact_rows(k)
    chosen = selected_rows_mod(integers,PRIME)
    assert len(chosen) == 25, f'No full-rank certificate: {name}'
    determinant = determinant_mod([integers[i] for i in chosen],PRIME)
    assert determinant != 0
    singular = np.linalg.svd(k.astype(np.float64),compute_uv=False)
    tolerance64 = max(k.shape)*np.finfo(np.float64).eps*singular[0]
    tolerance32 = max(k.shape)*np.finfo(np.float32).eps*singular[0]
    matrices[name] = k
    records.append({
        'seed':seed,'arm':arm,'shape':list(k.shape),'matrix_key':name,
        'matrix_c_order_fp32_sha256':hashlib.sha256(k.tobytes(order='C')).hexdigest(),
        'original_fit_arrays_sha256':sha(original),'frozen_candidate_sha256':sha(candidate),
        'selected_rows_zero_based':chosen,'selected_row_denominator_exponents':[shifts[i] for i in chosen],
        'determinant_mod_prime':determinant,'certified_exact_column_rank':25,'exact_head_nullity':0,
        'numerical_rank64':int(np.sum(singular>tolerance64)),'rank_threshold64':float(tolerance64),
        'numerical_rank32_threshold':int(np.sum(singular>tolerance32)),'rank_threshold32':float(tolerance32),
        'largest_singular_value64':float(singular[0]),'smallest_singular_value64':float(singular[-1]),
        'condition_number64':float(singular[0]/singular[-1]),
    })
np.savez_compressed(OUT/'validation_features_fp32.npz',**matrices)
certificate={
    'created_at_utc':datetime.now(timezone.utc).isoformat(),'source_commit':COMMIT,
    'frozen_candidate_seal_sha256':sha(FROZEN/'CANDIDATES_SEAL.json'),
    'independent_v2_replay_report_sha256':sha(FROZEN/'INDEPENDENT_POSTRUN_REVIEW.json'),
    'feature_artifact':'validation_features_fp32.npz','feature_artifact_sha256':sha(OUT/'validation_features_fp32.npz'),
    'modulus':PRIME,'modulus_formula':'2^61-1',
    'clearing_rule':'For each row multiply all exactly represented binary32 rational entries by the maximum denominator in that row; denominators are powers of two. The row scale is nonzero.',
    'implication':'A nonzero integer-minor determinant modulo the modulus implies a nonzero integer determinant, independent of a primality assumption. Nonzero row scaling preserves rank. Rank 25 for 25 columns implies ker(K0)={0} over the reals.',
    'strict_protection_definition':'Real-arithmetic equality K0 @ delta_w == 0 for the same fixed feature coordinates and affine intercept.',
    'scope_exclusions':['Does not exclude nonzero edits preserving only rounded FP32 outputs or decisions.','Does not exclude approximate retention constraints.','Does not cover changing the encoder, adding dimensions, a new branch, or nonlinear parameter edits.','Does not establish ranks on arbitrary models or user populations.'],
    'records':records,'wall_seconds':time.perf_counter()-START,'python':platform.python_version(),'numpy':np.__version__
}
(OUT/'certificate.json').write_text(json.dumps(certificate,indent=2,allow_nan=False)+'\n')
lines=['# 固定读出头的严格保护编辑：精确满秩证书','',
       '**本次 12 个现有模型的 64×25 验证特征矩阵，均取得精确列满秩证书。因此，当编码器、标准化和截距坐标固定，且“保护旧行为”定义为实数意义的 `K₀ Δw = 0` 时，唯一允许的读出头编辑是 `Δw = 0`。**','',
       '这是一项有限维线性代数结论，不是“所有权重编辑都不可行”的结论。它说明当前这批已占满的线性坐标无法同时提供严格不变的旧输出和独立的新线性能力。','',
       '## 证书如何成立','',
       '输入来自固定源提交 `'+COMMIT+'` 的真实资格实验制品：四种 encoder × 三个 seed，原始验证集各 64 行；使用此前逐 bit 重放通过的 FP32 特征和 train-only 标准化，再加入一个 FP32 常数截距列。读取现成制品，无训练、无新候选、无 GPU。','',
       '每个 FP32 有限数都是精确二进有理数。逐行乘该行最大的二进分母，得到整数矩阵 A = D K₀，D 的对角元均非零。对每个模型选出 25 行，计算该 25×25 整数子式在 p = 2⁶¹−1 下的行列式；12 个值均非零。这直接证明整数行列式非零，从而 rank(K₀)=25。此非零蕴含本身无需假设模数为素数。证书包含行号、清分母指数、模行列式、原始 FP32 矩阵与源文件 SHA-256；独立验证器再用整型 Bareiss 算法计算完整整数行列式。','',
       '| Encoder | Seed | FP64 数值 rank | FP32 阈值下 rank | 精确 rank | 最小奇异值（FP64） | det mod p |',
       '|---|---:|---:|---:|---:|---:|---:|']
for r in records:
    lines.append(f"| {r['arm']} | {r['seed']} | {r['numerical_rank64']} | {r['numerical_rank32_threshold']} | 25 | {r['smallest_singular_value64']:.8g} | {r['determinant_mod_prime']} |")
lines += ['', '数值 rank 均用同一组 FP64 奇异值估计，阈值分别为 `max(64,25) × eps64 × σmax` 和 `max(64,25) × eps32 × σmax`；FP32 阈值列描述有效数值秩，不是新的精确秩证明。', '',
          '## 对保护编辑的直接含义','',
          '若同一坐标下旧输出须严格不变，则对任何单输出编辑 `Δw`，有 `K₀Δw=0 ⇒ Δw=0`。多输出矩阵编辑逐列满足同样结论。精确零空间投影 `P = I − K₀†K₀` 为零，不能依靠这个固定头的精确保护零空间容纳新能力。使用截断 SVD 得到的“近零空间”允许的是近似保护，不是上述严格等式。','',
          '可继续研究增加特征维度、改变 encoder、引入新分支、选取更窄的保护子空间，或明确给旧行为误差预算。满秩而病态时，软约束 `||K₀Δw||₂ ≤ ε` 仍允许 `||Δw||₂ ≤ ε/σmin(K₀)` 的变化，因此这里没有否定近似保持旧任务的实际可编辑性。','',
          '**精度限定：**仅要求最终 FP32 舍入输出逐 bit 不变，或只要求旧题分类正确率保持，并不等同于实数等式 `K₀Δw=0`；这些较弱要求可能容许非零编辑。证书也不适用于改变特征映射的非线性全模型编辑，不能外推为 AlphaEdit、WeightCode 或所有 neural network 的一般不可能性。','',
          '## 复核','',
          '在此目录执行 `python verify_certificate.py`。独立验证器只读取本目录中的矩阵和证书，以 Python 整数精确计算 12 个完整子式，不依赖训练仓库或浮点 rank 阈值。', '',
          f"构造耗时：{certificate['wall_seconds']:.4f} 秒。单 CPU 线程；未修改任何封存候选或原始制品。", '']
(OUT/'README.zh-CN.md').write_text('\n'.join(lines))
print(json.dumps({'certificates':len(records),'all_exact_rank':25,'all_exact_nullity':0,'wall_seconds':certificate['wall_seconds']},indent=2))
