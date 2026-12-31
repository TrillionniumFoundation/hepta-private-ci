# 固定 a45 提交：重投影、来源绑定与 dyadic Gram 的独立静态审阅

## 1. 结论与审阅边界

本轮可以接纳三项有明确范围的新进展：两个固定 Laya 父模型所对应的软 L2 问题，经保留原 q=224 的补空间重投影和 QR 后，与另一条全零空间最小二乘参考的物理参数解相对差由约 1% 降至约 4–5×10⁻¹¹；新 Typed 小块确实来自本次重建并绑定的基，且解析的是已经校验过的 NPZ 字节；dyadic Gram 在保持这些小块的精确统计值与 canonical wire 不变的条件下，降低了同进程 decode 的 CPU 时间。未发现推翻这三个受限结论的数学或成功路径实现错误。

必须同时保留四个限定。第一，物理解的比较是 F64 数值诊断，不是实数区间证明，也不是 F32 模型编辑验收。第二，Typed 实际只完成每个父模型一个 28×32 数据块，未完成 q224 全问题。第三，8–12 倍是三个预定重复的 decode CPU 中位数之比，不是训练、模型前向或完整子进程的加速。第四，数值 V2 的旧记录没有完整 B 摘要；本次新 B 已完整绑定，但不能据相同输入和一个诊断标量断言跨两次执行的 B 字节相同。

审阅固定仓库 `TrillionniumFoundation/hepta-private-ci`，commit `a45cd28a8d5aae5c2651f5af32323ad9d24926c7`，tree `b6ecf54a2c43532e63580daac44d5fffe7c86bb4`，parent `86aa2c73ae3a1bb5bef7c9059427e857b2a49cc4`。该提交是外部并行研究线程的成果，不归功于本审阅者。本文不追踪移动分支，也不替代此前 d6 审阅。

以下路径均相对于固定提交中的 `research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/decentral_bridge/`。固定来源入口：[GitHub 固定目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a45cd28a8d5aae5c2651f5af32323ad9d24926c7/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/decentral_bridge)。三个目录共 28 个文件，加 12 个必要依赖，共 40 个文件、354,979 字节，均按 Git blob、字节数及 SHA256 核对。完整身份见附带 `SOURCE_MANIFEST_V1.json` 和 `DEPENDENCY_MANIFEST_V1.json`。

本轮完整读了三个目录的核心、执行脚本、协议、控制设计、说明及已存结果 JSON；依赖中完整读了 10 个与当前数据轴有关的文件。`references/typed/parameter_axis.py` 和 `actual_feature_probe_dependencies_v2/runner_body.py` 只取得并核身份，不声称本轮重新全文审完它们。未打开任何实际 NPZ、私有 trace、context 或 stat；没有导入被审模块，没有运行任何对方控制、求解器、Typed API、模型、HIA 或云任务。只运行了标准库的文本、JSON、AST 字面量和身份元数据核对，结果是 40 文件、96 项身份/清单检查通过。这些元数据操作有成本，不称为“零计算”。

## 2. 关键身份与证据层次

| 固定路径 | 字节 | SHA256 |
|---|---:|---|
| numeric_reduction_v2/protected_reduction_v2.py | 7,160 | b8b0a350948c30ec7a730e4421cc5108f65981ddb8c7eb7964440b81230bb9ca |
| numeric_reduction_v2/check_actual_features.py | 24,160 | 0279694fe6f075df443a626957363ed5027d59185f20bfd5f367d86a294a1b75 |
| numeric_reduction_v2/actual_run/RESULT.json | 15,034 | 735c010e417b80880fd819ba174c93bd5539f2022b231ebf203f607dc29721e6 |
| new_basis_typed_v3_retry1/check_new_basis_records.py | 33,205 | 00214599edd3a56a1cd8a4934682d4f019b9cc48587ac05c0370db732ee0540b |
| new_basis_typed_v3_retry1/io_recovery_controller.py | 6,327 | e4873fe3ad1ce47d9e00f9596681ed75a0eb27b5ab9938ba839917dc63868070 |
| new_basis_typed_v3_retry1/actual_run/RESULT.json | 19,447 | c0790564201a93329fe2f0c9094452dcc18fd9c8282ed8611df54d92ac6f676f |
| new_basis_typed_v3_retry1/FIRST_ATTEMPT_FAILURE.json | 1,679 | d85a9d770213ae7d043b542ec2775b38526cc90b2198487bb6abb8f97a1ed753 |
| dyadic_gram_v3/dyadic_gram.py | 10,411 | c0b6e712efb824ba2efabee391d24992192ceae4ed2f27e3f2657fdf35da0a13 |
| dyadic_gram_v3/check_dyadic_gram.py | 9,409 | 78bcf77aa8d49dd065ecee0c2bcb749ce67d6b07601e67e483ca0d80c6243123 |
| dyadic_gram_v3/EXACT_RESULTS.json | 9,369 | 6ae4c6fd96bf08091b056eeb797dbcc405bea7a4cce9ff4f12a79d1cc753abd3 |
| dyadic_gram_v3/check_actual_records_v3.py | 10,081 | d7c6b69d63deb2c225eadac7654ea8942bd7c42b3394508a8f820b27efc8bfe3 |
| dyadic_gram_v3/ACTUAL_RESULTS.json | 52,838 | 98dc375d4b1ccccc0dfe5da9404d5df525922c3d8fe7a5949661ff3b48562edd |

数值 V2 和新基 Typed 的 `protocol_sha256` 是协议对象的 canonical JSON 摘要，分别为 `cba7d7ab5636dd910caff4805e9de7b85320c0184b871cdedae1bb4a9fd974de` 与 `a8d926df880801f5c95881d1333e873748382bbc279d0d7b0a9cfc32bf3177b4`。它们与排版后的 `PROTOCOL.json` 文件摘要不同是预定编码差别；本轮通过 AST 字面量核对源内协议、外部 JSON 和结果内协议相等。dyadic 的协议摘要直接是文件摘要 `49463661db70bd9d52736438c0f7aeca26a09c11035a1bbd75a2db754cf5407d`。

已存结果是原作者实际执行的公开证据；本轮确认其代码、清单、结果之间的静态一致性，不将取得这些结果视为本轮重新独立执行。私有输入值及私有 controller 回执未打开；仅核它们在公开源码和结果中被要求绑定的身份与消费路径。已发布 source hash 也不等于远端节点认证或通用恶意输入沙箱。

## 3. 数值重投影：修复了哪个问题

### 3.1 精确问题与有限精度实现

固定问题是

\[
\min_{K^T\Delta=0}\frac12(H^T\Delta-r)^T\Omega(H^T\Delta-r)
+\frac{\lambda}{2}\|\Delta-p\|_2^2,
\qquad \Omega=\operatorname{diag}(w),\quad\lambda>0.
\]

令 P 为 `ker(Kᵀ)` 的正交投影，a=Pp，U 为 `range(PH)` 的正交基，T 为可逆坐标变换，B=UT。设 z₀=T⁻¹Uᵀa，offset=a−Bz₀。标准表示定理给出最优解的形式 `Δ=offset+Bz`：保护空间内与 `range(PH)` 垂直的方向不影响观测，其最优取值由先验 a 固定。因为 `Bᵀ(I−P)p=0`，有

\[
\|\Delta-p\|_2^2=(z-z_0)^TB^TB(z-z_0)+\|(I-P)p\|_2^2.
\]

因此约化的观测矩阵必须是 HᵀB，目标必须是 r−Hᵀoffset，metric 必须是 BᵀB；不能将非正交坐标的 metric 任意换为 I。新核心保留这些量及旧 `ReducedProblem` 类型。它先按原 SVD 门保留 q，再两次执行 `U ← U−QK(QKᵀU)`，最后 thin QR；R 的最小奇异值失去预定秩门时拒绝，不通过降低 q 来改善诊断。此处在精确投影假设下不改变保留子空间，有限精度下减少保护空间泄漏。

这段等价论证的条件是 U 覆盖所需的 `range(PH)`。一般 SVD 阈值截断仍是数值近似，不是无条件的原实数问题等价证明。当前实际两父均 q=224，原秩门、数据和目标规则保持，报告没有宣称新实数区间资格。rank(K)=112、物理维度 768；独立参考从 `SVD(Kᵀ, full_matrices=True)` 构造 656 维零空间，再做增广 least-squares，未复用约化 Gram 或约化坐标。它与约化算法不同，但仍依赖同一 NumPy/F64 环境，不是独立数值库或精确算术证明。[来源：`numeric_reduction_v2/protected_reduction_v2.py`；`check_actual_features.py`；`block_l2_v1/protected_reduction.py`。]

### 3.2 原实际记录支持的改善

| 指标 | configured_parent | latest_retained |
|---|---:|---:|
| 原 max abs(KᵀB) | 4.203861213667587e−6 | 3.0074659557463926e−6 |
| 新 max abs(KᵀB) | 2.0650148258027912e−14 | 3.019806626980426e−14 |
| 原物理解真相对差 | 0.010548452181160885 | 0.00817627292712604 |
| 新物理解真相对差 | 3.8296610422986374e−11 | 5.021601901560825e−11 |
| 新物理解绝对差范数 | 7.911782831326674e−15 | 1.033839422762179e−14 |
| 全空间参考解范数 | 0.00020659224782404938 | 0.00020587841151661958 |
| 新投影梯度范数 | 2.6419838539126772e−15 | 2.1588633658531364e−15 |
| 新解/参考解目标值 | 0.14314160666514894 | 0.14208807265791865 |
| 加权残差 RMS | 0.5350543623314747 | 0.5330817038033823 |

真相对差的分母是非零参考解范数；代码明确纠正历史以 `max(1, ||Δ_full||)` 缩放的旧字段口径。不能仅凭约化 normal residual 很小就判断物理解准确，新版确实加入了物理坐标差和独立参考。上述数据来自 `numeric_reduction_v2/actual_run/RESULT.json`；没有在本轮重新计算。

目标由已存实际 F32 logits 提升正确 choice 至竞争者最大值加 0.01 后形成，残差基准是冻结权重的理想 F64 head 计算。这个目标不把软 L2 解变为硬 margin 解；残差 RMS 仍约 0.53。`strict_margin_acceptance=false`、`deployment_accepted=false` 是正确限定。它不是新模型前向，也没有已应用 F32 权重后的 7-way/全词表模型验收。

### 3.3 恢复历史不能拼接冒充旧执行

`ACTUAL_FEATURE_PROBE_RESTORATION_ZH.md` 区分旧 RESULT、已丢失的旧完整 trace，以及另经授权的恢复执行。旧完整 trace 未恢复；新 trace `9811796571abdd7b444f6f09d03cfe444daa246e50d58d3948ef7ee2c250f4a7` 是新执行证据，即使六个私有输出 artifact 摘要匹配历史，也不能倒填为旧 trace。旧未执行的 7,036 字节源码丢失后，新 7,160 字节核心被明确重新冻结，不冒称原字节。本轮没有重新恢复或执行任何这些科学流程。

## 4. 新基 Typed 链：来源绑定闭合到哪里

新执行读取固定的三个输入 NPZ、原提取 terminal/协议、数值 V2 源及其公开结果和私有输入身份 trace。原输入加载器与新投影块都从先前大小/SHA 校验过的 bytes 构造 `BytesIO`；不再对相同 pathname 第二次读取并将那次内容作为实际解析源。新块写出后，重新读取其固定字节，解析后核 shape、dtype 和逐字节数组内容相等，再把**解析后的值**转为精确 Fraction。这个消费路径补上了旧 source-Gram peer 指出的“哈希一份、路径再读一份”的字节层缺口。[来源：`check_new_basis_records.py`；`actual_feature_probe_dependencies_v2/input_contract.py`；原 `SOURCE_GRAM_V2_PEER_REVIEW.json` 仅作历史缺口对照。]

每父仍重建完整 q224 基，但只选择首 28 个观测和首 32 个坐标产生一个数据块。context 绑定 parent、graph、H/K、完整本次 B、完整 metric、目标/先验规则、坐标与样本顺序、权重、单位、存储及实现成本身份。本次两个完整 B 的摘要分别是：

- configured：`135e74be84f8148eb34cdff82ce8a06a7a64a1b9595cd49b55097e8173e6a54f`。
- latest：`f8f016ca68a77ca9b4d63f513c6ac2704d2ec827833d89e25ab4f7aed83979d9`。

数值 V2 的 trace 绑定 H/K/r/w/p 等输入，却没有保存完整 B 摘要；新程序要求这些输入身份相同，并记录保护诊断标量与先前值相同。因此**本次 B → 本次块 → 本次 context/stat** 的链成立，而“本次 B 与上次 B 逐字节一致”没有相应证据。新 Typed 执行也没有再次求全零空间参考或物理解，应保留该差别，不能把前次物理解误差计作新执行复核。

数据块使用所有 224 观测的预定 F64 权重 `float(1/224)`，不局部重归一化；这些已存二进制数不是有理数 1/224 本身。局部 28 项 F64 和为约 0.125。统计是这些已存 F64 源精确转为 Fraction 后的 `G=AᵀΩA, g=AᵀΩr, c=rᵀΩr`。Typed context 的局部共同 prior 为零；聚合 API 仍只加入共同 prior 一次，但这次加入的是零，不是完成了原 q224 物理正则项。

| 当前链中的固定产物 | configured_parent SHA256 | latest_retained SHA256 |
|---|---|---|
| projected_raw.private.npz，均 8,396 B | c024c3b2ebdd8009401fcbabc53c5c82a38127fbbf5e01943beca7bbeab2a8b1 | 000b843cf630e44b58651d19d1b7c6037f95065a6ffe9b58fc328215c591517f |
| context.private.json，均 14,275 B | 8e4a27b9a5b82df8df720e50a7da6245fc25fa266a8abe10bae822e5e7519f05 | d93fc48c67642af68715f541a3030c97f620574bd3c2407446f2ecd636333e86 |
| stat.private.json，105,563 / 105,615 B | 6192842094c7d8312b5b6ff1e1be8e602bc3e1301b24f0e0f5edb8b3de72b872 | 81c8389f48fb73ffa8a5f5af9286c31da3ba45004383c35650e13cb526155ddb |

上表身份同时出现在新基结果和后续 dyadic 固定协议中，本审阅只读公开身份，没有打开这六份私有 artifact。原始 F64 数组负载每父为 7,616 B，与 8,396 B 的 NPZ 容器口径不同；context+stat 对数组负载比约 15.735 与 15.742，并没有通信压缩获益。

## 5. Dyadic Gram 的数学、位界与语义

### 5.1 为什么整数累计给出同一个统计量

对 n≤32、m≤32 的固定块，令 X=[A,r]，内部增广列数 p=n+1≤33。全部源 Fraction 分母必须是 2 的幂；设公共源指数 s、公共权重指数 t，写成 `X=Z/2ˢ`、`w=N/2ᵗ`，其中 Nᵢ≥0。则

\[
X^T\operatorname{diag}(w)X
=\frac{Z^T\operatorname{diag}(N)Z}{2^{2s+t}}
=\begin{pmatrix}G&g\\g^T&c\end{pmatrix}.
\]

这是对已存数的精确重写，不是量化近似。非负权重给出增广矩阵 PSD 的直接证明。代码逐项核完整 raw digest、context/axis、样本 roster、Fraction 类型和所有统计字段；自洽地重算伪造 wire 的摘要不能绕过 raw-source 重建。完整贡献集合必须覆盖且标签唯一；共同 prior 只加一次。原 Typed 类型、schema、维数/字节/bit 及工作量门不改。

canonical stat wire 可以保持完全一致，因为记录字段仍是同一组规范 Fraction。聚合结构中的 profile 则由 `diagonal-source-gram.v2` 改为 `dyadic-source-gram.v3`：源码比较的是 G/g/c 和来源身份等相应内容，不应将“SAME_AGGREGATE”扩写成两个含 profile 的完整 Python 对象逐字段相等。[来源：`dyadic_gram.py`、`source_gram_v2/source_gram.py`、`check_actual_records_v3.py`。]

### 5.2 有限整数循环的逐项界

令 `Lᵢ=max_j |Zᵢⱼ|`，预先核

\[
M=\sum_i N_iL_i^2.
\]

它界定任意 Gram 项绝对值，也界定任意行前缀的带符号部分和，因为绝对值不超过对应的非负和。整数 Lᵢ 非零时 Lᵢ≥1，所以第一步加权乘积 `|NᵢZᵢⱼ|≤NᵢLᵢ²`；Lᵢ=0 时该项为零。第二步乘积同样不超过 `NᵢLᵢ²`。因此在已接受的 M 位界下，后续整数循环不靠正负抵消才能满足大小界。

输入规范 Fraction 的 numerator/denominator cap 是 4096 bit；lift 在移位之前检查位长；公共 Gram 指数 E=2s+t 必须小于 4096，保证 `2ᴱ` 的 bit length 不超过 4096；最后 Fraction 规范化后仍逐项检查。预先计算 M 的旧 `Work` 算术是产生候选结果后检查，故不能把全部失败路径描述成“从不临时构造任何超过 4096 bit 的对象”。但接受后进入整数累计的中间结果有上述证明。这里是 Python 整数边界，不是已实现的固定宽硬件保证。

设 Tₚ=p(p+1)/2。整数循环预留 `m(p+Tₚ)` 次乘法和 `mTₚ` 次加法；预留先于循环，预算不足时不运行该循环。实际中断时预留数不能冒称全部完成，只有循环完成才记录 completed。移位、比较、GCD、Fraction 规范化、JSON 和 Python 开销不等于这些逻辑算术计数；CPU 实测已包含相应实际成本。

该 profile **不是 V2 全接受域的等价替换**。非 dyadic 输入会拒绝；公共分母、lift 或 M 的充分界也可拒绝某些原 profile 能接受的零权重或强抵消实例。这是预先定义的更窄表示域，不是原数学问题无解。一般非零 prior 仍走原通用 PSD 检查，其中间 bit 上限问题没有被消除。

### 5.3 已存有限控制的区分力

`check_dyadic_gram.py` 与 `EXACT_RESULTS.json` 的 24 项是 5 项正例和 19 项预期拒绝，全部存为通过。正例包含原 generic/V2 数值一致、非零非对角共同 prior 只加一次、4096-bit 权重的零行，以及带符号交叉项/零权重；拒绝包含错误 G/g/c、负权重、源变化、context 错配、bool 冒充 count、非 Fraction、自洽伪造 wire、缺失/重复分片、非规范 wire、非 dyadic、三种表示超界和预留预算边界。直接预留门控制是有限预算边界检查，不是大规模实际数据运行。

已存资格 CPU 0.014944267000000011 s、wall 0.0156986500005587 s，是作者控制函数范围，不是含 Python 启动/写结果的全部进程成本。该 JSON 保存 3 组详细 trace；其余拒绝保留 case 与拒绝信息，不扩称每个失败都有完整 partial-work trace。本轮未重跑这 24 项，也未重复旧 suite。

## 6. 实际 decode 比较与成本口径

### 6.1 实际测了哪些调用

固定协议对每父安排 3 对交替顺序的 V2/V3 decode；两父共 12 次 decode。它们位于同一个进程，使用相同已核字节、相同解析 context、相同精确源、相同 wire，decode 内包括 canonical 解析、摘要及 exact source 核验。原始 NPZ 读取、context decode 和首次 F64→Fraction 转换在逐 decode 计时之外，在 `run()` 总体范围内。

每父另测两种 builder、两种 encode、两种 aggregate 各一次，所以总计 24 个被 `timed` 包裹的 API 调用；context decode/setup 另列。报告中的 chain 是一次 builder + 第一轮 decode + encode + aggregate 四段 CPU 之和，不是另运行的一条完整进程链，也不是三个 decode 全部耗时。新基探针曾 monkeypatch `Work.rational` 做额外位长观察；dyadic 对比没有那层 instrumentation。因此跨这两个不同探针的绝对时间不可直接相除，而本次同进程两 profile 的窄范围比较可读。

### 6.2 原结果的实际 CPU 数

| 父来源 | V2 三次 decode CPU（s） | V3 三次 decode CPU（s） | 中位数之比 V2/V3 |
|---|---|---|---:|
| configured_parent | 0.163610989；0.242315982；0.262567398 | 0.019881002；0.019957856；0.023376251 | 12.141383423149264 |
| latest_retained | 0.164912096；0.165342863；0.234070184 | 0.031937801；0.020212975；0.019923737 | 8.180035991733147 |

| 父来源 | 四段 chain V2 CPU（s） | 四段 chain V3 CPU（s） | 比值 |
|---|---:|---:|---:|
| configured_parent | 1.052583174 | 0.085931504 | 12.249095209598607 |
| latest_retained | 1.691728191 | 0.104102602 | 16.250585081437254 |

这些是已存结果原数字，不是 reviewer 新测。三个重复、交替顺序减少部分顺序影响，但不足以给出跨进程、跨机器的稳定性能推断，结果也没有置信区间。8–12× 是**中位数的比**，不是逐对比值的中位数。不得外推到模型前向、权重更新、网络通信或端到端训练吞吐。

两父的源 exponent 为 61，权重 exponent 59，公共 Gram exponent 181，lifted integer 最大约 62 bit，M 为 177 bit。每次 decode 的 V3 预留/完成整数乘法 16,632、加法 15,708；加上 M 计算，算术工作计数 32,424，V2 为 32,340。V3 并非少做了所有逻辑乘加，而是利用来源与 majorant 不变量减少昂贵的 Fraction/逐项重复核验；validation 数约 21,867 对 241,212，最终增广上三角只需 561 次规范化。177 bit 仅是这两个固定实例的观测，不能变成所有未来来源的容器上界或 HIA 性能结论。wire 字节没有降低。

### 6.3 总体时间、预算及缺失成本

| 原记录 | 明确计时范围 | CPU（s） | wall（s） | RSS peak（B） |
|---|---|---:|---:|---:|
| numeric V2 | main 入口至结果构造，排除最终序列化/写入与 controller | 1.554022049 | 1.631328811 | 77,856,768 |
| new-basis 成功重试 | main 入口至结果构造，含 imports/Typed instrumentation，排除最终写入/controller | 7.981312945 | 9.428661472 | 59,527,168 |
| dyadic actual | `run()` 总体；排除前段标准库导入、最终 JSON 序列化/写入 | 4.065829096 | 4.540421576 | 29,659,136 |

numeric 与 new-basis 另有 `ru_utime+ru_stime` 快照，分别为 1.775871 s 与 8.402970 s；这覆盖进程开始至该快照，但快照仍先于最终文件写入，并不是进程退出时完整 CPU。new-basis READOUT 另报告 controller 观察的 child wall 为 10.054655965 s；公开 RESULT 不包含完整私有 controller 回执，本审阅不将该数升级为亲自读过完整回执的结论。

dyadic `check_actual_records_v3.py` 第 161 行开始总计时，163–165 行结束/取 RSS，随后才写 JSON。因而其结果中的 “whole experiment” 应解释为该 `run()` 范围，不能称完整 child-tree CPU/端到端成本。RSS 是采样时可见的 SELF 高水位，也不是所有潜在子进程的聚合。

三条实际科学脚本均冻结单线程、CPU soft/hard 30/31 s、60 s alarm、2 GiB address space、8 MiB 单文件上限；固定 NumPy 2.3.5 / Python 3.12.16。Typed 限额仍为 MAX_DIM 32、MAX_PARTS 16、MAX_AXIS 512、MAX_BITS 4096、MAX_BYTES 2 MiB、MAX_ARITHMETIC 10⁶、MAX_HASH_BYTES 32 MiB、MAX_VALIDATIONS 2×10⁶。这些限制与实际结果一致；8 MiB 是单文件限制，2 MiB 是 Typed wire 限制，不是所有 I/O 的严格合计预算。若干读取是在取得 bytes 后检查其长度，不能扩称为任意恶意文件的预读取内存上界。

### 6.4 首次失败与成功重试都必须保留

`FIRST_ATTEMPT_FAILURE.json` 记录新基第一次 exit 1，最终 TRACE 写入发生 ENOSPC。只有 configured 的 raw/context 两个产物完整；stat、latest raw、trace 为零字节，完整 RESULT 不可用；确认闭合 Typed records 是 0。该次 controller wall 5.859281933 s，CPU/阶段成本是 null，不能置零，也不能据后次成功重建。

第二次使用同科学源码和数学/资源门、另一输出文件系统成功，完成两个记录。`io_recovery_controller.py` 的 free-space 门与及时归档提高了这次留存可靠性，但它不是覆盖任意进程异常的完整 operator 资格：最后一次 kill 后 `communicate(timeout=2)` 仍可能异常，且未收完整 child-tree CPU/RSS；dyadic 的局部 `timed` 也没有在异常路径持久化整个 partial trace，main 未提供最终写入失败的独立 fallback。以上不推翻已保存的成功记录，但未来不能把这些脚本直接描述为对所有失败都有完整成本/终态记录。这里不建议为补记账重跑成功科学。

## 7. 旧缺口与当前状态对照

| 原缺口 | a45 的实际变化 | 仍不能据此声称 |
|---|---|---|
| 约化 normal residual 小但物理解约 1% 不一致 | 两次补空间重投影+QR，保留 q224；两父与全零空间参考达到 4–5e−11 相对差 | 一般实数误差界、F32 存储/模型验收、历史全权重识别 |
| source-Gram 实际仍来自旧有泄漏的基 | 当前重新建立新基，绑定完整当前 B/metric/context，完成两个小块 | 与前次数值 B 逐字节一致，或当前新解再次通过独立物理比较 |
| 哈希 bytes 后又按 pathname 解析 | 固定 bytes→BytesIO，解析值参与 exact source digest/rebuild | 全系统恶意 TOCTOU/节点认证已解决 |
| 重复 Fraction 计算/检查导致 decode 成本高 | 已证明 majorant 下 dyadic 整数累计；同源同 wire decode CPU 中位比 8.18/12.14 | wire 变小、训练/forward/网络变快、一般输入都能准入 |
| generic 原检查因中间分母超过 4096 拒绝 | 来源 Gram 已有结构证明，V3 进一步在更窄 dyadic 域降低检查开销 | 非 dyadic、任意 prior、全 q224 的所有 exact solve 已闭合 |
| 失败时产物无法完整持久化 | 首次 ENOSPC 原样保留，成功 retry 独立记录并归档 | 整个研究只执行过一次，或首次 CPU=0 |

完整 q224 的所有分片/交叉块（原计划的 840 记录）仍未完成；局部零 prior 不是全局物理正则的替代。数据分片的共同 primal coordinate 不能混成参数分片的 residual-space Gramian，也不能将不同基下的独立 full-target 解直接相加。当前固定 Laya 七 choice 特征实验不能移植为本线程 Pythia 自回归协议的已执行证据。物理分布式 workers、实际网络、无 BP 的全模型编辑训练、独立 heldout/总体保持、从输入/答案识别唯一历史权重，均不由本轮三项结果闭合。

## 8. 接纳建议与最小文字澄清

接纳本次受限的数值修复、当前新基来源闭合和精确 decode 性能结果，并原样保留其来源、失败与成本记录。无需重跑已有结果。后续汇总只需作以下文字澄清：

1. 将 8–12× 明确标为同进程、相同已准入来源、每父三次 decode CPU 中位数之比；四段 chain 另列。
2. 将 dyadic “whole experiment” 改述为 `run()` 计时范围，numeric/new-basis 的 rusage 也标为最终写入前快照；未知全成本保持未知。
3. 将“新基相同”限定为同冻结算法/输入及当前完整 B 绑定，不追加缺失的旧完整 B 字节身份。
4. 将“SAME_AGGREGATE”解释为相同来源下 G/g/c 等数学内容相等，保留新的 profile 标记。
5. 新基阶段明确总两次实际尝试：一次保存失败、一次成功；只成功记录两个闭合块，首轮缺失计数不回填。

本审阅未要求修改或覆盖已冻结源与结果。附带元数据检查的源码及输出、40 文件来源身份、阅读范围清单与本报告一同保全；Git 发布及是否进入下一科学阶段由主线程统一处理。
