# 相关仓库 main 增量审计：固定到 2026-12-31 14:38:58 EST

本轮发现并补齐 GitHub 比较接口的文件截断：hepta-private-ci 从 0ff442e 到 79313c58 有75个提交，compare仅返回300文件。随后按两个固定根树递归遍历所有不同子树，94个完整且未截断的树响应、76对子树，得到 **518个变更叶条目**；队列清空、读取错误为0。逐项路径、模式与前后Git对象身份保存在 [STRUCTURAL_INVENTORY.json](STRUCTURAL_INVENTORY.json)。

结构差分完整不等于518个文件均已逐行语义审阅。本文精确列出8个全文读取对象；新增HCSN实现的独立源码审阅另行记录。此前37仓目录盘点也保持其原范围。

## 1. 刷新的仓库身份

| 仓库 | main固定身份 | 本轮范围 |
|---|---|---|
| hepta-private-ci | 79313c58a6dddcc25b03d75fa4f9ce24b2ecb639 | 完整增量叶清单、8文件全文 |
| hepta-papers | d627651b9670ccaa291eab4f1e040e99c467f9c4 | 相对faa3ed00共2提交、3文件；均为DQN目录/索引 |
| Hepta | 9a26894ff9da20a9da97e616205b28c9f58c65ad | 相对4fd4ea8共4提交、53文件；另读2份完整新接口文档 |
| hepta-runtime | f9f67a16a6a49d3e7bca5c1069bb9254b2e5c896 | main身份刷新；与此前固定session修复提交相同 |
| HeptaTorch | 1842ad54400049763646e0c9727b2e4121544925 | 本轮仅main身份 |
| heptatrader | 51bb798efd594d556bd13e6ba0c64b165986656a | 本轮仅main身份 |
| Trillionnium-Chain | 660e56ddb933c9a30740599d86ea932d07dc6f5e | 本轮仅main身份；没有新增共识/密码安全结论 |

这些是读取时的固定快照，后续并发提交另作增量。hepta-private-ci的518项中没有 tools/parameter_field/ 路径变化；该事实来自完整树差分，而不是只查看前300个文件。

## 2. HCSN时钟记忆：有实际直接权重，但目标是记忆状态

全文读取 [README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313c58a6dddcc25b03d75fa4f9ce24b2ecb639/research/hcsn_clock_memory_20261231/README_ZH.md) 与 [完整理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313c58a6dddcc25b03d75fa4f9ce24b2ecb639/research/hcsn_clock_memory_20261231/THEORY_ZH.md)。

固定稀疏状态矩阵 F 和输入矩阵 G 的非零系数均为1，采用 \(s_{n+1}=Fs_n+Gy_{n+1}\) 保存已编码通道的历史。源文报告一次资格包含65次CPU ingest、52次精确有理插值、3次snapshot恢复、2次容量分化和26项拒绝；自然任务、OU采样、HIA及GPU执行均为0。本轮没有重跑该资格。

理论给出 \(F^{m+1}=0\) 的移位结构、摘要混叠的明确反例，以及已声明OU模型中完整格点插值的
\(\mathbb E\|O-I_\delta O\|_{L^2}^2\le L\delta/3\)。
availability区分未输入槽与真实零观察；缩容后再扩容不会恢复已删除历史。固定0/1系数属于可直接构造的功能部件。编码器语义、任务充分状态和实际NDU改进仍需要各自的模型与证据。

## 3. 整数Bellman：有限原生算术资格已进入main

全文读取 [526次原生资格说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313c58a6dddcc25b03d75fa4f9ce24b2ecb639/research/integer_mass_bellman_native_qualification_20261231/README_ZH.md)。其已保存报告为520次owned调用加6次构建准入，后续原件复核覆盖1968个节点及1480条质量更新。这里记录原报告的执行事实；本轮没有执行526次，也没有重新生成参考结果。

精确对象为K=1、两个隐状态、两个终止动作、h≤3的未量化Bellman，资格中最宽观察值5603位。纯整数配置编译器消费直接给定的有理字段，查询不通过浮点归一化。status10/11在写入前拒绝并保持整块输出；status15的accepted后溢出可能已改暂存区，不能统一称所有失败都整块原子回滚。

该模块闭合有限算术实现的一项障碍。自然任务样本、GPU、梯度步均为0，176.780343297秒总流程包含服务和持久I/O，文档没有给出与同任务强基线的速度优势。把它累计成新的foundation训练收益会超出其对象。

## 4. R14参数Taylor场：可审的源算法，数值反演仍待执行

全文读取 [多目标协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313c58a6dddcc25b03d75fa4f9ce24b2ecb639/tools/hcsn/parameter_taylor_field_20261231_r14/MULTI_TARGET_PROTOCOL_ZH.md) 和 [独立core审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313c58a6dddcc25b03d75fa4f9ce24b2ecb639/tools/hcsn/parameter_taylor_field_20261231_r14/INDEPENDENT_CORE_REVIEW_ZH.md)。

它使用固定金融系数场、五个C目标和三个rate、两种实际格式，计划30组[c,s]写入及回读。区间包含目标却未满足误差门时记录resolution_failure，不能按中点猜测择边。成功路径最多200次root查询，十次真实编码c查询，30次钟提案及字节观察；这些均是计划，未由源码存在自动变成执行次数。

独立审阅已核对dyadic14状态核的递推、degree0..64残差、反向读出及参数七阶余项。21,716,874个核心乘积槽仍是静态计划。MappingProxyType本身不足以证明工厂来源，后继差量补充同Budget的对象身份登记；这与数值递推的有效性分开。当前记录的AST-only检查没有运行ODE、反演或字段写入。把此局部金融场当作任意LLM张量同构仍缺具体映射。

## 5. Direct13与普通worker：算术改进和模型采纳各自记账

全文读取 [Direct13实际说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313c58a6dddcc25b03d75fa4f9ce24b2ecb639/research/ndu_portfolio_continuation_20261229/direct13_actual_v1/README.md)。固定合成Binary64资格包含13组、14次候选公开调用、24/21评价进入/完成、3个返回accepted更新。13次独立参考有12返回和1次预登记checkpoint停止。原strict_global_gap、natural_law_calibration及net_utility_improvement仍为null；0模型forward、0native solver、0full-stem更新。accepted只用于这个固定合成对象，不能填充真实独立效用字段。

另全文读取 [普通worker接入说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313c58a6dddcc25b03d75fa4f9ce24b2ecb639/research/hcsn_live_ledger_20261231/SHARED_WORKER_PROCESS.md) 与 [293行实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313c58a6dddcc25b03d75fa4f9ce24b2ecb639/codex-rs/hepta-infer-worker-host/src/native_cli_shared_learning.rs)。

新paired flags把普通CLI接入同一Agentd durable owner。源码要求原完整Decision及其已确认历史、匹配的ContextAttached状态和独立Observer；它不自行构造RunStart或补造历史。代码将owner激活、原任务检查、实际driver与durable capture连在一起，并在daemon退出时取消和等待worker。该新增模块没有选择或消费一个新的HCSN Model/Parameters工件。文档明确完整成功live任务尚未通过这条新组合路径执行。

资格是一次540 passed/4 failed/6 skipped后，四项剩余测试分别通过；不能写成同一次544全部通过，也不是全190成员工作区测试。模型工件、实际消费、任务完成与学习采用仍有独立边界。

## 6. HIA最新接口与本任务固定内核

Hepta的53文件增量新增Core结构化结果和编译器对象服务。全文读取 [编译器对象服务](https://github.com/TrillionniumFoundation/Hepta/blob/9a26894ff9da20a9da97e616205b28c9f58c65ad/docs/HIA_FIXED_COMPILER_OBJECT_SERVICE_V1.md) 与 [Core value结果](https://github.com/TrillionniumFoundation/Hepta/blob/9a26894ff9da20a9da97e616205b28c9f58c65ad/docs/HIA_CORE_VALUE_RESULT_V1.md)。

前者规定显式选择的local M0对象服务与固定6调用消费路线，并保留原8个公开export及私有f0。它不把普通Worker/MCP自动变成全自举执行。后者保留67次既有VM观察；74次native为其另行冻结的计划，不能继承VM或其它模块的PASS。本轮未读取这些新组件的完整原始native回执，所以没有追加通过次数。

本任务Unit9仍使用原固定4fd4ea8编译器，实际测试和输出已有独立身份。新语言接口没有自动改变该内核的实测性能：Unit9两父完整路径的四样本中位数为4.244188/4.270883毫秒，对同轮最佳Python基线约为3.07083/3.12381倍。更新编译器或改变批处理必须形成新的明确候选和同条件比较。

## 7. 对当前研究路线的直接影响

这些main进展提供了可复用的记忆部件、整数Bellman算子、数值场源码和普通owner入口。下一步应把一个具体父模型、实际可写参数、观察/保护目标、工件消费及独立任务结果接起来，并同时保留构造、求解、通信和验证成本。

既有参数场小预算不可达界、共享标量评分头约束及物理度量没有因这些新增文件而消失。HCSN某部件的直接构造、状态推断、参数拟合、真实部署和任务收益应按实际发生的对象归档。本文新增模型、科学数值、native和云science执行均为0；新增的是完整增量盘点和逐文/源码审阅。
