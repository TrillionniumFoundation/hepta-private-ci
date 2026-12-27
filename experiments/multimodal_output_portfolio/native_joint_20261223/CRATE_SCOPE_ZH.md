# 全仓路径范围与 49 个 Hepta crate 入口审计

日期：2026-12-27。固定基线：`4da5a690c24b92d3ff7d073cd14516bea6ac1036`。

**本轮完成的是全树路径库存、源码身份复核、已有 49 个入口审计的有条件复用，以及 NDU/Bellman/Neuron/Intelligence 四个 crate 关键路径的深入审查。** 这些层次不等同于全仓逐行语义审查，也不构成全仓测试通过或四模态模型已经训练完成的声明。机器可读范围证据见 [AUDIT_SCOPE.json](AUDIT_SCOPE.json)。

## 1. 全树与本地物化范围

输入 `main_tree.json` 与本地 Git 对基线执行 `git ls-tree -rz` 得到的全部 `mode/type/OID/path` 逐项一致，共 **21,077 个叶子条目**，全部是 Git blob。其中 20,982 项为普通文件模式、94 项为可执行文件模式，1 项为符号链接模式。Git 中符号链接也是 blob，本报告将其计为一个路径，不追踪链接目标增加计数。

原本地工作树实际物化 **18,469 项**，缺失 **2,608 项**。这里的“物化”只表示对应基线路径有文件或符号链接，不表示逐行读过、内容与基线相同、成功编译或执行。候选实现和其他新增文件不加入基线分母；缺失也不代表这些文件不存在于 Git。

| 顶层范围 | 基线叶子 | 本地物化 | 未物化 |
|---|---:|---:|---:|
| (root files) | 33 | 33 | 0 |
| .cargo | 1 | 1 | 0 |
| .codex | 18 | 17 | 1 |
| .devcontainer | 11 | 0 | 11 |
| .g1 | 6 | 0 | 6 |
| .github | 159 | 159 | 0 |
| .vscode | 3 | 0 | 3 |
| apps | 93 | 0 | 93 |
| bazel | 18 | 18 | 0 |
| codex-cli | 7 | 0 | 7 |
| codex-rs | 10423 | 10423 | 0 |
| docs | 244 | 244 | 0 |
| evidence | 16 | 0 | 16 |
| experiments | 89 | 57 | 32 |
| external | 2 | 0 | 2 |
| patches | 28 | 28 | 0 |
| qa | 31 | 0 | 31 |
| qualification | 683 | 14 | 669 |
| research | 7694 | 7205 | 489 |
| scratch | 1 | 0 | 1 |
| scripts | 191 | 191 | 0 |
| sdk | 118 | 1 | 117 |
| third_party | 15 | 10 | 5 |
| tools | 1193 | 68 | 1125 |

`codex-rs` 的 10,423 项和 `docs` 的 244 项均已物化；这保证关键源码和模块登记可用，不保证它们全部已被语义审完。未物化主要集中在 tools、qualification、research、sdk 及 apps；不能把这些路径库存冒充各领域实现审查。

以上数量来自原工作树 `/home/agent/hepta_ndu_84ab/repo` 在执行环境离线前实际返回的统计。环境随后被新实例替换，本文件保留原观察及分组计数，没有将其他 host 的完整 checkout 改记为原环境物化率。未保留逐条缺失路径清单；不可变全树仍可由基线 Git 对象重新枚举。

## 2. 源码身份及已有审计复用

已有逐 crate 报告是已发布的 [CRATE_PROGRESS_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6e802aa9b714ecb400f4489b619693816728859d/research/ndu_portfolio_20261226/CRATE_PROGRESS_ZH.md)。它实际审阅的源码基线是 `26eb2d635916be55600fdd1c47cc4d07d24e2805`，覆盖 Cargo、公开 lib/main 入口、相关模块登记及关键产品消费方，没有宣称运行全仓测试。本轮将该报告本地副本与发布提交中的 Git 对象逐字节比较，完全一致；报告为 76,931 字节，SHA-256：

`d674d121c52f17783e39481e814716ddfc50cb1b94ea1ee58c1df6e62304428d`。

对旧审计基线与本轮基线的 `codex-rs/hepta-` 前缀逐项比较，均有 **1,824 个叶子**，全部 `mode/type/OID/path` 相同。按 Git traversal 顺序将每条编码为 `mode type oid\tpath\n`，UTF-8 字节的 SHA-256 均为：

`1b1eb0723a41fe3b14527ee4f3898ce6c1f8bbcc724d017f6a428f5dab633f93`。

因此可以复用既有入口审计对相同源码的公开职责判断，同时把本轮新增实现与旧基线能力分开记录。该结论不自动覆盖发生变化的其他目录、外部依赖、部署配置、硬件环境或历史报告可能遗漏的问题。

49 个顶层 crate 的 **49 份 Cargo、49 份 lib.rs 和 4 份 main.rs，共 102 个入口文件全部物化**。已按当前字节计算 Git blob SHA 并与基线比较：99 个相同，3 个因本轮候选修改而不同，分别为 Bellman 的 lib.rs、NDU 的 Cargo.toml 和 lib.rs。它们不会改变“两个不可变基线之间源码相同”的事实。Cargo 中额外具名 binary 的存在也不代表本轮逐个执行或审阅其全部实现。

### 后续主干观察

本轮主审代理另从 GitHub 比较元数据核对 `4da5a690… → c56c787266bb3f56fc28bab0330014bd4688e9c8`：前进 1 个提交、变化 27 个文件，全部在 `research/wsp_continuation_20261226_29b5/`，没有 codex-rs 源码变化。范围作者实际读过保存的比较响应中的路径、状态和 blob SHA；该提交不在范围作者当时的本地对象库。

随后主审代理报告 `c56c787… → c1024d731ec166ea1ba421d9ef15415785da47c6` 的 GitHub 元数据比较：前进 5 个提交，变化在 WSP research 和 tools/hcsn 研究路径，没有 codex-rs 变化。后一个观察来自同轮主审代理，不宣称范围作者重新物化或运行这些研究。比较来源 URL 及观察来源分别写入 JSON。

这些增量支持本轮观察时的 Rust 源身份延续性；**21,077 的完整盘点分母仍固定在 4da5 基线**，没有把后来研究文件或候选代码混入该分母。新的研究算法、HIA 结果与 HCSN 方法进度应另读对应结果，不因文件变更清单而视作本轮重新运行通过。

## 3. 本轮四个关键 crate 的源级审查

| crate | 直接审阅的关键路径 | 审查重点与边界 |
|---|---|---|
| hepta-ndu | recursive、preference、conditional_moments、covariance、feedback_generation、modality_portfolio、generation_rollout、group | 递归效用、偏好/生成状态、预算与执行握手；不是一般 NDU 端到端训练器的完整证明 |
| hepta-bellman-operator | lib、joint_world_model、joint_entropic、joint_action_table、work_control | 联合律、续期值、完整声明动作集与计算预算；本轮另审新增有限时域规划及 sharp-TV 实现 |
| hepta-neuron | shared_encoder、multimodal_stem、hcsn_qvi、continuous_time | 共享 feature、Q24 模态输入、时间状态及固定模型；不能替代 raw media encoder/decoder |
| hepta-intelligence | pipeline_v3、canonical_continuation、ndu_snapshot、capability_snapshot、ndu_stochastic_admission | 同一快照、组合估值、暂停后重验证与资格边界；不是已部署全模态生成闭环 |

这里的深入审查指关键语义与调用路径，不表示逐行审完四个 crate 的全部文件。集成、测试和实验结果分别见 [INTEGRATION_ZH.md](INTEGRATION_ZH.md)、[THEORY_ZH.md](THEORY_ZH.md)、[BLOCKERS_ZH.md](BLOCKERS_ZH.md) 及实验结果文件；本范围清单不为它们追加未发生的测试、部署或总体最优性声明。

## 4. 全部 49 个顶层 crate 简表

以下是既有入口审计的压缩索引，同时按本轮固定基线的 [CARGO_BINDINGS.json](../../../docs/modules/CARGO_BINDINGS.json) 和 [MODULES.json](../../../docs/modules/MODULES.json) 复核模块归属。crate 名链接到 Cargo，L/M 分别链接到 lib.rs/main.rs。链接是当前树的便捷入口；职责描述的来源基线与复用前提见第 2 节，不能推断所有 host 默认激活。

“module”采用 Cargo 包所有者登记，48/49 有对应登记；`hepta-compiled-use` 在本基线未绑定。MODULES 的直接 root/evidence 映射另存 JSON：六个已有 Cargo 所有者的包没有直接 root/evidence 链接，不能因此判断为没有模块归属。本轮候选对登记的后续修改不回填为基线事实。

### 学习生成（13 个）

| crate / 入口 | Cargo module | 公开职责 | 对 NDU 多过程方案的作用 |
|---|---|---|---|
| [hepta-bellman-operator](../../../codex-rs/hepta-bellman-operator/Cargo.toml) · [L](../../../codex-rs/hepta-bellman-operator/src/lib.rs) | learning.operator | 有限 world model、联合转移律、entropic 估值 | 有限状态/动作 Bellman 基准与求解核心 |
| [hepta-compact-engine](../../../codex-rs/hepta-compact-engine/Cargo.toml) · [L](../../../codex-rs/hepta-compact-engine/src/lib.rs) | compact.engine | 带保留条件与损失报告的 checkpoint | 长轨迹压缩、有限记忆和重放接口 |
| [hepta-compiled-use](../../../codex-rs/hepta-compiled-use/Cargo.toml) · [L](../../../codex-rs/hepta-compiled-use/src/lib.rs) | 未绑定（基线） | 五类 UI action 的 ABI、proposal 与队列 | 分离建议和执行；不执行 OS/browser 调用 |
| [hepta-context-compiler](../../../codex-rs/hepta-context-compiler/Cargo.toml) · [L](../../../codex-rs/hepta-context-compiler/src/lib.rs) | context.compiler | 上下文编译、序列化及 delivery ports | 组织目标/记忆/预算条件；不是媒体 encoder |
| [hepta-infer-core](../../../codex-rs/hepta-infer-core/Cargo.toml) · [L](../../../codex-rs/hepta-infer-core/src/lib.rs) | inference.control | request/reservation ledger、模型和 feature 身份 | 共享表示、批处理和资源归属；不执行模型 |
| [hepta-intelligence](../../../codex-rs/hepta-intelligence/Cargo.toml) · [L](../../../codex-rs/hepta-intelligence/src/lib.rs) | intelligence.control | 目标/估值/候选/上下文及 shadow pipeline 组合 | 同一快照下决策与独立 outcome 的编排 |
| [hepta-intelligence-eval](../../../codex-rs/hepta-intelligence-eval/Cargo.toml) · [L](../../../codex-rs/hepta-intelligence-eval/src/lib.rs) | learning.eval | OPE、区间、holdout 与资格评估 | 候选收益与不确定性；不自动 promotion |
| [hepta-intuition](../../../codex-rs/hepta-intuition/Cargo.toml) · [L](../../../codex-rs/hepta-intuition/src/lib.rs) | intuition.policy | 有界候选、校准、OOD 和慢路径/弃权 | 低成本策略近似及必要时回退求解 |
| [hepta-ndu](../../../codex-rs/hepta-ndu/Cargo.toml) · [L](../../../codex-rs/hepta-ndu/src/lib.rs) | utility.ndu | 可行性、递归效用、条件矩、feedback 与 group | 全局 utility 及偏好/生成过程核心接口 |
| [hepta-neuron](../../../codex-rs/hepta-neuron/Cargo.toml) · [L](../../../codex-rs/hepta-neuron/src/lib.rs) | neuron.runtime | 共享 encoder 契约、Q24 stem、cell/时间状态和 QVI | 共享表示、动态状态及局部 head |
| [hepta-objective](../../../codex-rs/hepta-objective/Cargo.toml) · [L](../../../codex-rs/hepta-objective/src/lib.rs) | objective.compiler | 目标、风险/资源约束和可行性编译 | 固定控制集合及外部收益语义 |
| [hepta-plasticity](../../../codex-rs/hepta-plasticity/Cargo.toml) · [L](../../../codex-rs/hepta-plasticity/src/lib.rs) | learning.plasticity | 参数/拓扑候选、registry 与 structural canary | 学习候选和回退治理；不是反传训练器 |
| [hepta-prompt-optimizer](../../../codex-rs/hepta-prompt-optimizer/Cargo.toml) · [L](../../../codex-rs/hepta-prompt-optimizer/src/lib.rs) | prompt.optimizer | prompt/factor 优化及 shadow resource portfolio | 有限干预和相关资源组合的对照基线 |

### 运行治理（10 个）

| crate / 入口 | Cargo module | 公开职责 | 对 NDU 多过程方案的作用 |
|---|---|---|---|
| [hepta-authbus](../../../codex-rs/hepta-authbus/Cargo.toml) · [L](../../../codex-rs/hepta-authbus/src/lib.rs) | auth.authbus | 既有 admission、quota、replay 与 settlement 接口 | 固定资源和输出的权限可行域 |
| [hepta-authbus-p1-3-qualification](../../../codex-rs/hepta-authbus-p1-3-qualification/Cargo.toml) · [L](../../../codex-rs/hepta-authbus-p1-3-qualification/src/lib.rs) | auth.authbus | 封闭负例集合及资格报告 | 回归既有 admission 边界，不承担学习 |
| [hepta-automation](../../../codex-rs/hepta-automation/Cargo.toml) · [L](../../../codex-rs/hepta-automation/src/lib.rs) | automation.taskflow | 持久任务、scheduler、lease 与 TaskFlow | 承接作业恢复、取消和完成状态 |
| [hepta-control-plane](../../../codex-rs/hepta-control-plane/Cargo.toml) · [L](../../../codex-rs/hepta-control-plane/src/lib.rs) | control.runtime | 快照、advisory planner、器官图和拓扑类型 | 资源/动作可行域与状态组合 |
| [hepta-evidence](../../../codex-rs/hepta-evidence/Cargo.toml) · [L](../../../codex-rs/hepta-evidence/src/lib.rs) | kernel.evidence | receipt、尝试、uncertainty 与恢复记录 | 独立 outcome、成本和终态事实 |
| [hepta-fleet](../../../codex-rs/hepta-fleet/Cargo.toml) · [L](../../../codex-rs/hepta-fleet/src/lib.rs) | runtime.fleet | host/release 生命周期、容量与 lease registry | 计算资源、故障域和模型发布归属 |
| [hepta-operations](../../../codex-rs/hepta-operations/Cargo.toml) · [L](../../../codex-rs/hepta-operations/src/lib.rs) | kernel.operations | 持久 intent/outbox、dedupe 与 reconciliation | 归属真实 effect 及未知结果 |
| [hepta-operator-acceptance](../../../codex-rs/hepta-operator-acceptance/Cargo.toml) · [L](../../../codex-rs/hepta-operator-acceptance/src/lib.rs) · [M](../../../codex-rs/hepta-operator-acceptance/src/main.rs) | learning.operator | 验收、seal、G5 与 target-host lifecycle CLI | 独立验收材料和资源证据；不是训练器 |
| [hepta-shadow-qualification](../../../codex-rs/hepta-shadow-qualification/Cargo.toml) · [L](../../../codex-rs/hepta-shadow-qualification/src/lib.rs) | learning.eval | 冻结 oracle、驱动和 terminal seal harness | 可复核实验；dev 依赖不是生产接线 |
| [hepta-supervisor](../../../codex-rs/hepta-supervisor/Cargo.toml) · [L](../../../codex-rs/hepta-supervisor/src/lib.rs) · [M](../../../codex-rs/hepta-supervisor/src/main.rs) | runtime.supervisor | daemon、进程世代、deadline 与 writer 恢复 | 训练/推理 owner 的生命周期管理 |

### 存储协议（17 个）

| crate / 入口 | Cargo module | 公开职责 | 对 NDU 多过程方案的作用 |
|---|---|---|---|
| [hepta-agent-protocol](../../../codex-rs/hepta-agent-protocol/Cargo.toml) · [L](../../../codex-rs/hepta-agent-protocol/src/lib.rs) | runtime.agentd | 控制 DTO、能力协商及 run/cancel/context/evidence 协议 | 关联 NDU 决策的目标、版本和终态 |
| [hepta-cognitive-read](../../../codex-rs/hepta-cognitive-read/Cargo.toml) · [L](../../../codex-rs/hepta-cognitive-read/src/lib.rs) | cognitive.read | 快照读取、重验证与只读适配 | 保持估值和执行使用同一记忆版本 |
| [hepta-cognitive-store](../../../codex-rs/hepta-cognitive-store/Cargo.toml) · [L](../../../codex-rs/hepta-cognitive-store/src/lib.rs) | cognitive.store | 持久事实、修正、撤回、snapshot paging | 保存可重放状态及来源 |
| [hepta-cognitive-types](../../../codex-rs/hepta-cognitive-types/Cargo.toml) · [L](../../../codex-rs/hepta-cognitive-types/src/lib.rs) | cognitive.types | 记忆记录、快照与有界程序类型 | 统一记忆身份及可观察接口 |
| [hepta-contracts](../../../codex-rs/hepta-contracts/Cargo.toml) · [L](../../../codex-rs/hepta-contracts/src/lib.rs) | kernel.authority | 身份、权限、resource lease 与 quota 合同 | 固定调用、预算和输出 effect 的边界 |
| [hepta-kg](../../../codex-rs/hepta-kg/Cargo.toml) · [L](../../../codex-rs/hepta-kg/src/lib.rs) | knowledge.graph | 关系投影、增量更新及 factor projection | 语义约束和模态一致性的结构条件 |
| [hepta-learning-artifacts](../../../codex-rs/hepta-learning-artifacts/Cargo.toml) · [L](../../../codex-rs/hepta-learning-artifacts/src/lib.rs) | learning.artifacts | 不可变 manifest、lineage 和候选协调 | 冻结 encoder/decoder/operator/policy 版本 |
| [hepta-learning-ledger](../../../codex-rs/hepta-learning-ledger/Cargo.toml) · [L](../../../codex-rs/hepta-learning-ledger/src/lib.rs) | learning.ledger | Decision/Outcome/Credit、dataset freeze 与 journal | 关联行为、独立终态及可重放训练集 |
| [hepta-matrix-protocol](../../../codex-rs/hepta-matrix-protocol/Cargo.toml) · [L](../../../codex-rs/hepta-matrix-protocol/src/lib.rs) | channel.matrix | 通道身份、请求、approval 和 outcome DTO | 关联用户输入、输出及终态 |
| [hepta-matrix-store](../../../codex-rs/hepta-matrix-store/Cargo.toml) · [L](../../../codex-rs/hepta-matrix-store/src/lib.rs) | channel.matrix | inbox/outbox、尝试、fence 与恢复 | 区分排队、发送尝试及已观察交付 |
| [hepta-memory](../../../codex-rs/hepta-memory/Cargo.toml) · [L](../../../codex-rs/hepta-memory/src/lib.rs) | cognitive.store | SQLite 事实 owner、检索、KG 与 compaction | 长期状态、输入证据及数据事实底座 |
| [hepta-memory-federation](../../../codex-rs/hepta-memory-federation/Cargo.toml) · [L](../../../codex-rs/hepta-memory-federation/src/lib.rs) | memory.federation | 有范围的共享观察、lease 和取消接口 | 多个过程/Agent 的可撤销共享条件 |
| [hepta-memory-retrieval](../../../codex-rs/hepta-memory-retrieval/Cargo.toml) · [L](../../../codex-rs/hepta-memory-retrieval/src/lib.rs) | memory.retrieval | 检索、候选完整性、settling 和重验证 | 检索条件、成本及 credit 来源 |
| [hepta-paths](../../../codex-rs/hepta-paths/Cargo.toml) · [L](../../../codex-rs/hepta-paths/src/lib.rs) | platform.types | typed state/fleet/agent 路径布局 | 隔离实验、模型与 owner 数据 |
| [hepta-prompt-registry](../../../codex-rs/hepta-prompt-registry/Cargo.toml) · [L](../../../codex-rs/hepta-prompt-registry/src/lib.rs) | prompt.registry | prompt/factor 版本、realization 与 withdrawal | 冻结可比较条件及模型归因 |
| [hepta-types](../../../codex-rs/hepta-types/Cargo.toml) · [L](../../../codex-rs/hepta-types/src/lib.rs) | platform.types | fixed point、有界值、身份与数值误差合同 | 统一概率、成本、权重及数值语义 |
| [hepta-wire](../../../codex-rs/hepta-wire/Cargo.toml) · [L](../../../codex-rs/hepta-wire/src/lib.rs) | platform.wire | 版本协商、schema 与有界流式编码 | 传递状态/决策/receipt，不授予执行权 |

### 产品集成（9 个）

| crate / 入口 | Cargo module | 公开职责 | 对 NDU 多过程方案的作用 |
|---|---|---|---|
| [hepta-agentd](../../../codex-rs/hepta-agentd/Cargo.toml) · [L](../../../codex-rs/hepta-agentd/src/lib.rs) · [M](../../../codex-rs/hepta-agentd/src/main.rs) | runtime.agentd | App Server、控制 socket 与配置后的 owner 组合 | 实际试验宿主及生成请求/终态接线 |
| [hepta-bao-adapter](../../../codex-rs/hepta-bao-adapter/Cargo.toml) · [L](../../../codex-rs/hepta-bao-adapter/src/lib.rs) | secrets.heptabao | 不透明 secret/lease 引用与 final-use host | 复用计算服务与模型 provider 的受控凭证引用 |
| [hepta-codex-adapter](../../../codex-rs/hepta-codex-adapter/Cargo.toml) · [L](../../../codex-rs/hepta-codex-adapter/src/lib.rs) | runtime.codex | 请求、观测、terminal/retry 与 wire 适配 | 绑定实际请求及可辨认终态 |
| [hepta-infer-worker-host](../../../codex-rs/hepta-infer-worker-host/Cargo.toml) · [L](../../../codex-rs/hepta-infer-worker-host/src/lib.rs) | inference.worker | 配置 provider 的 driver、batch 与授权端口 | 实际执行边界及 turn/feature receipt |
| [hepta-inferd](../../../codex-rs/hepta-inferd/Cargo.toml) · [L](../../../codex-rs/hepta-inferd/src/lib.rs) | inference.control | request/worker/reservation 的 dispatch plan | 描述 worker 调度；不是 daemon 执行器 |
| [hepta-matrix-sdk](../../../codex-rs/hepta-matrix-sdk/Cargo.toml) · [L](../../../codex-rs/hepta-matrix-sdk/src/lib.rs) | channel.matrix | 会话、sync、outbox sender 与交付授权 | 交付获准输出并记录通道观察 |
| [hepta-matrixd](../../../codex-rs/hepta-matrixd/Cargo.toml) · [L](../../../codex-rs/hepta-matrixd/src/lib.rs) · [M](../../../codex-rs/hepta-matrixd/src/main.rs) | channel.matrix | SDK/store/Agentd/App Server 的 daemon 组合 | 用户交互及可见输出终态 |
| [hepta-native-gateway](../../../codex-rs/hepta-native-gateway/Cargo.toml) · [L](../../../codex-rs/hepta-native-gateway/src/lib.rs) | runtime.codex | loopback 状态路由与只读产品入口 | 观察研究状态、receipt 和能力边界 |
| [hepta-runtime](../../../codex-rs/hepta-runtime/Cargo.toml) · [L](../../../codex-rs/hepta-runtime/src/lib.rs) | control.runtime | 状态组合、wire、cell migration 与拓扑 owner | 状态观察和受授权拓扑变更 |

## 5. 可复核方式与结论边界

复核两个不可变基线差异不需要运行代码测试：

```bash
git diff --exit-code \
  26eb2d635916be55600fdd1c47cc4d07d24e2805 \
  4da5a690c24b92d3ff7d073cd14516bea6ac1036 \
  -- 'codex-rs/hepta-*'
```

在具有两个提交的仓库中，可按本报告的精确前缀与编码复算 1,824 项身份摘要：

```python
import hashlib
import subprocess

for commit in (
    '26eb2d635916be55600fdd1c47cc4d07d24e2805',
    '4da5a690c24b92d3ff7d073cd14516bea6ac1036',
):
    raw = subprocess.check_output(['git', 'ls-tree', '-rz', commit])
    rows = []
    for entry in raw.split(b'\0'):
        if not entry:
            continue
        header, path = entry.split(b'\t', 1)
        if path.startswith(b'codex-rs/hepta-'):
            rows.append(header + b'\t' + path + b'\n')
    print(commit, len(rows), hashlib.sha256(b''.join(rows)).hexdigest())
```

物化数量依赖报告时的本地工作树；完整 checkout 的缺失数会不同。`AUDIT_SCOPE.json` 保留当时基线、已返回的分组计数、102 个入口的覆盖与差异统计、49 个 crate 的 module 和职责、四个 crate 的关键审阅路径，以及后续主干观察的来源，不伪装成新实例的物化状态。

本范围工作未新增测试，也不把源码库存、已有入口审计和本轮关键路径审阅合成“全仓全部通过”。原始四模态编解码、有效动态控制、真实成本、独立评估及训练/推理联合闭环仍应按各自证据判定。
