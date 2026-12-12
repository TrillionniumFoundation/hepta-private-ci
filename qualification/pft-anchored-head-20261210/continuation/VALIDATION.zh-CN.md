# 通信、复验和链端适用条件

## 一、复验范围

在固定的 [488b9e96](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/488b9e96991a661d3f2294dfb5b4eaf595744873/qualification/pft-anchored-head-20261210/continuation) 上，重新取回 70 个文件和上一级 exact_head.cjs，共 1,301,082 字节，并从 hepta-papers 重新取得两组 cache.npz、两份采集记录和另一任务的 40 个外部状态。在无旧模型对象的托管 V8 模块中重建五个头。八项完整比较覆盖五份头的权重与样例、混合批次、整数 Gram、原顺序浮点、节点分割、余量下界、局部投票和因果回放。五头的 20 个固定输入共 260 个 Q24 动作分数又按整数逐项计算。后续扩展由 [补充报告](EXTENDED.zh-CN.md) 记录。[复现实验](REPRODUCE.zh-CN.md)包含完整输入和命令。

[verify.cjs](verify.cjs) 检查清单覆盖文件的大小、SHA-256、数学反例、整数样例和归档结果之间的关系。[recheck.cjs](recheck.cjs) 用原输入执行上面八项计算，读取时校验来源。校验器和清单本身不自我引用。加上 Rust 的第五个头后，静态用例与 Python 核对入口同为 20 个和 260 个。未在真实环境运行 Node 命令行、编译 Rust、运行 Python 或得到提供商回执。这里不报告运行时间优势。

## 二、去掉训练统计量的全互发

训练行有共同顺序，母模型、标签、参与者名册、定点编码和运行标识事先一致。将 85 个隐藏状态的列切给 $P=2^h$ 个参与方。以最后一行为原点，每方形成 84 阶整数 Gram 的下三角，含 3,570 个有符号 72 位数。按顺序把三角数组切为 $P$ 个几乎等长的片段，分界为 $\lfloor3570i/P\rfloor$。

对编号二进制从高位到低位，节点和翻转该位的节点配对。每方发出对应对方的半区、接收自己负责的半区并求和。每轮后，保留位置数减半，和中覆盖的原始来源数加倍。归纳至最后，每段有一位不同的保管者，已是全局和。随后按相反顺序交换已完成的片段并拼接，全员获得完整整数 Gram。各端只求本地输出列，集中式参考仅在评估时用于核对。任一中间结果超过有符号 72 位范围则失败退出。

每个位置归约需要 $P-1$ 次传输，反向分发同样多。总数值载荷为 $2(P-1)\cdot3570\cdot9$，原全互发为 $P(P-1)\cdot3570\cdot9$。共 $2\log_2 P$ 轮。当前每帧 72 字节附加信息含运行摘要、阶段、配对、下标范围与内容摘要。未计共同身份的形成、原始特征与标签的供应、网络栈以及发布结果的分发。

| 逻辑节点 | 全互发数值字节 | 新数值字节 | 含帧字段的字节 | 轮数 |
|---:|---:|---:|---:|---:|
| 2 | 64260 | 64260 | 64548 | 2 |
| 4 | 385560 | 192780 | 193932 | 4 |
| 8 | 1799280 | 449820 | 453276 | 6 |
| 16 | 7711200 | 963900 | 973116 | 8 |

[源代码](cube.cjs)和[完整输出](cube.json)。16 个节点时，两个场景共核对 114,240 项，所有副本与基准相同。每轮对一个位置暂缺消息并补发，注入三帧错误，给另一个位置一帧重复。八轮拒绝 24 帧，忽略 8 帧重复，8 次阻止提前进入下一轮，重传后完成。受扰试验另有 304,065 字节，其中也计入假定丢失的首次发送。每个规模均在受扰场景重算权重，五个头摘要都与集中整数版本相符。该版本与最早浮点顺序有一个坐标相差一个 Q24 单位。若须逐位复用旧头，走 [原累加顺序](ordered.cjs)。

仿真中一个驱动控制执行次序，没有专用聚合节点。归约树依赖参与者在线，永久退出会中断。旧九方擦除恢复适用于预发布的计数包，不能替代此处丢失的私有特征列。摘要只能检测传输差异，不能证明来源内容的质量。节点能看到共同的几何统计量。证明去中心化现场训练还需独立主机、真实按列前向、各方版本独立持久化、重启与一致采用的记录。

## 三、链端和代码核对

本次核对主线快照为 [Trillionnium-Chain 59bd6ae4](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88)、[hepta-private-ci 7b19b226](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7b19b2269f57776d464d0f5364dd601a2765ba2b)、[hepta-runtime 4cecfc3a](https://github.com/TrillionniumFoundation/hepta-runtime/tree/4cecfc3a5d3e1ab227b663751a3057ee30cdd10a)、[hepta-papers 0b0deb48](https://github.com/TrillionniumFoundation/hepta-papers/tree/0b0deb48727defd62aab2221b1f4b7396758a675)、[theta-theory c964ec6b](https://github.com/TrillionniumFoundation/theta-theory/tree/c964ec6b631c3935488392be495711017ef9393d)。主线后来可能移动。实验证据另有单独的历史提交。核对集中于论文依据、数据、求解、分片、执行、发布和链端约束，未逐行查看所有仓库的全部分支。

- [神经工作定义](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/docs/protocol/pon-nakamoto-v1/NEURAL_WORK.md#L1-L11)仍将生产资格列为未通过。[有状态 Cell 关系](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/docs/development/specs/pon/USEFUL_CELL_RELATION_V2.md#L1-L13)描述有界整数路由重放。两者均不能用来判定本轮 Q24 或 Q22 工件已获生产资格。
- [交接代码](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-research-protocol/src/hepta_handoff.rs#L1-L10)接收上游已经授权的工件。训练、内容质量评价、模型注册和最终生效另有责任主体。[2026 年 11 月 8 日的对接候选](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/docs/development/specs/pon/NEXT_HEPTA_OWNER_BINDINGS_V1.md#L1-L8)记录了普通任务跨仓整合的暂停状态。该记录只针对指定候选。
- [异步结算提案](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/docs/development/specs/pon/ASYNC_PROOF_SETTLEMENT_BOUNDARY_V1.md#L1-L9)描述拟议接口。本轮没有提交链上交易、结算或激活模型。合格模型应有独立验证任务、对旧任务的影响、版本和撤销记录、可重放的采纳结果。相同的权重哈希单独不能回答训练对外部任务是否有用。

## 四、未解决的关键问题

1. 纯文字端点无法识别一般参数轨迹，见[原方程内的反例](THEORY.zh-CN.md)。若目标是恢复指定模型，应补测真实参数敏感观测，选定对称性代表元，并实际验证激活的秩与误差传播。
2. [既有 3,072 行输入的采集记录](https://github.com/TrillionniumFoundation/hepta-papers/blob/8f67964b87d35f58ab2471caf88c5aebac16d7e7/papers/LLM_theory/experiments/decentralized_field/endpoint_decisions_dacb/native-mlp/full-layer/independent/acquire.json)可绑定历史规模。检查的目录中未取得 53,484,794 字节的原始观测包。旧 13 个编辑与 36 个保护前缀的两份原数组仍缺，不能用 61 加 24 的新缓存替代。
3. 目前的五头打分需要同版本的归一化和历史聚类，计算分片尚无真实分布式特征采集和独立发布。Q22 增量需要原生全词表重放、独立改写、完整负例、跨版本持久化与回滚。尚无同算力下与全模型 BP 的耗时比较。
4. [HeptaRuntime 云端路由](https://github.com/TrillionniumFoundation/hepta-runtime/blob/4cecfc3a5d3e1ab227b663751a3057ee30cdd10a/tools/cloud-compute/router/README.md#L1-L24)需要配置好的工作机。本轮没有可连接的 Linux 执行端，未产生新的 Colab 或 Kaggle 作业号、原生编译记录或 GPU 回执。代码和旧归档重放均不能替代实际训练。
