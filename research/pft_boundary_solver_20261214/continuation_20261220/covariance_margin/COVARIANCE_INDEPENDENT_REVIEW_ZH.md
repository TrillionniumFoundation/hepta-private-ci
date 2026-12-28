# 协方差 margin：独立数学与执行前审阅

日期：2026-12-20，America/New_York。

## 结论与执行范围

固定 κ=0、1、10 和同一输出/保护可行集下，Cholesky 方向、正定度量、完整词表 KL 上界、Pareto 命题及条件 η 界均成立。原 **12 条 SLSQP/KL/Pareto 检查**、**3 个非对角解析案例**、新增 **20 条指标/执行完整性检查**全部通过。没有导入 torch、加载模型、执行真实输出头/模型或做远端探测。

确认并修复的执行缺陷仅涉及新 covariance 目录：失败收尾可能保留 `complete=true` 或丢失结果，wrapper 没有保留冻结文件的前后身份，以及大共同 logit 偏移下的 NLL 计算失真。数值目标、约束、κ、面板、阈值和候选顺序保持原注册内容。原两个冻结 margin 程序已按其 `SOURCE_FREEZE.json` 核对，字节未变。

本审阅不是 covariance 模型实测。真实通过率、实际恢复、观察质量与耗时仍须由后续冻结运行提供。

## 1. 度量与白化方向

定义实际使用未中心化二阶矩 `C_R=RᵀR/m` 和 `Qκ=I+κC_R`。κ≥0 时 Q 正定。若 `Q=LLᵀ`，令 `U=L^{-T}V`，则

\[
E_\kappa(U)=\tfrac12\|V\|_F^2,\quad
HU=(HL^{-T})V,\quad PU=(PL^{-T})V.
\]

源码 `solve_triangular(L,H.T,lower=True).T` 和回代 `solve_triangular(L.T,V,lower=False)` 方向正确。它复用白化保持空间中的 QP，随后重新计算原坐标全词表 margin、`PU`、原 Q 能量、普通能量和参考误差，并检查能量恒等式。

独立解析例：`H=[1,0]`、`R=[1,1]`、P 为空、只写一个 token、父 logits 为零。其解为

\[
U_\kappa=[1,-\kappa/(1+\kappa)]^T,\quad
E_\kappa=\frac{1+2\kappa}{2(1+\kappa)},\quad
\|RU_\kappa\|^2/m=(1+\kappa)^{-2}.
\]

三个 κ 全部匹配。原参数坐标的 SLSQP 逐词类不等式 oracle 与白化/零空间/OSQP 路径不同，9 个数值解也全部通过。

有限 SVD 阈值可能使各 κ 的数值保持子空间与精确数学子空间有差异，故仍需保留保护秩、原坐标残差和 QP 诊断。这些是浮点证据，不是区间证明。

## 2. Pareto 证明

令同一可行集 C 上 `A(U)=||U||²/2`、`B(U)=||RU||²/(2m)`。κ₁<κ₂ 的精确最优性给

\[
A(U_1)+\kappa_1B(U_1)\le A(U_2)+\kappa_1B(U_2),
\]
\[
A(U_2)+\kappa_2B(U_2)\le A(U_1)+\kappa_2B(U_1).
\]

相加得 `B(U₂)≤B(U₁)`；代回第一式并用 κ₁≥0 得 `A(U₂)≥A(U₁)`。C 非空时，严格凸且强制增长的目标给唯一最优解。

因此单调性针对理想参考 logit 平方变化和普通参数能量。它没有证明 F32 实际 KL、标签 NLL 或新观察质量单调改善。近似解的比较必须披露数值残差和容差。

## 3. 完整词表 KL 与条件 η 界

对 `f(z)=logΣexp(z)` 和完整增量 `v=Embed_S(hU)`，

\[
D_{KL}(p^0\|p^U)=f(z+v)-f(z)-\nabla f(z)^Tv.
\]

Hessian `diag(p)−ppᵀ` 的绝对行和为 `2p_i(1−p_i)≤1/2`。二阶积分余项再给 1/2，所以

\[
D_{KL}(p^0\|p^U)\le\|v\|^2/4,\qquad
\overline{D}_{KL,R}\le\|RU\|_F^2/(4m).
\]

`reference_logit_mse` 是每行完整增量平方范数的均值，没有再除以可写列数。κ>0 时该界等于同一个 U 上的 `(Eκ(U)−E0(U))/(2κ)`，不是两个不同最优解的最优值差。

这是理想固定头提议的界。新增 `reference_kl_bound_scope` 明确排除 F32 安装/实际前向舍入；实际完整词表 KL 另外测量。不能把理想界直接改称实际安装后的保证。

若 `Σ=E[hhᵀ]` 且已知 `||Σ−C_R||op≤η`，则

\[
\mathbb E D_{KL}(p^0\|p^U)
\le\|RU\|_F^2/(4m)+\eta\|U\|_F^2/4.
\]

证明由 `tr(UᵀΣU)` 的分解和统一算子界得到，因此允许 U 依赖 R。独立有限总体例中，U 特意依赖二阶矩差的特征向量，得到实际 KL≈0.0506375、条件界≈0.250417；这只是构造例验证，不是实际分布估计。

对 IID、几乎处处 `||h||≤b` 的情形，稿件常数正确：1/4-net 大小≤`9^d`；固定向量的 `(vᵀh_i)²∈[0,b²]`，双尾 Hoeffding 为 `2exp(−2mt²/b⁴)`；union bound 后 `t=b²sqrt((dlog9+log(2/δ))/(2m))`；对称矩阵 net-to-operator 因子为 2。又由两二阶矩都在 `[0,b²I]`，得到确定界 b²。因此

\[
\eta\le\min\{b^2,\ b^2\sqrt{2(d\log9+\log(2/\delta))/m}\}.
\]

本实验 d=m=128 时，δ=0.05 的第二项约 `2.109997b²`，会退回确定界 b²。实际确定性书籍窗口也没有 IID 设计。因此该式不能被用于宣称本轮总体泛化或能力保持已获有用统计保证。

## 4. 数据与结果隔离

目标和保护数组与继承归档逐字节一致。新数组按固定 token 位置准备，准备程序不加载模型、不读取旧候选结果。

| 数据 | 来源范围和角色 |
| --- | --- |
| case_01/02/03 | 自然文本 token 1024–1183；另追加 EOS；目标长度 9/17/33 |
| 参考 R | 128 行，起点 `10000+128i`；含末标签的整体范围 10000–26384；隐藏特征拟合 Q，标签只报告 |
| 新观察 | 64 行，起点 `30000+160i`；含末标签整体范围 30000–40208；不拟合、不选 κ、不作接受门 |
| 旧观察 | 含末标签整体范围 16000–26208；没有复用为本轮最终观察面板 |

这些范围是位置覆盖的整体范围，新观察窗口之间存在步长间隔。参考覆盖上一轮已观察区域，因此应明确是本轮拟合参考。新观察与目标、参考和旧观察在这些位置上分离；不据此声称预训练未见或 IID。

求解器只接收目标 H/z、token、P、参考隐藏 R 和预定 κ。新观察 logits 仅进入报告。三种 κ 全部报告，不根据新观察 NLL 选赢家。

## 5. 实际评价、恢复与成本

目标设计使用真实 backbone 的 teacher-prefix 隐藏状态和 F64 完整父头乘法，后者单独计数。实际 greedy 每步重新执行 backbone 和完整 Torch head，只追加实际 argmax，在首次不匹配或 EOS 终止。随后真实运行 16 行保护、64 行新观察、128 行参考面板，并计算完整词表指标。

目标 margin 门仍为 0.5；保护门仍为 top-1 变化 0、最大 logit 漂移 1e−5、最大绝对标签 NLL 变化 2e−5。参考和新观察质量没有接受门。安装维持 F32 字节读回；每臂恢复完整父头并核对全部参数/命名 buffer 摘要。

若全部 9 臂安装且走完目标序列，控制流上限为：310 次 backbone、307 次 Torch head、3 次 F64 设计头乘法、2260 行上下文、291436 个输入 token。拒绝或提前停止会降低实际计数。这不是实测耗时，还需计入协方差/Cholesky/SVD/QP、指标、序列化和全状态摘要成本；没有同质量 BP 比较。

数据 owner 可归并 `ΣR_jᵀR_j` 和行数；d=128 的 F64 矩阵载荷为 131072 字节，不含特征、通信与验证成本。一般稠密 Q 跨参数列耦合，不能直接套用块对角 Q 的物理 owner 加法公式。本轮没有物理去中心化或 HIA 执行。

## 6. 修复与回归

1. 新 `finalize_results` 分别记录恢复、源/模型文件和资源检查失败，令 `complete=false`。启动后的模型核验、导入、加载和初始面板失败也进入结果；尚无父头时明确无需恢复，不伪称已恢复权重。wrapper 保留运行前后冻结摘要，冻结不一致/超时不能得到成功退出状态。
2. 原 helper 在四类 F32 logits 都为 `2^60` 时返回父 NLL=0，而正确值为 `log4=1.3862943611198906`。新 `compare` 先中心化再 log-softmax，该反例及独立 Decimal 完整 KL/NLL 检查通过。旧冻结代码没有修改。
3. 补充实际观察/安装有限值拒绝、固定 NumPy/Torch/Transformers 版本及 EOS/无 bias 假设检查。冻结映射必须包含实际继承的 `../output_margin/margin_qp.py` 哈希；commit 标签本身不能替代字节绑定。

20 条新检查包括七个合成收尾情形、两个 wrapper 后处理分支、完整指标、条件 η/常数、调用预算和旧源身份检查。它们没有执行真实模型或张量恢复。既有 AST 检查已更新，准确区分保留的 backbone/panel/state、greedy、每臂 finally 与新增外层收尾/指标改动，没有保留过时的“所有 finally 相同”声明。

## 7. 最终源码绑定

- `covariance_margin.py`：`c061abf279854e577a0bf47155f6e257de57879d5b8db0acaf6c00291c014e23`
- `run_covariance_experiment.py`：`32eb58b876784d4f879a7621abedc509c8d1f7755a53bd962ad1e66de82ad390`
- `execute_registered.py`：`e2c4921a869d205364df2d6d7c5a45da40b0cbb8a3060321ef7116581a2ed5ce`

机器记录：`COVARIANCE_INDEPENDENT_REVIEW.json`。新增重放程序：`check_runtime_integrity.py`。所有绑定哈希已经核对。下一步由主任务冻结最终源码并执行固定实验，保留所有失败和拒绝。

## 8. 后续流式补丁的定向复核

主任务随后仅将 compare 改为逐行完整词表计算，保留中心化向量化参照 compare_vectorized_reference.py，并补充阶段事件和 MALLOC_ARENA_MAX=2。本次按指示不重复原数学或完整套件。对128×50304真实词表尺寸的有限F32数组及大共同偏移例，全部字段与已审向量化参照完全一致，最大差为0；记录在 COVARIANCE_STREAM_EQUIVALENCE.json。未导入torch，未做模型前向。

第7节哈希标识前一审阅阶段；流式阶段的最终源码哈希如下。原20条记录保留为前一阶段证据，本追加不把它们伪称为重新执行。

- `run_covariance_experiment.py`：`e5f6f7d67f29b4f0b0ecc9d37cdf1ea756d12720112331d686bd445eae4a4b0e`
- `execute_registered.py`：`a9c42dcec36eba7311a29e87f78d97d5ce61796b90d797c7ccbe520de0384e82`
- `compare_vectorized_reference.py`：`fa316ff7a8c01bf58bb552941266d52e79c747fd22f1620ffc8eec10df7af4a3`
