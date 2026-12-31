# 非负 posterior residual：独立数学与存储合同审阅

**结论：12 维非负残差的表达与原预算兼容，但最终资格必须针对实际 F32 字段和原 μ；1.1 μ 只作求解缓冲。独立检查全部旧 354 行后，HCSN/EWMA 都没有单行不可行证书，故不能省略既定 LP，也不能宣称已可行。**

本次是新受限问题的独立审阅，不修改原 R4 零 LP 后续核验。已完整读取原 `posterior_reachability.py`、`posterior_guard.py`、协议及独立 checker 的相关实现，科学源固定为 `83a71aaa19411041c75cffcec19d756046f53ef1`。另读取 main 到 `704586985798ce8d989f6f45a8a1e1dfe78b6246`，其新增仅是 leased_stem 的实存 F32 预算修复，不是本问题的结果。历史输入与运行身份继续固定。[原协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/83a71aaa19411041c75cffcec19d756046f53ef1/tools/hcsn/task_margin_edit_20261230_r3/POSTERIOR_REACHABILITY_PROTOCOL_ZH.md)、[原 guard](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/83a71aaa19411041c75cffcec19d756046f53ef1/tools/hcsn/task_margin_edit_20261230_r3/posterior_guard.py)

## 1. 精确 formulation 与预算

每个原命名行保留原 s_i、μ_i、约束角色与 row_id；不得改成真实标签重选符号或删除保护错误 parent 的行。h_i 是保存的旧 24 维 F64 特征，W0 是实际 F32 parent，q 是保存的 24 个 F64 posterior 坐标。以下量均按输入浮点数的精确二进有理值计算：

```text
b_i   = s_i Σ_k h_ik (W0_1k − W0_0k)
M_ij  = s_i (q_i,j+ − q_i,j−)
r_i   = μ_i − b_i
c_j   = S_j+ + S_j− > 0
a ≥ 0,   M a ≥ r,   cᵀa ≤ 4 .
```

c 是原 named RMS 度量，不是欧氏范数，也不是旧 25 维 b 字典的 L1 范数。精确检查必须使用 `Fraction(S_plus)+Fraction(S_minus)` 和 `Fraction(q_plus)-Fraction(q_minus)`，不能用先经 F64 加减后的一个数替代。b_i 由旧 F32 两行差与保存特征精确内积得到，不能直接使用归档浮点 score。μ 也是原保存 F64 的精确值，不偷偷替换为十进制 0.0001。

原执行模式为最小化 cᵀa，LP 内不放预算上限，落盘字段再验 ≤4。将预算放进上面的可行性系统用于证明，不改变这一执行模式。本问题只是旧 48 维自由权重问题的受限子空间；受限失败不否定旧 TRAIN 成功。

## 2. 无需额外拟合的 row / dual 不可行界

### 单行

定义 κ_i=max(0,max_j M_ij/c_j)。对任何 a≥0、cᵀa≤4，有 M_i a≤κ_i cᵀa≤4κ_i。因此精确 r_i>4κ_i 足以证明预算不可行；等号不构成不可行。若所有 M_ij≤0 而 r_i>0，则 κ_i=0，非负残差即使不限预算也不能满足该行。

### 多行

任意精确 λ≥0、ν≥0，若：

```text
Mᵀλ ≤ νc,   λᵀr > 4ν,
```

则 λᵀr≤λᵀMa≤νcᵀa≤4ν 产生矛盾。ν=0 给出不限预算的锥分离证书；单行证书就是 λ=e_i、ν=κ_i。

最小成本 LP 的对偶是 λ≥0、Mᵀλ≤c，下界 L=λᵀr。**这是单边条件，不能把旧无符号限制权重的 |Mᵀλ|≤c 当成本问题的完整对偶。** 可从唯一既定 LP 的 inequality marginals 提出乘子，再将有限非负提议转为 Fraction，用共同因子 d=max(1,max_j(Mᵀλ)_j/c_j) 得到 λ/d，精确验证单边条件。无需另解见证优化问题。

只有使用原 μ 的 exact L>4 才能宣布原预算不可行。浮点 infeasible 状态、L≤4 或缺失乘子都不能单独升级为数学定理。缓冲 RHS 的 dual 与原 μ 的 dual 须分开，不能把不同问题的目标差称为精确最优间隙。

## 3. 1.1 μ、F32 写回和实际资格

原 LP 使用 1.1×μ，但原 certify 与独立 checker 最终检查的是原 μ，并扣除点积误差。仅证明缓冲系统不可行，不足以否定原合同。源码 `1.1*required` 包含 F64 常数与乘法舍入；若检查缓冲系统，须保存实际 RHS，不能悄悄改成数学 11/10。原合同证书直接使用原 μ 的 Fraction 值。

令 t_j=round_F32(a_j/2)，新 q 权重写为：

| 输出行 | q_j+ | q_j− |
|---|---:|---:|
| row 0 | −t_j | +t_j |
| row 1 | +t_j | −t_j |

实际分数系数 a_hat_j=2t_j，residual 为 Σ a_hat_j(q_j+−q_j−)。原完整 48 列的 score-weight 更新度量恰为 Σ_j(S_j+ + S_j−)a_hat_j，没有额外 1/2 或 2。连续 a 的预算不能替代 F32 后的实际预算。

原 guard 不单独强制新子空间，故需额外检查：

1. 旧 24 列两行 bytes 完全等于 parent，不重构或重新中心化。
2. 新两行中心化、q 每对严格反对称，实际 a_hat≥0；solver 容差中的小负数不能自动获准。
3. 全字段有限，先保存实际字节，再报告 margin / 预算 / 子空间失败；不做事后裁剪来冒称原唯一求解结果。
4. 按原 q 两列分别进行完整 48 维 Fraction 检查，不能先将 q_plus−q_minus 舍入再乘系数。

原 guard 对实际 F64 特征和提升至 F64 的 F32 权重，使用误差界：

```text
error_i = gamma99 Σ_(k,j) |x_ij W_kj| + 196×2^-1074
gamma99 = 99u/(1−99u),  u=2^-53 .
```

最终须满足 signed exact score−error_i≥原 μ、实际浮点输出落入误差界、实存预算≤4，并通过新子空间检查。前提是原有 round-to-nearest、无溢出、渐进下溢算术模型；这没有包围神经状态生成误差。

## 4. gamma99 guard 在本子空间的精确线性形式

旧 24 权重冻结、q≥0、a_hat≥0 时，令：

```text
K_i  = Σ_(旧24,k) |h_ij W0_kj|
P_ij = q_i,j+ + q_i,j−
γ    = gamma99,  τ=196×2^-1074 .
```

两个输出行的绝对乘积和等于 K_i+Σ_j a_hat_j P_ij。原 signed-margin 下界检查等价于：

```text
M_tilde_ij = M_ij − γ P_ij
r_tilde_i  = μ_i − b_i + γ K_i + τ
M_tilde a_hat ≥ r_tilde .
```

这给出更强的必要条件，仍可直接使用同一 row / dual 界。若其连续非负松弛不可行，所有属于该子空间的 F32 字段都不能通过原 guard。该结论无需把 1.1 缓冲改成验收门，也无需重新生成状态。连续松弛可行仍不保证存在合格 F32 网格点，actual readout 包围条件也应照常验证。

若复用已绑定相同 POSTERIOR 输入的全局 |q_hat−q_star|≤ε 证书，新增理想 q 输出误差可保守界为 2εΣa_hat_j，并单独从存储行下界扣除；旧 candidate 的 ideal-q 通过结论不能直接移用给新字段。此加强结论仍将旧 h 视为固定保存行。

## 5. 已执行的独立保存行检查

三个历史原包及关键成员均已绑定并只读检查：

| 原包 | SHA256 |
|---|---|
| TASK_EDIT_RESULTS.zip | `7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9` |
| POSTERIOR_REACHABILITY_V1.zip | `19307dbe9abad7dfecdfb759d32b4a977bc0682eba7f4ef6c414d0bab682309d` |
| REACHABILITY_V1.zip | `e7a002482412bcfe0174d25d32dae52f4523d4a99126ca61a990e9f13a1d8680` |

本地尝试因环境离线明确启动失败（Failed to create unified exec process / transport disconnected）；随后在 ROG 上消费同样已绑定原包完成一次标准库 Fraction 检查，没有重复模型或优化计算。ROG job `1a2cbac2153-13a23-381f` 为 succeeded、exit 0、完整持久输出；限制 1 CPU affinity、CPU 30 秒、512 MiB address space，外层 45 秒。

| 检查 | HCSN | EWMA |
|---|---:|---:|
| 原命名约束行 | 354 | 354 |
| 原 μ 单行预算不可行证书 | 0 | 0 |
| gamma99 guard 单行预算不可行证书 | 0 | 0 |
| 新 LP / 模型 / 过滤器 / 生成器调用 | 0 | 0 |

**未找到单行证书不构成可行性证明。** 多行交叉约束仍可能使受限问题不可行，或最小成本超预算。本次没有做额外对偶拟合、候选枚举或放宽合同；应继续执行代理事前冻结的唯一 HCSN/EWMA LP，并对返回的乘子做上面的原 μ 精确复核。

原只读产物已保存在 ROG：

`/home/qian-qi/work/wsp-positive-belief-residual-bd719729-20261231/`

- `independent_row_audit.py`，SHA256 `a03f7b51b84b2f73f5c8a558d4b6f5d93365b13e541daff368baea5904936a10`。
- `INDEPENDENT_ROW_WITNESS.json`，1013 字节，SHA256 `afd49e2f8bb496b7a4d32f7d34a2861c218877c89b91b38605c1db9ba64852b4`。

JSON 的 `exact_unbuffered_budget_infeasible=false` 表示本检查没有构造出该单行证书，不表示证明可行。没有读取 R4 新面板来改目标，没有新候选或生产采纳。若后续 LP 成功，也只证明固定旧 TRAIN 的受限可达性；high-hazard 质量仍需新的预冻结观察验证。
