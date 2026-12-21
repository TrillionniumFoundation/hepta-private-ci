# A5c 实际执行：temporal 候选进入 Agentd 下一任务

2026-12-21，本切片在 ROG 的完整 `codex-hepta-agentd` 上通过了真实任务消费测试：原 temporal Completed 候选经过持久发布、独立角色选择、实际 activation lease，进入另一个新创建的 AuthBus 任务，生成数值评分并完成原有 policy ledger 的持久提交。坏候选保留 HOLD；已有发布 ACK 不会因为后续资格失败而被隐藏。

实现及测试源已分批推入既有七细胞研究分支，最后一批为 `c97c6fab87a778065302056296ea937f16143046`。这关闭了本切片的“真实 temporal 来源无法接到 Agentd policy 消费接口”缺口。普通 AgentdConfig 的默认部署、独立进程恢复采用、开放任务的泛化效用与 RSI 仍有各自的工作量。

## 1. 实际走过的执行链

测试先固定动作含义、数值 profile、参考动作和评价规则。两个候选接受相反方向的受控 scalar credit，分别留下真实 temporal journal。随后才通过 AuthBus 创建一个新的 holdout 任务，使用原始 capture 和真实发布物进行有限评价。好候选在该任务上纠正父模型的错误，并拒绝固定越界输入；坏候选没有取得 selector 签名。

好候选取得实际 activation lease 后，测试创建第三个 AuthBus 任务，经过来源复核、原任务输入绑定、真实数值 scorer、正常 Generator/Evaluator/Observer 资格、`prepare_v3` 和 `commit_v3`。保存了原始任务、数值 admission、评分、角色声明和持久 decision receipt。候选只替换合同允许的 utility 坐标。

同时覆盖缺失 activation、替换候选顺序、替换 policy profile、换用另一条 temporal 来源以及 admission I/O 期间撤销来源。来源撤销会阻止后续数值入口；已经发生的训练、发布与执行事实保留。完整行为条件见 [CONTRACT_ZH.md](CONTRACT_ZH.md)。该合同的“尚未执行”句子是执行前快照；本文与原始执行记录给出之后的实际状态。

## 2. 测试范围和真实结果

| 验证组 | 通过数 | 原始入口与意义 |
| --- | ---: | --- |
| 新 Agentd 消费集成 | 1 | `temporal_consumer_real_source_hold_and_next_task_policy`；真实 AuthBus、发布、选择、激活、评分和 policy 提交 |
| 相关既有 Agentd 回归 | 2 | 原输入 durable capture/cold readback；原 policy owner 两阶段更新、丢失回复及冷读取不重训 |
| temporal research crate | 22 | 原材料、admission、真实 credit、持久 completion、handoff、publication 和来源拒绝 |
| 本切片合计 | **25** | 针对本切片的测试；不是全仓测试总数，也不与前轮包含的同名测试重复累计 |

所有 Rust 测试通过仓库要求的 `just test` 运行，使用 nextest、`--locked --offline` 和完整真实 Agentd lib。测试期间的隔离资格 overlay 只加入三个既有本地 research crate 作为 dev dependency；没有 stub、同名替身、裁剪后的 Agentd 或 canonical 生产 Cargo 依赖变更。离线 lockfile 解析只增加这三个本地包，没有改变外部依赖版本。

新集成测试自身用时 6.427 秒；约 210.38 秒的外层过程包含编译。两项相关 Agentd 回归的外层过程约 2.277 秒，temporal crate 约 17.82 秒。以上不同层次的时间不可互换为吞吐量或 HIA 加速比。

## 3. 失败记录与最终源码

第一轮资格准备发现缺失的 research crate，未进入测试。补齐固定来源文件并加入准备阶段的存在性检查后，第二轮测试成功。第二轮外层来源检查最初把 nextest 新写出的 JUnit XML 计为输入变化，因而给出失败状态；逐路径复核确认 **11,163 个原有输入文件均未改变，唯一新增文件是测试输出 XML**。原 FAIL 报告、JUnit 和该判断的复核记录同时保留。

之后按仓库顺序完成 `just fix`，再运行 `just fmt`。首次格式化因隔离 checkout 缺失既有 frozen-artifact manifest 而退出；从原 Git 基线恢复 manifest 与其列出的固定来源后，格式化成功，没有绕过格式保护规则。fix/fmt 后没有复测。

最终集成的是 18 个本切片拥有的源文件。测试前后与格式化前后的来源身份、差异和归档均保留；两处无关 clippy 修改没有进入 canonical 本地源，并已在 ROG 原工作树恢复原字节。参见 [LOCAL_SOURCE_INTEGRATION.json](execution_v1/LOCAL_SOURCE_INTEGRATION.json)、[OWNED_FINALIZATION.diff](execution_v1/OWNED_FINALIZATION.diff) 和 [FINALIZATION.json](execution_v1/FINALIZATION.json)。

## 4. 完整证据的无损重建

原始 `EVIDENCE.tar.xz` 为 **2,176,520 bytes**，SHA256 为 `ade0413fdda32fac1f383e90167ddc886879aca07b7d4a7ef29837603f3fdff1`。它包含 291 个记录文件和原 manifest，覆盖失败准备、实际测试、AuthBus 原任务、保留的候选及最终化来源。

仓库以六个不超过 384 KiB 的分片保存原压缩字节，未改变 blob 大小规则。独立物化已逐项验证全部 292 个恢复文件，并另按原 manifest 复核其中 291 个记录；该操作没有重训、调用 native 或重复产品测试。首次物化因输出目录位于受保护来源树内而被工具正确拒绝，原失败日志保留；改用独立 `/tmp` 目录后通过。

```bash
python -B execution_v1/storage_v1/materialize.py --destination /tmp/hepta-a5c-review
```

输出目录必须不存在。包内 `round2/retained/RESULT.json` 是实际集成测试的结果；`round2/JUNIT.original.xml`、`finalization/` 和 `authbus_task/` 保留相应原始事实。分片、原文件身份及物化结果见 `execution_v1/storage_v1/PACKAGE_MANIFEST.json` 与 `STORAGE_RESULT.json`。

## 5. 本结果的准确边界

这是一项隔离开发域的功能资格例。holdout 只有一个新任务，正负 credit 是受控构造；不同角色拥有独立开发密钥，但并非外部科学评价者。Artifact Owner 与 temporal journal 的 close/reopen 在同一测试进程内，不等于新的独立进程 cold adoption。测试使用受控 Artifact/activation 逻辑时钟，AuthBus 与 policy ledger 使用各自原有入口。

`CurrentCellHeadPolicySourceV1` 是受信任宿主扩展接口；其普通 trait 实现本身不授予来源资格。真实适配器委托给从原 Completed journal 和 Artifact Owner 私有构造的来源对象，Agentd 另外检查 selector、activation、任务与 profile。该接口没有自动安装 AgentdConfig 或分派外部效果。

因此，25 项通过支持来源到下一任务 policy 提交的有限实现正确性。它们不能独立证明全 HIA 执行、开放任务净收益、七族全部可塑、自动部署或递归自我改进。下一项采用工作应保留同一来源链，增加独立进程冷读取和实际宿主安装，再以未来任务与总成本决定是否采用。
