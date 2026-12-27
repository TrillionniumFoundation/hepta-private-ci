# 真实研究 Encoder 的来源恢复与受管运行失败原件

**已找回真实 Qwen 研究源码、原始资产 pin、历史执行和冷恢复证据；本轮尚未恢复可运行的预训练 checkpoint，也没有执行新的模型 forward。** 受管 Colab 任务在单文件资源检查中拒绝，随后完整收集并释放；Kaggle 的另一份计划在调度前因 transport 状态不可用而拒绝。失败原件、完整程序和费用相关计数都在这里保存，不能以 Agentd fixture encoder 的合同测试代替这些缺失条件。

## 三种特征协议不可互换

| 来源 | 实际或拟定输入 / 输出 | 当前能证明什么 |
|---|---|---|
| 历史 `research/cell-real-encoder-continuity-20261208-043f`，commit `d6536c7976af2e99c4bd4483892f4f8d64e7ae39` | 固定 Qwen3-0.6B；software-view canonical prompt，chat template，最多 512 token；最后 prompt token 的 1024D FP32 hidden state，不归一化 | 原两次模型 forward 与独立进程冷恢复的数值连续性；不是新用户或新任务效用。 |
| 已冻结的旧 Circuit encoder `41e31e90…` | 6 × 512 = 3072D normalized Q24 特征 | 旧 recorded-feature 及 CellHead / Circuit 回放；这批没有找回其可执行 encoder producer。 |
| 本次冻结恢复程序 V1 / V2 | 独立 canonical ObjectiveFunction JSON fixture，经明示可逆 byte→Q24 输入，再由文本 backend 解码；拟输出 1024D L2 float64 归一化、最近偶数 Q24 | 输入合同的本地拒绝检查及受管资源预检失败。新 tokenizer、模型加载和 forward 均未执行。 |

本次 JSON fixture 为 739 bytes，SHA256 `29ad7919a3edbe50adfe97136ad6231aed90c56b2474beac75f9e68674c44d37`；它不是从真实 Agentd source 授权得到的正文，不是用户 Episode。其新 profile 与 Rust 后继 typed JSON 接口可以逐字节对齐，但这里没有运行原生 `SharedEncoderOwnerV1`，没有把 Python 函数称为已有生产 driver。

## 原始来源与当前资产存在性

历史代码基于 `bd2442cc15755eb5c79178181706693a638e3a9d`，原 archive 为 953,306 bytes，SHA256 `c9f6fe82d19ef357801cda2c13d2dfaa7c2af44c133ed991edbf7d2019806cd4`。原容器超过仓库 512,000-byte blob 上限，因此按完整逻辑成员无损重封装为 native-binary 与 source-evidence 两个 tar.xz，未切分任何文件字节、未改变门限。172 份成员的完整 payload 与基本 metadata 已逐项复核相等；原容器 SHA 保留，压缩后的容器字节并不相同。`historical_encoder/LOSSLESS_REPACK_MANIFEST.json` 给出每一成员的身份、原/新容器 SHA；原容器另留历史原件。逐文件解包清单、已核 hash 的 ROG source / readout checkpoint 和原资产清单亦在 `historical_encoder/`。

原 Qwen revision 固定为 `c1899de289a04d12100db370d81485cdf75e47ca`。权重文件 1,503,300,328 bytes，SHA256 `f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b`；九个文件总计 1,519,207,673 bytes。历史 source 还引用了 Smol，但本次恢复程序只恢复实际使用的 Qwen，不重搬另一个模型。

ROG 原 source 和小型读出 checkpoint 仍存在并重新核过 SHA；原清单对应的大模型资产当前缺失。ROG / desktop 的已知默认 cache 与旧专用目录、以及 ai395 / pocket4 / x230 的已知精确 revision 路径只做有界存在性检查，未找到可复用的完整权重。没有全 home 扫描，没有读取其他任务数据，没有在这些查询中导入模型或触发下载，也没有访问 Mac。

## 本次受管 Colab 请求的实际结果

冻结 V1 source 为 14,704 bytes，SHA256 `19333cc251a29784295e6d81dd770b02e206b30455f9158c9df6318d2c6ac360`。它检查当前 RLIMIT_FSIZE 和磁盘，严格核九个资产 hash；仅在资源允许时才使用任务私有依赖和模型目录，最多执行一次新 profile fixture forward。程序不调整资源限制，不切片权重，不使用 CPU fallback。

请求 `hepta-objective-qwen-profile-4379-v1` 使用既有 HeptaRuntime Colab / tomas / T4 合同。第一次 execute 返回 `RECONCILIATION_REQUIRED / ALLOCATION_NOT_CONFIRMED`，不能把 CLI exit 0 当作模型成功。随后只 inspect 同一 request，确认原 runtime ownership；按现有 CLI 源码合同只继续尚未开始的 bind / submit / run 阶段。原 runtime、kernel、任务 submit 和最终 release 各一次，没有重放未知效果或改账号。

最终任务看到 RLIMIT_FSIZE soft=hard=33,554,432 bytes，而目标权重超过此界限；磁盘空闲 120,838,152,192 bytes。它在 0.002714249 秒预检后拒绝：**0 下载、0 依赖安装、0 模型加载、0 forward**。T4 被分配并不等于 GPU 执行过模型。`collected_v1/RESULT.json` 是原始结果；5,908-byte 原 archive SHA256 为 `8b93b14a0c870247a7367413d6c5fd2c4c48802b85b7ef5f346973ce3edd23cb`。收集及 runtime 释放均得到确认。

## 另一 provider 的计划失败

V2 source 为 14,762 bytes，SHA256 `c54d373604826204a32099143c24ca7225d9cff973e3b41bb53173876e990a86`。它把模型 / 依赖放入正常临时目录，输出仅保留小证据；数学、输入和资源检查不变，没有调整 RLIMIT。

Kaggle / tomas / T4 请求 `hepta-objective-qwen-kaggle-4379-v2` 在 2026-12-10 06:39:43 UTC 的 plan 返回 `NO_READY_ACCOUNT`，具体 blocker 为 `TRANSPORT_ERROR`；即便额度观察值为 108,000 秒，submission_ready 仍为 false。没有可执行计划，也没有 compute dispatch。这不是第二次模型实验。

## 当前恢复边界

HeptaRuntime 的现有 plan 明示支持 Kaggle `--model-source` / `--dataset-source`；Colab 路由不接受这类显式挂载引用。官方 Kaggle 文档也描述了模型挂载机制。但可读目录中的真实模型字节仍需匹配固定 revision / SHA；型号名字或相同维度不足以证明身份。当前没有用猜测 ID、替代权重或调整资源限制使任务表面成功。

后续若已有受管资产可用，必须先固定其真实来源、读取精确资产并核 hash，使用新且明示的输入 / 输出 profile，并在真正的 source 授权和 owner 调用下执行。此前本轮新增用户样本、训练步数、真实新模型 forward、纯 BC 全路径和任务收益计数均保持为零。

`runtime_receipts/` 保存 current help、冻结 / evaluate / plan / execute / inspect / 同 request 合法续进 / collect 原件及三个 Linux cache 查询；`source/` 保存两个完整冻结程序。`SOURCE_AND_RESULT_PINS.json` 给出关键来源与明确结果，`PACKAGE_MANIFEST.json` 逐文件绑定整个资格包。
