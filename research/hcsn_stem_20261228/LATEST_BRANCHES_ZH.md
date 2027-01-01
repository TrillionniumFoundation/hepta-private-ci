# HCSN 分支覆盖补查与最新架构核对

日期：2026-12-28，America/New_York。固定主线：`a09f6a410113eea200c5d4651d1c61d8dc7e0fea`。

## 结论

**本次新增审阅没有找到能够以已验证质量推翻当前共享 stem 主线选择的另一套 foundation 架构。** 未覆盖的最新 HCSN 名称候选 Razr 是 4,092 参数的有限工具控制器；新增 PFT、Pen 和 Cell 分支提供了有价值的数值、生命周期和 HIA 组件，没有证明在“根据知识直接赋权、无梯度、GPU 只测试”的约束下获得更优通用基座。

同时，必须修正过于笼统的缺失判断：最新非 HCSN 名称分支已有 **37,212 参数模型的 HIA 完整前向、信用计算和有限更新资格**，也已有受控 canonical owner 的采用后真实消费记录。不能继续写成“HIA 只有一个标量核”或“仓库没有受控换代消费”。它们的有限模型、任务、执行 profile 和权限边界不能转移为三档新模型或完整 RSI 的验收。

这是分支发现与重点源审结论，不是全局最优证明。所有 6,034 个分支的内容、251 条 HCSN 名称分支的所有历史文件都没有在本补查中逐行读取。

## 1. 输入完整性与日期分布

输入为 `research/private_ci_remote_heads.tsv`，597,961 字节，SHA-256：

`a45d9373911e4e3edae7c4b6ee46d032937040b4c3c31aa7f86c244dffbd9f37`

其中有 **6,034 个远端 head、251 个名称包含 HCSN 的分支**。本次逐一保留了这 251 项的名称、完整 head SHA、日期串和多标签主题，详见 `branch_coverage.json`。没有重新执行组织范围检索。

| 名称内日期 | 分支数 |
| --- | ---: |
| 2026-10 | 3 |
| 2026-11 | 197 |
| 2026-12 | 28 |
| 无有效日期串 | 23 |

名称日期不是 commit 时间。旧日期名称可能继续更新，23 个无日期名称也不能简单列为“旧分支”。JSON 保留全部逐日统计与本次取得的真实 commit 时间。

### 251 项按名称主题分族

下表采用声明的正则规则，按优先级分配一个主族；同一项的重叠主题另外保留。它是发现索引，不是把名字自动认证为已实现的架构。

| 主族 | 数量 |
| --- | ---: |
| 编辑、伴随、保持与优化 | 19 |
| 接线、资格、修复与来源 | 74 |
| 记忆诊断／生命周期 | 1 |
| PFT／参数分区 | 3 |
| Razr GLES 控制器 | 1 |
| 相位、边界、renewal 与状态 | 37 |
| 数据集与任务对照 | 24 |
| 表示／编码器 | 7 |
| 研究轮次与综合报告 | 12 |
| 历史 closure／sixwork 子任务 | 58 |
| 目标、预算与控制成本 | 10 |
| 共享 stem／从零直接构造 | 2 |
| RSI 任务实验 | 3 |

## 2. 20261227／28 的 HCSN 名称分支已逐项处置

| 分支 | 固定 head | 覆盖 |
| --- | --- | --- |
| `research/hcsn-rsi-stem-20261227-49878` | `143a05e75e0c2bc3bb2b7d23196316dff5968eb0` | 主代理已审的共享事件 stem |
| `research/hcsn-direct-programmed-20261227-7ccdb09f` | `f96ac595e14585f6d0046560e5a5497211817065` | 主代理已审；knowledge、dynamics、parameter_field 位于该谱系内 |
| `fix/hcsn-material-inputs-20261228` | `55cbc64fe18be113759c03a875c8c4f9d48c2348` | 主代理及需求审计已审的 material 输入修复 |
| `hcsn/razr-gles-008-20261227-6e5b8fc1` | `3c6601d5795cda3c6b44733ef306b397bd84b662` | 本次新增源审，下面详述 |

主代理另外明确提供的已审候选是 paired-renewal `26cec04b62cdc4e0b3fc9ac36dfd188e67f01d82`、independent-audit `a35a68359871462c6526982ac76f621de8af5f38` 与固定 main。本补查不把这些既有审阅重复记成新增完成量。

### Razr：适合移动端有限控制，不能替换共享 foundation

固定源码定义 32 个结构化观察特征、32 个通道的两个状态、28 个 raw heads，共 **4,092 个 F32 系数**，权重文件 16,432 字节。中文意图由有限解析器处理；模型不承担开放语言理解。其输入、状态、张量布局和更新舍入顺序都有明确 ABI。[README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3c6601d5795cda3c6b44733ef306b397bd84b662/tools/hcsn/mobile_razr_20261227/README_ZH.md)；[ABI](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3c6601d5795cda3c6b44733ef306b397bd84b662/tools/hcsn/mobile_razr_20261227/core/ABI.md)。

`literal_weights()` 确实按显式启发规则填写权重，无样本、随机源或教师。GLES31 实现包含 transition 和 head 两个 compute shader，执行对应浮点前向，要求 Adreno/GLES 3.1/SSBO 能力。它没有大型残差矩阵栈，也没有从语言自动获得知识的机制。[赋权与消费源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3c6601d5795cda3c6b44733ef306b397bd84b662/tools/hcsn/mobile_razr_20261227/core/provider.py)；[GPU 源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3c6601d5795cda3c6b44733ef306b397bd84b662/tools/hcsn/mobile_razr_20261227/source/src/org/trillionnium/hepta/hcsn/HcsnGpuForward.java)。

留存 CPU 资格为 13 cases／124 checks，包含 ODE、状态、生命周期及受保护 head 编辑；只证明声明样本和数值机制。本次没有运行手机或重新测试。README 明确手机独立任务、NPU、HIA ARM64、完整 foundation 与 RSI 未完成，Android 构建仍依赖缺少完整源代码的既有 JAR 类族。可复用它的移动端 ABI、状态边界与有限控制器设计，不能把 4K 控制器扩写成三档模型的语义成绩。[资格原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3c6601d5795cda3c6b44733ef306b397bd84b662/tools/hcsn/mobile_razr_20261227/qualification/cpu-portable/RESULT.json)。

## 3. 仅按 HCSN 名称会漏掉的最新研究

扩展名称发现得到 **19 条** 20261227／28 的相关非 HCSN 名称分支。14 条取回精确 commit 元数据，另外 5 条是已审后继比较中的具体祖先。10 个本次新源审 head 包含上面的 Razr 和下表中的 9 个相关分支。

| 分支 | 固定 head（缩写） | 本次深度 |
| --- | --- | --- |
| `codex/cell-native-credit-audit-20261227-f8053` | `85c5b963ca73` | 定向源审 |
| `feature/hepta-agentd-pen-cbdf5b0-20261228` | `c72cd4079084` | 定向源审 |
| `feature/hepta-cell-slices-cbdf5b0-20261228` | `c2e32dd96243` | 定向源审 |
| `feature/hepta-exact-pen-moments-cbdf5b0-20261228` | `f3e6de588446` | 后继比较包含 |
| `feature/hepta-independent-revocation-reader-cbdf5b0-20261228` | `6d9f93cbb286` | 提交/路径核对 |
| `feature/hepta-neuron-infer-joint-cbdf5b0-20261228` | `8b2564c1ffd2` | 定向源审 |
| `feature/hepta-neuron-test-context-cbdf5b0-20261228` | `9355b5eeae11` | 提交/路径核对 |
| `feature/hepta-pen-advice-cbdf5b0-20261228` | `6b3e35cb7f92` | 提交/路径核对 |
| `feature/hepta-pen-head-merge-cbdf5b0-20261228` | `7b446ad1eea9` | 后继比较包含 |
| `feature/hepta-pen-head-transfer-cbdf5b0-20261228` | `d50d61b4f5ee` | 后继比较包含 |
| `feature/hepta-pen-native-step-cbdf5b0-20261228` | `35b3ef7fbac2` | 后继比较包含 |
| `feature/hepta-pen-published-readback-cbdf5b0-20261228` | `cb5282f5e41b` | 提交/路径核对 |
| `feature/hepta-selected-input-reopen-20261227-ce49` | `3690373e3aff` | 提交/路径核对 |
| `feature/hepta-shared-pen-cbdf5b0-20261228` | `ef40a8c7834d` | 后继比较包含 |
| `research/cell-federation-20261227-f83` | `9a236cf2c4c2` | 定向源审 |
| `research/cell-training-integrated-20261227-528c` | `cec4a9beb421` | 定向源审 |
| `research/decentralized-cell-learning-native-20261227` | `5bea41b8d28a` | 定向源审 |
| `research/pft-same-hidden-ed55cd-20261227` | `26fb5e56808b` | 定向源审 |
| `research/pft-shared-field-inverse-20261227-c1ae` | `35d3c729b985` | 定向源审 |

### PFT：同 hidden 绑定与局部求解，表征来源仍需真实执行

`pft-same-hidden` 的当前文档说明，128 个 F32 hidden 同时供 base head 与 correction 消费，组合结果不可任意重拼；但 hidden 仍由调用者提供，真实 backbone producer 与完整 Agentd actor 集成是另一层工作。50,304 项 F64 词表输出不能直接挤入旧 Q24 feature 合同。文档讨论的源基线也单独固定，不能把报告日期当作实际部署日期。[集成边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26fb5e56808b5b09b979ea07ccf151048644f47a/research/pft_boundary_solver_20261214/continuation_20261227_ed55cd/agentd_integration_v1/INTEGRATION_ROUTE_ZH.md)。

`pft-shared-field-inverse` 保留了真实预训练 Pythia 头的无 backward 端点构造结果，也保留 fresh8 的平均 NLL 和最差两任务门失败。最新 label-aware 单步是固定表示上的显式投影梯度，不满足本轮“零梯度、凭知识从零填写”的构造要求。该分支明确区别：给定结构与目标的可达参数解、未知一般模型历史权重的唯一反演、独立新任务收益。[当前报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/35d3c729b985037bdf7ddd71f49537a34dac9758/research/pft_boundary_solver_20261214/continuation_20261227_c1ae/RESEARCH_REPORT_ZH.md)；[单步独立审查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/35d3c729b985037bdf7ddd71f49537a34dac9758/research/pft_boundary_solver_20261214/continuation_20261227_c1ae/theory/LABEL_AWARE_SINGLE_STEP_REVIEW_ZH.md)。

这些方法适合为明确可观测的局部目标提供编辑与保留约束；没有提供新的通用 HCSN 表征或应替换三档 stem 的比较证据。

### Pen 与最新 native reader：改善有限读出和执行链

`hepta-neuron-infer-joint` 相对固定 main 为 ahead 20／behind 0，返回 76 个变化路径；其直接父分支为 ahead 19，返回 64 个路径，两者都未到 compare 的 300 路径上限。增量包含固定 48 特征的 Pen 读出、exact/Q24 舍入和分组数值门，以及 `HcsnPenReadoutPairV1`：两个完整、独立 pin 的模型必须有逐字相同 encoder，才共享一次编码并返回两个读出。

本次读取的近端 readout 明确需要已授权训练行与标签，并用实际 F32 native 分数核验候选；它是离线局部学习，不是凭知识从零训练共享表征。它没有部署/采用权限。body/head 拆分可减少仅换 head 时的载荷，但总请求、验证和连接成本仍须另计。[原生读出合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8b2564c1ffd2466d4dfd4b1b4bf9315752f8c13f/tools/hcsn/pen_native_readout_20261228/README.md)；[Q24 舍入资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8b2564c1ffd2466d4dfd4b1b4bf9315752f8c13f/tools/hcsn/pen_native_readout_20261228/CERTIFIED_Q24_HEAD.md)；[权重传输布局](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8b2564c1ffd2466d4dfd4b1b4bf9315752f8c13f/tools/hcsn/pen_native_readout_20261228/PEN_TRANSPORT.md)。

Agentd Pen、published-readback 和 selected-input-reopen 最新提交新增受控冷重开、显式选择与撤销测试；independent-revocation-reader 改动允许独立只读客户端追踪持久撤回代际。源码存在应纳入接入设计，本次没有运行这些测试，不能登记为新测试通过或自动生产启用。[Pen owner 测试源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c72cd407908497a5c76e84e96e38103059b0b675/codex-rs/hepta-agentd/src/hcsn_pen_runtime_tests.rs)。

### Cell federation 与 memory：已有实现不可漏记

当前 federation 文档保留真实 canonical CAS、旧对象拒绝、generation 2 后续消费和 resident 修复证据，同时保留普通 provider、原 deadline、持久恢复及独立用户效益的限制。它不是默认生产激活的声明。[12 月 28 日续作快照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9a236cf2c4c282f31fdb13b6daf3011a4ca2307d/research/cell_federation/continuation_20261228/README.zh-CN.md)。

Persistent Memory 已有 HMCELL3 整数 head 改动的全输入输出界、输入/表示绑定和 margin 条件。Memory→router 研究明确区分版本身份、同 query 全域函数漂移与变化 query。最新文档及其历史 baseline 同时保留 V6 路由和 OOD 失败，不能把给定正确路由时的 oracle 成绩作为端到端记忆能力。此次新的 exact-key bank 应表述为独立有限记忆模块与组合验收，不能宣称仓库此前没有记忆权重或生命周期研究。[持久记忆研究](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9a236cf2c4c282f31fdb13b6daf3011a4ca2307d/research/cell_federation/persistent_memory/README.md)；[router 接口研究](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9a236cf2c4c282f31fdb13b6daf3011a4ca2307d/research/cell_federation/memory_router_adapter/README.md)。

Cell training 的最新递次反馈研究显式使用旧 CLINC150 输入和假设误差模型；重复同一模型回复的相关性会破坏独立投票收益。其成本/可靠性结果不是新留出任务质量。Decentralized Cell 报告已有局部轨迹学习、直接权重补丁和有条件 Circuit，但仍明确保留开放任务表征、跨任务信用、长期组织和完整成本缺口。[递次反馈](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cec4a9beb4218da116537fc3938cfb5c8f4d4e6e/research/cell_routing_20261226/SEQUENTIAL_BITS.md)；[局部学习与未闭合项](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5bea41b8d28afd51d25f4b23acca6108fb9d12d5/research/decentralized_cell_learning/ROUND2_PROGRESS.zh-CN.md)。

### HIA 的范围需要更新：已有完整有限模型更新

`cell-native-credit-audit` 的固定报告记录 **Q40、两层、37,212 参数**事件模型的全部可写块更新：36,992 个可写坐标、220 个固定 bias 坐标。50 次原生调用产生 5 个接受的正步、14 个接受的零步及保留拒绝；所有正步都有独立连续目标下降区间。这里存在完整前向、信用和候选更新的有限资格，不能只概括为标量更新。[完整结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/85c5b963ca73b41d0a39644d78d67626fd0dbebe/research/cell_system_review_20261227/continuation_r3_f8053/temporal_full_update_v1/RESULT_REVIEW_ZH.md)。

它使用已知有限输入与目标、显式信用计算，未证明从知识直接生成三档语义基座；native worker 的实际采用、冷 next-use、未来任务、保持和 improver 自身进化仍分开验收。新 Q40 证明还只对相同 drive/time/reset 的第一层通道给出遗忘界，残余为 `82/2^40`；第二层输入会随第一层状态改变，完整 cascade 没有被该证明覆盖。长期 MEM 仍需持久 owner 与版本语义。[Q40 共同驱动界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/85c5b963ca73b41d0a39644d78d67626fd0dbebe/research/cell_system_review_20261227/continuation_r3_f8053/stem_quantized_bounds_r13_v1/Q40_SHARED_DRIVE_FORGETTING_ZH.md)。

## 4. 架构选择和剩余覆盖的准确表述

当前证据支持继续采用主代理已比较的共享事件 stem 作为条件性的结构主线，并按明确接口组合知识、可寻址记忆、状态和小角色读出；移动端控制、固定 Pen 表示、PFT 词表校正和 HIA 有限训练可作为各自适用域内的组件。没有新增的匹配任务、同预算、同构造限制比较，足以证明某一候选是全仓普遍最优，或参数越大就能力越强。

本补查完成：

- 251 个 HCSN 名称 head 的全量身份、日期、主题记录。
- 4 个最新名称候选全部有明确处置；主代理已审 3 个，本次补审 Razr。
- 19 个相关非 HCSN 最新名称候选的 commit/祖先定位，10 个新 head 的重点源审。
- 26 份完整文件取回：17 份全文审读、8 份定向段落/字段审读，1 份仅取回留存；15 个单 commit 元数据请求、2 次 compare 均成功。

尚未完成的是其他 245 条未由本任务标记为主代理已审或本次新增源审的 HCSN 名称分支的全面语义审阅，以及没有命中名称规则的其他分支。旧日期名称的最新 commit 活动也没有逐一重新核对。cell_routing 目录导航命中 1,000 条上限，不能称完整文件树。没有解码无关归档、重新训练或重跑历史实验，也没有切换/修改实现、提交或推送 Git。

可报告“最新显著候选已补查，未发现可证更优的替换架构”；不能报告“所有分支均已逐字审计、全局最优已证明、所有 RSI blocker 已关闭”。

