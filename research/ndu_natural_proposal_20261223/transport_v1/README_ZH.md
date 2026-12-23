# 新 proposal 的私有运行与原件收取契约

本目录是新的运输候选，入口调用 `proposal_worker.run`。原始三臂 worker、已完成结果、旧 `transport_v2` 均未编辑。本目录尚未启动新数值资格或训练，不能将标准库契约测试解释为新科学资格。

## 两种明确模式

`qualify-only` 只接收 `natural-bank.zip`，绑定原始 295 文件 bank、原始完整初始化、已独审的实际 Torch 环境与新的完整生产者源。它使用 `QualificationStore`，由新 worker 完成原始初始律和固定的新 loss 数值资格，不提交优化器更新。

`capability-train` 接收排序后的两个私有输入：`loss-qualification.json` 和 `natural-bank.zip`。前者最多 16,384 字节，必须是 root 在完整收取资格原件、保全双副本及新独立审计通过之后生成的 `natural-proposal-loss-admission-v1` 派生准入原件。它引用完整资格 ZIP、完整独审原件和独审源码的 SHA，绑定当前生产者源、数值协议、原始 core、真实环境、bank 和初值，并声明 30 件原件及日志已完整保全。生产者验证这些关系与固定资格项数；没有把派生收据称为 native 回执，也不重新执行资格。训练模式使用固定字节分区的 `Store`。

配置明确使用 `natural-proposal-private600-execution-v1`，不把新模式改写为旧 `train` 来调用旧合同。`original_scientific_run_function_unchanged` 为 false；继承不变的是原 21 份 core 及其中的 actual generator。

## 源身份与边界

`IMPLEMENTATION_SOURCE_MANIFEST.json` 的原始 SHA 为 `52b121eb7d8b556dbd6a6c9a1af296f8376caedaddc53f0d7ad2cb534fc36f0e`。它绑定 13 份数值、约束、资格器、协议和接口文件，未绑定 root 的 worker、Store 或原父协议。构建器完整嵌入这份原清单与 13 份原件，再由独立的 `PROPOSAL_SOURCE_MANIFEST.json` 完整绑定额外的 worker、Store 和父协议。此完整清单须在各科学源码定稿后冻结。

执行闭包预计 47 份文件：原 core 21、core 环境清单 1、原 core 快照 1、新 adapter 6、原实现组件 13、原组件清单 1、worker/Store 2、父协议 1、完整生产者清单 1。构建器和收取 gate 留在执行闭包之外。全部闭包与 JSON envelope 各不超过 512 KiB，原生入口不超过 256 KiB，文件数不超过 48。

`build_cloud_candidate.py` 只读源码、公开的真实环境小清单和私有声明；训练构建还读取 16 KiB 内的准入原件。它不打开 bank 载荷，不导入科学模块，不实例化 provider，不创建远端请求。公开源码的 0644 权限与私有输入必须 0600 的规则分别检查，均要求无符号链接、单硬链接、严格长度上限和读取前后身份不变。

## 原生资源与完整原件

资源仍为 `private-ml-cpu600-as16g-art96m-v1`：600 秒外层、576 秒协作截止、CPU soft/hard 550/560 秒、AS 16 GiB、单文件 4 MiB、NOFILE 64、CORE 0、nice 至少 15、单 CPU affinity。未声称 cgroup 或聚合配额。源执行前核实际 native attestation 与真实 rlimit、PID、Python、输入和七个单线程环境变量。原资源守卫的资源语义保持不变；唯一输入变化是显式的一文件或两文件名单及总量。

输出仍为 24 个最多 4 MiB 的真实流式 ZIP_STORED 分卷、volume index、transport status、两份 native 自动 attestation，再加完整 provider stdout/stderr，共 30 件。普通 collect 前必须检查 native 已停止、完整 after attestation、每件大小和 SHA、全 ZIP CRC、完整源/bank/环境/私有输入的前后身份、全部原文件清单，以及含原日志的总量不超过 96 MiB。完成两份持久全 SHA 副本后才可 collect/release。

`identity_before.json` 保留完整初始快照；`identity_checks.json` 保留原始 before/after、各自规范 JSON SHA、逐项观察和失败信息。快照字段是 `source_files`、`bank_files`、`entry_source`、`core_manifest_sha256`、`environment`、`private_inputs`、`proposal_source_manifest_sha256`。`verification.json` 明确记录新 worker、模式、源和实际计数；累计 `RUSAGE_SELF` 记为 `process_CPU_seconds`，未伪称净科学 CPU。

缺卷、状态未知、容量或身份失败时保留 owned runtime 和现有前缀，不截断、不删除、不补跑科学。完整的科学负结果或完整失败包仍可在同一原件 gate 和双副本条件成立后收取。`ARTIFACT_MANIFEST.json` 继续使用原通用文件清单 schema，这不表示旧三臂科学日程或旧完整审计已执行。

## 标准库检查记录

首次 15 项检查中，合成输入文件以默认 0644 创建，被既有私有输入读取守卫正确拒绝；该失败的 stdout、stderr 和源码绑定回执完整保留在 `evidence/offline_first`。只修合成 fixture 为 0600 后 15 项通过。随后新增公开源码读取上限/符号链接/权限边界测试，最终 16 项通过，原件在 `evidence/offline_source_guard`。这些检查未导入 NumPy、Torch、SciPy 或 mpmath，未执行任何科学计算或 provider 操作。

资格项数接口与所有新 schema、容量、输入及声明槽位在 `TRANSPORT_CONTRACT.json` 中逐项列明。实际 entry、config、build receipt、完整生产者清单和独审 reader 均须公开冻结并获得具体请求 GO 后才可派发。
