# 固定 177 世界三臂完整 Actor / 固定 law 价值诊断：独立静态复核

日期：2026-12-20（客户端日期）。审阅者：wsp_resume20。此文是源码、原字节、协议和资源封套的独立静态审阅，不是执行结果。

## 结论与边界

最终源码、方法、协议、入口和父进程封套已完整阅读，未发现阻止一次已冻结诊断的源码或数学问题。该结论只支持按既定合同进行诊断：不能把三臂原结构合同的失败改为通过，不能把已曝光世界当作新 holdout，不能将固定 law 下的价值变化当成真实交易收益。

本审阅没有导入目标科学模块，没有调用 Actor、DP、argmax、训练、求解器、数值 fixture 或新标签计算。离线发生时，没有由本审阅者启动的科学进程。完整原件已经由任务作者保全到 Library；此文另以 Git blob / 消息保全，未更新任何分支。

## 1. 冻结身份

科学 key：wsp601614-q147-native-adam-value-fixed177-20261220-v1。

核心最终源码：

| 文件 | 字节数 | SHA-256 |
|---|---:|---|
| source/value177_worker.py | 21636 | 32ebe1c5343ddfce2e1b738e9687b96e785652e666c01663d59c3536d9141aff |
| source/actual_actor.py | 4011 | ee47ac6bce76127449f5183ec16d3a5a583ed254532f5d79039f91f18a26aca5 |
| source/value_io.py | 5655 | c6380b14ae8add2bdc34376206cced13c75e2fd044567e048d8a3b2de2731cdf |
| source/support_contract.py | 10277 | d454c16af4b1b78784be0b3c5fd7262090f9727ac9bd845d1a97a35c28f5e0b3 |
| source/exact_paired_value_summary.py | 3855 | ac8b0cdfc6cce9d7795756bd797ac8263020c8a5d65c904fea372d1a706ae0e0 |
| source/runtime_guard.py | 6295 | ce39658d33adc140cc75750df8a27b145d3927b92bb57fade81e1061bee1160b |
| source/ORIGINAL_SIGNATURE_SOURCE.py | 17734 | 841aad7bf946dd5485760b1883df2ffb6d3a081e56dff9958584f4e23166c484 |
| run_once.py | 14848 | 3e5c29d50e5efb35cd98ea4e9fc0fa96faefb43cd82c3e96a89e76a3bebdb571 |
| scientific_entry.py | 3231 | beec4b9c75106aa6b6e52cdb7560d67d2c4ad2e18fd3a68b5e7ea0b1efeb3043 |
| METHOD_FOR_REVIEW_ZH.md | 12924 | d608f72b668009c7349511fb466014bd425d289320eea86cba574879f7315acc |
| PROTOCOL_FROZEN.json | 10256 | 19d5e8e3fd0bab7112f98ab543a6c4896509c0a5632e6661099126d1b78a9abe |
| EXECUTION_ENVELOPE_FROZEN.json | 4963 | 333d0ed680311ab37b0d20225f764427b27d9018d584476baec0e8bdb3297c40 |
| UNIQUE_EXECUTION_REQUEST.json | 960 | ac725fbc0331c5838f5abdd2eab317b413574dc2a7f8c3967c6556980deb62f8 |

输入 ZIP 为 9645767 B，SHA-256 eeebbd0138dba41d2e0d197e66aad6e896e48d393054e8dfa5ef460e8e2a7e67。414 成员合计 10727823 B。原独立逐字核验检查了 ZIP 全字和全部成员的大小、SHA、case/world 绑定，未读数值数组或求值。源目录迁移只改变输入 binding 的 bundle.path；最终绑定的格式化文本为 267461 B / 6353a26736c6a330261f4e5f63d76edf3869b9a2aa35056ad38ed9dc9546018e，旧 binding 保留。Root 又独立核对了最终 24 件冻结文件和全部 414 个 ZIP 成员；其复核回执为 78582 B / 553b1a72ecfff33025ab5e4978b02cc897957f43e6f77ab519da5471969f1c05。

三端点 gzip 身份固定：

- R3：162023 B / 90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff。
- 单轮 native 唯一末点的 RN32 候选：162019 B / fcfcab250494f24bdbf63d086aa6b8246ac35e13f4978cfb432eb033feb29348。
- Adam 固定最终点：162029 B / ca9681a1c899e9b4f2a724225123426d46c158c49615d99d42820d29fc39fa00。

累计八轮端点不进入这三臂。两候选 prior RESULT 原字均保留；原 NATIVE_FINAL_RN32_ORIGINAL_CONTRACT_REJECTED 和 TRAINING_FINAL_POINT_EXACT_CONTRACT_REJECTED 不因本诊断改写。

## 2. 完整 Actor 定义未裁剪

审阅读取了归档原 legacy_task.py、joint_task.py、joint_deploy.py、frozen_value_core.py。原 joint_deploy.py 为 4445 B / c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26；原价值核心为 4912 B / b98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314。

加载器保留完整 prior_mass / NumpyPolicy、原 SCHEMA / THRESHOLDS 和特征构造。每状态重新执行 prior mass、因果历史、解析转移表、emission/confusion 更新及 forecast bank，没有用保存的 H 代替 Actor。

实际头继续按原表达式计算：

out = W2 @ tanh(W1 @ concat(public43, mass33, bank9) + b1) + b2；
p = float(1 / (1 + exp(-clip(out[3], -700, 700))))；
q = [0, out[0], out[1], out[2], 1-2p, 2p-1]。

全部 50 个前向输出字保留。完整类中未走到的其他分支也没有被剪去；固定模型 family 决定实际分支。三个 Actor 实例来自同一个已核 AST 源，不使用三个未经核对的实现。

模型来源检查只允许 W2 前三行与 b2 前三个字改变。将这部分恢复到 R3 后，完整 canonical 模型必须逐字一致；各实例的四个实际 NumPy 参数数组还要满足形状、有限性和 JSON 中原 F64 字一致。这里没有再做 F32 量化。B49 不变，core / confusion / 其他张量不变。

signature 使用原函数的完整 AST，只移除 id / packets / packet_sha256 三字段后 canonical JSON；不运行原生成器，也不因名称相似把不同 world 合并。

## 3. 支持集与 law 的语义

case 顺序固定为旧 33 世界、已曝光 fresh5 的 16 世界、已曝光 128 世界：

- 旧 33：13452 状态。
- 已曝光 16：7140 状态。
- 已曝光 128：56392 状态。
- 总计 177 世界 / 76984 状态。

没有 Fresh6 成员。独立旧 NPZ 检查覆盖 49 世界 × 两个历史端点共 98 件保存文件，只读取 NPY 头、键、shape 和 dtype，不解码数值数组、不计算动作。

每一个 case 的 independent / learned 两种 law 都绑定该 case 的原 raw 来源；不会假定 49 与 128 使用相同父模型，不会为候选重新生成 OwnTableLaw。source group 的父身份与每件原 law 一起保存。

law 检查包括完整状态、合法动作、reward、后继、非负概率和 fee、child 索引严格向后以及 tick 加一。概率按原 row total 用 Fraction 归一。固定有限 DAG 的 reverse evaluation 是对该候选已选动作做评价：terminal 动作为原固定 reward，continuation 为原概率加权的 child value 减原 fee。没有重新求最优动作、没有新 oracle、没有把 critic Q 当作 reward。

保存了所有状态，包括根不可达状态；它们可以用于结构诊断，但不能因数量多而替代根价值。两种 law 是不同评估语义，不是两批独立样本。

## 4. 计数、负结果与完整输出

成功所要求的计数是：

- 230952 次完整 Actor 状态调用，即 76984 × 3。
- 531 个 world × arm 动作选择块，覆盖全部上述状态；first-legal tie 由原有限 q / mask 与 np.argmax 顺序决定。
- 354 个 law 验证块。
- 1062 次固定策略 / 固定 law 的世界 DP，即 177 × 3 × 2；合计 461904 次状态价值更新。
- 41184 个历史动作复核状态；82368 个历史 Bellman residual 检查状态。
- 11 个冻结 path identity 检查。
- 7236496 个非 Q 固定通道字比较，即 47 × 76984 × 2。

这些是冻结目标计数，不是已经执行成功的数字。started / returned / written-completed 分别保存；失败时不能把未完成部分记为零误差。

每状态 50 个 F64 原字的三臂前向输出共 92380800 B，动作和全部 DP 向量另存。每 64 行形成可恢复前缀和 fsync；非有限原行先保存再失败。每个 DP 保存完整 exact value vector，所有世界、所有状态、所有根的坏结果可从原件恢复。三组 pair 都报告正 / 零 / 负差、min / max、root delta 和动作变化，没有仅保留改善世界。

七个固定 strata 分别为旧 33 的 old1、train16、validation16，已曝光 16 的 iid8 / ood8，以及已曝光 128 的 iid64 / ood64。它们保持原 provenance，不合成一个不加说明的 OOS 均值。signature 重叠原样报告，不通过去重选择好看的子集。

有限的结构不安全、target/protected 或 forced-state 失败只允许继续这个新的诊断，并明确保留失败标志。它不追认原 46686 门。非有限、非法动作、来源 / 固定通道 / law 失败会中止整个事件；没有跳过坏世界、补零、换候选或 best-iterate 选择。

## 5. 独立本地资源合同

这是一项新冻结的本地诊断，不是扩大旧 cloud unknown 任务的预算。正常 Colab readiness 与当前输入 / 资源 fit 必须分开陈述：正常 private profile 的 45/46 CPU、60 wall、1 GiB、16 输入、单件 4 MiB / 总量 8 MiB 并不容纳该 9645767 B 原包和本任务更大的已声明边界。Colab readiness 本身没有被改写成 unavailable，也没有通过 inline 绕过上限。

子进程是 299/300 秒 CPU、360 秒 wall、2 GiB AS、16 MiB FSIZE、NOFILE 64、CORE 0、单核 nice15。限制在导入科学源之前生效。seccomp 禁止新的进程、线程和网络；没有 SDK、SciPy、安装或账户调用。每臂 80 秒、公共 30 秒与内部 295 CPU / 350 wall 是分块检查，不声称能在任意数值指令内硬中断，也不承诺完整诊断必在预算内完成。

父进程最多一次 Popen，create-only execution 和 durable claim。它先完成原字来源核验，再启动子进程；自己的较小 CPU / AS 封套在 child 启动后设置，避免子进程继承错误的父硬限制。父 launch 后约 29/30 CPU、512 MiB AS、420 wall，和 child 的完整 wait4 rusage 单独记录。这里实际使用 os.wait4 / WNOHANG，并保存原 wait status；没有将 Popen.wait 的间接 rusage 标签误写成 wait4。

超时只终止自己的 child session 并 wait4 回收。前后所有 source pins、stdio、started prefix、父成本和子成本保留。输出最多 256 MiB、单文件 16 MiB、4096 件；归档最多 128 MiB，raw + ZIP 最多 384 MiB，并有 512 MiB 可用空间门。集合 / 归档失败与科学失败分开；原 raw 留存，不能以收集失败为由重跑科学。

最终 success 同时要求 child exit0、scientific_completed、全部计数、源前后原字一致、完整 collection 和无错误。ENTRY_RESULT 不是独立 watchdog 或 provider attestation。父 preflight 不属于 launch 后 420 wall 的计时起点，文档没有把这一点隐藏为整个父生命周期的硬 wall 限额。

## 6. 已发现并修正的真实 profile 缺陷

原 runtime_guard 在禁止 subprocess 后调用 platform.platform()。独立静读实际 Python 3.12 platform.py（43388 B / f5ff83f15c841792be42709a6710dc8d7a9f72791c1ae4cad719b1fb0abe0a05）发现其 lazy processor 路径可能尝试 uname -p，并在 OSError 后继续；因此“未崩溃”不能证明没有触发被拒绝的 Popen 尝试。

最终修订只把这个 profile 字段改为 os.uname() 五个字段。旧 6243 B guard 全文与 1001 B diff 保留，diff SHA 为 cb4b527d68449d162c4a956eac14ead74841aa183370a5cb317efde20ab36016。未放宽 audit / seccomp / subprocess 禁令，也未通过预热 cache 消除可观察性。

这一修复只适用于新诊断，不能删除既有 Adam prior RESULT 中保存的 Python_denial_attempts。该旧结果原字保持不变。

## 7. 本审阅的证据与尚未发生的事

本审阅自身的原输入逐字回执为 1120 B / ae0da5cdf2eee4a8437565046ccf29c001f45d86ce99890ba0ee161ea3346a1e；98 件旧 NPZ 头回执为 120632 B / 4ed9de3c1254e64e5e53e912723a7d5e8f5d4c3e0fddbb129f70b09090a2a3dd。它们是只读来源证据，不是科学运行。

Root 最终原字审阅、作者 Library 原包和本独立源码审阅是不同证据层。任何实际 177 世界的结果、成本、终态与模型质量结论，都必须等原唯一执行的原件，不可由此文预先宣称。