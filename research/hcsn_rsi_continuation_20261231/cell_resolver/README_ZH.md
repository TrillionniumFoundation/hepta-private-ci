# 持久化 Cell 历史动作接入权重编辑 resolver

## 本次发布行为

Cell 的某次历史动作需要与当时的目标、有效组合权重、generation 和 eligibility 精确对应。新的 `CellPlasticityActionV1` 从原来的活跃 owner 读取这组信息，并把历史动作的身份与最新共享 head 区分开。resolver 每次准入都重新读原 owner；仅复制结构体不能获得修改权限。

`CellOwnerJournalV1::witnessed_plasticity_action` 检查原日志与独立 witness、历史和当前 definition/frontier/epoch 的一致性，以及父代分裂后的 fence。`PlasticityDynamicOwnerEvidenceResolverV1::new_with_cell_history` 把该动作接到现有 NDU、artifact、broadcast 和 parameter-signal 检查。新的 Cell 路径允许同一谱系继续处理后续动作，同时保留被选择的旧动作；它拒绝把最新共享 head 替换成原 NDU action subject。

本次发布 9 个生产源码文件：6 个 Neuron 文件与 3 个 resolver 文件。源码来自 base `305348a50f1679a5c3e1c618a7143ae3824d9773` 上的冻结资格快照。逐文件摘要见 [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json)。

## 实际验证范围

- Neuron 的 `just test -p codex-hepta-neuron --lib --offline --test-threads=1 -E test(cell_journal)`：113 项通过，283 项未选入此次执行。
- 独立 resolver 资格 workspace 使用 11 个实际 Linux Hepta 依赖库，并编译原生产 resolver 源码。包含这 9 个文件相关的 7 项测试全部通过。
- 更大的冻结快照还通过 6 项 Cell JSON/descriptor/bootstrap 分支测试，整次日志为 13/13。本次没有发布那 6 个后续接入文件，因此不能把 13 项都计作本次 main 接入完成。
- 资格路径执行了 `just fmt` 和 scoped `just fix`，编译后源码身份保持。所用 reduced workspace manifest 和重新生成的 offline lock 属于测试夹具，不替代完整 Agentd workspace。
- [QUALIFICATION.json](QUALIFICATION.json) 保存原始日志的 SHA256、这 7 项测试的原始名称、实际范围与保留失败说明。完整私有执行包已另行持久保存。

## 继续接入的边界

生产进程 JSON 入口仍使用既有 Sparse 路径；本次提供可由宿主明确调用的 typed Cell 构造器。完整 ProcessBootstrap loader、owner source selector、Agentd main/runtime 的编译接入仍在推进。

只有真实 Sparse checkpoint 及明确的 typed wrapper 支持这条 eligibility 路径。Temporal、ProgramCell 和未知 kernel 不会被转换成伪造的 Sparse eligibility。测试中的 NDU 结果是夹具，未被当作真实环境收益，也未触发生产模型采用、设备动作或自主 RSI 升级。
