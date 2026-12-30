# 主线 81ddffff 增量独立只读复核

## 结论

固定比较 `d8daa472d2e59024c7ed26f8966cee836e41bbe1 → 81ddffff7980820f6afde14c5afeaceb281fecd4`：21 个提交、73 个路径，全部位于 research。该增量没有修改生产源码或证明安装升级。

新证据闭合了一个具体工程连接：**对已知历史质量输出，真实 native patch 工件经 HIA 拒绝后，使用本次 patch ID 调用 native restore，恢复全部原字节。** 它没有闭合质量收益、运行中 Cell 状态迁移、普通 Agentd 自动采纳或 RSI。新增凸优化文档在明确的固定律与凸可行域条件下给出可用的数学分支；还没有新求解器执行或实际 checkpoint 最优性证书。

本次读取 38 份固定 GitHub 原件，只做源码/数学阅读、文件身份重算和公开 JSON 一致性核对。新模型、科学实验、solver、HIA/native 执行均为 **0**；没有 checkout、修改 Git refs 或 Agentd 冻结源码。

## 原件身份与核对范围

完整复核记录在本目录 `READ_ONLY_CHECKS.json` 和 `SOURCE_IDENTITIES.json`。38 份取回字节的 Git blob 均重算匹配。v2 清单自身 SHA256 为 `2cc88d58b561d8f00f3b0fa08f3c441300e7a349e02859169567c3a974c475a0`；其 27 个成员、共 141,397 B 的长度及 SHA256 全部匹配。

| 原件 | 已核验身份 |
| --- | --- |
| v2 RESULT | 18,024 B；`7ccf5b7488124bc456b0f59187178ba99c24cafc5ea6cbcee8fd75fb1fd743e1` |
| v2 PROTOCOL | 9,891 B；`d537890d8bd066f48e57dfd0d4e7774e989018ed8e3dff8519d160936b9a9359` |
| v2 EVENTS | 9,976 B；`e34c9ab2b1fa1e819d8edd2eb2fce84f484730b22dbceab9a6eb40a76d0d3529` |
| 原 v1 失败 RESULT | 14,467 B；`458bd39b2b6d0e07aaa8f1b3d2b27e33204974b30522742d35fbd064816f67f8` |
| 凸编辑推导 | 6,464 B；`27774be2cf9c3d758b69ba72dd0d8c620510f7a135d2b6c0f22578e7256a9f25` |

另外核对了 22 项 before/after 身份逐项相同、五份执行源码与 protocol/execution 的绑定、43 个事件的序号和分支次序、15 个 ABI dispatch/return 对应、原 v1 失败在 v2 协议中的绑定。这里只验证仓库公开记录的内部一致性，没有重新访问远端私有原件、加载 ELF 或重放 harness。相关身份来自 [v2 manifest](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/81ddffff7980820f6afde14c5afeaceb281fecd4/research/wsp_checkpoint_bridge_20261229_c072/conditional_native_restore_replay_v2/manifest.json)。

## 1. 原生条件恢复实际闭合的边界

原 v2 唯一 job `1a2c5739c87-49c7-1d8f7` 的公开 durable 终态为 succeeded / exit 0，没有重试。真实 native patch 1 次、restore 1 次，均 reused=false。768 个 F32 A3 元素实际改变 3,022 个文件字节；编辑区以外逐字节不变，恢复工件的 9,988 B 回到原 child SHA256 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`。候选 SHA256 为 `39f85685dbdbcc33a4468b330828cdf8a3be81d2176863bc9c752111f4698a68`。[v2 结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/81ddffff7980820f6afde14c5afeaceb281fecd4/research/wsp_checkpoint_bridge_20261229_c072/conditional_native_restore_replay_v2/RESULT.public.json)

这次调用已有 Linux x86_64 / LP64 的 HIA ELF 共 15 次：begin 2、row_first 6、add 6、decide 1、finish 0。真实 decision word 为 `0000000703000000`：结构有效，status=0，child 和 candidate 都是 0/3。源码在取得该返回后才选择恢复，明确传入本次真实 patch 的 artifact ID；finally 只做进程和身份收尾，没有无条件 restore。事件 37/38/39/41 分别记录决策、选择分支、派发恢复和核验恢复字节。[分支源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/81ddffff7980820f6afde14c5afeaceb281fecd4/research/wsp_checkpoint_bridge_20261229_c072/conditional_native_restore_replay_v2/replay_engine.py)

因此可以关闭“已知历史拒绝结果没有真正连到 native 工件恢复”的工程 blocker。准确实现是 **Python 条件控制 + HIA 数值决策 + Rust native 工件操作**。它不是将整个采纳或恢复控制流编译为 HIA，也不是已经迁移正在执行的 Cell/Agentd 模型状态。

质量输入是原完整 CPU 实验中已暴露于训练和选择的三个历史位置，标签为 [3,3,1]、7 类；没有新前向、拟合、观察、候选提议或 HIA 编译。0/3→0/3 满足严格分类收益门的拒绝条件，证明拒绝分支接线正确，**不构成性能改进**。[历史输出绑定源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/81ddffff7980820f6afde14c5afeaceb281fecd4/research/wsp_checkpoint_bridge_20261229_c072/conditional_native_restore_replay_v2/historical_quality.py)

原 native receipt 的 behavior_evaluated=false、production_eligible=false、source_modified=false 保持不变。没有新增 MCP 质量路由、可信外部质量回执、active pointer、生产激活或生产 crash recovery 资格；接受分支也没有取得生产采纳证据。约 0.696 秒仅是历史条件回放时间，不能当成模型推理、训练或完整优化成本。

## 2. 原失败与资源合同修复

原 v1 是失败执行：patch RPC 1 次但成功 patch 0，HIA 0，restore 0。stdio 以 exit 0 正常关闭，并不能把内部 parser exit 1 或整个研究状态变成成功。原失败、协议和事件独立保留。

固定旧 parser 在启动时逐项设置 AS=768 MiB、CPU=25 秒、NOFILE=64、CORE=0、FSIZE=64 MiB，而且把 soft/hard 都设为请求值。v1 harness 却先把 FSIZE soft/hard 都降到16 MiB；在没有相应权限的进程中，后续将 hard 提高到64 MiB存在确定冲突。但原通用 setrlimit 错误没有记录资源种类，AS/CPU/NOFILE 又更早执行，故不能声称已追溯证明 FSIZE 是第一个失败 syscall。[固定旧源诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/81ddffff7980820f6afde14c5afeaceb281fecd4/research/wsp_checkpoint_bridge_20261229_c072/conditional_parser_limit_audit/README_ZH.md)

v2 在自身新进程中读取并核验五项继承 hard，使用 FSIZE soft16/hard64 MiB；其余 parser 请求、既有 binary、config、policy 均不变。外层仍为 512 MiB、1 核、180 秒。原记录峰值51,920,896 B、OOM为0。旧失败和独立只读 getrlimit 快照不能合并为“首次即成功”的历史。

实际 binary 仍为源 commit `2d6af0fc259986e2a048c1fc783b800fe987805f` 关联的 SHA `ac9ff7670a861deb3fe1f88c41df8f3bb0f391c43441c83477f618c8ea350664`。本次成功没有把最新 Runtime CI、FirstPassage 或其它安装资格追授给该旧 binary。

## 3. 凸 NDU 编辑推导闭合了什么

在固定概率律、固定表示、固定有效权重坐标、非空紧凸可行域，以及文中参数条件下，h严格递增使最大化U=h⁻¹(F)等价于最大化F。仿射继续值 y=c+Aθ 的风险项可写为一个仿射映射的范数，因而 F 凹；当 C 有线性/二阶锥表示时，可准确改写为 SOCP。

对仿射读出和负平方误差，文档明确加入合法盒、βM≤1和盒约束后非空性。F在该盒中逐坐标单调，二次误差的旋转锥提升才与原问题等价；恢复真实误差时也同时重设t，避免留下不可行辅助点。这些前提和论证在当前文本中是完整的。[推导原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/81ddffff7980820f6afde14c5afeaceb281fecd4/research/wsp_checkpoint_bridge_20261229_c072/NDU_CONVEX_WEIGHT_EDITOR_DERIVATION_ZH.md)

最优性段使用的是同一有效参数θ上的复合梯度。给定真正可行点、非负乘子、正确等式、已知直径D，可用互补项加D倍站立性残差给出F差距上界，再除以h′的全局下界得到U差距界。这提供了后续独立验收方案；不能把solver的success字段或未绑定的原子值梯度当成证书。

有限时域、固定策略/转移/观察/Reset结构、逐步合法域保持时，单调凹复合可后向归纳。联合优化离散策略、变化概率律、修改encoder、双可变LoRA因子、硬rank约束、无限Reset循环和实际Float写回均另有条件，当前推导没有解决一般网络的全局最优。

新solver、模型前向、候选、参数写入和形式化证明器执行都是0，没有实际checkpoint的εF。故闭合的是一个**有条件的理论分支和验收形式**；求解实现、精度资格、任务质量、真实安装和持续收益仍未闭合。

## 4. 不应遗漏的历史 NDU 实验更新

增量附带的固定82655405只读训练核对报告指出：四臂真实Torch训练已经发生，每臂6次更新，共24次；128个固定混合原子的全law cotangent确实进入了同世代模型反传。不能继续笼统报告“没有实际NDU权重训练”。这项历史训练仍是反传，不是本文新凸编辑器，也不是原生HIA训练（native calls=0）。[训练结果与成本核对](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/81ddffff7980820f6afde14c5afeaceb281fecd4/research/wsp_checkpoint_bridge_20261229_c072/ndu_global_training_audit/README_ZH.md)

该报告同时记录：两种架构的NDU臂在validation/test共同U上都低于对应mean，所有终态语音MSE都差于预声明非神经基线。72次试探中48次拒绝仍计入成本；384次模型反传、2,176次B8预测也未被抹掉。其development heldout先前已经访问，不能作为新确认集。本次只读这些保存结果与来源，未独立重跑训练、求根或私有梯度。

## 尚未闭合的 RSI 关联条件

- 受控历史拒绝→工件恢复已证实；新真实任务的独立评价与可重复能力提升尚未证实。
- 工件字节恢复已证实；普通Agentd选择、真实Cell状态/拓扑迁移、持久active pointer和生产崩溃恢复不是该研究证据的覆盖范围。
- 声明条件下的凸优化方法已给出；实际模块是否满足这些条件、Float落盘后的可行性、求解证书和收益仍须逐项建立。
- 当前分支没有在这些研究结果上自动放宽权限、激活模型或证明完整RSI。

