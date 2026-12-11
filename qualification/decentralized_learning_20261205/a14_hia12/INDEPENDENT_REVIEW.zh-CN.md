# A14 / HIA12 既有原生资格的独立复核

## 结论

两处目录中存在已完成的原生编译及执行证据，不能继续把它们停留在早期“仅源码 / 仅采集准入”的状态。独立复核确认：

- **A14**：固定 FP64 增量 ridge 数值 profile 的 14 个 Rust case 执行成功；其中新增 10 个逆更新子情形包含 5 个真误差包络通过、4 个预期拒绝、1 个下溢误差模型反例。原来的 33 个点积子情形、4 个真实 route 子情形也保留并通过原 oracle。
- **HIA12**：真实 HIA 共享库参与了 22 次 raw dot，12 次实际 encoder owner / 原始公开 head evaluate 调用中，11 次完整输出或错误一致；第 12 次明确记录 width 65 不受当前 width 64 backend 支持。
- **本次复核**：只读保全 68 份原件、779,916 字节，校验 19 个编译源码在 manifest、build receipt、run result 三处一致，复核 49 个内容指针及 4 个原 build/run job 的完整输出。两套原 Python oracle 在本地重放，得到的分析对象与原分析逐字段完全相同；另外编写独立有理数 / 整数复算，5 个逆更新误差包络与 22 个 raw dot 全部通过。重放用时 0.0323 秒；本轮没有调用 native 程序、编译器或训练。

这关闭的是**固定有限数值 profile 与真实 ABI 集成的资格缺口**。完整模型训练、真实模型特征来源、生产调用启用、全域 backend 等价、可验证有用性及全网 PoUW 不在这些证据的已证明范围内。

可复算入口为 [independent_replay.py](independent_replay.py)，结果为 [INDEPENDENT_REPLAY.json](INDEPENDENT_REPLAY.json)。执行命令：

```bash
python -B independent_replay.py
```

脚本只读 originals，向当前证据包写入新的独立结果；不运行原 controls 中的 native runner 或 collector。

## 1. 版本与执行绑定

| 项目 | A14 | HIA12 |
|---|---|---|
| 固定 profile | hepta-research-incremental-ridge-fp64-point-dot-aggregate-inverse-v3 | linux-x86_64-hia-rawdot64-original-q24-host-v1 |
| 编译源码数 | 14 | 5 |
| 原始编译 job | 1a248e572db-e37d-1221a | 1a248e60601-e37d-1221e |
| 原始运行 job | 1a248e6be6d-e37d-12225 | 1a248e6c497-e37d-12226 |
| 原编译 / 执行 exit | 0 / 0 | 0 / 0 |
| timeout / 自动重试 | 均 false | 均 false |
| result SHA256 | 21db8d054d374a5f172d3693c8a29dbb1e29e949cbc06695137ff4923a70dc39 | 60b132b85ed2da04782eeca1141aab2609b5b698a077533b0c177ae752b18998 |
| 原生二进制记录的 SHA256 | 617b5f17ee41cae074ed9c5eaa1c6f7e3c51b2cec770faa1e8681d2cc145e835 | ad2bd33269b5251b20b2c862893f91050d3fc8a788158c15ac0bf2740fafde35 |

两个 build 都记录使用固定 rustc：

`/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin/rustc`

SHA256 为 `ba4b837efb6612dfa8d941c5a72b8a50d1d03a0f36216743b173949aa8d9eb75`。A14 使用 opt-level 0 编译本地原 solver 与新数值体；HIA12 standalone source 使用 opt-level 3，引用实际既有 neuron/types rlib。因此不能利用两者的零散计时声称统一编译优化级别下的速度优势。

build receipt 记录的源树为 `e84770eca8d63f05bdefd79545ca8a678c81adb4`，接在 J79 成功资格之后。相邻 fingerprint / dep-info 不构成独立的 rlib 源码生成证明；两份 build receipt 都明确写了这一点，也明确 `full_transitive_graph_rehashed_after_build=false`。本复核检查了这些声明，没有把它们改写成可重现构建证明。

证据链采用原始字节而非重新排版后的 JSON：run config 绑定 build config、build receipt、build terminal 与二进制；start 的最后两个参数绑定 config 路径和 SHA；host-bound terminal 保留原 terminal 的全部字段；现在重新读取的四个实际 job stdout 分别给出相应 build/result 的路径、长度和 SHA，与保全原件一致。[LIVE_JOB_READS.json](LIVE_JOB_READS.json) 保留原始字节十六进制及文本，避免 JavaScript 对大整数的精度截断。

A14/HIA12 的 SOURCE_MANIFEST 和早期 build receipt 内仍有 source-only / unexecuted 字段。这些是**前一阶段冻结事实**，而后续 run result 与成功终态是下一阶段事实；不应把早期字段当作所有后续工作没有执行，也不应反向改写早期原件。

主要原件：

- [A14 result](originals/a14/numeric-qualification-v1/result.json)、[A14 exact analysis](originals/a14/numeric-qualification-v1/exact-output-analysis.json)、[A14 stdout](originals/a14/numeric-qualification-v1/original.stdout)、[A14 build receipt](originals/a14/build-v1/built.json)。
- [HIA12 result](originals/hia12/integration-qualification-v1/result.json)、[HIA12 exact analysis](originals/hia12/integration-qualification-v1/exact-output-analysis.json)、[HIA12 stdout](originals/hia12/integration-qualification-v1/original.stdout)、[HIA12 build receipt](originals/hia12/build-v1/built.json)。

## 2. A14 到底证明了什么

### 2.1 无 BP 可解的对象

固定特征的平方误差读出头，可写成

$$
\min_W\;\sum_i\|\phi_i^T W-y_i\|_2^2+\lambda\|W-W_0\|_F^2.
$$

其正规方程为

$$
G W=H,\qquad G=\Phi^T\Phi+\lambda I,\quad H=\Phi^T Y+\lambda W_0.
$$

这类凸二次问题可以直接求解；新增或移除一行特征时可利用 rank-one 更新。A14 当前输入是调用者提供的整数 Gram、RHS 和当前 prior，内核并不自行证明它们来自哪些真实轨迹、是否被授权、是否重复计数或是否有学习价值。[moments.rs](originals/a14/source/moments.rs) 的数值坐标 identity 是不透明字符串，不是来源身份或权限证明。

当前数值范围是 p ≤ 65、输出通道 k ≤ 17、Q24 值绝对值 ≤ 8×2^24、Q48 统计量绝对值 ≤ 2^62、有限正 ridge ≤ 10^6。moment seed 允许 row count 0..256；实际 propose 要求更新后的 row count 为 1..256，且与 before 相差指定的 ±1。最后一维特征必须是 Q24 截距 1，整数 Gram 增量必须逐项等于 ±xxᵀ。

这不是针对全网络非凸目标的闭式解。改变隐藏 encoder、特征归一化、时间状态或输入语义后，旧统计量与新坐标是否兼容仍须额外证明。

### 2.2 逆更新与 roundoff 的数学边界

对精确对称矩阵 B、特征 u 和 s∈{−1,+1}，定义

$$
v=Bu,\qquad d=1+s\,u^TBu,\qquad B_*=B-s\frac{vv^T}{d}.
$$

若 B 恰为 G 的逆，且相应正定条件满足，这就是 Sherman–Morrison 更新。实际代码中的 B 是通过残差 gate 的近似逆，故只证明新 roundoff 半径还不够，还必须传播旧逆误差、Gram 转换误差、downdate 正定条件和 normalization 误差。

[aggregate_inverse_bound.rs](originals/a14/source/aggregate_inverse_bound.rs) 明确限定实际运算顺序：先乘积、再除 computed denominator、再从 B 元素减去结果，最后对称赋值；不是对任意外部提供的新 B 发证。对每个 primitive，它拒绝 NaN、无穷和有限饱和边界，但保留下溢到零并显式覆盖其绝对误差。

令 t 为实际计算的 Bu，\(\hat d>0\) 为实际 denominator；区间给出 \(|v_i-t_i|\le e_i\)、\(d\ge d_\ell>0\) 和 \(|d-\hat d|\le\delta_d\)。取 \(\epsilon=2^{-52}\)、\(\nu=2^{-1074}\)、\(\gamma_3=(1+\epsilon)^3-1\)。每行真误差可按下式界定：

$$
\begin{aligned}
E_i\le{}&
\epsilon\sum_j |B_{ij}|+
\gamma_3\frac{|t_i|\|t\|_1}{\hat d}
+p\left((1+\epsilon)^2\frac{\nu}{\hat d}+(2+\epsilon)\nu\right)\\
&+\frac{e_i\|t\|_1+(|t_i|+e_i)\|e\|_1}{\hat d}\\
&+(|t_i|+e_i)(\|t\|_1+\|e\|_1)
\frac{\delta_d}{\hat d\,d_\ell}.
\end{aligned}
$$

前三项控制三步运算的 rounding，后两项控制向量与 denominator 的输入误差。实现使用非负向上舍入的加乘除，并把最后的两个除法顺序执行，以免先计算 denominator 乘积时溢出或下溢。它依赖 binary64 / gradual-underflow 平台 guard 与被冻结的 primitive 顺序；不应迁移到 FTZ、任意 fast-math 重排或不同融合算子后直接沿用证书。

[new update caller](originals/a14/source/update.rs) 还把 B 的旧逆残差传递到新问题。设 \(r\ge\|I-GB\|_\infty\)、\(\rho_B\ge\|\widehat B'-B_*\|_\infty\)、\(\rho_A\ge\|\widehat G'-(G+suu^T)\|_\infty\)，则

$$
\|I-\widehat G'\widehat B'\|_\infty
\le r\left(1+\frac{\|u\|_\infty\|v\|_1}{d_\ell}\right)
+\|G+suu^T\|_\infty\rho_B
+\rho_A\|\widehat B'\|_\infty.
$$

删样本还会修正“用近似逆算出的正 denominator 不一定意味着真实 downdate 正定”这一问题。随后代码对实际 rounded normalized system 做残差与条件数检查，利用逆范数给出解误差半径；只有整个误差区间严格落在同一 Q24 rounding bin 内，才接纳量化结果。真实 half-integer 被拒绝，不能声称任意情况下与旧 Cholesky 的中间 FP64 位模式相同。

因此，证书针对**实际构造及正规化后的 native 数值问题**。它不是“原始精确整数统计量所定义的实数问题的每个中间数都没有转换误差”的声明。

### 2.3 独立 exact 复算

本次 verifier 不调用新的 rho_B 计算实现，而是从 stdout 十六进制浮点位型直接构造 Fraction，计算真实 v、d、B_*，再计算实际记录的 \(\widehat B'\) 与 B_* 的逐行绝对误差和。

| 子情形 | 真 ∞ 范数误差 | 记录的 rho_B | 结论 |
|---|---:|---:|---|
| scalar-exact-add | 0 | 6.66133814775095e−16 | 包络通过 |
| coupled-inexact-add | 7 / 76561193665298432 | 9.345977791495638e−16 | 包络通过 |
| coupled-inexact-remove | 17 / 117093590311632896 | 4.229030012440511e−15 | 包络通过 |
| signed-zero-vector | 0 | 4.440892098500628e−16 | 包络通过 |
| actual-product-underflow-add | \(2^{-1076}/(1+2^{-538})>0\) | 2.220446049250314e−16 | 包络通过 |

最后一项的真实误差小到转换回普通 float 会打印为 0；独立记录使用精确分子、分母保留这个非零误差，没有把下溢误差当作数学零。

局部 primitive 反例取 \(l=r=2^{-538}\)、\(d=2^{-800}\)。乘积 \(2^{-1076}\) 先下溢为 0，后续除法无法恢复；真实误差是 \(2^{-276}\)。遗漏 \(\nu/d\) 的模型确实失效，保留它才包住此例。原件与本复核都把它标为 **local model witness**，没有把它计为一个可接纳的完整模型更新。

4 个新增拒绝边界是：正 denominator 无法证明、有限饱和边界、非有限乘积、有限 bound 求和溢出。新 helper 子情形没有额外调用原 solver。旧 route 的 fallback / shadow 仍然保留；shadow 成功也不会授权把原生产返回值偷偷替换掉。[routing.rs](originals/a14/source/routing.rs)

暖更新的矩阵运算复杂度可以是 O((k+1)p²)，初次 seed 和直接因子分解仍有 O(p³) 成本。资格检查、统计量重建、失败回退、量化、记录和通信也必须纳入任何时间优势比较。当前记录没有完成这项全成本速度比较。

## 3. HIA12 的真实作用与限制

### 3.1 已经补齐的集成部分

实际共享库 SHA256 是 `5ec03f1eb68d4ce502954b5ffaaf46f0cb412c1aae765290e81f112e04792c56`。既有 HIA build receipt 描述的是 Linux x86_64 ELF，导出 raw_dot64，以 128 个 i64 标量参数接收 64 个特征和 64 个权重，返回 i64。它不是在本次复核中重新编译或执行的产物。[HIA build receipt](originals/hia12/evidence/ACTUAL_HIA_BUILD_RECEIPT_V1.json)

[dynamic_raw_dot64.rs](originals/hia12/source/dynamic_raw_dot64.rs) 的调用入口校验继承 descriptor 的 seals、长度与 SHA，固定加载 /proc/self/fd 路径，再解析唯一约定符号；每次行计算前检查输入范围。HIA12 原生运行记录确实调用了该共享库 22 次，超出了早期“只有生成物，没有真实调用”的证据层次。

host 保留原 encoder identity、generation、cell membership、feature width 的拒绝顺序；这些不匹配时 native 调用数为 0。当前 backend 仅接受 width 64，width 65 被明确拒绝为 unsupported-profile，原始 Rust head 在该对照上仍可接受；因此不能宣称全域替代原 head。

实际 candidate head 源码是原始 11,487 字节前缀加一个私有资格 child module。本次直接切片并 SHA 检查前缀，与原始 head SHA `2d61547d8d36cbb19a4972435c2a2ca4e070f43cf4069d91c249c436a42b26fd` 一致；partition 源也逐字节绑定。这样私有 action digest 语义没有通过另造简化 head 被绕开。

### 3.2 为什么 raw dot 与 host 量化必须分开

输入和权重的 Q24 整数绝对值不超过 \(2^{27}\)，64 项任意前缀和的绝对值上界为

$$
64(2^{27})^2=2^{60}<2^{63}.
$$

所以此域内原生 i64 raw dot 不溢出。host 用更宽整数先加 bias×Q，再进行一次向零截断：

$$
q=\operatorname{trunc}_0\!\left(\frac{\sum_j x_jw_j+bQ}{Q}\right),\qquad Q=2^{24}.
$$

“先除 raw dot 再加 bias”并非等价。实际反例 raw dot=−1、bias=1 时，正确结果为 0，错误拆分结果为 1。两个 Cell 的中间 Q24 quantizer 也不能因线性代数外观就删除；原资格 case 明确得到保留量化时为 0、错误融合后为 1。

这些事实说明 HIA 可以承担确定性、有范围证明、保留协议语义的算子执行层；有效的跨 Cell 编译优化还需保留量化位置、时序状态、ownership、query 可见性与 digest 编码，不能单凭“都是线性头”就融合。

### 3.3 有限样本与模型能力不同

12 个 case 中，5 个 accepted 行为情形、2 个数值拒绝情形、4 个绑定拒绝情形合计 11 个完整观察一致；另有 1 个 unsupported width 对照。独立 verifier 对所有实际 native 行重新计算精确整数 dot，随后复算 action/value/uncertainty、严格大于阈值的 abstain 和输出范围。

这些特征是明确声明的 fixture；虽然走了真正的 SharedEncoderOwner 与公开 head evaluate，`authenticated_model_forward=false`。它证明传入这些特征后 seam 的执行与身份语义，不能把它描述成已认证真实 foundation model 特征生成，更不能从 12 个有限 case 推出任意输入域的 backend refinement。

## 4. 成本证据及没有做出的速度结论

原日志记录的 command 阶段耗时：

| 阶段 | A14 | HIA12 |
|---|---:|---:|
| 原始 standalone 编译 wall | 1.14054 秒 | 1.95703 秒 |
| 原始有限 native command wall | 0.02901 秒 | 0.04536 秒 |
| 原始 exact analyzer wall | 0.02473 秒 | 0.01148 秒 |

HIA12 的 22 次 native call 累计 67,207 ns，是 261,962 ns candidate 时间的内部子项，不能再与 candidate 时间相加。fixture/codec 还用了 14,310,438 ns，shared load/hash 2,449,829 ns；单列的原 head evaluate 累计 355,871 ns 没有覆盖共同成本、构建差异或代表性工作负载。因此不应拿 67,207 对比 355,871 得出端到端训练加速倍数。

本次只读 exact replay 的 0.0323 秒是审计复算成本，不是训练性能。此次没有重复旧 25-window/392-update benchmark，也没有启动新的 native 性能实验。

## 5. 对原目标的更新

当前可合理推进的技术路线是：用固定/版本化特征上的闭式或增量读出头，承接可验证局部改进；用严格的身份、量化和消息契约接入 HIA；然后在新的数据、图与 decoder 合同下验证跨 Cell 信息是否真正被利用，以及累计收益是否超过训练、验证和通信成本。

本次证据可以把“无 BP 的局部读出优化是否只有公式”更新为“已有实际有限域实现、拒绝/回退和原生资格”；把“HIA 是否只有源码包装”更新为“已有真实共享算子与现有 head/owner 的有限集成资格”。它仍没有证明如下跨层命题：

1. 任意 agent 轨迹都能转换成有因果 credit 的训练目标，且取得外部数据/模型的合法使用与可删除性。
2. 不同用户的 encoder、归一化、target schema 可无损合并，或同一源不会重复奖励。
3. 离散 graph 搜索会自动出现稳定、有益、可扩展的 Neural Circuit；HIA 的执行正确性本身不会选择拓扑。
4. 直接权重编辑可以在保护既有能力的同时替代非线性全模型 BP，或在所有诊断与验证成本计入后拥有时间优势。
5. 计算正确的证明足以证明新增能力、跨用户泛化、反串谋奖励和全网 PoUW。

这些边界来自实际 profile 和字段，不是新增审批要求。继续小预算、可封存、可独立复算的后继实验即可，不需要重复本次已经关闭的 finite numeric / ABI 资格。

## 6. 审计可信度边界

本包保存原源码、原 stdout、原 exact analysis、原 result、config、原 start / terminal、完整 build receipt 与独立重放代码。内容 SHA 和版本链可复核。

本次没有下载或重新哈希 119 MB 依赖、两个 native qualification 二进制或共享 ELF，也没有执行新的 Rust 编译。二进制与源码的关系依据固定 build/run records、原实际 job 的输出以及一致的元数据；这不等于独立 reproducible build 或硬件远程证明。已明确声明的该边界不影响从保全 stdout 中独立核验有理数/整数数学结论，但限制了“审计者亲自重新执行 native 算术”的表述。

全部原件在复算前后重新 SHA 核对，保持不变。本包只包含小型源码与证据文本，没有拷贝原 Cargo target 或占用共享编译产物。

