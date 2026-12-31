# 4acac9a：完整首层全局界与 GELU 常数独立静态审阅

## 结论与实际范围

在明确写出的 captured-feature-anchored 连续实数模型、固定原参考预算和所选必要 margin 内，未发现新的数学或核心实现阻断。L=113/100 的两条严格证明、联合扰动交叉项、向外范数和必要预算方向均成立。结论不扩张到未锚定理想网络、FP32 整个程序或扩大预算后的可行性。

固定 commit 为 4acac9ab9fbd001ed59388464d62d69ae2aa3be6。全文读完两个目录的 16 文件、1,287 行；不是目录列举。16 个 Git blob 与获取的 UTF-8 字节一致；manifest 11 个身份及 10 项跨文件字段核对合计 21/21 一致。只做文本/哈希/身份元数据核对，未导入或执行被审源码，未读 NPZ/权重，未跑模型、旧测试、GELU 检查器或新数值边界计算。完整路径、blob、SHA256、已读行范围见 SOURCE_IDENTITIES_AND_READ_SCOPE_V1.json。[I]

## 1. L=1.13 的严格性

精确 GELU 的 g′=Φ+xφ、g″=(2−x²)φ，正最大导数在 √2；g′(−x)=1−g′(x) 与端点极限给出同一个全局绝对导数最大值。这是实数函数结论，不是 FP32 实现误差界。[T][G]

Mills 路线的残差排列 xPQ−Q²−P′Q+PQ′ 正确。残差 −720 给
\[
(Ee^{-x^2/2})'=-720e^{-x^2/2}/Q^2<0,\quad E=R-P/Q.
\]
Q 在正半轴为正，R≤1/x 和 P/Q∼1/x 给出无穷远边界 0；从 x 积到无穷远得到 E(x)>0，符号未反转。在 √2 处 P=65√2、Q=173。Machin/交错级数及正项 e 级数进一步给出有理上界 1879741/1663741<113/100。[T][S]

独立积分矩路线也正确。I₀=R、I₁=1−xR，Iₙ₊₁=nIₙ₋₁−xIₙ；在 x²=2 时，偶数项写 aR−b√2，奇数项写 a−b√2R。JS 两整数系数递推正好符合此奇偶解释，五步得到 I₆=173R−65√2>0。e>1957/720、π>25/8 的最后一步与其正整数比较方向一致，不依赖前一 Python 计算。EXACT_RESULT 保存的系数与源码静态递推相符；本审阅没有重跑 BigInt，也没有把它称为整段实分析的形式化验证。[G]

## 2. anchored 联合上界没有漏项

固定捕获 u、h、z，任意有限 a，定义
\[
e_j(D)=g(a_j+Du_j)-g(a_j),\qquad
\bar z_j=z_j+(w+v)^Te_j(D)+v^Th_j.
\]
所选 pair 的改善至多
\[
L R_1(\|w\|+R_3)(\|u_y\|+\|u_k\|)
+R_3\|h_y-h_k\|.
\]
逐元素 Lipschitz、谱范数≤Frobenius、三角不等式和 Cauchy–Schwarz 足以推出它，不需正交假设。第 155–208 行构造完整 768 项 w=base+B₃A₃；第 186–188 行分别保留首层、读出、交叉项并核对合并公式。[S]

全首层 D 空间包含同物理预算的 rank-two 子族及两组因子之差；无需把这种差误称仍 rank two。将联合球放松为两个独立向外半径，以及忽略保护/action 约束，均扩大允许集合，适合做排除。sqrt_upper 用 isqrt 给最小 2^-40 网格上界，并检查当前平方与前一网格平方，方向正确。[T][S]

## 3. 结果、计数与身份

下表是原公开结果的显示值，不是本次重算。原文件的两个 exact_gap 分子均严格为正。[R]

| 父 | required | outward upper | gap |
|---|---:|---:|---:|
| configured_parent | 3.441580020656586 | 1.2984349919969669 | 2.1431450286596188 |
| latest_retained | 3.4288887612724306 | 1.2986108694574166 | 2.130277891815014 |

每父 32×6=192 对，合计 384。源只在 required 严格增大时更新，故保留首个 i/k 字典序 tie。报告的 384 scans、2 个最终 bound、2 个最终 gap 比较、3 个 NPZ 字节包身份与 2 个 parent binding，符合成功源码路径。“2 integer comparisons returned”只指最终 margin 判断，不是所有整数/有理运算的总计数。[S][R]

代码先核全输入字节 SHA，再从同一内存 bytes 解析 ZipFile，没有先哈希后重开文件的消费错位。verified_npz=3 不等于全档 NPY 数值资格：u/h 只解码选定 pair 的向量。完整首层基权重未载入，是因为全局界对任意有限 a 成立，不是已重验整个网络。[S]

本次哈希确认 global 源 d57392cc…、necessary 源 38728be5… 与原结果记录一致；公开协议的 artifacts/common fields/parent IDs 与结果相符。必要预算输入引用与 private_full_result_sha256 相同。但没有获取该 private 原件，不把这项引用一致说成原件 SHA 重验。[I]

## 4. 必要预算不是充分预算

在固定原 R₃ cap 下，A=(113/100)(W⁺+R₃)S⁺>0、B=R₃d⁺，达成目标必须满足
\[
\|D\|\ge\max\{0,(\mathrm{required}-B)/A\}.
\]
A/B 使用上包络会使下限偏松，不会把方向变成充分条件。源码的原上界重构、代回等式和 gap/surface 等式正确。[N]

原结果必要下限为 0.1348112611297334、0.1342844980484941，约为原 R₁ cap 的 2.751185、2.740436 倍，均明确 sufficiency_proved=false。[B] 倍数以固定 R₃ 为条件，不能解释成“统一扩大预算这么多就足够”；放大读出预算、重新耦合联合球或改变质量目标需要另分析。

## 5. 未闭合的外推与证据限制

- **未锚定理想后缀：** 尚须严格包围
  \[
  |\varepsilon_y-\varepsilon_k|+R_3\|q_y-q_k\|,
  \quad\varepsilon_j=w^Tg(a_j)+b_3-z_j,\quad q_j=g(a_j)-h_j.
  \]
  总误差小于对应 gap 才能迁移排除；旧 F64 观测残差不是有向包围。理想 encoder 输入若变化，还需输入误差。[T]
- **FP32 整个程序：** 还需矩阵乘法、GELU、LoRA、读出和存储误差。有效物理矩阵范数不约束各因子中间量或抵消；当前结果没有排除所有 FP32 factorization，结果中的 false 标记正确。[T][R]
- **历史执行证据：** 本次未读原 private 全结果、原 protocol 字节、输入 NPZ 或 supervisor 原回执，因此没有独立重验 pair 选择、384 对数值扫描和全过程终态；读取的是明确标注的公开投影/摘要。[I]
- **未来复用封装：** global 源只在 execute 入口核一次自身 SHA，无程序内 source-after；necessary 脚本虽绑定 proof SHA，也不是完整失败收尾 operator。GELU EXACT_RESULT 是算术结果，未带独立 OS 终态/成本或 source-before/after。它们不推翻静态数学论证；后续若升级成新资格接口，应另建有界、保留失败的来源/终态封装，保留旧源不变。[S][N][G]

旧 Jacobian V2 的 PP 局部门问题仍由原单独说明保留，global 源不调用该 solver。本次没有用新界关闭旧 PP 复用问题，也没有推导去中心化训练效率或参数场全局求解已经完成。

## 发布边界

本次完整快照额外绑定了 ROOT_REVIEW 和隔壁 GELU 三文件；它们不在原 full-bound manifest 的 11 个 hash 项中。本 peer 不改写原 manifest。公开白名单仅为本报告、STATIC_FINDINGS_V1.json、SOURCE_IDENTITIES_AND_READ_SCOPE_V1.json、PUBLIC_DELIVERY_MANIFEST_V1.json；没有私有 NPZ、weights 或运行节点资料。

[T]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4acac9ab9fbd001ed59388464d62d69ae2aa3be6/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/full_first_layer_global_bound_v1/THEORY_AND_SCOPE_ZH.md
[G]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4acac9ab9fbd001ed59388464d62d69ae2aa3be6/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/gelu_lipschitz_v1/INDEPENDENT_GELU_LEMMA_ZH.md
[S]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4acac9ab9fbd001ed59388464d62d69ae2aa3be6/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/full_first_layer_global_bound_v1/exact_global_bound.py
[N]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4acac9ab9fbd001ed59388464d62d69ae2aa3be6/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/full_first_layer_global_bound_v1/necessary_budget.py
[R]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4acac9ab9fbd001ed59388464d62d69ae2aa3be6/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/full_first_layer_global_bound_v1/PUBLIC_RESULT.json
[B]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4acac9ab9fbd001ed59388464d62d69ae2aa3be6/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/full_first_layer_global_bound_v1/BUDGET_NECESSARY_RESULTS.json
[I]: SOURCE_IDENTITIES_AND_READ_SCOPE_V1.json
