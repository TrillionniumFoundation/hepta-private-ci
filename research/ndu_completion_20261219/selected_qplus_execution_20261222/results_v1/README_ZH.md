# 实际 selected q+ 路径与逐层 MAC：唯一资格结果

本轮固定源码为 [c0d848c6e72cb63a49bb2e85a4aeba9f921ad2e7](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c0d848c6e72cb63a49bb2e85a4aeba9f921ad2e7/research/ndu_completion_20261219/selected_qplus_execution_20261222)。真实 H job `1a2a389c0c9-d253-13efd` 成功退出 0，107 B stdout、0 B stderr、双 EOF，输出 complete/durable/terminal-confirmed。受管 child 真实 wait 返回 0，最终 ECHILD、observed=[]；没有重试。公开工具投影不含 private nonce 或控制能力值。

## 已实际闭合的边界

固定三份 JointLowCost STEP600、seed 7103/8207/9301，每 seed 取官方适配 MNIST 的前 32 行。baseline c=0，对照既有 posthoc 选出的 c=−10/−8/−8；没有重训。每 seed/arm 执行五条定向 route 见证和 32 条自然路径，共 222 条；192 natural、30 witness 全部返回。所有实际路径完成之后才解 targets 和保存的全树批次。实际路径不接收标签、奖励 oracle、critic 或整树；每次只执行被选中的 refinement。

q+ 使用已资格的精确 binary64-ratio 正支持 midpoint compiler；自然条件节点每次消耗 PCG64 原始 u64 的高 52 位。两个 arm 共享初始 seed/input 流，分支后是顺序流耦合，不承诺不同分支仍按语义节点配对。见证用区间首 cell，单独标记，不计入自然概率覆盖。

本轮实际观测为：222 路径、674 节点、572 个自然 raw-u64、340 次 actor、1,488 次 dense Linear/actor 调用、1,830,848 MAC；其中 generator 1,732,928、actor 97,920。原 14 次 NPZ 完整解码包含旧 checkpoint 中未用于路径的优化器/critic 数组；不能把解码范围说成只有参与层。没有 full-tree forward、critic forward 或 optimizer update。所有 binding-after-call 与内部恢复观察为真，binding recovery 计数 0；source/runtime/input 首末身份一致。数据见 `ORIGINAL_WORKER_RESULT.json`、`RESULTS.json`。

## 自然覆盖和实际零增益

| seed | 每 arm 自然 STOP / T | 每 arm 自然 MAC | 两 arm 差值 |
|---|---:|---:|---:|
| 7103 | 13 / 19 | 260,832 | 0 |
| 8207 | 16 / 16 | 250,368 | 0 |
| 9301 | 20 / 12 | 236,416 | 0 |

自然路径合计 STOP 98、T 94、MAC 1,495,232；没有自然 I、TI 或 IT。30 见证的 STOP/T/TI/I/IT 各 6 条，共 335,616 MAC。见证补充的是实际分支执行接线，不能替代自然到达率、收益或泛化证明。STOP 路径仍支付已执行 actor 的 288 MAC；T/I 的先后状态、TI 更新后的 token 和 IT 原 token 语义按固定模型保持。

96 对自然单次 realization 的 quality、reward、pixel_error、MAC 差值**全部严格为 0**。这不是 CE 估计，也不支持这 32 行上有编辑收益或节省。完整 96 对原记录在 `PAIRED_REALIZATIONS.json`，12 组原聚合在 `GROUPS.json`；零值和所有潜在负项均未筛选。本轮输入曾被旧方案使用，c 也来自先前 posthoc 选择，不能称新的 IID holdout 收益。

## 与旧全树保存值的数值差异全部保留

资格在实际访问前缀上对照保存节点与 terminal leaf；它不重新生成未访问分支。原预声明容差为概率 2e−13、image 2e−11，实际最大概率差 4.107825191113079e−15、image 差 3.3306690738754696e−16。共有 3,047 个概率 word、7,066 个 image word 不同；整数 count 914 个位置不同，count L1 总和 1,224、单节点最大 36。不能据容差通过宣称逐字相同或完整策略 law 相同。

同 cell 选择差异实际为 **2**，均是 input_id 2000000 的 baseline TI 定向见证：seed 8207（记录 76）与 9301（记录 150），actorT 的实际区间首 cell 选择 I，而旧保存节点同 cell 选择 STOP。它们不属于自然随机路径。精确 cell、counts、全部节点差值在 `BOUNDARY_SELECTION_DIFFERENCES.json`；没有假造反事实 STOP 路径的模型输出。222 条 selected-leaf quality 对照中 218 条差值为 0，4 条为 +2^-53，没有负值；这是已保存局部数值差异，不是策略收益。

这也限定后继 HIA 接线：若 native 仅替换整数 cell 查找，它必须消费**本次实际即时 q+ counts**，不能把旧全树 cache 的 counts 当作同一输入。后继 native 资格尚未执行。

## 时间、原件与仍未闭合项

- outer 末次工件前窗口 4.417921218 s；driver 对应窗口 3.262140975 s；worker 结果前窗口 0.820309693 s；后验保存值审计 wall 0.302065153 s。窗口相互包含，不相加。
- 时间包含身份/导入、记录和检查等各自范围；本轮没有匹配的性能实验。MAC 是按实际 dense 运算形状登记的逻辑乘加量，不是硬件计数或墙钟加速。
- 完整 run 原件 **19 个文件、1,657,531 B**（含最外层 MANIFEST）；原外层 18 个 payload，原科学 12 个 payload。两份原 manifest 按字节复制公开；所有文件已按 immutable version、chunk hash、完整 size/SHA 取回并比对。原件继续保留 ROG，目录与完整工具回包在私有交付索引。
- `RESULTS.json` 是 stdlib 保存记录投影，无模型、NPZ 解码、RNG、原 oracle 或 Fraction 重新运行。最初一次本地汇总器误读 attempt 包装为直接 path 而 KeyError/exit1；原记录保留，改按真实嵌套 schema 读取，不涉及重跑科学或改结果。
- 本轮是已有**两输出**小生成器的真实选中路径验证；不代表 Omni 完整权重、四模态生产系统或 HIA native 已接通。原 UNKNOWN HIA operation 没有被查询、替换或重提。
