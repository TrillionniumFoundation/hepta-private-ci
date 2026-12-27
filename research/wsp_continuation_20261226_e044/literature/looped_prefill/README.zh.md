# LoopedWSP 最新 prefill 变化：边界核验与双轴分块研究副本

**结论：完成了官方新旧程序的固定输入功能比较，并修正研究副本中单个 attention score 矩阵的通用上界。没有修改任何模型权重，没有训练，也没有取得新的模型能力或 Hepta NDU 收益证据。**

本轮观察时间为 2026-12-26。LoopedWSP 论文的首次版本发布于 12 月 24 日；随后官方主线合入了 12 月 25 日的 causal prefill 改动。本轮针对这项新代码变化做增量验证，未把此前的小任务成功重新计算为新的研究发现。

## 1. 官方来源与变化

比较以下固定公开源：

- [旧程序，ced6af4f31c0d603ac51f739b59ab1c23e9a724b](https://github.com/mbzuai-oryx/LoopedWSP/blob/ced6af4f31c0d603ac51f739b59ab1c23e9a724b/weights/run.py)。
- [新程序提交，8b97f86fd85db7d6cb9da4a80ef93d75098a9b17](https://github.com/mbzuai-oryx/LoopedWSP/commit/8b97f86fd85db7d6cb9da4a80ef93d75098a9b17)，提交时间 2026-12-25 12:53:59 UTC；当时观察到的主线为 `faa5fa4f7fc5c0d82a7a47895ad7521d9cbc40dd`。
- [论文](https://arxiv.org/abs/2612.41432) 与 [官方 weights README](https://github.com/mbzuai-oryx/LoopedWSP/blob/8b97f86fd85db7d6cb9da4a80ef93d75098a9b17/weights/README.md)。

该提交只修改 `weights/run.py`、`weights/test_run.py` 和 `weights/README.md`。其主要变化是：causal prompt 从逐 token 前向改为整块 prefill；attention 沿 query 轴分块；仅输出一个 token 的任务不再保留每一 loop 的 KV cache。它没有变更已发布权重，也没有提出新的权重编辑算法。

本轮取得并逐字绑定了两个原程序、十个官方 config，以及三个小型官方 NPZ。原始程序与本轮 `PROTOCOL.json` 在执行后没有修改。MIT 许可与作者声明保留在 `upstream/new/LICENSE` 和研究副本中。

| 权重 | 文件字节 | SHA-256 |
|---|---:|---|
| hanoi.npz | 14,246 | `ad50bed09f7c77d596bf5660087b6bde888fdb85bbc53e36b6b9c87bf7d0af0c` |
| checker.npz | 34,848 | `cadcae225e41ffa2ac45bfda40d545aed529af0f8d44d8e0de9437277e6678de` |
| parity.npz | 38,249 | `1d260717a0d7ddd9866b20aba14b8512b072d290e4564e4989e667700f635e13` |

公开归档提供程序、配置、来源与完整摘要，不重新发布 NPZ。复现时从上述固定官方提交的 `weights/networks/` 取得这三个文件，并校验本表及协议摘要。

## 2. query-only 上界的准确范围

官方新函数使用 `rows = max(1, MAX_SCORES // len(k))`，其中 `MAX_SCORES=2^20`；单 query 则直接计算 `q @ k.T`。当 `K≤MAX_SCORES` 时，通常的分块乘积满足上界；当 `K>MAX_SCORES` 时，query 行数已经不能小于 1，因此 `1×K` 仍然超过它。

这是单矩阵元素数的限制。8 MiB 从来不等于总内存上限：KV、Q、输出、多个 softmax 临时数组、BLAS 工作区、缓存扩容与进程其他内存均在其外。

### 小常量反例

冻结 `cap=8`、`K=9`、单 query、全零 attention logits、`V=(0,1,…,8)`。官方函数实际向 softmax 传入 `1×9` 的 float64 数组，即 9 个元素、72 B。研究副本最大 score tile 为 `1×8`，即 8 个元素、64 B。两者都精确输出 4。双 query 与 causal offset 版本也保留了相同的正确结果。

这个结果直接证明 helper 的通用上界限制，未模拟百万键，也未产生 OOM。

### 官方任务域是否可能越界

读取十个固定 config 后，九个 `max_tokens≤16384`。Hanoi 是例外：`max_tokens=2097152`，`position_field=false`，词表包含 `N=1…20`，`max_new=null`。实际 NPZ 的 token embedding 为 `[262,264]`，合法 N=20 prompt 共 42 个 token，最大 token ID 为 261；因此没有更小的位置表把这一路径排除。原 `generate` 只按 config 限制上下文。

若 N=20 正确生成其最优的 `2^20−1` 步，最后一条 move 加入 cache 后有 `K=1048617`，单 query score 为 8,388,936 B，比 8 MiB 多 **328 B**。这是根据程序、输入词表与解长度得到的条件结论；它发生在解码尾部。合法 prompt 本身只有 42 个 token，不能把这个论证写成当前官方长 prompt 实测故障。

本轮没有运行 N=20 的百万步生成，没有测量该规模的实际峰值内存，也没有观察到官方任务 OOM。读取 config、构造 N=20 prompt 和检查 embedding 范围不等于执行该任务。

## 3. 研究副本的修改与数学范围

`hepta_copy/run.py` 仅替换 attention 的资源实现，委托 `bounded_attention.py`；`hepta_run.diff` 给出与固定官方新程序的完整差异。其余 layer、loop、mask、cache、输入解析、读出和权重保持原样。

对正整数上限 C，取 query 块长 `min(Q,floor(sqrt(C)))`，key 块长 `floor(C/query_block)`，因此每个实际 score tile 的行列乘积不超过 C。所有 keys 都参与归一化，不截断上下文。causal 位置使用原 cache 规则 `K−Q+query_index`，逐 tile 屏蔽更晚 keys。

每个 query 行维护最大值 m、归一化质量 l 与 value 分子 z。对新 key 块分数 s，令 m′ 为旧最大值和块最大值的较大者，再计算：

\[
l' = e^{m-m'}l + \sum_j e^{s_j-m'},\qquad
z' = e^{m-m'}z + \sum_j e^{s_j-m'}v_j.
\]

末尾输出 z/l。全 masked 的块不产生有效质量；初始 `(-∞,0,0)` 必须保持不变，程序不计算 `-∞−(-∞)`。本轮单独检查了“先全 masked、后合法”与“合法后全 masked”的状态更新，并通过真实 causal 用例覆盖后续 tile 中部分行全 masked 的情况。

这是既有的稳定 online softmax 思路，参见 Milakov 与 Gimelshein 的 [Online normalizer calculation for softmax](https://arxiv.org/abs/1805.02867)。本轮贡献是针对上述固定官方代码的资源合同、边界反例、最小研究副本与资格材料，不把 online softmax 当作新的数学发现。

实数算术下，它与完整行 softmax 等价。float64 中，分块改变归约顺序，**不能证明任意输入都逐位相同**。本轮预设的消去诊断中，等权平均 `[2^54,1,−2^54]` 的实数答案为 1/3，而 dense 与 online 两者均得到 0；此诊断说明浮点误差仍然存在，不作为精度提升或反例筛选。

研究副本校验非空 shape、float64、有限输入及 causal `Q≤K`；非有限 dot product 或最终输出明确失败。**有限输入本身仍不足以保证可接纳性**：未归一化的 value 分子可以先溢出，即使数学上的归一化均值有限。独立源码审阅指出，零 logits 与两条 `V=1e308` 就有这个范围问题；这条说明来自递推与 F64 范围的分析，未追加执行。研究副本的替换资格只适用于本轮已测试的数值域，不是对全体有限 F64 输入的无条件替换证明。冻结源及其结果保持原样。

单个 score/weight tile 有界，但完整 KV、value 分子、输出与临时工作区仍可随输入或 value 维度增长。本实现也没有宣称比官方代码更快；保守地遍历 masked key 块可能增加工作量。

## 4. 执行前冻结与实际资源

`PROTOCOL.json` 于 2026-12-26 13:07:44.052027 UTC 冻结，5,405 B，SHA-256 `df569d63b73d99a21dc1f664d3492dcff75cebc8f73e33d4fddf50537fc3bd43`。它绑定 25 个程序/输入文件、全部固定用例、预设容差与资源上限。冻结后只有一次资格执行。

固定程序在 13:07:56.642624–13:07:58.392566 UTC 执行，退出 0。CPU 1.71289905 s、wall 1.750029864 s、Linux peak RSS 48,060 KiB（约 46.9 MiB）。使用 Python 3.12.16、NumPy 2.3.5，实际观察到 OpenBLAS 0.3.30、一个线程；单 CPU affinity。外层 55 s timeout、内层 45 s alarm、CPU 30/32 s、地址空间 768 MiB、文件输出 4 MiB 上限均在运行前固定。

Colab/Kaggle 优先资源的同日官方 CPU readiness 为六账户 0 ready，已另存完整回执；本次只是小型本地离线资格。实际峰值属于整个资格进程，不能分配为各程序的峰值或拿来推断大任务的总体内存。

## 5. 功能结果

11 个 attention helper 用例涵盖 noncausal、正 cache offset、无 cache causal、单 query、`K>cap`、`cap=1`、不整除末块、大 logits 与单 key。研究副本全部满足 score tile 上限；相对逐行参考的最大绝对误差为 `2.220446049250313e−16`，小于预设 `rtol=atol=1e−12`。六个非法输入资格均拒绝。

四个官方小输入是两个固定 parity 串、Hanoi 3 盘和 Checker 2；另外四个固定合成网络覆盖 `none/prefix/causal` 与 `last/all` 读出。每个输入运行旧官方程序一次、新官方与研究副本各运行默认 cap 和缩放 cap=8，共 **40 次 generate**。全部生成 ID 相同，全部对齐读出 logits 在本组用例中也逐位相同；官方任务各自独立答案/合法性检查通过。这里的有限用例通过不推广为所有输入的逐位等价。

默认 cap 下的实际调用与缓存观察如下。一次 `forward` 可以是单 token 的 cache 更新或完整 prompt；表中不把它们统一称作完整上下文重算。

| 固定任务 | 旧 forward 次数 | 新 forward 次数 | 旧 layer 调用 | 新 layer 调用 | 旧最大 score 元素 | 新最大 score 元素 | 旧/新 cache backing 字节峰值 |
|---|---:|---:|---:|---:|---:|---:|---:|
| parity，7 bits | 8 | 1 | 56 | 7 | 8 | 64 | 3,136 / 0 |
| parity，37 bits | 38 | 1 | 1,406 | 37 | 38 | 1,444 | 73,408 / 0 |
| Hanoi，3 盘 | 15 | 8 | 30 | 16 | 15 | 64 | 20,160 / 10,752 |
| Checker，2 | 20 | 9 | 60 | 27 | 20 | 144 | 118,080 / 94,464 |

新旧的 layer query 行总数仍按实际记录保留。减少 Python 调用不等于减少相同比例的神经算术；整块 prefill 的单个 score 可以比旧单行调用更大。缓存表只覆盖 `Cache.K/V` 的实际 backing array，不包含其他激活与临时分配。资格包含插桩，未作独立性能基准。

在缩放 cap=8 下，37-bit parity、Hanoi 3、Checker 2 的官方新程序最大 score 分别为 38、15、20 个元素，研究副本均不超过 8；任务结果保持相同。这些是受控常量缩放后的资源合同测试，不是默认 8 MiB 配置发生过这些数值的超限。

## 6. 可迁移到 HeptaRuntime 的内容与未取得的证据

可直接使用的是一种可审查的算子变换合同：固定源码和权重身份，声明形状/数值前提，分别验证 mask、归一化、输出与分配上限，记录真实调用，再保留原程序作为回退。权重空间编程系统不能把一个局部 tile 界自动扩展成整个模型或进程内存准入证书；KV 总量和运行时资源仍需另计。

本轮没有执行 Hepta Actor、HIA/native route、训练、梯度、交易、行情请求或生产部署，没有读取新的质量测试集，也没有计算 NDU。因此这里闭合的是小范围实现与资源陈述的可验证性；Hepta 状态表示、Continuation Q、Belief、Call/Put 等权重级能力问题仍需要其各自的实际 Actor 和独立目标证据。

`RESULT.public.json` 是完整数值结果的公开投影，只把 NumPy 动态库绝对路径替换为 basename；`RESULT.projection_receipt.json` 记录原始文件摘要与精确投影规则。原始 `RESULT.json` 为 133,111 B，SHA-256 `ea5620dfd5eb4261b6d9d7eb5ab62351333c359263cbcc8eba0e86d3d6b6ba14`，保留原样。

## 7. 文件与复现

`PROTOCOL.json`、`INPUTS.json`、`qualify.py`、`run_qualification.py` 构成冻结资格；`bounded_attention.py` 与 `hepta_copy/` 是研究实现；`upstream/` 是固定官方源码/配置。`prepare_qualification.py` 解释研究副本如何由官方源生成，但复现已冻结协议时无需重新生成它。

在一个新的目录中放入公开包与三个已校验 NPZ，保留原协议，且不复制旧的 `RESULT.json`，执行：

```bash
timeout --signal=TERM --kill-after=2s 55s python -I -B run_qualification.py
```

入口在导入 NumPy 或模型之前核验全部 source/input SHA，并在 `RESULT.json` 已存在时拒绝静默重跑。不得修改输入或容差后沿用原协议标签。完整官方来源、输入/输出摘要与公开文件清单另见 `SOURCE_IDENTITIES.json`、`PUBLICATION_MANIFEST.json`。供维护者提交的本地绝对路径映射另存，不属于公开内容。
