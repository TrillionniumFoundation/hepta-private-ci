# Cell 电路的权重编辑边界、路由稳定性与 HIA 数值核

日期：2026-12-30。源码对象固定为
[e9920642](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e9920642b2f2acb6fed9d1dcb1d0e13771635294)。
本文给出当前 Q24 affine Cell head 的精确算术结论、组合电路的条件定理及原生实现范围。新基础模型的质量由独立训练实验判断。

## 1. 保持真实 CellHead 的一次除法语义

令 Q=2^24。实际 CellHead 每一行计算

\[
 F_{w,b}(z)=\operatorname{trunc}_0\!\left(
 \frac{bQ+\sum_{i=1}^d w_i z_i}{Q}\right),
\]

其中 trunc_0 表示向零取整。输入、参数及被接受的输出均有整数界 |z_i|,|w_i|,|b|,|F|≤8Q。
[Rust 实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-neuron/src/cell_head.rs) 使用 i128 累加，所有乘积相加后才除一次；输出越界返回错误。

本次 HIA kernel 限定 1≤d≤64，对应轻量在线读出应用。它使用 i64 累加仍不会丢失合法域内的整数精度，因为

\[
 |bQ+\sum_i w_i z_i|
 \le 8Q^2+64(8Q)^2
 =1\,155\,173\,304\,420\,532\,224<2^{63}.
\]

这一上界同时控制每一个部分和。width 在任何乘法和偏移计算前受限；输入长度必须精确等于 16+16d，输出长度必须为 8。第 i 项的两次读取范围为 [16+8i,24+8i) 和 [16+8d+8i,24+8d+8i)，均在已检查的输入内。循环索引严格递增且上界为 d，最多执行 64 次。

所有数值检查均先于输出写入；拒绝返回 status=1（形状/输入域）或 status=2（输出域），原输出字节保持。成功返回 status=0 并写入有符号 Q24 数值的小端补码表示。它只计算一行，不处理来源授权、head 身份、Generation、value/uncertainty 布局或调用效果；这些仍由现有 Cell host 管理。

逐项除法不等价。取 d=2，w_1=w_2=1，z_1=z_2=Q−1，b=0：一次最终除法得到 1，而两个乘积各自取整再求和得到 0。直接替换为算术右移也会改变负数非整除时的向零取整语义。

原始 Core 草稿因函数级 SSA 名称重复被正式 verifier 拒绝（E_HIA_SSA），保留在 failed_attempts。第二稿只对块内定义和引用作一致重命名；74 个输入及所有预期输出、输入缓冲区摘要均保持原冻结字节。

## 2. 单行编辑的整数扰动界

同一特征向量下编辑 (w,b)→(w+δw,b+δb)，令

\[
 D=Q\delta b+\sum_i\delta w_i z_i.
\]

对任意实数 a,b，

\[
 |\operatorname{trunc}_0(a)-\operatorname{trunc}_0(b)|
 \le \lceil |a-b|\rceil.
\]

证明：同号时化为 floor 或 ceil 的整数间隔不等式；异号时，向零取整只会缩短两端距离。因此，对两个均通过实际输出范围检查的 head，

\[
 |\Delta F|
 \le U_{\triangle}:=
 \left\lceil\frac{Q|\delta b|+\sum_i|\delta w_i z_i|}{Q}\right\rceil.
\]

另由 Cauchy–Schwarz，

\[
 |\Delta F|
 \le U_2:=
 \left\lceil\frac{\sqrt{(\delta b^2+\sum_i\delta w_i^2)
 (Q^2+\sum_i z_i^2)}}{Q}\right\rceil .
\]

实现检查时可对整数乘积先取向上整数平方根，再作向上整数除法，避免浮点下舍入把界算小。两界的较小者仍有效。总 head 参数预算可以提供较保守的统一界；逐行真实 delta 给出更紧的路由检查。

这是固定特征的代数界。若 encoder 改变，必须增加特征漂移项并重建对应统计。当前 campaign 对非 action 行和阈值保持原值；在相同真实特征上，value/uncertainty 与其 abstention 判定因此不变。该结论不允许给旧 SharedFeatureBatch 更换 Generation 标签来通过新 head 的身份检查。

## 3. 保留电路路由的充分条件

设两次真实 head/batch 检查均成功，旧路由未 abstain，且编辑后 uncertainty 判定保持不变。现有 router 的获胜分支为 j，输出间隔为 s_j−s_k，编辑后每行扰动界为 U_k。当前正整数 margin m≥1 的路由规则，在

\[
 s_j-s_k\ge m+U_j+U_k,\qquad k\ne j
\]

时保持同一获胜分支，且编辑后仍满足 margin。证明直接来自
s'_j−s'_k≥s_j−s_k−U_j−U_k≥m。

[实际路由实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-intelligence/src/cell_circuit_route.rs)
还检查真实 native head 输出、同一特征/请求/roster、encoder 与 generation，并先处理 uncertainty abstention。上述代数条件不能代替这些契约。

greedy 的 m=0 分支使用最小索引打破平局，不能直接把上一式中的 m 改为 0 就宣布分支相同。反例：旧输出 [1,2] 选择分支 1，改为 [2,2] 后选择分支 0；旧 gap=1 恰好等于扰动界之和。与 tie policy 无关的充分条件应为旧 gap>U_j+U_k。

路由条件按输入成立。要对整个输入集合保证路由稳定，须对那个集合统一控制特征与 margin。只在已见样本满足条件，不推出未见请求的同一结论。

## 4. 多 Cell 反馈电路的条件界

对固定任务输入 u，设状态满足 h=F(h,u)。令 D 是非空完备集合，F 在 D 的每一点均有合法实际输出且映入 D。对所有 h、h̃∈D，假定每个坐标的实际算子有非负耦合界

\[
 |F_i(h,u)-F_i(\tilde h,u)|\le\sum_j M_{ij}|h_j-\tilde h_j|.
\]

若存在 v>0 和 0≤q<1，使 Mv≤qv，则 F 在加权最大范数
||x||_v=max_i |x_i|/v_i 下为压缩映射，固定点存在且唯一。这里 M 必须控制包含 Q24 取整的实际算子，不能直接由连续权重绝对值替代。

编辑后的 F' 若也在同一完备不变域具有固定点，并满足统一局部误差
|F'(h,u)−F(h,u)|≤ε，则

\[
 |\Delta h|\le(I-M)^{-1}\varepsilon,\qquad
 \|\Delta h\|_v\le\frac{\|\varepsilon\|_v}{1-q}.
\]

证明：两固定点之差满足 |Δh|≤M|Δh|+ε；rho(M)<1 时，非负 Neumann 级数求逆成立。无环电路的 M 可按拓扑序置为严格三角矩阵，级数在有限步终止。

局部很小的权重修改仍可能被反馈显著放大。两 Cell 电路 h_1=a h_2+ε、h_2=b h_1 的第一坐标变化为 ε/(1−ab)。a=b=99/100 时增益为 10000/199。a=b=1 且 ε>0 则两式矛盾。限制每条边的单独增益≤1，不足以证明反馈电路稳定。

即使没有阈值和事件切换，Q24 最后一次除法也足以破坏连续松弛的压缩性。取合法 raw 参数 w=Q/2、b=1，在 D={0,1,2} 上，F(z)=trunc0(z/2+1) 的输出为 [1,1,2]，有两个固定点 1、2；输入从 1 到 2 的输出差为 1，因此实际耦合界不能取连续系数 1/2。取 w=−Q/2、b=1，在 D={0,1} 上得到 [1,0]，形成二周期且没有固定点。两个 Cell 以第一组参数互读，在 {1,2}² 上也同时存在两个固定点和一个二周期。它们违反的是所声明的实际耦合前提，而非上述条件定理。

这些精确见证由独立审查实际执行，见 [Q24 独立审查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0b2905b0c547496a7bd690233d6d8f8683fa00a5/research/decentralized_cell_continual_20261229_b949/diagnostics/circuit_q24_independent_review_20261230/REVIEW_ZH.md) 及同目录 Fraction 程序与结果。该审查未重复本目录的 12,288 项控制，也未把有理数控制称为原生 host 或 SharedEncoder 执行。

HCSN 的阈值、reset、first-passage 事件与硬 argmax 进一步可能使简单全局 Lipschitz 假设失效。要使用固定点界，应先取得覆盖实际量化、事件和路由的耦合界与不变域，或为有限执行轨迹另作误差分析。解析神经算子本身不自动提供所需 M、不变域及统一误差界。F' 的固定点存在性仍须单独假设或另证；小参数扰动本身并不提供存在性。

### 4.1 实际量化反馈的有限时域预算

令 G(h)=trunc0(Ah+b)、G'(h)=trunc0(A'h+b')，其中 A=W/Q；两条轨迹以相同外部输入和各自冻结的完整参数版本，在共同合法不变域 |h|≤H 中执行。取 M=|A|、β=|b'−b|+|A'−A|H，则逐坐标
\[
 e_{t+1}\le\lceil M e_t+\beta\rceil .
\]
因此 E0≥e0 时，E_(t+1)=ceil(M E_t+β) 上界每一步真实误差。这里 M 仅控制连续 affine 部分，没有假定它是实际量化 Lipschitz 矩阵。递推对输入上界保序，不表示 E_t 随时间递增；β=0、E0=0 时精确递推保持0。

若 Mv≤qv，v>0、0≤q<1，使用 ceil(x)≤x+1 可得
\[
 \|e_t\|_v\le q^t\|e_0\|_v+
 \frac{1-q^t}{1-q}\|\beta+\mathbf1\|_v.
\]
每坐标的1是一个 raw Q24 格点，归一化后为1/Q。这是有限时域或渐近邻域界，仍允许二周期，不推出固定点存在、唯一或收敛。完整证明及五组八步 Fraction 轨迹控制见 [有限时域补充](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/22dbb70086f171fa16f74835260eac1456bc6b55/research/decentralized_cell_continual_20261229_b949/diagnostics/quantized_finite_horizon_20261230/FINITE_HORIZON_ZH.md)。这些控制没有执行 native host 或训练模型。

## 5. 并发训练与实际 epoch

并发 Cell 的局部版本应保留独立身份，同时一次实际电路运行必须固定一致的 parameter bundle。使用 raw Q24 单位的精确反例：两段串联行的 bias 均为 0，旧权重为 (−Q,−Q)，新权重为 (Q,Q)，输入 z=Q。两个完整版本均输出 Q，混用 (Q,−Q) 则输出 −Q。目标为 Q 时，完整版本平方误差均为 0，混合版本 raw 平方误差为 4Q²，归一化实数平方误差为 4。所有行参数、输入和输出均在合法域内；该算术反例没有构造 SharedEncoder 来源许可或绕过 Generation 检查。

现有 shared-encoder route 强制同一 Generation，不能为了异步训练直接删除比较。可兼容的后继设计是显式 circuit epoch：绑定 encoder、接口、router、每个 cell 的本地版本/head digest 和整个 bundle；请求固定一个 epoch，已有 owner 在真实后继发布/采用边界检查 predecessor。局部工作者继续产生候选，完整 bundle 再独立评估和切换。

目前 publication registry 的 head CAS 与实际 adopted campaign 的 CAS 不同。把 parent_campaign_digest 放进 lineage 仅记录身份，不能充当实际 active campaign owner。现存选中/加载、拓扑迁移和参数 bundle 类型仍须按照各自真实权限接线。这一部分继续作为实现缺口，不在本文中虚构已完成的 adopted owner。

## 6. 电路效率的可执行方向

每个请求只执行有用的稀疏子图。共享同一 encoder 的 Cell 复用同一不可变 feature batch；路由仅分派选中 child，版本固定的权重按需缓存，调用传递小型输入/输出与身份引用。节点数 N、每节点度数 k 受限时，图的边数和固定每边消息成本按 O(Nk) 增长；全连接则为 O(N^2)。这只是复杂度关系，实际延迟还取决于网络往返、批处理和放置。

反馈强连接分量优先置于同一低延迟执行域；跨域采用有界消息、背压、明确 deadline 和恢复协议。分化应由独立评估的互补收益驱动，增殖/剪枝同时核算路由、存储、重启和验证成本。更多用户可以扩大数据覆盖和并发候选数，不能单由人数推出全局质量单调改进。

## 7. 本次有限控制与证据解释

circuit_math_controls.py 以固定 seed=2026123002 实际完成 4096 个路由场景、12288 个 Q24 行扰动比较；3328 个场景满足正 margin 充分条件，全部保持分支和 margin。25 个有理数两 Cell 反馈实例逐项核对固定点方程及压缩界，并保留 greedy 平局、逐项取整、混合代际、单位环增益四个反例。详见 CIRCUIT_MATH_RESULTS.json。

有限控制用于核对推导和反例；一般结论依赖上文证明与明确假设。它们不测 foundation-model 质量。HIA 的 74 个预期值控制还需由实际 Core/native 工具完成；工作负载因 inline 文本上限分成两个完整、互斥的传输部分，原序列可精确重组，不删输入或预期缓冲区摘要。分别报告两部分的测量，避免把分组中位数拼成不存在的总体速度。
