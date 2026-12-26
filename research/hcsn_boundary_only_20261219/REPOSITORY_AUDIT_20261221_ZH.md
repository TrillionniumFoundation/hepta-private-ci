# HCSN 仓库进度复核：清单、数值语义与产品连接

日期：2026-12-21，America/New_York。

## 1. 固定版本与覆盖范围

主干固定为 `7e6060e2290d126527565933ba74a50836990ed0`，研究基线固定为 `1c6cff91e84bbedfe46fdd40d5addf84b62e4e03`。本轮没有合并主干、删除分支、改变生产部署或修改 Rust 产品代码。

清单刷新使用研究基线保存的完整读取记录 `audit/main_source_inventory.json.gz`，逐项比较当前 Git tree 的路径、mode 和 blob 身份；重新读取、重算全部新增及变化的 blob。历史基准读取没有在本轮重复执行。脚本与结果分别为 [refresh_inventory_delta.py](audit/refresh_inventory_delta.py) 和 [MAIN_REFRESH_7e6060e.json](audit/MAIN_REFRESH_7e6060e.json)。

| 清单项目 | 固定主干观测 |
| --- | ---: |
| Git blobs | 12,636 |
| 可识别文本文件 | 12,390 |
| 文本行数 | 3,489,434 |
| 总字节 | 176,529,072 |
| 与历史清单路径、mode、blob 完全相同 | 12,577 |
| 新增并重新读取 | 41 |
| 修改并重新读取 | 18 |
| 删除 | 0 |
| 本次对象读取或身份核对错误 | 0 |
| 重复内容组 / 额外路径 | 141 / 220 |

这是一份全仓元数据清点及变化字节验证，**不是本轮逐行审完 349 万行代码，也不是全仓安全保证**。语义审查集中在神经模型、Cell population、Sequence Reader、授权执行、恢复接口及相关测试。重复字节可能属于测试夹具、接口或布局要求，不能仅据此删除。

主干中 `codex-rs` 占 10,416 个 blob，另有 qualification 689、tools 489、docs 244、scripts 191、`.github` 159、sdk 118、apps 93。研究原型与产品运行链分布在不同位置，不能用某个目录存在或某个同名模块推断整条路线已经完成。

## 2. 本次主干增量的实质进展

主干确实新增了库级的固定 Cell 集合、授权 Q24 序列执行、完整数值回执及 Cell 提交/恢复连接。下表位置均指上述固定主干，而非研究工作区当前文件。

| 模块 | 已实现 | 不应外推的能力 |
| --- | --- | --- |
| `hepta-neuron/src/cell_population.rs` | 完整定义集合固定，共同 agent/run/principal、唯一 Cell，逐 Cell 推理与 journal 恢复 | 不是三细胞耦合 QVI 求解或自主模型采纳 |
| `cell_population_staged.rs` | prepare/admit/dispatch 分阶段，快照、版本、时间与 deadline 检查 | 实际时钟与跨进程恢复所有权仍需宿主 |
| `bin/hepta-cell-population/` | 独立本地 Q24 affine 参考消费者，完整版本、CAS、请求固定、旧版本保留 | 不是库级 Cell journal 的产品宿主，不实现 QVI 或学习规则 |
| `hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs` | 已准备 Cell 经实际 Reader 数值执行，生成并保存新回执 | 不是直接接入研究版解析边界模型 |
| `sequence_reader_host_v2.rs` | 异步 V2 授权、执行端消费、双日志核对与不确定恢复约束 | 不替代真实 issuer、普通请求生命周期及预算结算 |

可复核入口：[cell_population.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-neuron/src/cell_population.rs#L54)、[staged](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-neuron/src/cell_population_staged.rs#L87)、[bridge](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs#L66)、[Host V2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-infer-worker-host/src/sequence_reader_host_v2.rs#L142)。

CLI 明示 `native-q24-affine-reference.v1`、`grants_authority:false`。它的 IdentityEncoder 复制 Q24 输入，各 head 为 affine 计算。测试中的 `perc/mem/pred/ctrl/verify/act/learn` 是 Cell 名称，不足以证明七类细胞已经具备相应的记忆、预测或学习机制。

## 3. 必须区分的三个数值模型

### 3.1 研究三细胞模型

`qvi_dynamic_v1/` 使用局部条件冻结的 QVI 根、有限概率/年龄状态和受约束的边界通信，并实现前向、JVP 与 VJP。局部静态根嵌入设计的动态系统，不等于求解任意快速反馈下的联合非平稳 QVI。

事件监督闭式辨识进一步限定已知拓扑、已知初始状态、已知其他物理量及五个未知参数。既有无噪声结果与本轮噪声修复实验都必须保留这些条件。

### 3.2 主干 HCSNQ001

主干 `hepta-neuron/src/hcsn_qvi.rs` 本次未变化，仍是 research-only 的 8 Cell、166 参数、1526 字节模型，包含 40 个活跃状态和 8 个年龄状态。实际边界更新为

\[
\text{target}=\text{LOW}+\text{SPAN}\,\sigma(\text{value}),\qquad
\text{velocity}=\text{RELAXATION}(\text{target}-\text{boundary}).
\]

这里是 sigmoid/relaxation 边界，不是研究版的隐式解析根。有限网格上端外流另行记账；该文件没有赋予激活、发布或选择权限。另一个 `HCSNPD01` profile 也不能互换。

直接证据：[hcsn_qvi.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-neuron/src/hcsn_qvi.rs#L262)。文件名含 `qvi` 不是模型等价证明。

### 3.3 新 Sequence Reader

新接入的数值核调用既有 `evaluate_sequence_heads_v3`，使用 Q24 query/key/value/local 参数、mask 与坐标，输出标量。Cell readout 将该标量写入指定的一个 drive 坐标，其他 drive 与 prediction 坐标为零。

投影拥有独立 head/manifest/runtime 身份，并在新回执生成前执行，是真实数值链路，但不是三细胞耦合边界网络。runtime profile 明示 `sequence-v3-q24-i64-i128`、`scalar,score-only,no-encoder,no-gpu`、`vector-cap=512`。

来源：[Reader provider](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-infer-worker-host/src/sequence_reader_provider_v1.rs#L250)、[Cell readout](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-infer-worker-host/src/cell_sequence_reader_v1.rs#L276)、[runtime](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-infer-worker-host/src/sequence_reader_runtime_v1.rs#L53)。

## 4. 输入、执行与恢复的功能边界

`HCSQ0001` 保存序列 identity、expiry、形状、Q24 数值、mask 及空间/时间坐标，并在解码后核对完整序列身份。它适配已准入特征，不是图像/音频 encoder；512 是完整向量项数上限，不是任意长多模态序列能力。实现不靠静默截断或池化伪装兼容。

Cell input identity 与来源绑定、来源 tokenizer/normalizer 与模型 tokenizer/preprocessor 分开记录。模型加载器读取并解析同一份有界字节，runtime 绑定实际 Linux 可执行映像。这些有利于复现，但身份一致不替代真实来源 owner、当前 lease、模型数值资格或采纳决策。

V2 获取端返回未消费的授权，由执行端核验和消费；数值回执仍为 `AuthorityPosture::DENY_ALL`。新 Host 依赖已经分配的普通请求，不自行 submit/reserve/assign/settle。源码和定向 Agentd 调用点审查没有建立普通产品路径已经调用此新 Host 的证据。

attempt 文件、control WAL、worker metrics WAL、Cell journal 分别存在。`ReconcileOnly` 保留不确定执行的协调责任，不自动重跑。Cell 提交后，普通 inference 请求结束及 reservation 结算仍需外层处理；`UnmeasuredQueueCost` 也不能算作零排队成本。

这些是功能和集成边界审查，不包含攻击复现或漏洞利用工作。

## 5. HIA 进度不能与 Rust 链路混算

已有 `hia_monotone_v1/NATIVE_PROTOCOL_ZH.md` 记录独立的 HIA 功能资格：其 baseline/candidate 使用同一生成工件，允许 unchanged，没有性能提升或生产 slot adoption 主张。本轮没有将该历史资格重记成新执行。

本轮重新读取的安装 profile 见 [HIA_PROFILE_OBSERVATION_20261221.json](audit/HIA_PROFILE_OBSERVATION_20261221.json)。它是受限 Linux x86-64 scalar direct backend，integer/bool ABI，不包含已声明的 HCSN 浮点/exp/tensor/GPU 路径。新 Rust Reader runtime 的映像绑定不构成 HIA 候选加载、native 数值资格或生产采纳。

因此当前应称为：**主干已具备固定 Cell 集合管理，以及授权 Q24 序列推理进入 Cell 日志的库级集成；研究三细胞 QVI、HIA 数值执行与生产采纳尚未由这批主干增量连接。**

## 6. 仍需闭合的产品接口

| 接口 | 当前缺口 | 可验收交付 |
| --- | --- | --- |
| 研究模型 → backend | 现有 Reader 与三细胞模型数值语义不同 | 唯一 profile、参数布局、更新/输出语义、与冻结参考的误差核对 |
| 真实输入 → prepared Cell | 现有 bridge 接收已准备数据 | 真实 source owner、encoder、RunStart/cohort 与 Cell/Circuit 准入调用链 |
| 普通 Agentd → Host → 结算 | Host 只接入已 Assigned 的请求 | 正常成功、失败、不确定状态的实际调用、终结与 reservation 结算 |
| 生产 issuer → V2 获取 | 协议/客户端有实现，审阅测试使用 fixture | 部署中的 issuer、配置和真实 policy/source owner 集成验证 |
| 多日志 → 跨进程恢复 | 没有跨所有存储的原子提交 | 文件映射、独占运行、持久化、时钟与真实进程重启恢复验证 |
| 候选/HIA → 完整 cohort | 集合版本固定不等于候选采纳 | 完整资格、旧 run 保留、新 run 选择、slot adoption 连接 |
| 模态与批处理 → 吞吐收益 | 当前 head 为单项，参考 encoder 复制输入 | 真正模态 encoder、多 Cell workload、完整成本与强基线测量 |

## 7. 测试和性能证据的范围

审阅测试覆盖固定 cohort、旧请求保留旧版本、混合版本拒绝、授权等待取消后的恢复、真实 Reader 输出、日志/数值不一致时拒绝恢复成功等行为。它们是实质测试代码，不应忽略；但本轮环境无 `cargo`/`just`，**没有重跑 Rust 测试或完整 CI**。

CLI Python 测试设计上使用独立子进程覆盖本地 store；Reader/bridge 的部分 cold 测试则是同一测试进程 drop 后重新打开对象。不能将后一种测试写成生产 issuer、程序映像升级及完整 Cell owner 已通过跨进程部署验收。

局部 latency、一次 RSS、payload 字节数和 worker 字段不等于完整端到端成本。缺失测量由 `measurements_mask` 区分，不以默认零替代未知。授权等待、排队、构建、失败与恢复仍需纳入最终成本。

研究层本轮新增的噪声推导和实验有独立协议、源码身份、失败保留及计时，不将其成功外推为这些产品接口已闭合。数学可行性见 [THEORY_AND_SCOPE_20261221_ZH.md](THEORY_AND_SCOPE_20261221_ZH.md)。
