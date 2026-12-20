# 第七批全源码审阅：真实文本 Encoder、参数训练、Bellman 与默认策略入口

## 结论和范围

本批在固定提交 `9b849ab60cb26677831b3fcac409317093e9585e`、树 `87bc796d1993c52fb13ebd1a45edd7b0cc446af2` 完成 48 个此前未覆盖路径的全文语义审阅：18,533 行、735,074 字节。继承第六批 302 个同路径、同 Git blob、同字节数的已读文件后，累计为 350 个路径。609 项纯文件身份与覆盖核对全部通过，正常命令终态为 `64cfe5 / exit 0`。这不是全仓完成声明；Hepta 范围仍有 627 个实现候选和 590 个测试／支持文件未全文审阅。

新增文件按原全仓清单分类为 24 个 Rust 实现候选、21 个 qualification 源码、3 个测试／支持文件；其中两个测试在 Hepta Rust 范围。Bellman operator 的 10 个实现文件现已全部覆盖，Objective 的 16 个实现覆盖 8 个，Agentd 的 83 个实现覆盖 50 个。继承已有 infer-core 15/15、infer-worker-host 35/35 和 neuron 51/51 的实现覆盖；这些数字只说明源码阅读范围，不代表相应功能已经部署或测试通过。

核心判断是：仓库有真实、可重载的文本分类头和记忆 Cell 训练实现，有真实的模型参数发布 owner，以及默认拒绝缺失产品配置的 Agentd 策略准入链。它们为用户提出的训练／推理方法提供了可复用的组成部分。但是本批读到的文本 Encoder 并未直接生成 Cell 的初始动态状态，Bellman 实现也没有自动变成全模态随机控制求解器。不能把这些彼此独立的实现合并表述成已经贯通的全模态 NDU 最优组合模型。

本批只做全文源码阅读、静态提案和文件元数据核验。没有 import 仓库代码、AST、Rust 编译／测试、Python 科学运行、H、Colab、Kaggle 或其他云作业；没有更新 Git ref，也没有修改已冻结 Torch 科学包。测试和 runner 的存在在下文均表述为静态证据，不报告未经执行的成绩。

## 1. 真正存在的文本到记忆回答调用链

| 阶段 | 实际实现 | 训练／状态意义 | 本批能够确认的边界 |
|---|---|---|---|
| 文本规范化 | NFKC、casefold、声明的实体／日期槽位处理 | 减少输入形式差异 | 不是声音、图片、视频解码 |
| 共享 Encoder | 固定来源与文件 pin 的 MiniLM ONNX，CPU 推理，最大 128 token，masked mean 与 L2 | 输出 384 维冻结特征 | 基座参数不训练 |
| 路由头 | 平衡 multinomial logistic regression；可拼接字符 2–5 gram TF-IDF | 拟合 operation 分类参数并保存／重载 | 在 6 种操作与 reject 间选择 |
| Cell 地址输入 | 确定性地址特征 | 以实体地址定位已写入关联 | 不是 MiniLM 语义向量 |
| Cell 学习 | NumPy tanh MLP、解析反向传播、Adam、裁剪 | 参数真正发生更新，完整参数和 value catalog 可持久化 | 输出属于显式有限目录，不是开放生成模型 |
| 回答执行 | CLI → Router → MemoryRuntime → 参数 Cell／精确事件源 | 校验来源 cut、版本、lineage；组合有限操作 | apply 的程序集合预先限定 |
| 跨进程组合 | 3 个 loopback HTTP 节点、独立数据库／artifact 文件 | 本地多进程读、重启、协调发布／迁移 | 不等于跨机器一致性或自动全局撤回 |

文本基础可以逐个函数追踪：`MiniLMEncoder.encode` 实际产生语义特征，`Router.fit` 实际拟合分类头，`Router.save/load` 实际保存和读取 NPZ 参数；`memory_cli.py` 的 read 入口实际把分类结果送入 `MemoryRuntime`。但是 `AssociativeCell` 的输入来自地址特征；它的训练标签来自已写入的结构化值。因而“文本 Encoder → 操作路由”和“实体地址 → 已训练 Cell → 目录中的值”是这里的两个实际数据路径。当前代码不能支持“文本 Encoder 输出就是生成过程的初值”这一更强解释。参见 [encoder.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/v6/encoder.py)、[router.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/v6/router.py)、[cells.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/v6/cells.py)、[memory_cli.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/memory_cli.py)。

`train_snapshot` 读取 SQLite 当前 semantic／procedure 行并训练两个 Cell；参数对象和 manifest 经过本地 artifact owner 的持久化与 CAS 后成为当前版本。新建的 MemoryRuntime 会从磁盘重载该版本，而不是依赖训练进程仍保留的数组。参数读仍校验当前 source cut 和 lineage，事件 current/history 使用精确源数据，apply 组合读取并执行固定类型程序。默认 research API 的全零 router digest 仅满足格式，实际 CLI 会绑定选定路由 artifact；不能把默认值当成强路由来源证明。参见 [runtime.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/v6/runtime.py)、[artifacts.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/v6/artifacts.py)、[store.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/v6/store.py)、[values.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/v6/values.py)。

本批的模型训练是真实算法源码，不是只写 manifest。但它的有效性主张应限制在声明范围：Cell 训练和选择数据包含已经写入的关联；value catalog 完整保留目标值；旧／新选择与 retention 测量属于记忆和结构选择。这里不能推出未见语言／新值的一般化、参数信息压缩率或大模型能力。语言语料是同一研究作者构造的英中模板；L-BFGS 对这些输入的种子重复不是独立随机初始化证据。参见 [learning.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/v6/learning.py)、[study_data.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/v6/study_data.py)、[training_language.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/v6/training_language.py)、[train_router.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/train_router.py)。

## 2. 已有组合选择算法，可以作为有限基线

`evolution.py` 实际拟合 refit、固定 2/4 Cell、split、merge、keep 等有限候选。地址聚类不使用标签，候选的搜索／训练成本计入比较，并对固定结构提供较有利的基线成本。选择目标包含前期成本和预计查询量乘以误差／推理工作代理；若自适应结构没有净收益则回到固定结构。这是可用于验证“组合选择是否值得”的现有有限离散基线。它的 whole-search budget 在候选拟合结束后检查，因而不能作为训练过程中的严格抢占预算。所谓 sleep 释放内存数组而保留序列化缓存，不能单独证明 RSS 降低。参见 [evolution.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/v6/evolution.py)。

`transfer.py` 有实际的有限 DAG 编译器、4 种预声明专家 Cell、调用成本代理，以及用 ridge 回归拟合的反馈路由器。路由器在新领域写入前固定，后续专家重新训练新关联，能支持“冻结组合策略在新关联任务上如何表现”的研究设计。但是实际优化是有限专家上对观测错误加工作代理的 argmin；它没有定义或求解全局连续时间 NDU，也没有证明多模态输出的随机控制最优性。该实现适合成为新方法必须击败的基线之一。参见 [transfer.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/v6/transfer.py)。

`run_language.py` 已实现 source／模型 pin 冻结、held 前校验、6-arm 配对评测、路由消融与逐行 JSONL 记录。读到这一 runner 不等于已经核验某次归档运行。其 latency、RSS 和 transport 口径也有明确限制：共享特征缓存与路由成本分开计，RSS 为采样而非连续峰值，RPC bytes 为 JSON body 而非实际网络线上全部字节。后续报告应保持这些口径，不把局部成本代理直接命名为完整 NDU。参见 [prepare_run.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/prepare_run.py)、[run_language.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/run_language.py)。

## 3. Bellman 的实际数学内容与边界

10 个实现文件已全部阅读。基础 `build_targets` 计算 Q32 定点数 target：reward 加 discount 乘调用者提供的 next value；terminal 分支续值为零。`train` 在该入口是兼容别名，不执行参数学习。learned 入口则确有训练，但训练的是完整离散 sensor × action 网格上的样本均值／极值／数量，不是神经算子：重复证据、缺失格子或不足样本会拒绝，预测是表查找。artifact 的 identity 绑定执行阈值，读取时检查统计量的可实现性与 canonical grid。参见 [lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-bellman-operator/src/lib.rs)、[learned.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-bellman-operator/src/learned.rs)、[loaded.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-bellman-operator/src/loaded.rs)。

`reference.rs` 对给定有限候选集做 farthest-point 几何选择，保守记录 fill／separation／mesh ratio；它明确对应有限候选集。完整网格的 Bellman target 与 action gap 可以计算，但没有 HJB 的迭代求解。所谓 regularity／applicability 入口检查的是调用者提供的 nu、rank、gain、residual、OOD、期限等量与阈值。签名和精确来源绑定可以证明“谁为哪些字节和声明负责”，不能替代从实际模型推导椭圆性、光滑性、离散一致性或控制问题的验证定理。参见 [reference.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-bellman-operator/src/reference.rs)、[authenticated.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-bellman-operator/src/authenticated.rs)。

`dataset_bound.rs` 把证据集和 dataset receipt 做完整集合绑定，仍不从每条源记录重新推出输入数值 target；`owner_terminal.rs` 则是更强的窄 producer：它读取当前认证 owner 的 decision／terminal outcome，核 objective、episode、run、action set、单位和时间，并在拟合前重新校验 dataset，实际导出 terminal target。产物仍是常量状态下每个 action 的终端收益样本均值。这个实现应被承认为真实 owner-to-fit producer，同时不扩大为一般因果策略改进。参见 [dataset_bound.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-bellman-operator/src/dataset_bound.rs)、[owner_terminal.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-bellman-operator/src/owner_terminal.rs)。

`world_model.rs` 实际估计离散 action 条件的平均 outcome 和下一状态经验分布；采用 largest remainder 使 Q32 概率精确求和。它把预测明确标为 synthetic 且无权限，不把模拟结果提升为真实事实。该离散模型可以服务小规模动态组合基线，但不能由此推断已经学得跨文字、声音、图片和视频的联合生成动力学。参见 [world_model.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-bellman-operator/src/world_model.rs)。

## 4. Objective 是目标语义与可行性层

正常公开编译入口要求已 admitted 的 opaque objective；旧未 admitted 编译入口由默认关闭的 qualification feature 控制。目标 IR 包含硬约束、success predicates、合法 action、soft preference 和单位映射。编译器保留 intrinsic abstain，不能将它禁止或强加确认；冲突返回 inclusion-minimal core，不静默删除硬约束。参见 [objective/lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-objective/src/lib.rs)、[compiler.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-objective/src/compiler.rs)、[model.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-objective/src/model.rs)。

可行性求解器真实执行有界区间交、有限 enum 和正 Horn action implications，不是空壳；它有 atom／action／oracle-call／byte／deadline 限制。它的语法不能表达任意非线性连续组合约束，soft weights 本身也不构成可微 NDU 函数或最优控制器。`objective_admission.rs` 把认证语义 context、来源、scope、schema、期限和六个资源 axis 降为固定 typed constraints；context 的认证仍依赖 host，目标层不自行测量实际资源消耗。参见 [feasibility.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-objective/src/feasibility.rs)、[feasibility_model.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-objective/src/feasibility_model.rs)、[objective_admission.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-objective/src/objective_admission.rs)。

因此未来可以把研究定义中的 NDU、成本单位、可行 action、退出／abstain 规则投影到这个目标层；真正的值函数／策略学习和数值求解还需要独立实现和证明。协议字节可解析、摘要相等、约束可满足分别是不同结论；它们都不能单独推出最优性。参见 [objective_function_v1.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-objective/src/objective_function_v1.rs)、[scalar_adapter.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-objective/src/scalar_adapter.rs)。

## 5. 实际权重发布和默认产品门槛

Rust `LearningArtifactOwnerHost` 实际拥有写者文件锁、签名 lease、完整 payload 文件、registry snapshot、witness 和阶段 checkpoint。发布阶段为 Prepared → PayloadDurable → RegistryDurable → WitnessDurable → Acknowledged；创建后 file sync 和 Unix directory sync、exact retry、重启精确 snapshot 恢复都有代码。已发布后的生产重启需要独立保留的 current-head floor，避免仅从回滚后的本地存储推断“最新”。内嵌测试定义了 8 个 process-kill 窗口，但本批未运行，不能报告断电或平台无关 durability。标准签名库的正常验证仅被审阅为防御工程，没有进行密码分析。参见 [owner_host.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-learning-artifacts/src/owner_host.rs)。

`pinned.rs` 真正读取完整固定 payload，接受 owner 验证出的 opaque current view；revalidating candidate 在使用前要求同 binding、非回退、精确旧链前缀和当前资格，刷新失败后保持关闭直到重新加载。它不自行训练模型、寻找最佳新权重或自动激活候选。这条 Rust owner 路径与 qualification Python 的 SQLite／artifact owner 仍不能因名称相似而视为同一实例。参见 [pinned.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-learning-artifacts/src/pinned.rs)。

Agentd `intuition_policy_serving.rs` 在没有环境配置时默认 Production，要求 product-ready host；只有显式 Development 或 test build 的 Test profile 能走兼容缺省。实际服务先校验 canonical outcome 与认证策略的 candidate／propensity 一致，再使用唯一 LedgerWriter 提交 selected Decision。提交持锁期间取 owner clock、重查期限与 pin；若后续 generation／run／context admission 出错仍保留已提交凭据。这里有默认产品准入集成，不能再笼统描述为“完全没有接入”；但准入存在不意味着生产默认实例已经配置，也不代表 encoder、训练 producer 和多模态 decoder 已经安装并被该入口调用。参见 [intuition_policy.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/intuition_policy.rs)、[intuition_policy_serving.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/intuition_policy_serving.rs)、[intuition_policy_service.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/intuition_policy_service.rs)、[intuition_policy_admission.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/intuition_policy_admission.rs)。

`native/make_fixture.py` 会生成真实 Python 路由／Cell 输出对应的跨语言 fixture，但它明确是 synthetic fixture producer，不能当成 live Rust source owner 的生产 adapter。下一批应继续沿 objective input、prompt／lane runtime、learning iteration、PFT sidecars 和 plasticity topology 验证真实调用关系。参见 [native/make_fixture.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/native/make_fixture.py)。

## 6. 两个需处理的窄正确性／方法问题

### 6.1 路由误选率门槛目前只是排序优先项

在 `Router.calibrate` 中，`ood_acceptance_rate <= 0.05` 与 `known_wrong_rate <= 0.02` 形成 selection key 的首个 Boolean。随后无条件 `max(trials)`；训练入口又无条件 `max(candidates)` 并复制到 selected。如果所有候选都不满足条件，仍会保存一个 winner。候选网格没有显式必然全 abstain 的项目，因此不能把排序项视作强制发布约束。这里是源码控制流推断，不宣称已有某次实际运行违反门槛。原全文审阅后，关键代码又在正常分段读取 `6cbcb8` 中核实。参见 [router.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/v6/router.py)、[train_router.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/train_router.py)。

交付包含一个窄静态提案 `ROUTER_SELECTION_GATE.patch` 及完整 proposed `train_router.py`：先写出全部 CANDIDATES 记录；用实际 selection metrics 过滤 eligible；若为空，写 SELECTION_FAILED 并终止，不生成 selected／SELECTED；若非空，保留原 selection key 排序和完整 save/load 验证。拟议参数阈值与已有代码一致，没有新增训练或修改 encoder。它只保证有限 selection 集上的发布条件，不声称总体风险保证。原 source Git blob 为 `f3d971516a966c0edd5c3870353d83f01e52b793`，proposed 为 `895ae627793dbcc18644fd9a83367f46987c4efe`，patch 为 `3a2d954c3478fbb1090e9dc058fc2ec2cfbeabec`，两个精确差分块。提案尚未编译、导入、测试、合并或改变仓库版本。

最低验收应覆盖所有候选不合格时没有 selected、失败记录和全部候选都保留；存在合格候选时选择规则与旧有可行解一致；恰好达到阈值允许；读取持久化 winner 后数值决策完全一致。测试结果在本交付中为未执行。失败分支的 CANDIDATES／SELECTION_FAILED 写入并未新增 fsync durability 主张。

### 6.2 资源控制的作用边界

`fit_tabular_operator_strict_controlled_v3` 在底层样本上限／取消／deadline 检查前先收集并排序全部 evidence；`WorkControl` 的逻辑工作计数也不等于外部 CPU／内存／墙钟抢占。这是预算检查顺序的窄工程问题，需把有限输入上限与早期取消检查放到预处理之前，并保留 bounded metadata 处理。该结论只涉及防御性资源控制，不提供第三方攻击输入或复现。参见 [learned_strict.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-bellman-operator/src/learned_strict.rs)、[work_control.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-bellman-operator/src/work_control.rs)。

研究侧 `evolution.py` 的总搜索预算也在拟合结束后核对。若把该研究程序接入在线 NDU 控制，就需要决策前预计成本、每阶段真实消耗更新、拒绝继续分配和正常取消终态。外部部署预算仍由 ROOT 已冻结的资源合同管理，本批没有提高限制或启动工作。

## 7. 对原始训练／推理设想的实现含义

以下是由本批源码能力推出的工程建议，不是已完成结果。

| 必要能力 | 可复用部分 | 还必须给出并验收的实物 |
|---|---|---|
| 原始四模态到生成初值 | 文本 ONNX encoder 与已审 Q24／Cell 消费基础 | 每种模态的真实 adapter、联合状态 schema、时间／mask／缺失模态处理、实际默认入口接线 |
| 生成状态可控制 | 有限 Cell、类型化操作和离散 world model | 明确状态、action、转移／生成、停止条件及跨模态 decoder；不是只传摘要 |
| 统一 NDU 目标 | 单位适配、objective IR、资源 axes | 同一成本／质量口径的测量与转换，训练和推理都采用的确定目标版本 |
| 动态组合选择 | 有限专家反馈路由、结构成本搜索、tabular Bellman | 在声明模型／域内的策略或求解器；把近似误差和离散误差写入结果，不跳成全局最优声明 |
| 真正参数写回 | Python Cell 实际 fit/save/load，Rust payload owner | 对应同一个 producer 的完整参数产物、source lineage、已选模型身份、reload 后行为校验 |
| 产品使用 | 默认 Production 的认证策略准入与 ledger | startup 中真实 host 和 adapter 安装、完整调用见证、撤回／预算／取消贯穿同一运行 |
| 可检验改进 | 已有 finite baseline、held seal 和原始记录设计 | 与明确基线的独立质量、成本、校准和多模态评测；完整失败／无收益结果保留 |

若使用 HIA，合适的角色是表达有类型的状态／action／预算／模型身份和执行编排，并在 lowering 后与实际数值实现逐项对齐。它的语法和类型系统本身不能替代训练梯度、随机控制的存在／唯一性与验证证明，也不能从签名或 manifest 推出最优性。本批没有扩大 HIA 核心覆盖；HIA 的既有专项交付仍应独立提供具体语法和 lowering 证据。

本批没有把以上缺口一律标成整个项目尚未研究：其他分支可能有独立推导或实验。这里的严格结论是，所列源码本身不足以闭合这些能力，必须由对应已绑定 source／input／正常终态的后继证据补齐，不能用本次静态阅读替代。

## 8. 交付与保留历史

`SOURCE_FETCH_PINS.json` 和 `SOURCE_IDENTITIES.json` 给出 48 件的路径、固定 Git blob、字节、SHA256、行数、全文读取块和逐文件实质笔记。`CURRENT_COVERAGE.json` 逐路径继承 302 件并加入 48 件，保留整个固定版本清单的剩余分类。`IDENTITY_AND_COVERAGE_READER.py` 仅用标准库读取已保存字节、核对身份和计数，不载入仓库逻辑；其全文已在 `6985e7` 读回后执行。

保留的准备／输出异常包括：初始全树元数据呈现截断、首选集合发现四个已覆盖文件后重新选择、owner_host 一段输出因上下文截断后全文补读，以及路由关键字复核的宽输出截断后有界补读。所有截断部分均未获得额外语义覆盖 credit；历史异常没有被改写成成功执行。完整事件在 `AUDIT_EXECUTION_LOG.json`。

最终 DELIVERY 只引用已建立并全文 fetch 相等的不可变 Git blobs。源码提案未合并；parent/root 保留唯一 ref writer 和实验 launcher 的职责。
