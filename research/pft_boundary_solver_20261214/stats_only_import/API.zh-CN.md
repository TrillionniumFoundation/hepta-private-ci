# 受限 statistics-only 原生导入：数值声明、身份和真实性

本增量增加独立 `HeadSddMomentsV1` 类型与 `compile_head_sdd_ridge_v1`。它接收规范坐标中的整数 Gram/RHS，不接收行见证；精确检查对称对角占优（SDD）后，复用已有 ridge 求解体。原 `HeadStatisticsV1::from_rows`、原公开求解签名和已完成的 row-witness example/资格源保持原语义。

该类型表示**受检凸二次声明**。SDD、数值幅度和 bias 条件不证明这些矩阵由有限的、有界 Q24 样本联合产生，更不证明数据来源真实。因此不能将任意通过本入口的声明直接称为真实数据 ERM。

## 1. 最小接口

```rust
HeadSddMomentsV1::from_declared_moments(
    contract: HeadLearningContractV1,
    sample_ids: Vec<Digest32>,
    gram_q48: Vec<i128>,
    rhs_q48: Vec<i128>,
) -> Result<HeadSddMomentsV1, HeadSddMomentsErrorV1>

HeadSddMomentsV1::merge_exact(&self, source: &Self)
    -> Result<Self, HeadSddMomentsErrorV1>

compile_head_sdd_ridge_v1(
    moments: &HeadSddMomentsV1,
    prior: &CellHeadV1,
    config: &HeadRidgeConfigV1,
) -> Result<HeadRidgeSolutionV1, HeadRidgeErrorV1>
```

新类型所有字段私有，无 unchecked constructor。两种公开 solver 分别从原 row statistics 和新声明类型构造同一个私有输入 view；外部不能实现 trait 绕过入口。Cholesky 提议、整数残差、误差预算、改动预算和 CellHead 构造共用原实现，不另造近似求解器，不调整 λ 或修改收到矩阵。

`HeadRidgeSolutionV1.statistics_digest` 在新路径使用 `hepta.head-moments.sdd-declared.q48.v1\0` 域，绑定 contract、排序后的 sample IDs 和全部整数 G/RHS；原 row statistics 的 digest 域保持不变。同样数值可以得到相同候选，但其统计身份不会冒充拥有行见证的构造。

## 2. 数值接受条件

令 Q=2²⁴、M=8Q、f 为特征数、d=f+1，最后一坐标为 bias。

| 项目 | 受限条件 |
|---|---|
| Contract | 原 contract digest 检查；1≤f≤64，1≤q≤16，语义 pin 非零、动作 ID 不重复 |
| Samples | 1≤n≤65,536；ID 非零且不重复；n 由 ID 集合决定 |
| 形状 | Gram 为 d² 个整数；RHS 为 qd 个整数，action-major |
| Bias | Gbb=nQ²；每个 bias-cross 和 RHS-bias 被 Q 整除 |
| 幅度 | 非 bias 元素绝对值≤nM²；bias-cross/RHS-bias 绝对值≤nMQ |
| 对称 | Gij=Gji，逐整数相等 |
| SDD | 每行 Gii≥Σj≠i|Gij|，精确整数比较，允许等号 |

输入 `i128::MIN` 先经 `unsigned_abs` 幅度门拒绝，不在其上做会溢出的普通绝对值。入门前 off-diagonal 总和≤64·2⁷⁰=2⁷⁶，适合 checked i128。通过 SDD 后每行绝对和≤2Gii≤2⁷¹，原 ridge 的 i128 残差和 u128 向上误差预算仍安全；证明和实际分片核对另由理论审阅提供。

SDD 的直接证明为：令 μi=Gii−Σj≠i|Gij|，则

\[
x^TGx=\sum_i\mu_i x_i^2+
\sum_{i<j}|G_{ij}|(x_i+\operatorname{sgn}(G_{ij})x_j)^2\ge0.
\]

同一规范坐标中的正系数求和保持 SDD，因此 `merge_exact` 在合同相同、ID 集合不交且总 n 合法时闭合。实现仍重新检查合并对象。第一版不提供隐式动作置换或任意表示对齐。

SDD 只是 PSD 的充分条件。例如真实单行 (2,1) 的 Gram 是 PSD，但 bias 行的 1<2，受限入口会拒绝。此时原 `from_rows` 路径仍可使用；不能通过投影 G、增大 λ 或把拒绝改为警告来声称仍在求同一目标。

## 3. 规范坐标必须先确定

SDD 不是一般仿射合同变换下的不变量。既有 peer 协议必须先按真实已绑定 L 做 `L^-1 G L^-T`、`L^-1 T`，再精确转换成 Q48 并送原生入口。

实际既有两包的独立有理 readback 给出：

| 矩阵 | 最小 SDD margin，实矩单位 | Q48 整数 margin |
|---|---:|---:|
| ROG 规范 Gram | 383/4 | 26,951,229,020,045,312 |
| Colab 规范 Gram | 1367/16 | 24,048,518,322,716,672 |
| 合并规范 Gram | 3553/16 | 62,505,037,015,810,048 |

Colab 原本地坐标 Gram 的最小 margin 为 −219/4，不能直接通过此门；它不是错误 Gram，而是该坐标下不满足这一充分条件。新研究 driver 只处理已经冻结且可逆的实际 L，不假定任意非线性表示能对齐，也不近似取整无法精确落在 Q48 的变换结果。

## 4. 声明目标与原误差界

对收到的 GQ、TQ，入口求的实参数二次目标（省略常数项）为

\[
\Phi(W)=\frac{\operatorname{tr}(W^TG_QW)}{2nQ^2}
-\frac{\operatorname{tr}(W^TT_Q)}{nQ^2}
+\frac{\ell}{2Q}\|W-W_0\|_F^2.
\]

因 GQ≽0、ℓ>0，目标严格凸。令 p=QW、p0=QW0、D=nℓQ，则 H=GQ+DI≽DI、h=QTQ+Dp0。沿用原整数残差 `g=Hp−h` 和 `ceil(d*max|g|/D)` 参数 word 行误差界。实现没有把 SDD 的额外正 margin 用来缩小原误差界，以保持原数值验收行为。

只检查正则化 H 的 SPD 不足以复用该 D 下界：若 G 有负特征值，H 虽可能正定，其最小特征值也可能小于 D。新入口因此检查 G 的 PSD 充分条件，而不依赖浮点 Cholesky 成功来推断原误差界有效。

## 5. 四个层次分别由谁检查

| 层次 | 已实现/使用的检查 | 无法由它推出的结论 |
|---|---|---|
| 数值有效性 | 新类型检查对称、SDD、维度、整数幅度、bias 条件；compiler 复算残差 | 有限 Q24 数据集真实存在，或来自某些指定样本 |
| 包内容与分配 | 既有 receiver 检查 common、epoch/generation、角色、源码/config摘要、分配 ID、L 与内容 SHA；新 native request SHA 绑定实际输入 | SHA 是签名、角色是真实独立运营者、分配 ID 对应不同观测值 |
| 数据与执行真实性 | 本受控研究已有原 artifact/执行记录；新 native 不接收行或 seed | 开放参与者提交的 G/T 诚实、教师质量、真实世界标签正确 |
| 安装与动作 | 输出仍为不可变候选；已有 owner/adoption 路径另行处理 | 导入通过即可部署、推进代次或执行动作 |

原生 CLI 只检查 provenance 摘要格式和回显；它不读取原 peer 包自行完成身份认证。新 Python driver 核对 actual 包原字节、旧 receiver 的分配/合同关系和精确坐标恢复，再以请求 SHA 绑定 canonical 数值输入。角色分配的可信 common 必须从包外固定。

`sample_ids` 集合只能消除同 ID 的重复计数，不能检测同一真实观测换一个 ID、虚构记录、串通或劣质标签。未来签名可以证明某个密钥持有人发送了某个包，仍不能单凭签名证明其矩阵计算诚实。若要求开放节点的隐藏数据可验证计算，必须另引入绑定数据承诺的计算证明或可信执行根；证明与数据合法性是不同条件，本增量没有实现它们。

## 6. 必须保留的接受反例

`n=1`、G=diag(Q²,Q²)、bias-cross=0、RHS=0 满足全部数值门，且是严格凸声明的合法输入。但一条增广行的 Gram 秩最多为 1，而该 G 秩为 2；也可直接看到 feature mean=0 强迫唯一 feature=0，与正 Gxx 矛盾。代码测试明确接受这一数值声明，从而防止把 SDD 门描述成联合样本可实现性证明。

另对已经真实构造的 Gram 增加正的 feature 对角量，保留 n、IDs、其他统计并重算内容摘要，可以继续满足 SDD/幅度/bias 门，且改变求解候选。测试保留此接受行为，准确展示数值有效与数据诚实的区别。

本入口没有检查一般 `rank(G)≤n`、`RHS∈range(G)`、完整整数格点约束或有界 feature/target 联合可实现性。即便全部这些存在性条件都成立，仍不能证明矩阵来自声明的真实观测。

## 7. 不发送原行不等于隐私保证

新 native wire 没有 rows、seed 或角色原始配置，这是具体的信息路径约束。它不保证从统计量无法恢复数据：n=1 时，`a_i=G_(i,b)/Q`、`t_j=T_(b,j)/Q`，直接揭示唯一行；这甚至可以发生在通过 SDD 的 a=Q、t=Q/2 情况。若接收者已知其他 n−1 行，也可从总统计中减去它们，得到同样的单行信息。

因此最小实现能做到 statistics-only 运输，不能把它表述为普遍的“原行不泄露”。隐藏单节点统计需要另定聚合与可见性模型；抑制最终聚合的个体推断还需要发布策略和明确隐私目标。这些都不是给 ID 加 hash 或新增 SDD 验证就能自动完成的。

## 8. 接收器成本与 HIA 的位置

对 d≤65、q≤16、n≤65,536，固定整数矩数组为 `(d²+dq)*16` B，最大 84,240 B；原始 32-byte ID 数据最大 2,097,152 B，集合节点/分配器开销另计。数值与 SDD 检查为 O(d²+dq)，ID 插入和唯一性检查使用 BTreeSet，时间 O(n log n)、空间 O(n)。当前 merge 重新构造和验证 ID 集合，不能称为常数空间。固定分配可复用已完成的 allocated-ID codec 省去线上重复表示，接收端仍须生成 ID 并检查分配。

已有 dense 直接求解成本仍为 O(d³+d²q)，额外整数残差复核为 O(d²q)。在原生入口之前，对一般稠密 L 的精确有理求逆/运输也有 O(d³+d²q) 算术成本和分子分母位数成本；可按可信 L 摘要缓存逆矩阵，但不能把它漏出完整接收器分母。当前协议没有宣称相比梯度训练或全模型训练的端到端加速。

本轮另外实际读取了旧研究 commit `6b6cb63eeefb81cce3a7f1e1be4f62664fca62d3` 的 HIA `hia_q24_dot_partial/core.json`、backend profile 和真实 `native_bridge.py`。该冻结桥接使用 256 项 i64 partial 和 i64 finalizer ABI；其已检查整数操作对确定性小核有价值，但不能直接替代本门最高 2⁷⁶ 的累加域或全 Gram i128 检查。这里讨论的是已读冻结 profile，不能据此否定更新 HIA 后端的全部能力。

HIA 可在同一数学协议下表达受限整数校验、归并和类型/资源边界，减少语义漂移；它不会把数值声明变成诚实数据证明，也不会补足未知全模型端点的可辨识信息。最小 Rust 接口不需要等待全语言/运行时重写。本轮不修改 HIA 分支，也没有把局部原生导入提升为全 LLM 质量、泛化和训练效率闭合。
