# Hepta Weight-Space Programming：实际模型、解析控制与原生编辑研究

日期：2026-12-17（项目报告采用 America/New_York；原始执行记录保留 UTC）。这是持续研究的可核验快照。原始实验、失败记录、源代码和提交分别保留；完成状态只按对应的验收条件判断。

## 1. 当前结论与已完成增量

**直接权重编辑值得继续推进，但 Hepta 当前最需要解决的是模型图、信息状态、全局目标和实际浮点执行之间的连接。** 已有解析算子的正确性只覆盖其中一层。实际审计已经将三套不同对象分开绑定：

1. pocket4 当前 resident trainer 所用的 Laya/HeptaTrader 图及 source94a8 adapter；
2. hepta-private-ci 当前 main 上的事件算子、Reset、Belief 和 NDU 组件；
3. hepta-runtime 研究分支的 fit53 六动作 Actor、全局价值/风险实验和原生事务实现。

这项身份区分直接影响可修复性。source94a8 的六张量中没有可直接命名为 First-Passage、Reset、解析 Belief、Continuation Q 或 NDU 的参数组；这些研究组件存在于另外的实现与实验中。先把对应对象接到同一条可验证执行链，才能把收益差归因于某组权重。[实际图](current_model_audit/FROZEN_GRAPH_MAP.md)；[当前服务](current_model_audit/CURRENT_SERVICE_MAP.md)；[当前 CI 组件](current_model_audit/CI_CURRENT_RESEARCH.md)。

本轮已完成：

| 工作 | 实际结果 | 对原目标的作用 |
|---|---|---|
| 实际 checkpoint 与服务绑定 | 源/父/m1 adapter 完整取回；原 2.78 MB 数值 profile 全量恢复；当前 trainer 调用链与七份 CI 主线源码绑定 | 避免把另一模型、旧配置或守护进程存在当作当前训练效果 |
| Standard Library 官方模块复现 | 五个未改模块、六个线性边界情形和 32 个固定 SwiGLU seeds | 找出保护子空间、序列化与预算检查的具体接口问题 |
| MSP 官方原语复现 | 原始 protected_ridge.py，六类八次调用、89 条条件通过 | 验证闭式编辑可用性，并量化数值秩与完整实数行空间的差别 |
| MSP 原任务 B-W01 | 同一官方 checkpoint，原直接 patch 与原 LoRA1000；全部六臂先冻结后评分 | 闭合一个实际官方任务的直接编辑/训练对照 |
| T6 单共同 bias | 354 个原F64字、177种完整策略，原开发门通过数0；闭式BCE与Adam得到同一动作族 | 定位两个根风险约束覆盖该有限族的全部失败 |
| 实际 ACT 输入 | 原 configured-parent 全模型4次前向，原缓存各层逐字一致，补齐ACT输入及完整头权重 | 后续可分析真实PRICE→ACT耦合 |
| P1运行时修复 | 三源码已推实施分支，实际23/23定向测试通过；原工具精确恢复 | 完整19门仍在推进，不把23项扩写为完整CI |
| 实际四态可达性证明 | 精确有理数和向外界定的 GELU；扩大实数候选族后仍有 4/4 winner、84/84 pair-order 保持 | 证明一个明确局部搜索域无法改变该缓存头部排序，减少重复试训 |
| Hepta 终端风险推导 | 重算 256 条旧记录，排除原失败投影的所有统一正采用率 | 将“表示不变性修复”提升到原 root 价值与风险约束 |
| 原生 HIA 约束执行 | 590 个 guard 案例；285 个 synthesis 案例、6591 个候选 | 原生生成、校验并选择有限候选族的精确最优编辑 |
| 实际参数事务 | m1 的 768 个 F32 words 原生预览、所有原预算通过、完整逆向恢复 | 闭合实际参数字节验证与失败恢复；缺少可信质量门时拒绝采用 |
| SCAN 原最终评测恢复 | 恢复原唯一任务与八个不同模型结果，直接编辑 2563/2568 新组合正确 | 完成原论文程序重放与训练对照的最终结果链 |

每一项的样本单位不同。算术检查、源文件身份检查、构建检查和模型质量案例不合并成一个“成功率”。本轮未以延长空任务替代研究，也未设置按小时续研任务。

## 2. 最新论文及实际取舍

本轮检索至 2026-12-17，并重新读取以下一手来源。论文数值在这里仍是作者报告；本项目的独立运行范围另列。

### 2.1 从 GPT 读权重到可复用编辑算子

[Sparks of Weight-Space Programming](https://rikiyat.github.io/blog/weight-space-programming/) 展示 LLM 从小网络的原始权重识别功能、构造控制网络，并用程序修改已有模型。对 Hepta 最有价值的是“语义假设 → 电路定位 → 有界参数修改 → 原任务测量”的工作方式。高维模型通常还需要工具读取张量、检查结构、计算局部代数和测量行为；仅把巨量数字交给语言模型并不构成完整解释或效果保证。

[Weight-Space Programming Needs a Standard Library，2612.22773v1，12 月 14 日](https://arxiv.org/abs/2612.22773v1) 将该过程组织成 MCP/CLI/Python 原语，覆盖静态分析、线性补丁、稀疏 steering、硬件处理和预检。论文报告工具帮助部分任务和部分模型；其结果仍应按原任务及验证条件读取。我们固定官方 wsp-toolkit 提交 ca2afba7a241038b22952af3921e6131fb4e285f，实际运行五个未改模块，而没有把论文全部 222 个已验证运行重称为本项目复现。[本轮原件与结果](library_contracts/README.md)。

本轮发现：

- 精确保护全部行空间时，满秩保护矩阵只允许零更新；数值截断或平均保护损失会形成另一个合同。
- F64 中成立的线性等式，转成存储 F32 后可能具有非零的精确实数残差。
- 密集 rank-one 增量转成 F32，与分别舍入两个因子再相乘可产生不同的存储字。
- 单个总状态字段不必然与全部 rank、稀疏度、范数预算取 AND；调用方必须显式核对各门。
- 静态 SwiGLU steering 的一个已保留输入在回退分支产生很大的有限增量；“有限值”本身不足以构成可信编辑预算。

这些是原语及接口的实测边界，未被扩写成真实 Hepta 网络已经出现同样的能力故障。

### 2.2 表示改变属于 Model-Space Programming

[MSP，2612.20369v1，12 月 13 日](https://arxiv.org/abs/2612.20369v1) 将权重与架构同时作为可编辑对象，并允许在证据不足时停止采用。它对 Hepta 的主要启示是：若状态编码已把必须区别的历史、事件或终端类别合并，仅修改该表示后的权重不能恢复丢失信息。

本轮原样执行官方 protected_ridge.py。对同一微型残差问题，受保护、无保护、全保护的 MSE 分别为 1.9301192495、0.7081999161、3.1666666667；与独立 Fraction 正规方程最大差约 5.77e-14。该函数没有 backward 或 optimizer step，实际使用校准特征与残差求闭式解。

保护矩阵 diag(1,2^-56) 在实数中满秩，数值 SVD 却保留 rank 1。原始保护点上的漂移仅约 1.37e-17，但被舍弃方向的单位向量漂移约 0.9901。重标度为同一完整行空间的 I2 后返回零编辑。这里揭示的是保护合同和尺度依赖；原始保护样本本身没有大的数值漂移。[完整复现](msp_protected_ridge/README.md)。

原 MSP 数据集固定 revision 469f8c659c5e67ebb6b9e70118fbad80e5a056ea，官方程序固定提交9ed2aebf8a03c66efb418c1c19b5c4c096947ce6。**B-W01实际对照现已完成**，不再停留在原语或方案层。原8→4→8线性网络、64个F32权重及官方校准/评分字节均固定；官方直接patch/nullspace_solver与官方fit_w01 LoRA原样执行。具体结果见第4.4节和[全部六臂原件](msp_bw01_source_reproduction/README_BW01_ZH.md)。完整23任务及原Agent自主研究流程仍是更宽范围，未被这一个任务替代。

### 2.3 初始化与行为反馈的适用范围

[Initializing Kolmogorov-Arnold Networks by Weight-Space Programming，2612.23884v1，12 月 15 日](https://arxiv.org/abs/2612.23884v1) 让 LLM 看少量函数样本后写出 KAN 初值，随后继续标准训练。它支持“结构化初值可能减少后续训练浪费”的路线，属于编辑与训练结合。其函数族、优化器、探索性选择和信息预算必须一起比较。

[AstraForge，2612.21586v2，12 月 16 日修订](https://arxiv.org/abs/2612.21586v2) 先构造共享控制策略，再读每任务的行为轨迹修复权重，以固定初始条件上的跨任务均分决定保留。该流程可以借鉴到 Agent 的候选提出与行为诊断层；Hepta 的准入还需要原各组 primary 和各根尾部风险门。平均分提高不能自动覆盖个别根风险恶化。

这些最新工作主要是预印本。本文不将它们写成已完成正式同行评议或普遍取代 BP 的定论。

## 3. pocket4 实际模型和当前训练

完整 source adapter 为 9,988 B，SHA-256 94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0；configured parent 为 9,572 B，SHA-256 52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73。基座为 643,835,514 B，本轮远端完整 hash 与原记录相同；没有把 hash 核对称作对全部基座张量的重新下载分析。[来源绑定](current_model_audit/SOURCE_BINDINGS.json)。

当前可训练 adapter 含 2,379 个 F32 标量：

| 张量组 | 形状与位置 | 实际含义 |
|---|---|---|
| scorer.1 | A=[2,768]，B=[4,2]，只作用于前四行 | scorer 的局部 hidden 特征修正 |
| scorer.3 | A=[1,768]，B=[1,1] | PRICE marker 输出读出 |
| ACT 最后层 | A=[1,64]，B=[2,1]，只作用前 64 列 | ACT/ESCALATE correctness 输出 |

闭合前向图为 mmBERT encoder、typed head、marker gather，再经 LayerNorm(768) → Linear → GELU → Linear 得到 PRICE logits。ACT 读取 PRICE 的 detached softmax 概率所构成的 top1、gap、entropy、k/255，再与 pooled representation 拼接。detach 只断反向梯度，因此 PRICE argmax 保持不推出 ACT 输出保持。ACT/ESCALATE 也不具有 Call/Put 的事件含义。

本次相关进程核查区分了 trainer、evaluator、feed 与 source-readiness。cfd release 的当前进程是 feed；实际 trainer 的 wrapper、原配置、guard 的 import 验证及 resident_launch → resident_train 调用链仍绑定 08082 release。当前 objective 是 observed-future 300 秒 PRICE interval CE，加独立的 ACT correctness 阶段；每个 job 从 configured parent 重建，4 epochs 内沿用 optimizer。候选目录有 114 个 adapter 文件，不表示 114 次连续累计更新。守护进程存活也不等同于采样时刻正在执行 optimizer step。

### 六个研究组件的准确对应

| 组件 | source94a8 的对应 | 当前 CI / 研究原型 | 最先需要闭合 |
|---|---|---|---|
| 状态表示 | 通用编码、typed head、局部 scorer | 公共状态、解析 mass/bank、独立 Belief 支路 | 明确合法信息状态、特征来源及不可区分冲突 |
| First-Passage / Reset | 六张量图中无显式节点 | 事件族类型、稀疏 tick/reset、M-matrix reset 值界 | first-hit、terminal sign、survival 和 reset 时钟的一致映射 |
| Call / Put | ACT/ESCALATE 语义不同 | Gaussian put/neutral/call typed head | 同一 strike/horizon/law 与实际 policy reward 的绑定 |
| Belief | 无显式解析过滤节点 | supplied-law 区间过滤、85→48→4 分支 | 跨 law 误差、共同信息类与原根风险门 |
| Continuation Q | PRICE/ACT 图无 continuation head | 六动作 Actor 与有限 Q 原型 | 原费用、终端价值和候选 occupancy |
| NDU | 当前训练损失不是完整 NDU 控制 | finite-path Q32 recurrence、全局 root 研究 | 完整目标/约束、实际候选执行和独立数据验证 |

CI main 的观察身份为 215ae819345d0211b512edcbfbe59a03176ee4b8；七份文件完整读回并验证 Git blob。它们的实现能力与外部输入责任逐项见 [CI_CURRENT_RESEARCH.md](current_model_audit/CI_CURRENT_RESEARCH.md)。当前 weight_edit.rs 的仿射 feature-width 上限 256，实际 Laya head 为 768；适配时必须声明投影或扩域，不能删列凑接口。

## 4. 直接编辑与训练：现有真实结果怎样解释

### 4.1 当前 HeptaTrader

旧 935 行实验中，带标签的 F 为 426 行。以下数字针对 raw PRICE scorer：大步直接编辑达到 221/426，同容量 CE 训练臂为 207/426，简单 Jeffreys prior 为 228/426，原 raw scorer 为 17/426。完整原 v8 artifact 还包含冻结的 centered-Brier 后置校准器；此前完整输出的 F 为 228/426。因此 raw 的 17→221 不能当作完整模型的同幅改善。大步编辑的输出层偏移约为父范数的 307 倍，远超 0.005 的原层预算。旧 C/F 还存在时间重叠，不能将其视为新的严格时序 holdout。[原重放及校准边界](../wsp_r21_20261214/checkpoint/r18_reproduction/README_ZH.md)。

随后固定真实预算的小步实验中，m1 的闭式直接编辑与 APG 得到同一存储 checkpoint，SHA-256 b108884bf1d49f80108be2beb8125babba8a38221735f2cf22a723e7d2bf625b。它与 m4 的原所有层及 global AND 预算均通过，但 935 行 raw PRICE argmax 没有改变，F 仍为 17/426；NLL 有小幅改善。[同目标、同预算的原结果](../wsp_r21_20261214/checkpoint/parent_budget/RESULTS_ZH.md)。

本轮以该 m1 原件进行实际 HIA 参数预览与逆向恢复，重新核对全部预算。它证明编辑事务可正确执行，不增加一次独立质量实验，也不证明 ACT 或收益保持。完整记录见 [原生事务结果](https://github.com/TrillionniumFoundation/hepta-runtime/tree/15be6ff43979a50f2dbd272d362f06a4d8af0d98/examples/wsp22/agent_transaction)。

### 4.2 fit53 全局价值研究中的正、负结果

当前另一个已核实的实际发展实验直接修改 READ 的一个 binary64 bias word，primary 从 0.15084984416714725 提高至 0.191423864855176，增量约 0.0405740；其原五项 gate 全部通过。相同研究域的 PG3 三偏置训练候选约为 0.18426708032967953，但两组 IID CVaR5 下降，所以被拒绝。该对照说明：较高的训练目标不能自动满足风险合同，直接编辑也已经存在实际正例。

两者搜索空间和训练目标不同，PG3 并未联合优化 CVaR，不能据此断言所有传统训练较差；32 个发展世界已暴露，fresh32 验证尚未执行。[单 bias 实际结果](https://github.com/TrillionniumFoundation/hepta-runtime/blob/c6e41dde28bf828823ee10dca7d09a13af836209/examples/wsp_observable_head_realization_v1/axis_union_actual_validation_v1/actual_v1/REPORT.zh-CN.md)；[PG3 独立汇总](https://github.com/TrillionniumFoundation/hepta-runtime/blob/c6e41dde28bf828823ee10dca7d09a13af836209/examples/wsp_observable_head_realization_v1/matched_three_bias_development_driver_v1/independent_stage_b_aggregation_v1/REPORT.zh-CN.md)。

### 4.3 SCAN 官方程序重放

本轮恢复了原唯一 final64 任务、完整父/子身份、C selection、八个不同模型和 F 输出，不重跑已暴露的 F。

| 保留方法 | F 新组合正确 / 2568 | F 原能力正确 / 1000 |
|---|---:|---:|
| 原模型 | 0 | 996 |
| 官方直接编辑，257 个变化参数 | 2563 | 996 |
| 规则增强 + mask 训练，C 所选 | 2502 | 996 |
| 规则增强 + mask 训练，固定设置 | 2426 | 996 |
| 规则增强 + full 训练，固定设置 | 2527 | 986 |

直接编辑在这项任务的新组合上约 99.805%，比 C 所选 mask 训练高约 2.375 个百分点。固定 full 训练损害了旧能力，C 的旧能力门会拒绝它。表中的 64 是超参数组合，只有 16 条不同训练轨迹，不能称 64 个独立 seeds。

该结果支持原 SCAN 结构化编辑的有效性，但作者程序、未标注 grammar forwards、公开测试暴露和不同信息预算限制了更广泛推断。此前的程序重放耗时与这次八模型 F reader 的耗时不处于同一执行口径，不能据此计算速度倍数。[全部原始比较](scan_final_recovery/README.md)。

### 4.4 MSP B-W01：闭式编辑与原 LoRA 的同任务结果

所有方法使用同一原模型与16个校准输入；六个候选全部封存后才下载并读取8个评分输入。以下为64个输出残差的SSE，不能写成MSE。

| 方法 | 校准SSE | 评分SSE | 原编码器保留 |
|---|---:|---:|---|
| 原模型 | 22.708399170912422 | 36.333438673459874 | 基线 |
| 官方直接patch | 2.5 | 4.0（F64显示） | 32个编码器参数与128个已测输出word相同 |
| 官方LoRA，rank8/alpha16，AdamW1000步 | 2.5065801066573967 | 4.010528170651836 | 同上 |
| Identity架构控制 | 与原模型相同 | 与原模型相同 | 同上 |
| 直接patch的F32增量转回F64 | 已保留 | 4.0000000000000115 | 同上 |
| LoRA的F32增量转回F64 | 已保留 | 4.01052817299635 | 同上 |

最后两臂测试增量的存储舍入，执行仍为适配器F64，不能称整个模型的F32前向。LoRA的临时A/B有96参数，合并后改变同一32参数decoder；实际1000次反向步骤与非零梯度都有记录。直接臂不执行反向。原32个编码器权重不变支持这些固定端点的保留，不证明整个网络所有函数值都被某个非空保护子空间保护；官方本任务的normal_features为空。

在理想实数rank≤4模型中，评分SSE下界为4。原F64直接候选的精确dyadic残差略低于4，差约6.779e−17；报告保留这种浮点区别，不把打印为4当作全部F64权重的全局最优证明。原基准归一化S+使用base36.3334、ceiling4，而实际tied healthy模型为27.5497；因此对应3.681的gap recovery不代表能力提升3.681倍。

直接方法核心CPU约0.005583秒，LoRA核心约0.450007秒；成功generation整体CPU2.818439秒、wall5.870650秒，后续六臂评分CPU1.508638秒、wall3.155060秒。这个单一微型任务不能给出大型模型的80倍训练成本结论。初次任务因Torch惰性导入触发零梯度审计而在科学调用前失败；原错误保留，之后仅修正可信Torch预导入顺序，官方算法、数据及超参数未变。原LoRA质量和保留门通过；其zero-gradient eligibility失败符合它使用训练的事实，不能被记作模型质量失败。

## 5. 精确可达性：用证明排除无效的局部搜索

我们恢复了四个已使用训练态中的实际 post-LN F32 输入、parent hidden、base 参数及父本合并矩阵前四行。证明使用这些既有字节，不重新调用 encoder，也不把四态称作独立泛化样本。

对 parent 合并头的实数代理，记第一层改变量为 D、输出层改变量为 e。放松 rank、允许独立层预算，再用全局预算限制第一层；这形成实际预算的一个外包候选域。GELU 使用全局导数界 L=5/4、导数 Lipschitz 界 M=1。对两个 marker，利用同一个 D 的共享结构，把输出差变化界写成：

$$
|\Delta(f_j-f_k)|\le r_3\|h_j^0-h_k^0\|
+(\|p_{1:4}\|+r_3)T_{jk},
$$

其中 T 同时受各样本范数界与共享 D 的差分界限制。相比把两个 marker 的变化分别取最坏值，共享结构使界明显更紧。

决定性计算全部使用 Fraction：平方根以整数 isqrt 向外包围，π 用 Machin 交错级数，GELU 用带交错余项界的级数，最后按 dyadic 网格向外舍入。两个预算方案下，全部 84 个 pair order 与四个 winner 的下界均严格为正，最小 winner 安全量约 0.0096775。另有 31 项算术检查；高精度库交叉核对仅作诊断，没有取代有理数证明。[公式与原结果](reachability_exact/README.md)。

这个结论严格限定于实数合并缓存头。实际 RowLoRA 执行 base(x)+B(Ax)，预算却测合并矩阵。保留相同 BA 的 factor gauge 可改变中间 F32 舍入；本轮给出了合并距离为零、unmerged FP32 结果不同的明确构造。因此完整实际图的可达性需要额外的 factor 范围、浮点 reduction/GELU 误差或等价的执行合同。不能把合并实数证明推广为整个当前 GPU/ACT/NDU 网络不可能改善。

### 5.1 已补齐真实 ACT 捕获，继续约束可达范围

缺失的pooled/ACT输入现已通过一次原四态全模型事实捕获补齐。120个原Python源、原来源验证器、base/tokenizer及旧缓存先绑定；在CPU两线程、batch1、FP32/eval/no_grad条件下完成4次前向。全部原marker features、hidden、probabilities与post-LN snapshot逐字匹配后才接收新ACT数组。实际15.194862秒，peak RSS2,791,178,240B，无optimizer或新质量测量。

捕获基准是configured-parent52adec，按原构造恢复完整六factor且ACT B=0；source94a在此次仅验证身份，不能称它已完成训练后ACT全图评价。新私有快照含4×772 ACT输入、4×256第一层前后激活、4×2 logits及完整256×772/2×256头权重，SHA为5e33dafd52c752865bfbee8c49cf90da2f6d3f9a9e907a959dfe8f1d03e53ce3。公开包只含代码、协议、原回执和数组身份。[实际捕获](act_capture/README.md)。

下一步将PRICE概率扰动、top1/gap/entropy与ACT两通道联合界定。合并算子实数证明、缓存数值诊断、实际F32/factor-gauge论证仍分别保留；四个旧训练态不会因此成为新泛化样本。

## 6. Belief 正确为什么仍然没有全局收益

旧 85→48→4 Belief 投影保留原 Q/STOP，清除预定 nuisance 列后，4986 个信息类内的输出不变性得到修复。但三个投影臂产生同一个完整结果族：

| 原组 | primary 均值增量 |
|---|---:|
| IID / learned | −0.004009870866 |
| IID / independent | −0.003836419340 |
| OOD / learned | +0.009943259099 |
| OOD / independent | +0.013545870483 |

整体均值为正，仍有 6 根 CVaR5 下降、9 根负收益概率上升。原门要求四组 primary 非降且至少一组严格增加、全部 64 根 CVaR 非降、全部 64 根负收益概率非增；因此失败具有明确目标意义。[256 条字段重算](ndu_terminal_control/RESULT.json)。

### 排除统一缩小采用概率

令 A 为原策略、B 为该投影策略，保持同一终端前缀，并以统一 λ 随机采用 B。各 root law 为 (1−λ)P_A+λP_B。primary 和负收益概率对该混合线性；只要 λ>0，旧负组与损失概率失败仍然存在。

下尾 CVaR 的变分式为：

$$
C_\alpha(P)=\sup_\tau\{\tau-\alpha^{-1}\mathbb E_P[(\tau-R)_+]\}.
$$

它对概率 law 是仿射函数的上确界，所以对 law 混合为凸函数。原 CVaR 下降的根在任意正 λ 下也不能恢复。这排除了这一个统一随机采用族；参数插值、logit 插值、状态相关策略和新的表示是不同问题。

### 下一步：共享权重与全局风险共同求解

在固定前缀的终端子问题中，原到达占用 d_i(s) 使 primary 改变量线性。以原根的最优 VaR 阈值作为 anchor，可以构造充分的线性 shortfall 约束；负收益概率约束同样线性。随后必须将这些决策约束与共享合法特征、真实参数预算、STOP/tie 规则一起求解。

独立审查已修正一个关键接口：switch bit z 表示是否改变原动作，最终正类标签 b 满足 b=b0+(1−2b0)z。网络分类约束使用 b，风险差系数使用 z；若同一信息类的旧动作不同，最终标签共享而 switch bit 可以不同。big-M 还必须包括 margin，并由有界参数和特征推导。

固定 anchor 是保守内近似，已有精确反例证明它会拒绝一些真实 CVaR 改善；求得的最优点只能声称该已声明候选族的最优。原风险 summary 也不足以还原每个状态的分布，需要实际原子表、占用、特征和源身份。[已修正推导](ndu_terminal_control/DERIVATION.md)；[逐 occurrence、两-law、共享权重的完整最小接口](current_model_audit/JOINT_LAW_TERMINAL_INTERFACE.md)。

已有 c6 的 [antichain 全阈值 LPM 定理](https://github.com/TrillionniumFoundation/hepta-runtime/blob/c6e41dde28bf828823ee10dca7d09a13af836209/examples/wsp_observable_head_realization_v1/antichain_risk_contract_v1/THEOREM.zh-CN.md) 提供更强、也更保守的全状态保护。当前工作引用该既有结果，不把它重称为新定理。两项路线都需要区分 stored primary 和 posterior/charges 风险收益对象，以及固定终端占用与改变完整策略后的候选占用。

### 6.1 实际共同 bias：完整零通过结果已定位

在原独立85→48→4 F64 Belief分支中，仅编辑末尾b2[3]一个word，绝对精确半径4；原A前缀、Q、STOP与合法动作门保持。438份源/旧投影原件完整SHA通过，15066行原4×48末层重放与缓存一致，随后执行先冻结的354个偏置字。它们对应177个不同完整策略，**通过数为0**。

全部354候选中，343同时失败四组主值、CVaR及负收益概率；4个仅通过CVaR；7个通过四组主值和全部CVaR但负收益概率失败。事后只读精确核对发现，ood_13/independent与ood_12/independent两项负收益概率约束合起来覆盖全部354个候选，任何单项都不够。这是这个有限候选池的最小失败覆盖，尚未穷尽整个F64区间。[科学原件](terminal_bias/README_ZH.md)；[完整371成员公开归档与诊断](terminal_bias/posthoc/README_ZH.md)。

同一标量BCE目标、同一数据和区间下，闭式一维求解与Adam256的loss分别为0.6037360352802450和0.6037360352802451，两者改变相同185个原动作，整体mean ΔJ约0.005882568，四组主值及全部64根CVaR均通过；仅ood_13/independent的P(R<0)上升约0.00326394745，故两者均拒绝。完整模型末层、序列化、只变一word、shadow读回及逆向恢复均实际执行。有限NDU风险搜索与BCE拟合的优化目标不同，不能把它们混写成严格同目标比较。

整个科学执行15.194592秒wall、12.454478秒CPU；有192次原全根terminal replay，没有新encoder、早期层、DP、occupancy、world或seed。原负结果从未被重复训练或更换阈值抹去。

### 6.2 扩大到共同可观察策略族的精确模型

[共同CB策略推导](terminal_cb_policy/TERMINAL_CB_POLICY_BOUNDS.md)将每个正占用信息类的终端动作定义为共享的STOP/PUT/CALL。每个根的原完整law分解为固定前缀测度加类级终端混合；stored-primary与posterior风险对象分开，原A在同类内可能有不同动作，不能假设它本身属于新公共策略族。

有限收益原子集合允许把CVaR写为全部原子阈值上的线性形式最大值，因而得到精确有限析取/MILP。固定原VaR的anchor只是保守内约束，不是全共同策略空间的上界。按根—正占用类二部图分解后，只在分量内筛原根风险，四组主值必须全局合并，不能在每根或每分量擅加非降要求。局部分量最优值之和给出上界；若其某个组合同时通过四组门，即达到该有限公共策略族的最优值，仍须单独证明神经权重可表示性。

此数学模型已独立审阅；有界IR/分量求解实现正按冻结上限推进。真实结果中已有597-bit、非dyadic分母的精确全局主值，当前小维i64 HIA guard不能直接承载这些数值；扩展必须包含大整数或等价的严格数值处理，不能在宿主算出最终结论后冠以原生NDU求解。

## 7. HeptaRuntime 中已实现的原生子系统

[REA 原项目](https://github.com/morluto/rea) 的价值在于把反向分析、定位和可执行工具组织给 Agent。Hepta 的相应系统应以真实模型语义、声明目标和效果验证为核心，而非仅提供任意张量写权限。

| 阶段 | 本轮实际实现或已审基础 | 仍需扩展 |
|---|---|---|
| 读取与定位 | safetensors/原件身份、实际模型图、层/掩码/预算绑定；已有 Runtime 模型工具 | 自动推断电路语义与全模型干预定位 |
| 候选规划 | 闭式线性编辑、精确有限邻域、原 axis/global-value 研究 | 全局 root 风险与共享神经权重联合求解 |
| 原生约束检查 | 八维 HIA dyadic guard，精确整数运算，590 个案例通过 | 大张量、任意 dyadic 分母、多精度和完整实际浮点图 |
| 原生有限合成 | HIA 自行生成并选择最多 81 个候选；285 个案例、6591 个访问全部匹配独立 oracle | 更大结构化候选族与可扩展优化 |
| 实际参数预览与恢复 | 原 m1 的 768 words；层/global预算；原件不变；完整 SHA 逆向恢复 | 可信完整质量验证与正式产品准入 |
| 持久事务 | durable intent、validation_started、进程回收、故障恢复；22 项宿主故障检查 | 当前 P1 修复与原完整 CI 后续门 |

有限合成器要求 2..8 个 F32 值、两个可变坐标、半径 0..4、最多八个精确线性等式。目标按平方范数、到原向量的距离、word 字典序排序。原标准库序列化例子访问 25 个候选，选中 3f800000 / be1d89da / be6c4ec4；原按指定顺序的 FP32 输出在修复前后已经相同，因此这里的改善是存储实数等式，不是新的模型质量提升。[HIA 源、结果与独立审查](https://github.com/TrillionniumFoundation/hepta-runtime/tree/e4508f53bb5e1b7f677d58bfefb7c682b37902fa/examples/wsp22/dyadic_synthesis)。

HIA source 直接产生原生对象，外部 cc 用于链接；两次构建对象与机器码一致。整数范围和有限搜索完整性是源码级论证，不等同于所有 HIA 程序或编译器的完整形式化正确性。

真实 m1 事务通过所有原预算后，因缺少可信的新质量输入而拒绝采用并恢复；quality stage 没有被伪造为成功。已保留一次带无害末尾换行差异的 R2 与恢复原 runner 字节后的 R3，各有独立身份，未将二者拼成一次运行。

### 7.1 运行时产品修复的实际资格

SSH初始终态处理的三份Rust源已推入实现提交[711deab7](https://github.com/TrillionniumFoundation/hepta-runtime/commit/711deab7dcbec77a1a750d7b28c5b074aad649e0)。只有同一原始Child/PID/pidfd、初次try_wait仍未退出且身份读失败确为ENOENT时才等待该Child终态；保留原deadline/cancel/stop与stdin，不更换PID或重新spawn。

实际23/23定向测试通过，原父测试44情景包含其中，所有后代回收、零重试。cargo fmt、cargo check全targets/allfeatures及原profile新编译均通过；实际756文件Cargo源码域、6GiB内存合同与完整结果逐字记录。它不是完整711树的19门CI。原nextest/rg归档、binary与版本输出也已精确恢复，运输失败保留；完整711源码和原19门继续独立推进。[167文件完整资格与工具原件](https://github.com/TrillionniumFoundation/hepta-runtime/tree/379ebd89f5031e5f875e9690b9cedc4ce7174f3d/qualification)。

## 8. 严格实验设计与剩余验收

继续推进的顺序由实际依赖决定：

1. October原source仍为40/88小时。连接复用pilot仅执行一次，首缺小时503，2次GET/2次TLS/0次socket复用，无新增小时；已保存全部回执，不把运输mock资格当真实吞吐改善。[运输原件](october_transport_pool/README.md)。
2. MSP B-W01的实际模型、官方直接编辑及LoRA对照已经完成；后续跨任务扩展必须独立冻结数据与信息预算，不能把现有评分数据变成新holdout。
3. T6有限共同bias族已精确拒绝，继续更大公共类策略的精确界及权重可表示性。保持原全部root风险和四组门，不通过改门完成任务。
4. 原四态ACT输入已捕获；继续实际factor范围、PRICE→ACT耦合及浮点执行条件。单独说明configured parent、source94a与候选的身份。
5. P1三源码已发布并通过23目标资格；继续完整711源与原19门CI。原gate7的2880 pass/1 fail/46 skip和后续未运行历史保持，平台跳过仍为跳过。
6. fresh32及October未来完整质量评价仍需原数据、supported cloud plan、数值profile及实际独立运行；环境资格、运输成功和编译测试都不计作模型泛化实验。

对比直接编辑、梯度训练及混合方法时，统一父模型、允许信息、实际质量口径和保留规则；分别记录数据取得、模型 forward、solver、梯度步、候选数、Agent 和编译成本。全部失败候选计入成本。改变表示的 MSP 臂单列其架构变化，并与拥有同等表示的训练臂比较。

## 9. 计算资源与当前可继续工作

优先检查 HeptaRuntime 的 Colab/Kaggle。ROG 正式 evaluate 的三个 Colab 账户返回 AUTH_KEYRING_LOCKED，三个 Kaggle 账户返回 HTTP_ERROR；本轮没有为这些错误启动云科学任务。随后通过原固定 bootstrap 检查 registered completed-target route，返回 ADOPTION_TARGET_ALREADY_CLAIMED、available_targets=0，未覆盖或重用已被占用目标。Mac/desktop 的所查标准 hepta-compute 路径不存在，不能据此断言整机没有其他安装。[既有正式 evaluate](cloud/README.md)。

本地会话工作区曾离线并发生任务目录消失，/tmp及/dev/shm亦非持久存储。源码与结果从已发布Git对象、原远端文件及保留运输chunks恢复，并逐SHA核对；没有为重建文件重复科学实验。后续新源码和原件同时保留于工具会话存储与Git。环境离线、SSH运输错误和provider认证错误均不计作科学失败或新的模型样本。

原目标仍有真实未闭合项，见 BLOCKERS.json。这里不报告虚构的连续运行时长、总完成百分比、全局最优或实盘收益。已经完成的代码、推导和实验逐批自动推送；后续更新以新实际证据修订同一报告。
