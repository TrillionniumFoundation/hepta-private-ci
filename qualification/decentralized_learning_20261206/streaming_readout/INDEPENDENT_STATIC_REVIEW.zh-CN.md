# 固定 T 逐消息读出的独立静态审阅

审阅者：chain_pouw_audit。范围：源码、协议、原参考算术的只读审阅，以及 Python AST / JSON 解析；**没有 import、执行 study、拟合、SVD、生成任务或读取 fresh**。本文件不是实验通过报告。

## 最终审阅身份

| 文件 | Git blob | SHA-256 |
|---|---|---|
| stream_readout.py | d90c1fa5c4ddb3f1fef289365129c16660fc6d3b | 9e6c45728f89e890e249a28d10663304f570ba34a2c62a8c49e66e072f4d96c2 |
| qualify_stream.py | a76e2de0c0add8543a3adf0f3c66a3b74e80795c | 6632c16cfda3e11760ddacda78b0665dfcdb732b4446ff5e2ce41a5cd722166e |
| PROTOCOL.json | 33fb294ed12568015791bbc197db554b4c61c9d8 | 26cd95377d5665df79b99b527c2a847be0194e5e48781b9177afb99f0c930379 |
| DESIGN.zh-CN.md | 0517becb118db37cbe0f3c6414800ffeb0e10aa1 | f6acd1063fc2f7c88f9bd63e1b4b8d7bb1ba6a5192ff0894b50351c799d96d5d |

四文件共 43,646 B。暂存目录在审阅期间实际消失；核心由此前完整读取文本与已观察修订恢复，Git create 返回的 SHA 与消失前精确相同，其余三份由作者原 patch 文本恢复。随后审阅者重新从这四个 Git blob 读取全部最终内容，逐个重算 Git blob SHA，两个 Python 文件通过 AST 解析，协议通过 JSON 解析。恢复过程中没有运行实验，也没有以新实现替换丢失的字节。

另只读核对了原 receiver blob a89ac7430d2bc5ce720962efc8c91a613ef556a4 与原独立参考算术 blob e86e9c676eee635389ea24491d05b4bee87fe4ee。

## 数学与因果边界

原 T 的坐标确实是 40×2×3=240 个 payload，后接 40×2=80 个 receipt。实现对 tick=t、port=p 使用 payload 下标 6t+3p+c 与 receipt 下标 240+2t+p，和原 flatten 顺序一致。每步只能在正确 tick 被接受一次；每个合法 receipt 恰好把该包三个 payload 与一个 receipt 坐标从零输入基线替换为实际值。

零输入先经过原 FP32 减法及 FP32 除法，得到每个分支各自的零基线。实际四坐标也以相同 FP32 操作标准化，再拓宽至 FP64 后相减。这里没有使用通常不逐 bit 等价的 payload/scale 简化。以实数求和看，零基线常数加上所有被替换坐标的差值，得到完整原标准化向量的 affine 和 RFF phase；该展开成立所需的坐标唯一性由固定 tick/port 映射与逐步 admission 约束提供。

state 初始化不接收 query。t<30 的已收包更新两个可能的 query 分支；t=30 先接收实际本地 query，再只更新该记录选择的分支，后续 query 必须不变。finish 只在正好完成 40 步后选择输出。虽然开发 harness 持有整份封存记录，逐消息 state 实际只收到当前 tick 的切片，没有读取未来 query、任务 y、sender marker、onset 或源隐藏状态的调用路径。

FP64 phase 累加、FP64 affine 累加及最终 FP64 权重和都改变了原 dense FP32 dot 的归约顺序。原参考 helper 的 RFF 公式也确实是 FP32 normalize→FP64 projection+phase→cos×sqrt(2/64)→FP32 feature。因此“固定同一数学函数的新数值 profile”是恰当范围；不能把它写成原输出逐 bit 恒等或所有输入下的误差证明。

## 发现并在最终源中核对的修正

1. 原 step 只比较 epoch 值，Python 的 True==1 与 7.0==7 会穿过相等比较。最终源现在在每次 step 明确检查 int、排除 bool，并限制 u64 范围；固定边界例包含这两种等值错误类型。这里只静态核对了分支与反例，不声称这些例已经执行通过。
2. 最终 RFF 加权乘积现单列 size×width，编译阶段另列 640 个归一化坐标、640 个 affine product terms 与 640×width 个 phase product terms。它们明示不是完整机器指令或 FLOP 计数，完整 Python 检查、分配、hash 和归约成本仍由实际计时承担。
3. 边界例计数已区分成功 wrapper、手工成功 finish、被拒 wrapper 和预备 step。未把重复结束例中第一次实际成功的完整计算遗漏成纯拒绝。

这些修正没有重拟合或变更原 readout 参数。

## 冻结样本与计数

144 个候选来自固定集合 6 seeds×2 families×2 laws×3 policies×2 bases，限定原 FIT.json 的 T 视图与原 lambda_index。代码要求该完整键集合与行数同时相等，没有按新输出或 target 挑选候选。head 文件 SHA、整个 fit 文件集合与 CANDIDATES 内容哈希均被检查；主循环结束还会重查 fit seal 与本次源码。

每个全 batch dense 参考必须逐 bit 等于原封存 selected valid_prediction32，否则直接失败，不能继续解释后续比较。这个 gate 是否实际通过仍待运行。target 仅进入 paired_metrics，未流入 CompiledReadout、StreamState 或候选选择。

12 份 task×256 条=3,072 个独立开发 episode，72 份 receiver trace 复用了这些任务。不能将多个 fixed head 的重复调用累计成更多独立样本。每个 head 每后端有 6 次全 batch（首次加 5 次固定重复）和 8 次 singleton，因此主循环每后端 2,016 calls、222,336 episode executions，和协议一致。singleton 是各 query 分支前四个位置，不按 target 或误差选取。

40 个边界例为每个 width 各 3 个数值例和 17 个拒绝例。两个 width 合计：

- 6 次成功 dense wrapper 与 6 次成功 stream wrapper，各 12 episode。
- duplicate_finish guard 另有 2 次完整手工成功 finish，共 4 episode，然后才拒绝第二次 finish。
- undeclared_field guard 另有 2 次被拒的 stream wrapper 调用。
- 每个 width 的拒绝例预备步骤为 1+30+31+40=102 次成功 batch step；加数值例后，共 444 次成功 batch step、888 次 episode-step。

最终 runner、协议和中文说明已明确区分这些成本。上述数字是静态推导，实际日志必须保留是否执行到对应阶段。

## 数值与性能结论的限制

配对 MSE 界使用同一目标和同一分组，令预测差 RMS 为 d，则绝对 MSE 变化不超过 2√MSE_reference·d+d²。这是有限封存数据上的代数关系，不是泛化或统计独立性证书。经验阈值只作预先指定的偏差筛选；完整执行可能包含阈值不通过的行，status=complete 不能被解释为所有数值门槛通过。

首次计时固定 dense 在前，后续 5 次才按固定规则交替；协议正确地排除了公平冷启动结论。singleton 和 batch 的不同 BLAS 调度也不能预设逐 bit 一致，只能按保存的比较解释。compilation、固定表 nbytes、动态数组、whole-process wall/CPU/RSS 分开保留；表复制、incoming grids、临时数组和 Python 对象都不能被小型累加器字节数隐去。

readonly flags、generation 字符串与 profile digest 均不是恶意同进程调用者下的安全边界。重新 start 相同 epoch 不会提供持久化去重；这个实现没有乱序网络、跨进程 exactly-once、认证或授权机制。最终协议已明示这些范围。

## 审阅结论

在上述四个精确 blob 和原两个参考 blob 的静态范围内，未发现阻止执行这项限定开发资格实验的数学、坐标、query 因果或数据选择错误。可以先冻结源码与协议，再执行既定的开发数组检查。是否有数值退化、是否实际加速、是否存在运行错误，均等待原始结果，不由本审阅预先给出。

本审阅不证明新的独立任务质量、生产部署、HIA 数值内核、去中心化训练、PoUW 收益或 Foundation model 涌现。
