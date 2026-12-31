# 四模态真实 forward process：共同事务 owner 的功能资格

## 冻结源码恢复入口

本阶段的嵌套源码树已从当前 checkout 归入固定 Git 历史，避免 Windows checkout 的路径长度失败。原文件逐项的 Git 对象、字节数、SHA256 和完整目录树身份保存在 [冻结源码索引说明](../../../source-snapshots/README.md)。以下原研究结论、freeze、执行回执和旧公共包路径保持其历史含义；独有源码也可恢复。

在仓库根目录执行（目标必须是 checkout 外尚不存在的短目录）：

```bash
python3 scripts/hepta_research_snapshots.py export \
  --snapshot four-modal-joint-v1 --destination /tmp/four-modal-joint-v1 --fetch
```

Windows 可将 `/tmp/` 换成已存在的 `C:/hs/`。`--fetch` 仅在对象缺失时拉取索引固定提交，不切换或改写当前源码。导出的目录对应下表旧前缀的内部内容；原相对 import 与冻结字节均不变。

| 快照 | 原目录前缀 |
|---|---|
| `four-modal-joint-v1` | `actual_colab_v1/sources` |

复现或复核时用导出目录替换原源码根路径；实际运行仍需原合同中的私有输入与资格二进制。源码身份核验可独立执行 `python3 scripts/hepta_research_snapshots.py verify --fetch`，任何缺失或不匹配均直接报错。

本阶段已经在正式 Colab 私有输入合同下实际完成。文本、图像、语音和视频的已训练适配器共用一个持久预算 owner；模型状态、控制器进度、费用及输出 outbox 同事务提交。在原事务提交后、调用返回前主动终止进程，再由新进程仅凭已提交数据库和原权重恢复，四个模型最终 payload 与正常执行逐位相同。

这是 **32 个协调 round、44 个模型动作的功能资格**。一个 round 可以推进多个模态。它与另一个 **H36、每槽至多一个模型动作的 NDU 优化实验**具有不同调度语义；本结果没有运行 NDU native 求解器，也没有重新训练或重新评估生成质量。四个请求来自彼此独立的数据，不能据此声称共享语义 context 的全模态 foundation model 已完成。

原始科学结果在 [QUALIFICATION.json](actual_colab_v1/results/QUALIFICATION.json)，完整解释和核对在 [INDEPENDENT_REVIEW_V1.json](review/INDEPENDENT_REVIEW_V1.json)。本目录只保留一份逐字科学源及每项公开原件，索引见 `PUBLIC_SOURCE_INDEX.json` 与 `PUBLICATION_MANIFEST_V1.json`。

## 固定模型与输入边界

全部权重、来源和配置沿用此前已冻结的真实实验，原 15 件输入合计 1,605,515 字节。原始文本 token、像素、PCM、视频帧、权重、Tensor 和数据库仍留在私有运行目录；本包只保存其身份与公开观察。

| 适配器 | 固定 forward 能力 | 单次完整过程的逻辑输出 |
|---|---|---:|
| 文本 | 前缀初始化实际 HCSN state，16 次 byte readout，15 次将自己的 byte 回灌推进 | 16 B |
| 图像 | 实际图像 encoder → HCSN final state → 一次 learned image decoder，随后 terminal | 3,136 B |
| 语音 | 实际 PCM encoder → 最后有效帧 HCSN cache → 一次 waveform decoder，随后 terminal | 16,384 B |
| 视频 | 固定 primary seed 2993、validation 选中 step 400；4 个过去帧初始化 patch state，4 次预测、3 次自己的预测回灌 | 49,152 B |

总输出 68,688 B 指返回 Tensor 的逻辑字节数，不是 SQLite、压缩文件或序列化字节。原已发布的质量结果完全保留：尤其语音的静音/均值基线问题以及视频 MLP 的较低误差和较快训练均未因本功能成功而改变。

## 实际费用和准入

每次实际 neural root 进入计算前，独立 hook 都检查当前 controller 与该 round 的全部模型 ticket 已 pending、四轴预算已扣、epoch 一致。Linear 与时间事件 hook 独立累计前三物理轴，第四轴按真实 committed emission 测量。控制器的管理准入另计，不冒充模型计算。

| 路径 | Dense MAC | Neural root calls | 时间事件 | 新逻辑输出 B | Owner admissions |
|---|---:|---:|---:|---:|---:|
| 一个完整适配器组合 | 4,726,272 | 28 | 619 | 68,688 | 78 |
| 崩溃前缀，progress=(4,2,2,4) | 3,673,600 | 10 | 477 | 44,098 | 17 |
| 新进程剩余部分 | 1,052,672 | 18 | 142 | 24,590 | 61 个新增，最终 78 |
| 源模型直接参考 + 正常执行 + 崩溃/恢复，共三条完整物理路径 | 14,178,816 | 84 | 1,857 | 206,064 | 两个部署 owner 分别记账 |

一个部署 owner 承担 setup、32 round 和 close，共 34 个 batch、78 次准入，低于原 quota 80。源模型直接参考属于资格实验的额外实际计算，没有混入某个部署 owner 的余额。三条路径汇总是整个资格实验的真实成本。

## 提交后崩溃与新进程恢复

预声明故障在 `four-round-03`：原 `complete_batch` 已提交并返回新 frontier，包装器在 `JointForward` 接到返回之前保存观察并执行 `os._exit(73)`。此时数据库已是 round 4 / progress=(4,2,2,4)，本地控制器仍是 round 3，pending 仍存在；没有另写 Tensor snapshot 代替数据库。

父进程、崩溃进程和恢复进程是三个不同 PID。恢复目录中的五份原始输入——文本、图像、语音 PCM、语音有效长度、视频 context——均实际缺失。恢复 worker 保留原权重/配置，raw loader 的尝试、返回和拒绝计数全部为零。controller 加四个模型的 epoch 同时从 0 变为 1，包含已经 terminal 的图像和语音；原费用与已提交进度不回退。

正常执行对直接源模型的各项最大绝对差均为 **0**，原容差门仍为 1e-6。正常与恢复的四种模型 payload、模型内 RNG、pending 和历史输出逐位相同。控制器比较采用明确的语义投影，排除计时/序列化观察，未宣称整个控制器字节相同。全部原计时仍在结果中。

文本与视频的两个 committed outbox 分别读两次；首次 ack 为 true，重复 ack 为 false。12,289 B 本地重放不产生新的 neural work、准入或预算扣减，也不算新输出。数据库回收的序列化存储另量。这里没有外部接收方确认，因此 `external_delivery_acknowledged=false`，不能扩大为外部 exactly-once delivery。

## 所有资格及原始失败

19 个固定拒绝均实际通过，包括重复 setup/batch/operation、缺成员、错误绑定、绕过联合接口的单成员操作、六 ticket、错 controller 顺序、预算超额、缺 required video、旧 epoch、terminal 继续推进和重复 close。每例核对拒绝前后真实账本和模型计数不变。7 条逐阶段 fsync 的 partial 与最终原件一致。

故障子进程的 exit 73 是原协议事件。其 `SOURCE_AFTER` 和正常返回的 entry receipt 应缺失，不能补造。原 `CRASH_BOUNDARY`、当时 live context 及两个子进程日志全部保留。

生命周期读取曾有一次独立元数据错误：读取器假设 release receipt 含 `session_id`，实际字段不含，产生 `KeyError`。旧读取器、失败 status/stderr 和修订原因均保留于 `metadata_failure_history_v1/`；修正按官方实际 endpoint/kernel/lease 绑定核验，session 通过 execution/observation/submit 链比较。此次修正没有重复科学、分配或释放。

## 真实资源与收取

唯一科学启动耗时 **17.741063392 秒**；实际 affinity 为 `[0]`，Torch threads=2、interop=1。科学入口及子进程继承逐进程 AS 2 GiB，内部期限 180 秒，科学树期限 240 秒。平台合同没有提供 aggregate cgroup；本次 cgroup 观察也返回 `unexpected cgroup path`。因此只成立逐进程地址空间限制，**没有建立整棵进程树的 2 GiB 内存上限**。

subreaper 在任何 artifact/hash I/O 之前确认整树静止。正式 tomas 私有合同完成 `COLLECTED`，我方租约已释放；runtime、kernel 和 release submit counters 都为 1。安全的 [PUBLIC_LIFECYCLE_V1.json](review/PUBLIC_LIFECYCLE_V1.json) 只发布观察和原件 hash，原始 lease key、token 与内部 provider 地址不入本包。

独立读取核验了 48 件 packet source、40 件冻结科学源和 15 件输入身份。公开 ZIP 的 75 个成员全部重新核 CRC/字节；两个私有 ZIP 仅独立核原压缩文件 SHA 与中央目录，未解压或加载 Tensor，其成员 CRC 是 operator 已完成的检查。原包大小及 SHA 全保留于审计报告。

## 源码、重现和下一阶段

`actual_colab_v1/sources/` 保存完整运行时仓库树的一份快照，其中的 40 项科学 freeze、pinned HCSN、四适配器、owner、资格入口与运输源码逐字不变。`PUBLIC_SOURCE_INDEX.json` 把原公开 ZIP 成员映射到本包路径；`metadata/` 保存原 candidate、source locations、prepare、路由元信息与修订来源。展开代码、恢复私有输入和正式执行仍须沿原 RUN_FREEZE 与资源合同；本发布操作不启动模型。

当前关闭的是四个真实过程共同计费、同事务提交及指定崩溃点恢复这一功能缺口。H36 NDU 调度、持久 TAIL 行为及非零风险的联合 law 验证属于分别冻结的后续实验；自然语义效用校准、同 context 配对数据、端到端训练以及 HCSN 相对强基线的优势仍不能由本结果推出。
