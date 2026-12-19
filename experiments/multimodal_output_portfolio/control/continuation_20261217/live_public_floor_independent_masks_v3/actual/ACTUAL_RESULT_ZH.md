# 双掩码真实输出树：固定初始生成器的文字下限不可行

正常任务 `1a28e3654ec-774e-8857` 使用冻结初始 checkpoint `d82b85c59d506f2f0005e37623a6cafdbea65ffe3b343338f58f3d9465c9a348`、训练 context P06_02、两步域、四种可用输入与仅文字请求。正常退出 0，无超时、自动重试、取消或出版错误。控制流程通过；科学结果是这个固定域内文字期望质量下限 1/4 不可行。

## 实际结果

- 原始生成器现场执行 76 次 head/emit/decode、9 次 policy，构造 73 条 canonical 路径；76 份真实 payload 原字全部保存在 live_witness.json。没有模型 RNG 或训练更新，前后 checkpoint 与所有固定输入／源码验证相同。
- 严格公共历史 forest 有 10 个节点、9 条 chance 边、6 个行动分支、3 个决策组、1 个根。全部 3,375 张每合法动作至少一个 count、总数 16 的表被完整枚举，0 张可行，返回 infeasible_exact。工作合计 790,030，枚举增量 789,931；exp 6 次缩放平方、120 项，未作近似剪枝。
- 全部 73 条 canonical 路径的原测文字质量均为 0；合法 forest 的 7 个 terminal 全部从这些原件逐项连接。因此在该固定支持上，任何连续或离散概率混合也不能使文字期望质量达到 1/4。这个支持论证只针对本次固定生成器、context、初值、请求和两步域。
- 原日志记录 wall 15.674611920956522 秒，user CPU 12.719287、system CPU 0.448397、合计 13.167684 秒，峰值 RSS 354,320,384 B。stdout 156 B 完整；stderr 450 B 是既有 requires_grad tensor 转 scalar 警告，保留原文。

## 完整回收与 ROOT 独立数据核

7 个原件共 1,951,199 B 均完整接收，逐文件 bytes/SHA 与 manifest 相等。1,892,793 B 的 witness 经同一 native version 的 42 个连续分片接收，整体 SHA256 为 d9d073a0371e62d9262da939038496562435be9f9e4688a991c26f714ebb2790。传输故障只重读固定字节，没有重跑实验。

ROOT 重新核全部 76 份 raw payload 的长度和 SHA，全部 73 个叶子的四个 payload 引用及质量对应，使用 BigInt 有理数重新算 joint quality、深度费用、净 reward 和 ties-even Q32；原 count 总和为 1024。7 个合法 terminal 的 reward／quality／概率与对应 canonical 原件一致。h0、available、requested 三段原字和长度前缀重新组成同一 149 B public root。

ROOT 该数据核没有再运行模型或媒体评价器；原始单模态质量仍是正常任务保存的科学测量。原 H 返回文本原字保存，native version 作为字符串保留；派生汇总不是远端 inode 的新观测。

## 结论如何使用

这项实际结果明确要求先扩大或改善可用生成器支持，再讨论通过 portfolio 重分配达到文字下限。它不证明其他 checkpoint、context、更长域或不同生成机制不可行。

公共原字历史 oracle 的策略类宽于当前共享 NN 的 15 个均值＋valid 反馈；本结果没有断言 NN 可达最优。当前 leaf objective 仍是四模态 sum(q)/8+min(q)/2 再减声明费用，未把未请求模态从该 objective 删除；这是一项输入/请求接口与固定域可行性实验。

银行输入验证实际读了 train/eval 两类文件并完成 128 次 decode，随后只取固定训练 context；没有使用 eval 优化或新增 cohort，但不能称完全未读 eval 原件。更一般的四模态 floor、一般递归 NDU、自然任务泛化和生产提交仍需各自实际证据。

## V2 到 V3 的修复

V2 正常任务在 10 个结构 fixture 后、实时树前因 binding_facts 字典尾逗号变为 tuple 而退出 2。V3 只有五个唯一文本替换：删除该逗号、增加确切 dict 形状门、更新三个版本标记；固定科学输入、core、fixture、decoder、原预算与质量门均保持。失败原件与旧独审更正已另存，V3 源码、差分和独审随本包封存。
