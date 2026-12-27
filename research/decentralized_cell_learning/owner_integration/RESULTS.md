# Owner integration 实测结果

**本次实际 ridge 候选已通过原有 artifact owner、冷加载与 FinalUse fence，
完成真实 native forward。** 结果限定在 synthetic-owner qualification：
没有激活生产用户流，没有新增 signer 或放宽权限，没有赋予 Evaluation、
选择或 useful-work 奖励。

## 本次执行了什么

使用先前实际执行的
[`centralized_0.json`](../results/native/centralized_0.json) 中第一个子头：
63 个 frozen features、16 个 actions、generation 1，来自 114 个固定训练
示范。此次没有重新训练或按结果选择头；选定的四个输入行始终是
`[0, 712, 1184, 3503]`，分别对应全表首行、dev 首行、test 首行、末行。
位置选择不使用标签或预测正确性。

独立 Python caller 从既定 feature/schema/normalization/target declarations、
action 顺序、sum-squared objective 和 lambda 4 的零先验重建契约摘要；
另外从数值参数重新计算 head 摘要，并用整数算术计算完整参考输出。
三类结果均与已有 native receipt 一致：

| 绑定 | 值 |
|---|---|
| 原 native ridge trainer SHA256 | `9848d0faaa660adf49aefbe072d62326e0f15087ba5f14bb875f268436be3890` |
| 独立 expected contract digest | `e8aea22242278f5d65334be2ec7c315711477f57fbe2eee93845b6f540a5fe0a` |
| 数值 head digest | `6d93588da285fef544c6d0cac85465ddf4eee4fb99e81cad8856b92c8f7e0129` |
| 新可信输入 SHA256 | `d4d9c99b042a946e34bc66c45a403fa719a9f143a7fccf954fe3f0c573113880` |

原 `prepare` 通过真实 `LearningArtifactOwnerService` 发布 payload，并检查
完全相同的发布重试返回同一 receipt。另一个 `binding` 进程从持久化
registry snapshot 与 payload 冷加载，生成绑定，但不进入 encoder。
原独立 test issuer 为该绑定产生 synthetic grant。新的 `resume` 进程
再次冷加载，经原 `claim_final_use` 和 `with_verified_effect` 执行四个
`SharedEncoderOwnerV1` / `CellHeadV1::evaluate`，比较 action logits、
value、uncertainty、abstain，最后再次验证当前 registry。

## 实际通过项

完整记录见 [results/RESULT.json](results/RESULT.json)，原始输出见
[results/valid.stdout](results/valid.stdout) 和
[results/fence_tests.stdout](results/fence_tests.stdout)。

| 检查 | 本次观察 |
|---|---|
| 原有 active-effect fence tests | 4 / 4 passed |
| process qualification matrix | 27 次进程调用；另有一次测试二进制调用 |
| 有效 cold-load resume | 1 次成功，4 个完整 native 输出完全相同 |
| 实际 encoder driver 进入 | 有效路径 4 次 |
| 负控进程 | 16 次全部拒绝；各自 encoder_calls = 0 |
| 原语义和 payload 检查 | action order、encoder、generation、损坏 payload 副本全部拒绝 |
| 重启后重放 | 原 nonce owner 返回 `AlreadyClaimed` |
| 发布 authority | 仍为 Candidate / `DENY_ALL` |
| 临时私有 runtime | 退出后已删除；未复制进证据 |

16 类拒绝分别是 payload/scope/request/subject 绑定不符、过期、撤销、
无效签名、重启重放、缺少 grant、三个无 writer FIFO 输入、symlink trust、
directory trust、oversized trust 和旧 unfenced resume。它们返回的真实
错误及零进入计数保存在同一结构化结果中。原测试另外覆盖真实 forward
期间撤销返回 `DispatchInProgress`，以及 panic 后释放 fence 但不退还
已消耗 nonce。

整体 qualification wall time 为 **28.777545393 秒**，包含测试、27 个
进程、磁盘 owner 状态、输出记录等。它不是训练耗时，也不是热路径性能
基准，不与此前 ridge/梯度训练耗时作速度比较。

## 保留的初次失败与修复

首轮四个原测试均返回 `Unavailable`，尚未进入新的 head prepare/forward。
原始 [initial_failure/RESULT.json](initial_failure/RESULT.json)、stdout、
stderr 与 syscall trace 均保留。诊断确认，`/tmp` 虽报告有可用磁盘空间，
但该用户写入 128 字节时返回 **errno 122 / `EDQUOT`**；既有 task 临时
目录可正常写入。见
[nonempty_write_diagnostic.json](initial_failure/nonempty_write_diagnostic.json)。

修复只有研究 Python caller 的临时目录选择：去掉硬编码 `dir='/tmp'`，
遵循 `TMPDIR`，并记录实际 temporary parent；整个调用进程设置
`TMPDIR=/home/qq/hepta-dcl-13e483/tmp`。**三个 native binary 的 hash 在
失败与通过两轮之间完全不变**，原测试、owner 和权限检查没有修改或跳过。
初始 caller 源码也保存在 `initial_failure/`。预检还发现远端 sparse
checkout 未包含 qualification 目录，因此将原有七个源码文件按 SHA256
核对后传入独立目录，未修改生产 checkout。

## 构建和证据范围

构建在 ai395 的既有 checkout
`0629f1bed38265c4c9adeb2f5a62d3af7efe4b1e` 上完成，使用同一实际 ridge/batch
开发源码。原 `build_probe.py` 保持字节不变，以 `--locked --offline`
构建真实 `codex-hepta-neuron`、`codex-hepta-learning-artifacts`、
`codex-hepta-contracts` 的 all-targets，然后链接十个真实 rlibs。
没有 mock crate。测试执行是上述四个原 qualification tests，未把
all-targets 编译误记为全 workspace tests 执行。

显式工具链为 Rust/Cargo 1.99.0；仓库 pin 为 1.96.0，此差异与之前原生
qualification 一致，已记录。Git diff 核验 contracts、learning-artifacts、
types、Cargo manifest/lock 均无修改。详细源码、二进制 hash 与实际 rustc
命令在 [build/build_manifest.json](build/build_manifest.json) 及
[build/rustc-command.json](build/rustc-command.json)。

仅白名单公开文件被打包传回：构建记录、原始 stdout/stderr、public
trust/grant、结构化结果和诊断。84 个传回文件的大小/hash 见
[transfer_manifest.json](transfer_manifest.json)；压缩包与传输 chunk
SHA256 均核验。没有包含 runtime、`synthetic-key.bin` 或 issuer 私钥。

## 仍未闭合的生产条件

这次连接证明了**实际拟合出的数值 head**可以使用原有受限消费路径，
不是独立生产信任部署。artifact owner 仍为 `NOW=20` 的研究域；原 probe
各冷进程读取同一临时 synthetic artifact-owner key 重建 context。
FinalUse 仍使用系统时钟和无外部 anti-rollback frontier 的兼容构造器。
真实 writer/consumer 凭证隔离、受保护时间、外部持久 frontier 与当前
dataset/Evaluation/selection 事实不由此次 fixture 提供。

原 probe manifest 的 `training_code_digest` 仍指向 probe executable，
`source_dataset_digests` 仍指向可信输入，而不是完整训练执行与数据权利
链。独立 provenance 把数值 head 连接到此前实际 ridge receipt，但不能
替代生产 lineage owner。用户代理轨迹接入、生产 Agentd 激活、独立
usefulness 认定、抗重复结算与 foundation-model 能力证据均不在本次
qualification 的授权或结论范围内。
