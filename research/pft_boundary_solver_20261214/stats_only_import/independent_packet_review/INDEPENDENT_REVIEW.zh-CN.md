# 受限统计量原生导入：独立冻结审阅

日期：2026-12-14。审阅对象为本轮 `stats_only_import` 及新 `HeadSddMomentsV1` 路径。**当前结论是源代码与冻结输入审阅通过；本文件写成时，新原生 binary 尚未实际执行。** 前一次 row-witness 的实际运行和本轮 prepare 都不能替代这次执行。

## 1. 本轮具体闭合点

新的私有字段类型把“检查过的凸二次声明”与 `HeadStatisticsV1::from_rows` 的行构造语义分开。入口精确检查 ID 集合、容量、形状、Q48 幅度、常数 bias 矩、可整除的一阶矩、对称性和非负对角占优。旧 `from_rows` 及原 `compile_head_ridge_v1` 的公开参数、行语义和摘要域均保留。

新编译函数仅把两种受检类型转成模块内的 `RidgeMoments` 视图后共用原 Cholesky 候选与精确整数残差逻辑。该视图不公开，外部调用方不能自行实现一个绕过准入门的通用 trait。新统计摘要域明确是 `hepta.head-moments.sdd-declared.q48.v1\0`，不同于旧行见证域。

若后续固定 commit 的真实运行通过，才可把本例描述为：实际两 peer 的 canonical 统计量，无原始行输入，经新原生分片门、合并和编译，返回与前次行见证原生结果相同的候选。它仍是固定 synthetic head 的受限结果。

## 2. 精确数学与标度核对

令 `Q=2^24`，`M=8Q`，`d=f+1`，`G`、`T` 均为 Q48 整数。准入门要求对称矩阵满足

\[
\mu_i=G_{ii}-\sum_{j\ne i}|G_{ij}|\ge0.
\]

独立核对的恒等分解是

\[
x^TGx=\sum_i\mu_i x_i^2+\sum_{i<j}|G_{ij}|\left(x_i+\operatorname{sgn}(G_{ij})x_j\right)^2\ge0.
\]

因而新类型保持原残差论证依赖的 `G` 半正定前提。相同规范坐标下，对合法分片求和仍满足该门；合并后再次检查全部约束。仿射同余保半正定，但不保对角占优，所以必须先恢复共同坐标，不能对本地矩阵的 SDD 属性作错误继承。

原生目标使用 `D=n·regularization_q24·Q`，参数词为 `p`，正规方程是

\[
(G+DI)p=QT+Dp_0.
\]

`D` 在合并后加入一次，bias 包含在同一个 prior 与正则项中。由于 `G+DI ≽ DI`，逐动作残差 `r` 给出

\[
\|p-p_*\|_2\le\sqrt d\,\|r\|_\infty/D
\le d\,\|r\|_\infty/D.
\]

最终向上整数除法给出的 Q24 word 误差界独立于 binary64 Cholesky 的舍入；浮点失败仍允许返回 `NumericallyUnresolved`，本次没有把“存在唯一实数解”改写成“数值实现总能接受”。只检查 `G+DI` 正定而不证明其下界为 `D`，不足以复用这个界；新 SDD 门解决的是这个具体前提。

读回检查中，以 `L Gc Lᵀ = Glocal`、`L Tc = Tlocal` 的正向等式逐项验证实际两包，不重新求逆或求解正规方程。Q48 到标准库 Fraction 的转换精确；RHS 的 native 展平顺序是 action-major，原 peer 为 feature-major。另将冻结的 27 个 exact 参数代回原方程，全部为零；没有重跑 solver。

| 分片 | 本地最小 margin | canonical 最小 margin | canonical Q48 整数 |
|---|---:|---:|---:|
| ROG | `383/4` | `383/4` | `26951229020045312` |
| Colab | `-219/4` | `1367/16` | `24048518322716672` |
| 合并 | 不适用 | `3553/16` | `62505037015810048` |

Colab 本地不满足 SDD 而规范还原后满足，已经由真实 packet 的统计量给出，不是额外生成的演示样例。

## 3. 冻结输入和来源关系

`read_frozen_request.py` 只读取文件并进行哈希、等式、集合和单字段差异检查，输出 `FROZEN_INPUT_REVIEW.json`。没有导入 prepare、旧 row-witness helper、原始行生成器或 native binary。44 个记录项全部成立；这些是一次交付审阅项，不是 44 个训练实验。

核对包括：

- 五份输入副本与 manifest 指向的实际原字节一致；Python、协议、fixture、5 个 Rust 源均与冻结摘要和首源快照一致。
- 每个实际 packet/body 的 canonical SHA，与共同契约、角色和 allocation 关系一致；两组 384 个 ID 按共同契约重建后分别完全一致且互不相交。
- 新请求只包含固定 schema 的 contract/prior/config/provenance、两组 ID、两份 Gram/RHS。没有原始 rows、seed、consumer probes 字段。
- 新请求与旧 native 实际输出绑定同一 prior/objective/contract、actual oracle candidate 和两份 packet；expected 的整个候选对象取自旧 native 真实输出，未另行编造近似参考。
- 全部 canonical G/RHS 与先前独立 `SHARD_READBACK` 及旧 native 实际输出一致；新域摘要与原行见证摘要有意不同。
- 两个负例分别只有约定的一个差异：`G[0,1]+1` 和 `G[0,0]=0`。没有在看过新原生结果后改预算、门或期望。

| 文件/对象 | bytes | SHA-256 |
|---|---:|---|
| `stats_conformance.py` | 22383 | `1417afb5b8845cf8a9f58353ac7ad063531c71a4e48e060514d7523b9b5b59c2` |
| `STATS_PROTOCOL.zh-CN.md` | 5251 | `62e6162e8f610d7716d6cb2939509ae522852f81dc3980dbedf4e6e856f93964` |
| 新 native request | 57164 | `a45fa6d51359b4646752fec185693385e1511bcb1a2f4d302487d90c79216ead` |
| ROG 实际 packet | 27804 | `e19a5ea799c42657fe48d202c41d187ada09c615567e8d01bc511a7249b013d4` |
| Colab 实际 packet | 27830 | `cfaa075450b9d42e1a70665173f4bde033ba5c5425b2794bf7e033087daabacd` |
| 旧 native 实际输出 | 5669 | `48f646091a9027fab96baa70afaa9427b8dc749ffbe120afe2ceede7467db72d` |

新合并统计摘要为 `3fc073d98e3e2553dd3dfbfb882679b097991407987eafb63ecc0cd1ae7308cc`。被比较的旧实际 candidate head 摘要为 `8b8ae201569d05f9e63211de0efa117b635a7fccf9810159e1293d15424e0668`。前者当前已由 frozen request 的独立 framing 重算；后者当前只是本轮将要匹配的既有实际结果，不能提前写成新运行已经返回它。

## 4. 必须保持分开的四层保证

| 层次 | 本轮检查提供的事实 | 仍不推出的事实 |
|---|---|---|
| 数值 | SDD → PSD；有界 Q48、常数 bias 与部分整数必要条件；λ>0 后强凸；候选残差可检查 | 任意有效 PSD 都会被接受；所有声明都由同一批有界 Q24 行实现 |
| 字节和集合 | digest 绑定请求/来源文件；同一合并中的 ID 字节唯一；固定 protocol 可校验 allocation | ID 对应真实不同样本；teacher/encoder 实际执行了声明计算 |
| 数据来源 | 本次保留真实 peer 执行、来源产物和原字节链路；Python prepare 校验这条具体链路 | Rust 仅收到 provenance digest 就认证原 packet 或恶意方真实数据 |
| 采用 | 候选处于源 generation，返回未安装、不执行动作；数值界可供 owner 审阅 | 实际服务输入域、泛化质量、策略效用、授权和部署已验证 |

`n=1` 的二维对角正矩阵可满足新门，却因 rank 超过样本数而没有单行实现；零 feature Gram 配非零 feature RHS 也可能通过受限数值条件，但不可能来自真实共享行。它们不破坏加正则后的凸二次声明语义，因此不能把本 API 描述为完整有限样本真实性判定器。

SDD 对角增大并重算所有公开摘要，仍可合法改变声明及候选。该事实与此前 peer 的 semantic-forgery 反例一致。摘要和 PSD 门各自解决不同问题，不能合称数据诚实性验证。

## 5. 接收开销与信息披露边界

单次准入的数值检查为 `O(d²+dq)`；ID 的 BTreeSet 建立和去重可保守记为 `O(n log n)`，ID 存储为 `O(n)`。合并还需构建 ID 并集、相加矩阵并再次准入。对很多小片逐次合并会反复遍历增长中的 ID 集合，因此该具体实现不能把所有接收成本写成只依赖 `d` 的常数。是否采用平衡合并或批量接口需要另列实现和实测，本轮没有偷偷改变冻结路径。

最大 `f=64,q=16` 时，G/RHS 的 i128 payload 共 `(65²+65·16)·16 = 84240` bytes；65536 个原始 32-byte ID 已是 2097152 bytes，尚未计 BTreeSet、Vec 和 JSON 字符串管理开销。摘要构造另分配其 framing。当前例子的两个 384-ID JSON 数组各为 25729 bytes，显著占据 57164-byte 请求。已经完成的固定 allocation ID codec 可以削减线上冗余，但解码、ID 重建、去重和 SHA 计算仍有真实成本，且本次未替换冻结 native wire。

原生共用 Cholesky 的主要运算为 `O(d³+d²q)`，残差与最多 4 次修正还需计入。仿射恢复目前由 Python exact Fraction 负责，包含矩阵求逆/乘法及整数位长增长；它不能从端到端开销中消失。固定请求的 16 MiB 上限约束输入字节；反序列化分配、来源检查、I/O、进程启动、传输控制、失败重试、artifact 回收也属于系统成本。本轮在 native 真运行前没有这些阶段的测量，因此不报告速度提升。

“没有传原行”也不等于隐私。单样本时，bias 交叉项直接给出 feature words `Gib/Q`，RHS bias 直接给出 target words `Tb/Q`；满足 SDD 的实例也有这种披露。已知其余样本时可做差得到剩余样本统计。固定 allocation codec 是无损编码，没有加入隐私保护。本轮没有引入差分隐私、隐藏统计或额外密码协议，不能声称泄露问题已解决。

## 6. 与 HIA 的关系

本轮另保存并读取 pinned Git 源中的 `hia_q24_dot_partial/core.json`、backend profile 和 `hia_q24_native_two_host/frozen_v2/native_bridge.py`，不是只引用 README。该冻结桥的 i64 buffer/partial ABI、范围和 canary 检查可以服务受限确定性计算；它本身不证明发送方数据真实，也不提供 PSD 或共同特征坐标。

新 SDD 门在全容量下的临时 off-diagonal 累加上界达 `2^76`，因此不能直接用当前 i64 partial 接口替代该 i128 检查。HIA 若要承载这一门，需要明确宽整数表示、算术/范围 refinement 与同一摘要/绑定语义；本次没有改 HIA，也没有把它作为新 API 的阻塞前提。读取的是冻结 profile，不能据此对当前整个语言能力作更宽结论。

## 7. 后续实际回执的通过标准

本轮源审没有发现需改冻结代码的实质缺陷。后续仍须保留固定 commit 的 build/full-crate/三 fixture 日志，逐字节验证回收源和输入，核对原生全候选、统计摘要与全部 exact residual/bound 字段。失败应独立留痕后修复；格式整理后未重编的字节不能冒充此前执行源。

旧 consumer 的 6 次成功和 1 次范围拒绝只会通过“整个新候选等于旧实际候选”建立引用关系；本轮协议明确没有再次运行 consumer。真实 encoder owner 的输入域覆盖、非线性异构特征对齐、恶意数据来源、全模型可识别性和训练/泛化效率仍在本受限接口之外。
