# HCSN 默认入口与工程集成审计

**结论：已有真实的源码、构建和可选运行时集成；默认 HCSN 训练／预测链尚未成立。** 不能把全仓描述成“只有 research 脚本”，也不能把可调用接口和 CI 配置写成默认产品已启用。 本报告只读核查源码调用关系，没有启动训练、构建、CI 或云任务。

## 1. 精确源码身份与覆盖方式

| 范围 | Commit | Tree | tracked paths |
|---|---|---|---:|
| 本次主线基准 | `e76b324a27d8fdb4a3aeddbf2794123c860c48d5` | `7ecfd2d62f36f8d3427bf72b3a8a125069b993b1` | 12,548 |
| 独立最新研究快照 | `1936e7e39c4f7ad82e2cb064086b5a04b290747d` | `d27ce57f72962403126aad261ebdc4f487347a4e` | 13,348 |
| 本轮新算子参考快照 | `a5967415f7ed2a08f9cbaffa9750a9f372bf5180` | `edaf228955eca666f003b724ff181ea428c47723` | 不作为主线基准 |

日期标签沿用用户时区 2026-12-13；机器证据另记实际 UTC 观察时间。 两份 checkout 都可能稀疏；使用 `git ls-tree -r` 取得完整 tracked inventory， 再用 `git show <commit>:<path>` 读取入口、依赖、配置、分派和对应测试。 完整路径清单的 SHA256、39 份关键文件的 Git blob／SHA256 及调用链见
[integration_audit_evidence.json](integration_audit_evidence.json)。
这是完整路径枚举和选定调用链审查，不是声称逐行读完 12,548 个文件。 文本搜索用于定位；默认状态的结论来自构造器和条件分支，不来自“搜索无命中”。

## 2. 已经进入主线构建的内容

[Cargo workspace][workspace] 有 190 个成员，包含 `hepta-neuron`、`hepta-agentd`、
`hepta-automation`；没有设置 `default-members`。Agentd 将 Neuron 列为正常依赖。
[Neuron lib][neuron-lib] 无 HCSN 专用 feature 门控地编译／导出下列实现：

| 主线源码 | 实际职责 | 能证明什么 |
|---|---|---|
| `hcsn_pen_phase.rs` | HCSNPD01，24 个 cell，8 个二维点，10 类 logits | 有固定格式的原生 CPU 数值推理 |
| `hcsn_qvi.rs` | HCSNQ001，166 参数，8 cell 的 Euler/FIFO 群体模型 | 有独立 research-only CPU 推理模块 |
| `hcsn_shadow_readout.rs` | 七特征 streaming ridge head 的只读资格检查 | 有冻结特征／读出合同，不负责生成特征 |
| `continuous_time.rs` | 时钟、区间计划、checkpoint 提交合同 | 有时间语义；源码明确它不是数值 kernel |

[BUILD.bazel][neuron-build] 也登记 Pen 与 QVI fixture 输入。
“进入编译图”不意味着 CLI 每次运行都会实例化这些模型，更不意味着它们是同一数学网络。
特别是 [Pen predict][pen] 使用固定阈值 `free >= 0.5`、解析命中时刻和复位；
不能据其存在宣称所有主线神经元都已采用本轮连续双贴合边界动力学。
[QVI][qvi] 明确排除 HCSNPD01 兼容及 activation；[shadow readout][readout] 排除 feature generation。

## 3. 默认 CLI 与 Agentd：接到了哪里，停在哪里

根 [justfile][just] 的 `codex`／`exec` 运行 `cargo run --bin codex`；
`hepta` 与 `codex` 共享 [main_impl.rs][cli]。
无子命令分支进入 `run_interactive_tui`，`exec` 分支进入 `codex_exec::run_main`；
`hepta serve-ui` 则经显式 gateway 分支。这里没有把“仓库 README”当作训练入口。

沿独立 Agentd 二进制追查，得到以下正向调用链：

| 顺序 | 源码位置与动作 | 条件／边界 |
|---|---|---|
| 1 | [main.rs][agent-main]：构造 `AgentdConfig::from_process_environment`，处理显式参数，调用 `run` | 当前参数表没有安装 Pen runtime 的分支 |
| 2 | [config.rs][config]：构造器将 `shared_terminal_bootstrap` 设为 `None` | 默认不挂载；不是未知布尔值 |
| 3 | 同文件 `with_shared_terminal_runtime` | 调用方必须先提供匹配的 Intuition owner 和 bootstrap |
| 4 | [runtime.rs][runtime]：`if let Some(owner)` 才 spawn `shared-terminal-owner` | 条件挂载是真实运行时代码 |
| 5 | [shared_terminal_runtime.rs][terminal]：处理 `LoadPenPhase / PredictPenPhase` | 需要该 actor 已挂载且接收请求 |
| 6 | [shared_terminal_pen_runtime.rs][pen-runtime] → [hcsn_pen_model.rs][pen-model] | 验证现有 artifact／Replay 绑定，调用实际 `model.predict(points)` |

[运行时测试][pen-tests] 使用真实 owner task 和签名 registry 文件驱动上述预测，
因此该边界超过“声明一个 struct”或完全 mock 的层次。
但测试 fixture 主动装配 owner／bootstrap，不证明默认二进制或线上部署已经这样装配。
本次没有读取安装主机的产品配置、CURRENT 选择或线上请求日志，因此不判断其外部部署状态。

## 4. 训练与发布：接口存在，默认闭环证据不足

[HcsnTaskFlowDriver][taskflow] 定义 `hcsn.training.start / cancel`，
由 `AuthorizedEffectDriver::dispatch` 调用调用方提供的 `HcsnSupervisor::exchange`。
该模块注释与实现均表明：它管理任务身份／回执，不持有 tensor graph，也不发布或采用候选。

追到 [TaskFlow integration test][taskflow-test]，其 supervisor 是明确标注的
`FixtureSupervisor` 测试替身；它验证真实 DB／authority 边界，但没有在此训练网络。
生产 [automation_effect_host.rs][effect-host] 构造的是 `HttpProviderEffectAdapter`
和 `HttpAuthorizedEffectDriver`，由显式 host 文件提供配置；这是通用 effect 通道。
本次没有把这个 HTTP 通道推断成已部署、注册且自动运行的 HCSN supervisor。

[prepare_hcsn_publication_v1][candidate] 是另一个真实的候选校验接口：
它检查训练绑定、字节、manifest、lineage，并要求 `TaskLossBackpropagation` 及完整梯度计数。
这是“某个 BP 训练产物如何准备发布”的合同，不是训练器，不是接受任意权重编辑器的证明。
只有把真实 worker、终态回执、候选校验、注册和运行时消费者贯通，才能主张该训练闭环已集成。

本轮变量投影的发布资格另需明确。[候选实现][candidate] 实际强制 `gradient_parameters == expected.trainable_parameters`，并要求 BP rule、完整 cell 覆盖和既定 steps；[现有测试][candidate-tests] 将 40 个声明参数的梯度覆盖改为 39 后要求拒绝。如果 admitted 集合包括 11 个上游自由参数和 6 个 ridge 头权重，仅有 11 个真实上游梯度就不满足该门，不能把精确求解伪记为头参数 BP。另一方面，此接口只是预先绑定一个整数，没有枚举张量或定义解析派生头是否属于独立可训练参数，因此不能断言所有变量投影方案必被拒。本轮脚本没有产生 handoff/binding，未取得旧发布资格。合理后续是版本化的混合训练合同，分别绑定独立优化参数与解析头、目标和 lambda、头驻点残差、上游梯度覆盖及 solver/源码身份；当前保护门保持不变。机器证据的 `candidate_contract_followup` 记录本次追加复核身份。

研究训练则确有具体路径：[run_fits.py][fits] 启动 [training.py][training]，
后者执行 `make_model → Adam → loss.backward → optimizer.step`。
最新快照的 `bench/run.py` 也有独立 NumPy 梯度及 Adam 更新。
这些源码有明确运行入口；本审计没有重跑其历史科学实验，也不保证所有旧依赖当前开箱可用。

## 5. 默认 CI 已覆盖工程路径，不等于自动跑研究训练

[blocking-ci.yml][blocking] 在 PR 和 main push 触发；
其 native job 调用 `hepta_ci_dependencies.py --run`，该 [dependency planner][ci-deps]
按精确 base／tested 图选择 owner 和 reverse consumer，再生成
`just test --locked [-p ... | --workspace]`；根 justfile 最终进入 Cargo nextest。
HCSN 模块和 crate tests 属于这条 Rust 工程测试路径。

[scope selector][ci-scope] 对未知 research／tools 输入采取完整 native／repo fallback，
因此不能说这些路径“完全不触发 CI”；fallback 也不等于执行其中每个 Python 训练脚本。
[converged-learning workflow][learning-ci] 明确列出 Neuron／artifact 等包测试，
但自身为 `workflow_call / workflow_dispatch`，不应当作额外常驻训练任务。
`automation-taskflow-focused.yml` 的 push 仅限其指定工作分支，另可手动触发。
本次只证明配置与代码关联，没有查询某次 Actions 的实际成功回执。

## 6. 最新研究分支增加了可选 Encoder，仍须区别默认产品

最新快照在 [hcsn_rollover.rs][rollover] 实现 `SharedEncoderDriver for RolloverEncoder`，
并由 Neuron lib 导出；这是 crate 内的真实可选数值驱动。
[example][rollover-example] 显式加载摘要钉住的 encoder/head，构造
`MultimodalStemProjectionV1 → SharedEncoderOwnerV1 → encode_for_cells → head.predict`。
同一编码结果可以给两个消费者；该构造有对应 Rust tests 和独立回放说明。
[runtime README][rollover-runtime] 明确其由调用方选择、未注册成默认 backend。

对 15 份实际入口／配置／workflow 逐一比较 Git blob，最新快照与主线相同；
新增 driver／example 与这些入口之间的区别已记入机器证据。
不能仅凭 `SharedEncoderDriver` 实现就推出所有模态已自动采用它，
也不能把文档中的回放统计算成本次新执行的 CI 或线上结果。

## 7. 本轮新算子与下一步集成缺口

参考快照的 [native_contact][contact] 使用独立 `rustc main.rs` 入口；
其 PyTorch process bridge 为 CPU FP64 一阶导数参考，tensor 版为另一个显式 Python API。
这些新文件没有改变已审的 CLI、Agentd bootstrap 或训练 driver 装配。
已有 CPU 研究验证的效力，应依据相应科研 receipt；它与默认产品接入分别判定。

| 仍需闭合的具体边界 | 可复核的完成证据 |
|---|---|
| 新模型族与 PD01／QVI／Rollover 的关系 | 固定 schema、状态、数值域、时间语义及兼容／不兼容边界 |
| 默认或显式产品消费者的装配 | 一个实际入口选择该 driver，并穿过 owner 到真实输出的集成测试 |
| HCSN 训练 worker 到候选的装配 | 真实训练终态／产物进入候选校验，再由实际消费者读取；不能用 fixture 替代 |
| 效果与资源收益 | 同一实际装配链上的质量、耗时、内存及必要的任务基线 |

自动进化、持久任务、artifact owner 和 CI 的工程代码可复用；
这些基础设施成熟度不能代替神经模型的表示能力、可训练性或大规模收益证据。
本次交付的是上述边界的源码证据；没有更改默认配置、现有源码或候选选择。

## 源码链接

[workspace]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/Cargo.toml
[neuron-lib]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/lib.rs
[neuron-build]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/BUILD.bazel
[pen]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs
[qvi]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/hcsn_qvi.rs
[readout]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/hcsn_shadow_readout.rs
[just]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/justfile
[cli]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/cli/src/main_impl.rs
[agent-main]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/main.rs
[config]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/config.rs
[runtime]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/runtime.rs
[terminal]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs
[pen-runtime]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/shared_terminal_pen_runtime.rs
[pen-model]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/hcsn_pen_model.rs
[pen-tests]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/hcsn_pen_runtime_tests.rs
[taskflow]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-automation/src/hcsn_taskflow.rs
[taskflow-test]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-automation/tests/hcsn_taskflow.rs
[effect-host]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/automation_effect_host.rs
[candidate]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs
[candidate-tests]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-learning-artifacts/src/hcsn_candidate_tests.rs
[fits]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/tools/hcsn/unified_cell_r12_20261031/run_fits.py
[training]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/tools/hcsn/unified_cell_r12_20261031/training.py
[blocking]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/.github/workflows/blocking-ci.yml
[ci-deps]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/scripts/hepta_ci_dependencies.py
[ci-scope]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/scripts/hepta_ci_scope.py
[learning-ci]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/.github/workflows/hepta-converged-learning.yml
[rollover]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/codex-rs/hepta-neuron/src/hcsn_rollover.rs
[rollover-example]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/codex-rs/hepta-neuron/examples/hcsn_rollover.rs
[rollover-runtime]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/experiments/hcsn_rollover_flow/runtime/README.md
[contact]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a5967415f7ed2a08f9cbaffa9750a9f372bf5180/tools/hcsn/native_contact_20261213/README.md
