# 发布前 main 一次读回

报告生成：2026-12-27 18:17:05 UTC。用户时区 America/New_York。

**Hepta main 已新增完整 direct-stem 构造器、消费者及三档功能资格回执；此前 f28e1197“只有 upstream、没有 program/资格制品”的判断必须更新。Trillionnium-Chain main 没有变化。新增 Hepta 工作仍是数值事件骨干候选，没有关闭生产 provider、owner/CAS 或 PoUW。**

## 1. 本轮固定 HEAD

| 仓库 | 本轮 main HEAD | Tree | 提交 UTC |
| --- | --- | --- | --- |
| hepta-private-ci | `5e69c9d713231f8183bcbe9a71bac6103880fcf4` | `4d78c211552513a567c9c60e68584c6d02c7c996` | 2026-12-27T18:08:16Z |
| Trillionnium-Chain | `660e56ddb933c9a30740599d86ea932d07dc6f5e` | `2cf04cbc100c84c59eb8c834532816dcbf116673` | 2026-12-24T11:46:56Z |

每个 main 的 branch API 仅读取一次；后续全部使用完整 SHA，没有持续轮询追 HEAD。Chain 与指定已审基线逐字相同，因此本轮没有 Chain main 增量；这不否定其他研究分支的单独发布。

Hepta 从 `f28e1197b52d6351b4fd90cd3e5409912c761b93` 到本次 head，compare 为 ahead 12 / behind 0，merge-base 等于 f28e1197，共 **46 个变更路径**。所有变化均位于 `research/hcsn_foundation_20261227/` 与 `tools/hcsn/direct_stem_20261227/`，没有原生生产 runtime 或依赖文件变化。完整路径/增删行及读取文件 Git blob 保存在配套 JSON。

来源：[固定 compare](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/f28e1197b52d6351b4fd90cd3e5409912c761b93...5e69c9d713231f8183bcbe9a71bac6103880fcf4)、[Chain 固定提交](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e)。

## 2. Direct-stem 的程序和报告缺口现已补齐

新 tree 有实际 `program.py`、`consumer.py`、资格器/冻结协议/独立数值参考、CPU 构造回执、三份完整规模资格 JSON、manifest/report 压缩包和真实小型 head patch JSON/NPZ。不能继续沿用旧快照的“只有上游副本”状态。

构造器采用 DCT 正交基、固定排列和缩放、解析偏置以及输入左逆坐标探针，显式生成完整 F32 权重。源码不导入 Torch，不调用模型前向或优化器；消费者通过 meta 布局后在 CPU 分配并完整填值，核对 source/config/layout/count 和 RNG 状态。它复用既有 RSI 的两状态 boundary/ready 事件架构，与过去的已训练 RSI 模型、四坐标 x/v/b 数值场均为不同制品。

| 档位 | 实际参数 | 参数张量 | NPY 物理字节 | 归档功能门 | 单列 CPU/GPU 诊断 |
| --- | ---: | ---: | ---: | ---: | --- |
| 0.1B | 100,824,092 | 208 | 403,322,992 | 18/18 | 通过 |
| 0.5B | 503,687,196 | 256 | 2,014,812,272 | 18/18 | 通过 |
| 1B | 996,692,508 | 320 | 3,986,869,360 | 18/18 | 通过 |

我解析了三份完整资格 JSON，独立核对每个记录的 shape 乘积、numel 累加与公式 `4LD(D+1)+61D+28`，均与构造及加载计数相同；三份 JSON 的实际 UTF-8 SHA256 也均匹配已发布索引。这是归档一致性核对，**本轮没有重新分配或执行三个大模型**。

多 GB 基座 NPY 与原始 GPU 输出 NPZ 按报告保存在 Pocket4 `/home/alex/hcsn_direct_c7da57679085/`。本轮读取其路径、摘要和构造/加载回执，没有远端下载或重哈希实际大数组。Git 发布了程序和可核对的证据，不等于本次又独立复验了远端全部物理文件。

来源：[构造器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e69c9d713231f8183bcbe9a71bac6103880fcf4/tools/hcsn/direct_stem_20261227/program.py)、[消费者](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e69c9d713231f8183bcbe9a71bac6103880fcf4/tools/hcsn/direct_stem_20261227/consumer.py)、[构造回执](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e69c9d713231f8183bcbe9a71bac6103880fcf4/research/hcsn_foundation_20261227/direct_stem/construction_receipt.json)、[0.1B](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e69c9d713231f8183bcbe9a71bac6103880fcf4/research/hcsn_foundation_20261227/direct_stem/remote_evidence/qualification/0.1B_cuda.json)、[0.5B](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e69c9d713231f8183bcbe9a71bac6103880fcf4/research/hcsn_foundation_20261227/direct_stem/remote_evidence/qualification/0.5B_cuda.json)、[1B](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e69c9d713231f8183bcbe9a71bac6103880fcf4/research/hcsn_foundation_20261227/direct_stem/remote_evidence/qualification/1B_cuda.json)。

## 3. 功能资格的准确含义

冻结输入是 **4×6×32** 的有界无量纲数值序列，七个四维 head 是明确坐标探针。原始报告包含每个 Linear 路径消费、有限数值范围、独立小块 RK4 参考、并行/顺序/逐事件一致性、因果性、历史作用、有限锚点头编辑及默认初态冷加载/回滚重放。

CPU/GPU 最大差依次为 **7.45058e-7、1.01328e-6、2.38419e-6**。三档报告均明确 `semantic_quality_claim=false`、`NDU_quality_claim=false`、`calibration_claim=false`、`production_admission=false`。

ACT 头声明新键增量为 .03125，实际 GPU 全消费者增量分别为 .031251251698、.031249165535、.031250417233；有限旧锚点保护和回滚不自动涵盖所有旧任务或在途生产会话。参数规模和完整 GEMM 消费也不代表同数量独立知识，32 维输入、规则赋权与坐标探针尚未建立语言/多模态语义能力。

三档外部资格进程墙钟为 10.6724、26.1070、52.5767 秒，CPU 为 75.2950、166.4891、282.3144 秒。它们是归档的具体运行段成本，不能用作全研究费用、同质量训练优势或扫描加速比。来源：[冻结协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e69c9d713231f8183bcbe9a71bac6103880fcf4/tools/hcsn/direct_stem_20261227/qualification_protocol.json)、[外部进程记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e69c9d713231f8183bcbe9a71bac6103880fcf4/research/hcsn_foundation_20261227/direct_stem/remote_evidence/qualification/full_scale_execution.json)。

## 4. v1 勘误与 v2 失败保留分开记录

三档 GPU 历史运行仍绑定 v1 `9f30703313a5e8f9f50860792524c18e8f3fc642`，qualifier SHA256 为 `0551583b17a38c0348f281666d39126972b577301c2b0b0df7fd48d326c33075`。当前 v2 qualifier 为 `b441e4694b039f1a382c34c55cb661222c758b3019b1e3bfd4b8a7188558341b`，两者不能混报。

v1 的勘误保留了三点：CPU/GPU 比较不参与顶层 18 个功能 gate；异常时可能没有落盘已累积数组；微型历史 fixture 曾临时随机初始化 Linear 再清零。三份已经完成的 GPU 记录均保存 raw、功能门通过且单列诊断通过，因此不能反过来把这三次历史执行判失败。

当前 v2 增加统一失败收尾、严格 JSON 非有限值标签以及逐阶段 raw 收集。归档包含 **12 项 recorder 测试通过**，以及实际 CPU smoke 成功和“完成真实 CPU 前向后注入 RuntimeError”的失败报告。该失败报告保持 `status=failed, passed=false`，保留 traceback 和十个已有 raw arrays 的元数据/远端摘要。没有把失败翻成通过，也没有把历史三档 GPU 重标为 v2 新运行。本轮核对了当前 qualifier 的 catch/finalize 控制路径和这些原始记录，没有重新执行测试或下载对应 NPZ。

来源：[v1 勘误](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e69c9d713231f8183bcbe9a71bac6103880fcf4/research/hcsn_foundation_20261227/DIRECT_STEM_QUALIFICATION_V1_ERRATA.md)、[v2 说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e69c9d713231f8183bcbe9a71bac6103880fcf4/research/hcsn_foundation_20261227/direct_stem/FAILURE_RECORDING_V2.md)、[实际集成回执](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e69c9d713231f8183bcbe9a71bac6103880fcf4/research/hcsn_foundation_20261227/direct_stem/reporting_v2/integration_result.json)、[保留的注入失败](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e69c9d713231f8183bcbe9a71bac6103880fcf4/research/hcsn_foundation_20261227/direct_stem/reporting_v2/injected_failure.json)。

## 5. 生产 provider、owner 与 PoUW 结论不变

Hepta 这 46 项改动没有修改生产 provider、owner、CAS、journal 或启动组合路径；新报告本身也明确不宣称 production admission。Chain main 没有任何变化。因此，这次增量支持把“直接赋权事件骨干的程序、构造回执和有限功能资格”更新为已发布，**不支持把普通用户 agent 轨迹到信用分配、真实任务收益、候选采用、owner/generation fencing 和冷下一次使用的完整生产链路标成闭合**。

真实语义输入、持久记忆、长期任务保持、独立全费用 NDU/PoUW、跨用户并发净收益与整条 HIA 执行仍需各自证据。当前 README/ARCHITECTURE 自身也保留这些限制。来源：[当前 README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e69c9d713231f8183bcbe9a71bac6103880fcf4/research/hcsn_foundation_20261227/README.md)、[当前架构](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e69c9d713231f8183bcbe9a71bac6103880fcf4/research/hcsn_foundation_20261227/ARCHITECTURE.md)。

本轮没有修改分支、运行大模型、改 slot 或 push。HEAD 只读一次；报告固定于上述两个 SHA，不代表对之后变化的持续监测。
