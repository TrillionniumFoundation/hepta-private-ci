# HCSN 干细胞基座：全仓审计、直接权重编程与真实执行

日期：2026-12-27。研究快照固定到文中提交；新增工作位于 `research/hcsn-direct-programmed-20261227-7ccdb09f`。本报告区分历史研究、本轮实际执行和仍需实证的能力。

## 1. 已经做出的决定和实物

结合结束前固定到 `48de20776b0e0cd863f6112b2c2295774f020d38` 的主线增量，最终选择为：**以紧凑可编程 HCSN 核心承接已知数值任务，分别配置 renewal / moving-implicit 动态技能、真实 Bayes 信念与有限规划，再扩展受保护知识、长期记忆和角色专用能力**。三档稠密主体保留为已验证的构造和容量候选，当前不作为默认执行路径。新同任务对照支持紧凑核心；尚无比较证明通用 foundation 的全局最优架构。第 2.2 节给出这次选择修订的依据。

已在 Pocket4 CPU 上直接写出以下完整 FP32 权重。构造没有读取训练样本，没有导入 Torch，没有梯度、优化器或 GPU 参数更新。随后在 Radeon 890M 上实际加载全部张量并测试；构造程序、评价程序和测试输入都有固定身份。

| 配置 | 层数×宽度 | 实际参数 | FP32 张量净字节 | GPU 评价峰值字节 | 冻结评价 |
|---|---:|---:|---:|---:|---|
| 0.1B | 24×1024 | 100,807,692 | 403,230,768 | 626,387,456 | 通过 |
| 0.5B | 30×2048 | 503,654,412 | 2,014,617,648 | 2,507,717,120 | 通过 |
| 1B | 38×2560 | 996,651,532 | 3,986,606,128 | 4,887,978,496 | 通过 |

这些模型的准确身份是**直接编程的 HCSN 研究基座**。已证明若干明确规则与动态原语可由 CPU 构造为可执行参数；尚未证明开放语言、多模态理解、跨任务基础模型能力或递归自我改进。存储参数量与已表达知识量必须分开记账。

完整模型在 Pocket4 的 `/home/alex/hcsn_direct_7ccdb09f/campaign_v1/models/{0p1B,0p5B,1B}`；父权重不覆盖，补丁在同级 `patches`。仓库保存可重建源码、每个张量的路径/形状/散列和完整评价。索引见 [CONSTRUCTION.json](evidence/campaign_v1/CONSTRUCTION.json) 与 [REMOTE_EVIDENCE_INDEX.json](REMOTE_EVIDENCE_INDEX.json)。

本轮还完成了两项实际执行优化：三档 `fft_dense_out` 模式通过完整 latent 与编辑验证，在固定 GPU 负载上分别取得约 **1.18／1.58／1.57 倍**的中位耗时改善；HIA 有限决策头经全网格整数分析压缩为三个有效策略，真实 ELF 减少约 **70.49%**。两项分别衡量推理负载与编译工件尺寸，均未被计作基础智能或知识量增长。原始失败与修正过程见第 5、8 节。

## 2. 全仓审计覆盖和主要研究结果

当前连接可见 41 个仓库：TrillionniumFoundation 37 个、ProfHepta 4 个。已核对全部当前默认头，为 41/41 默认头建立完整路径树依据：4 个变化头重新枚举，37 个提交未变的仓库继承前次同一提交的完整树记录。分仓执行 41 次 HCSN 检索，224 个命中中有 165 个上下文候选、59 个编码负载偶然子串。

主仓库固定到 [`beab161a409ec0c621d016065c632a7af905cae3`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/beab161a409ec0c621d016065c632a7af905cae3)：21,806 个文件对象、1,420 个 HCSN 命名路径、5,922 个分支头、248 个 HCSN 命名分支；另外发现 Hepta 和 hepta-runtime 各一个未合并 HCSN 分支。以上是初始审计快照，不把本轮新建分支混入计数。

覆盖索引不等于逐行证明所有文件、分支和历史。实质审阅重点是当前架构、数学定义、可运行实现、原始实验、角色合同、PFT 和 HIA 部署边界。完整固定头和限制见 [CURRENT_COVERAGE_ZH.md](audit/CURRENT_COVERAGE_ZH.md) 与 [CURRENT_COVERAGE.json](audit/CURRENT_COVERAGE.json)。

| 来源 | 实际对象 | 本轮判断 |
|---|---|---|
| main HCSNQ001 | 原概率 QVI、8 cell、166 参数、吸收/重置分布 | 保留真实 first-passage / reset 语义，作为专用概率动力学参考 |
| fixed-H / moving-boundary | `(x,v)` 或 `(x,v,b)` 相位系统、Call/Risk 场 | 场的解析式不等于整个流解析；逆控制和可达性有建设性用途 |
| paired renewal | 成对群体、可编程有限双稳态 | 专用记忆候选；双稳定点不替代长期任务与噪声鲁棒证据 |
| stem `143a05e…` | 三档 dense、双状态精确条件流、完整 latent | 当前最可落实的大尺寸主体；原有拟合过程不满足本轮字面知识填写约束 |
| runtime `9a799f…` | 8 神经元、6 活动格点、3 不应期、QVI 与 resolvent | 物理语义更完整，但现有 sender 只准改 40 个数、工件上限 128KiB，不能装入 1B |
| Hepta `da1756…` | v11 FP64、native phase、原 Full166 移植 | 多项仍为 SOURCE_ONLY，部署 v8 不能继承未验收能力 |

逐项来源见 [架构审查](audit/ARCHITECTURE_SOURCE_AUDIT.md)、[控制和 runtime 审查](LATEST_CONTROL_AND_RUNTIME_AUDIT.md)、[HIA 审查及执行](hia/README_ZH.md)。

### 2.1 必须保留的不利结果

旧 stem 的 Prediction 标准化测试 MSE：100M/500M/1B 为 **0.81299 / 0.66807 / 0.72150**，persistence 为 **0.13410**；Value 为 **213.1648 / 295.9890 / 154.7619**，TRAIN mean 为 **133.1431**，且 Value 只有 9 个终值标签。因此“大模型权重已经存在”与“共享主体已经提供有用基础表示”之间仍有实质距离。后续部分头和 worker replay 的窄域改善不能代替共同主体的跨角色正迁移。[原始冻结评价](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/EVALUATION_RESULTS_v1.json)

最新 main 的 feasible-target、Pareto、curvature-Pareto 是六个存储参数、四个自由坐标、64 步实验，仍使用导数拟合。聚合 GN 总 SSE 改善 92.55%，Risk 恶化 76.48%；common-curvature 使两路改善，但八次混合系数全为零，选择 Risk 梯度端点。它们支持逐角色接受条件，不证明全局 NDU 或基础智能最优。

更符合本轮约束的是**显式因果逆控制**：给定合法目标和当前状态，直接计算控制，独立自由运行误差 3.33e-16。但逐时可实现的物理控制未必由同一受保护共享权重表示；该研究的 128×4 设计存在 3.4884 的控制像残差。[完整数据和数学范围](LATEST_CONTROL_AND_RUNTIME_AUDIT.md)

### 2.2 最后固定的主线增量改变默认执行选择

工作期间 main 新增 11 个提交、86 个文件，固定到 `48de207…` 后完成增量审查。这是另一套 `foundation_20261227` 实现，包含 1,438 参数的 `CompactProgrammableStem`、moving-implicit 动态适配器、三档格点场及 Q24 HIA 插值。它与本轮 CPU-authored dense/GPU 工件是不同模型系列。

新增主线保存的同机 CPU 比较使用 1,694 个输入和 56 条轨迹／2,688 步：

| 新增主线实现 | 实际参数 | 最大场误差 | 完整 step 中位 μs |
|---|---:|---:|---:|
| CompactProgrammableStem | 1,438 | 5.3644e-8 | 241.065 |
| 0.1B 格点场 | 99,550,567 | 6.4388e-4 | 853.507 |
| 0.5B 格点场 | 498,550,119 | 2.7122e-4 | 882.141 |
| 1B 格点场 | 998,191,653 | 1.8853e-4 | 913.135 |

这些是既有回执，本轮重新核对七个核心源码的摘要，但未重跑其大工件。它们不能与本轮另一设备、另一任务的 GPU 秒数混算。该任务上紧凑程序更准确、延迟更低，说明已知函数应优先紧凑表达；新增容量应承载有独立价值的知识、记忆或残差。

新增 `HCSNCell.analytic_control` 已实现可达目标反解，15 例最大误差约 8.88e-16；实际 LEARN head 编辑进入状态方程，产生约 0.10634 的状态变化。其 logistic `belief_score` 仍与本轮真正 Bayes 后验不同；连续 Risk 修正也不等于 hard-reset 事件。两种物理 profile 应保留明确语义。完整新来源、原始比较及合同差异见 [MAIN_REFRESH_48de207.md](audit/MAIN_REFRESH_48de207.md)。

## 3. 干细胞角色与真实接口

| 职责族 | 实际角色 | 基座需要的能力 |
|---|---|---|
| PERC | Representation | 带来源、模态、时间、单位和缺失标识的表示 |
| MEM | MemoryRead | 版本可寻址、可撤销的长期事实，加短期状态 |
| PRED | Predictor | 动作条件预测，分别定义 survival、首次命中和事件数量 |
| CTRL | Value、Decision、Planner、Router | 明确收益/成本/折扣、合法动作、条件价值和规划 |
| VERIFY | Evaluator | 数值/语义不变量、独立结果、风险和资源检查 |
| ACT | ActionProposal | 类型化建议，经现有 owner/dispatcher 执行 |
| LEARN | Plasticity | 约束→候选→评价→采用→下一代际→回滚 |
| 横切 | Communication | schema、scope、epoch 和消息预算一致 |

旧 `CellRepresentationV1` 为 1..256 个 Q24 坐标、范围 [-8,8]；共享 encoder 的完整 latent 上限 4096。三档宽度在共享端口维数范围内，但 raw latent 不会自动符合 Q24 语义。`CellHeadV1` 最多 16 个 action 输出；`CellDefinitionV1` 仍有 `SparseConfig`，角色标签不自动更换后端。[源码映射](audit/STEM_CONTRACT_SOURCE_AUDIT.md)

本轮 runtime 接受显式 32 维 features，返回完整 hidden 和 12 个命名读出。会话私有状态绑定模型、scope、generation、revision 和散列。它是实际可调用的研究接口；正式 `NeuronModelPort / SharedEncoderDriver / CellOwner` 的生产采用仍需独立集成。调用者自报 scope 不是系统权限认证，原始多模态语义前端亦未由此获得。

审计快照中的原生 PFT V1 profile 还有具体容量约束：2..16 个 logical owners、每个 owner 一个 shard、每 shard 最大 64MiB。因此聚合上限为 268,435,456 个 F32 标量，原始 0.5B／1B 稠密工件超过这一上限。执行压缩降低引用 payload，仍需要单独验证 shard 布局、算子 ABI、owner 生命周期和发布事务，不能仅按总字节数推断已经可以生产采用。[当前 profile 来源](audit/MAIN_REFRESH_48de207.md)

## 4. 选择的架构：共同状态主体，加可分化的类型化算子

基座以事件和状态转换为中心。已知数值任务默认使用新增主线的紧凑程序；共享合同保留不同动态 profile、输入坐标及编辑边界，每个 neuron/cell 保存私有状态，角色通过适配器、读出、技能表和记忆分区分化。长期事实进入有来源、版本和撤销语义的存储；短期相位状态承担连续演化。这样可以复用主体而分别评价角色，不必把事实、动力学、权限和任务效用混成同一组匿名数值。

下面是选定的集成结构。已验证的数值原语、有限技能与研究会话分别支撑其中部分节点；正式 owner、语义前端和跨角色采用仍按第 10 节的验收条件推进。

```mermaid
flowchart TD
    I["带来源的输入、时间与单位"] --> C["紧凑 HCSN 私有状态核"]
    M["有版本的长期事实与技能记忆"] <--> C
    C --> S["Belief、Value 与 Planner 算子"]
    S --> R["七族角色适配器"]
    R --> O["CellOwner 与执行回执"]
    O --> I
    C --> L["LEARN 受约束参数编辑"]
    L --> V["VERIFY 保留能力与任务收益"]
    V --> C
```

基础干细胞不必在内部复刻聊天解码器。若上游提供经过验证的类型化坐标，语义前端可作为独立模块；共同基座仍须证明能在真实多角色任务中复用状态、知识和技能。当前十二条规则与有限二状态规划，距离这种跨任务复用还有明确的实证缺口。

HCSN 的直接优势是状态结构清楚：每通道的边界与 ready 状态可流式更新，状态存储随层数和宽度线性增长；冻结步内速率时可用精确仿射流，首次命中、重置和等待时间又能形成独立的可检验算子。代价同样具体：当前稠密矩阵计算随宽度平方增长；内部步长需要明确映射才能代表真实时间；冻结速率的精确性与收缩界不能直接推广到任意反馈网络。这些取舍比“是否沿用自回归/BERT”更直接决定干细胞是否可用。

本轮把已知规则放进受保护坐标。令 \(E\in\mathbb R^{D\times32}\)、\(E^\top E=I\)，规则矩阵 \(B\in\mathbb R^{12\times32}\)，则：

$$
P=I-EE^\top,\qquad W_{\mathrm{out},l}=\alpha_lP,\qquad
W_{\mathrm{head}}=BE^\top.
$$

输入为 \(h_0=Ex\)，每层为 \(h_{l+1}=h_l+\alpha_lP f_l(h_l,s_l)\)，输入与残差输出偏置为零。因为 \(E^\top P=0\)，逐层有 \(E^\top h_l=x\)，所以最终读出严格等于 \(Bx\)。该结论允许 \(f_l\) 内部具有非线性、门控和时间状态；FP32 实际偏差由后述测试另行检查。[构造代码](../../tools/hcsn/direct_programmed_stem_20261227/compile_weights.py)、[独立审查](INDEPENDENT_IMPLEMENTATION_REVIEW.md)

当前 \(B\) 只有 **36 个非零系数、12 条规则**，涵盖预测残差、continuation、指定效用、Bayes log-odds、预算与期限余量等。大矩阵由 DCT 基、投影、排列和明确增益构成，全部实际存储和执行，却不代表近十亿条学得的语义。这个设计优先保证已知计算可编辑、可解释和可保留；它也意味着十二条规则的正确性不能证明非线性支路有用，动态技能必须拥有真正读取物理状态的独立输出。

## 5. 三档 GPU 实测与实际权重编辑

三档均在同一组 16×16 输入上评价 3,072 个规则输出，全部张量散列校验通过、全部线性站点实际执行，十项冻结检查全部通过。以下为 Radeon 890M 原始记录：

| 配置 | 规则最大绝对误差 | 编辑后最大误差 | 分步/整段 hidden 最大差 | 整段前向秒数 |
|---|---:|---:|---:|---:|
| 0.1B | 3.27587e-5 | 2.59131e-5 | 2.38419e-7 | 0.465369 |
| 0.5B | 3.36885e-5 | 3.19310e-5 | 1.19209e-7 | 1.248445 |
| 1B | 3.36885e-5 | 4.36991e-5 | 2.38419e-7 | 2.240863 |

来源：[0.1B](evidence/evaluation_v2/0p1B.json)、[0.5B](evidence/evaluation_v2/0p5B.json)、[1B](evidence/evaluation_v2/1B.json)。改变初始状态确实改变 hidden，但规则继续满足误差门限。直接 CPU 仿射计算的误差约 1.78e-15，所测耗时 0.045–0.199 毫秒；应保留这个低成本基线。跨设备的单次耗时不能充当受控架构速度排名。

随后在 CPU 把折扣 0.95 改为 0.975。continuation、指定 NDU 示例分数、Bellman residual 都采用“reward + gamma×next_value”的正号约定，因此三行的 next_value 系数均增加 **+0.025**。实际修改 head 标量数分别为 **3,072、6,144、7,680**；主体不变，GPU 只装载补丁进行测试。三档父权重均逐位恢复，回滚输出差均为 **0**。这是一次可复现的目标定义修改，而不是已经证明新折扣改善真实效用。[补丁编译](../../tools/hcsn/direct_programmed_stem_20261227/edit_rules.py)

### 5.1 结构化压缩发现并保留了一个数值反例

三组 drive/time/gate 矩阵具有可用 FFT 执行的已知 DCT 结构，输出矩阵则可在实数算术中写成秩为 32 的投影补空间。CPU 已为三档构造完整因子，并逐项核对原矩阵及偏置；因子分别保存 122,916、282,666、414,770 个 FP32 标量。它们是另一种存储表示，不能继续按原稠密参数量命名。

但全因子化版本在第一档 GPU 验证中被拒绝：十二条规则、末端状态、流式输出和补丁均通过，完整 hidden 却相差 **0.00378109**，另一组初态下相差 **0.02618175**，超过原定 **2e-4** 门限。0.5B、1B 的这条全因子化路径没有继续宣称通过。该失败和当时的源代码、原始评价完整保留。

原因定位区分了两种浮点实现：先把完整投影矩阵逐元素舍入到 FP32 后乘法，与用 FP32 因子执行低秩乘法和消去，并不是同一实际算子。最大 hidden 差异位于全零输入的第一步；接近语义子空间的残差很小，随后 RMS 归一化的局部放大上界可达 1000。逐层实验中，仅恢复原 dense out、保留 FFT 支路，hidden 差降为 **7.48783e-6**，另一初态降为 **3.14671e-6**；反过来保留低秩 out、恢复原 DCT 矩阵，较大偏差仍然存在。

这个结果直接影响共同基座的验收：末端十二条读出通过，不能代替整个 latent 的保真。后续采用明确声明的执行模式保留原始 FP32 输出矩阵及其原 Linear 计算，不放宽既定 hidden 门限。[推导与存储范围](structured/DESIGN_ZH.md)、[失败评价](structured/evidence_v2/evaluation/0p1B.json)、[实际定位](structured/evidence_v2/DIAGNOSIS_0p1B.json)

### 5.2 修正模式的三档正式 GPU 结果

`fft_dense_out` 复用原始 out 权重文件，并对另外三个 DCT 支路使用 FFT。三档全部通过 12 项检查，包括完整 hidden、两种初态、完整 32 维语义、最终状态、流式执行、规则、已有 CPU 补丁与逐位回滚。相同 Radeon 890M、相同 16×16 输入、预热后的五轮交替计时如下：

| 父代规模 | dense 中位 ms | 修正模式中位 ms | 耗时比 dense／修正 | 最大 hidden 差 | alternate hidden 差 |
|---|---:|---:|---:|---:|---:|
| 0.1B | 185.715 | 156.747 | 1.185 | 7.48783e-6 | 3.14671e-6 |
| 0.5B | 814.238 | 514.190 | 1.584 | 2.04612e-5 | 4.70951e-5 |
| 1B | 1,515.921 | 962.532 | 1.575 | 4.50157e-5 | 5.55627e-6 |

这些是同轮受控比较，不能与第 5 节最初的单次整段耗时混算。两种初态下完整 32 维语义误差最大为 3.05176e-5；最终状态差最大 1.84774e-6，流式差均为 2.38419e-7，编辑后规则误差最大 4.56065e-5，回滚差均为零。

修正模式的实际注册参数与 buffer 字节分别为 **101,253,168／504,692,784／998,195,248**，约为对应原模型的四分之一；这里没有把激活、FFT workspace 或总设备内存算进去。引用文件的净 payload 略高，分别为 101,253,264／504,692,904／998,195,400 字节，包含保留而不再执行的少量 out_gains 元数据。原始大权重继续完整保留，没有通过删除父代制造存储节省的说法。

由于保留了 dense out，最终执行模式仍有随宽度平方增长的项；本轮改善的是实际常数、注册权重字节和测得耗时，没有宣称整个网络已降为 FFT 的渐近复杂度。

基础因子在 Pocket4 的 `/home/alex/hcsn_direct_7ccdb09f/structured_v2/models/{0p1B,0p5B,1B}`；运行时同时引用原父目录的 out 文件。执行身份、所有父 out 摘要、全部原始计时和检查见 [0.1B](structured/hybrid_v1/0p1B.json)、[0.5B](structured/hybrid_v1/0p5B.json)、[1B](structured/hybrid_v1/1B.json)。这闭合了该冻结负载上的执行压缩问题，未证明未知输入上的全局浮点等价或更广泛的任务质量提升。

## 6. Parameter Field Theory 如何成为可执行约束

本轮把 PFT 用作“声明参数空间、保护条件和可达范围”的方法。对读出 \(W\)，保护键为 \(K\)，新键为 \(H\)，目标残差为 \(R=T-WH\)。取 \(N\) 为 \(\ker K^\top\) 的正交基，令：

$$
\Delta W=AN^\top,\quad X=N^\top H.
$$

于是旧键精确保留；新目标可精确实现的条件是 \(R=RX^\dagger X\)。保护键若已张成整个空间，就没有非零的保留编辑方向。本轮 hard-edit 解及满秩冲突拒绝直接检验了这条边界。

需要参数场的平滑、局部性或耦合先验时，可声明 SPD 度量 \(M\succ0\)，令 \(M_N=N^\top MN\)。软目标问题及其解满足：

$$
\min_A \frac12\|AX-R\|_F^2+
\frac{\lambda}{2}\operatorname{tr}(AM_NA^\top),\qquad
A(XX^\top+\lambda M_N)=RX^\top,\quad\lambda>0.
$$

应以线性求解实现，不显式求逆。正则项给出唯一的受约束折中，不把不可达目标变为精确可达；有限锚点也不能证明任意未来输入都不变。数值秩、条件数、实际保存精度和最终非线性前向必须分别检查。[方法与范围](audit/WEIGHT_EDITING_LITERATURE.md)、[仓内 PFT 合同](audit/STEM_CONTRACT_SOURCE_AUDIT.md)

少量端点条件通常不足以识别整个参数场。已给定系数的前向方程或 FBSDE 唯一性，并不等于从输入/答案反推出唯一权重。直接编程需要补充明确的方程、参数图、先验及语义目标；本轮选择可检验的小型逆问题，保留不相容和不可识别情形。

## 7. 最新权重编辑研究带来的设计取向

以下六项已按正式论文页核对；表中右列是本项目的设计推论。

| 研究 | 有用结论与本项目取向 |
|---|---|
| [CrispEdit，ICML 2026](https://proceedings.mlr.press/v306/ikram26a.html) | 能力损失约束与低曲率编辑：VERIFY 要测实际保留能力，不能只看更新范数。 |
| [StableEdit，ICML 2026](https://proceedings.mlr.press/v306/ma26f.html) | 运行统计归一化、ridge 与条件性的长期稳定分析：连续写入需要记录尺度、条件和容量。 |
| [M-ORE，ICML 2026](https://proceedings.mlr.press/v306/li26ji.html) | 模态分离统计、固定正交编辑子空间与递归更新：不同模态不应共享未经验证的统计假设。 |
| [NeuralDB，ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/73cadd87a4070ad4d836e9cacac22670-Abstract-Conference.html) | 显式神经 KV 与门控检索：长期可编辑事实宜有独立记忆合同；预训练模型中的事实规模不是从零技能规模。 |
| [MoEEdit，ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/da8abfd153886b745278b40b5df0be93-Abstract-Conference.html) | 专家编辑同时保护路由输入：cell 分化要检查 Router 是否改变了其他角色的分派。 |
| [Tracr，NeurIPS 2023](https://papers.neurips.cc/paper_files/paper/2023/hash/771155abaae744e08576f1f3b4b7ac0d-Abstract-Conference.html) | 已知程序可编译成权重：支持直接构造算法，但已知排序/括号程序不自动成为开放语言基座。 |

这些研究共同支持模块化编辑、显式保留与独立评价。多数编辑器依赖已有表示、统计或梯度，不能直接充当新模型的知识来源；本轮的知识来自明确填写的规则、物理方程和有限决策模型。[完整文献审查](audit/WEIGHT_EDITING_LITERATURE.md)

## 8. 已经补入的动态、信念与 HIA 能力

**时间原语。** 两阶段生成矩阵分别定义吸收式首次命中和命中后重置，输出 survival、first-hit CDF、endpoint-ready 和 expected-renewal-count；后者可超过一。252 案例对照独立矩阵指数、积分、半群及高精度参考通过。概率最大误差约 2.28e-13，事件计数积分误差约 4.78e-15；均值反演只在其余参数固定且目标可达时识别 hit。等速率、零速率、极短时间和长尾均有检查。[结果](PHASE_PRIMITIVES_QUALIFICATION.json)、[复现](../../tools/hcsn/direct_programmed_stem_20261227/qualify_phase.py)

**有限 Belief/Value/Decision/Planner。** 17 个字面量槽位描述两状态、两动作、两观测的已知模型，CPU 完整展开策略树。先计当前状态的即时 utility，再按动作时长转移、观测，并折扣未来。H 统计决策次数；H=3 保留 128 棵树，H=4 达 32,768，故不能把它直接扩成无限规划。默认每代保存 317 个 float64 和 417 个 int32，三代均已物化。

独立资格记录包含 **598 次价值比较、460 次明确动作比较**；成本编辑对全部三步策略的折扣动作占用量恒等式误差约 4.09e-16。base、成本编辑、折扣编辑三代的动力学与观测张量逐字节一致，读回恢复一致。ready 概率 0.9 时，提高 emit 成本使根建议由 emit 切换为 hold，体现目标改变后的实际条件决策。这是独立的小型状态算子，尚未接入三档稠密主体。[实际结果](finite_control_qualification/QUALIFICATION.json)、[解释与限制](FINITE_CONTROL_REPORT_ZH.md)

**HIA 实际执行。** 已安装 Core v8/hia-direct 把 Q30 状态更新编译为真实 x86-64 ELF。baseline、candidate 各完成 400 个正常返回与 13 个异常 SIGABRT；另有 256 步真正使用前一步原生返回值的反馈链，与整数 oracle 完全一致，与宿主 FP64 流最大差 5.37735e-9。两者使用同一工件，因此结果为 unchanged。指数和流系数仍由宿主计算；独立全输入 native refinement 为 unsupported，v11 源码不能继承本次资格。[完整 HIA 证据](hia/README_ZH.md)

### 8.1 有限决策权重也已进入真实 HIA，并完成精确压缩

H3 的 128 个两状态 alpha 向量已直接量化为 Q32 权重，输入信念采用 Q30。完整版本和紧凑版本都经过真实 Core admission、direct emit、ELF encoding check 与隔离执行。在同一个 208-case 工作负载下，两侧各得到 **204 次正常返回、4 次预期 SIGABRT、零整数 oracle 不匹配**；终止确认与报告均完整。

独立有理数分析发现，合法 Q30 网格上只有策略 9、13、77 会成为赢家。逐区间端点验证仿射分数差，覆盖全部 **1,073,741,825** 个整数输入。紧凑程序因此只执行两个阈值分支和一个策略评分，执行源码中的 alpha 系数由 256 个变为 6 个，未增加新的量化误差。

| 原生工件 | 完整 128 策略 | 紧凑 3 策略 |
|---|---:|---:|
| ELF 字节 | 46,488 | 13,720 |
| 机器代码正文 | 36,602 | 1,721 |
| 函数栈帧字节 | 9,360 | 528 |

安装评估器在 `artifact_bytes` 目标上报告 improved，ELF 减少约 **70.49%**。这不是推理延迟收益或总优化净收益的证明。两版仍有两处与原 FP64 策略不同的临界输入，其中一处改变根动作，最大真实效用 regret 约 **6.8782e-11**；这些差异都在实际原生执行中观察并保留。另有 12 次原生决策参与宿主 Bayes 反馈，全部匹配整数 oracle。

加载器已改为一次读取并核验不可变字节，通过 sealed memfd 加载已验证 ELF；实际文件替换回归通过。源码的全网格算术证明与机器执行记录分开保存：安装工具对全输入 native refinement 仍返回 unsupported，Bayes 更新和物理参数计算仍由宿主完成。此处没有把一个小型决策头的验证扩称为整个十亿参数网络的 HIA 证明。[完整 HIA 决策证据](hia_control/README_ZH.md)

## 9. 会话运行、恢复及覆盖补充

新增 runtime v2 的三档实际 GPU 会话全部通过：冷恢复后的 hidden/规则差为零，不同 cell 的状态隔离差为零，流式误差不超过 2.38419e-7。九类非法请求被拒绝，包含混合布尔输入及把 False 冒充 generation；独立的原位张量写入回归检查通过。此前审查发现的三项实现问题已修复。这闭合了有限研究会话的具体错误，不替代正式 owner/provider 采用。[0.1B](evidence/session_v2/0p1B.json)、[0.5B](evidence/session_v2/0p5B.json)、[1B](evidence/session_v2/1B.json)

runtime 研究分支的路径枚举也已补齐：固定到 9a799f…，git ls-tree 记录 **52,701 个叶节点、40 个 HCSN 命名路径**。此前的局部树记录保留，完整元数据覆盖这一阻塞项关闭；内容与运行资格仍按各自证据判断。[完整树](audit/RUNTIME_FULL_TREE.json)

## 10. 距离通用干细胞 foundation 的剩余阻塞项

| 阻塞项 | 当前边界 | 闭合所需证据 |
|---|---|---|
| 语义前端 | 有明确工程坐标，尚无开放文本/图像/音频语义前端 | 带来源的真实模态输入、独立留出集、未知输入处理与组合任务 |
| 动态任务优势 | 时间与有限规划算子已核验；稠密规则不依赖动态支路 | 相同任务的状态消融、直接解析/检索基线及真实任务收益 |
| 规模收益 | 三档权重与 GPU 执行真实存在 | 在固定数据与预算下，质量随规模改善并抵偿成本 |
| 七族十一角色 | 部分规则和控制语义已落实 | 各实际角色合同、专属探针、共享表示的正迁移与路由稳定 |
| 正式 owner/provider | 研究 runtime 可调用，会话隔离通过 | NeuronModelPort、CellOwner 真实接入、服务端身份及采用事务 |
| 完整冷启动重放 | 有限会话冷恢复零差通过 | 跨进程崩溃、历史代际、真实 provider 与补偿日志的端到端重放 |
| 完整 HIA | Q30 原语真实编译执行 | 浮点、稠密矩阵、门控、记忆及角色路径的目标 profile 实测资格 |
| RSI 闭环 | 已知目标的可逆编辑与评价成立 | 独立发现缺口、构造改进、未来任务验证、预算内采用与长期保持 |

应继续优先攻“有效表示和任务收益”，而不是仅增加相同规则的存储展开量。每个新技能都需要说明知识来源、输入范围、改变的参数、保留的能力和独立评价；只有跨角色可复用且在未来任务上有效的部分，才逐步进入共同基座。

## 11. 可重现入口与交付索引

[模型与位置索引](MODEL_ARTIFACT_INDEX.json) 保存实际工件身份。复现使用新输出目录，保留冻结父代与结果：

| 工作 | 入口 |
|---|---|
| 三档 CPU 直接构造 | [compile_campaign.py](../../tools/hcsn/direct_programmed_stem_20261227/compile_campaign.py)、[规则定义](../../tools/hcsn/direct_programmed_stem_20261227/rules.py) |
| CPU 补丁与 GPU 核对 | [edit_rules.py](../../tools/hcsn/direct_programmed_stem_20261227/edit_rules.py)、[evaluate.py](../../tools/hcsn/direct_programmed_stem_20261227/evaluate.py) |
| 时间原语独立资格 | [qualify_phase.py](../../tools/hcsn/direct_programmed_stem_20261227/qualify_phase.py) |
| 有限控制三代与参考递归 | [qualify_finite_control.py](qualify_finite_control.py) |
| 原生 HIA 反馈链 | [native_runner.py](../../tools/hcsn/direct_programmed_stem_20261227/hia/native_runner.py) |
| HIA 有限决策与精确压缩 | [HIA control 使用说明](../../tools/hcsn/direct_programmed_stem_20261227/hia_control/README.md) |
| 会话、隔离与恢复 | [runtime.py](../../tools/hcsn/direct_programmed_stem_20261227/runtime.py)、[qualify_runtime.py](../../tools/hcsn/direct_programmed_stem_20261227/qualify_runtime.py) |
| CPU 因子构造与三档执行优化 | [compile_structured.py](../../tools/hcsn/direct_programmed_stem_20261227/compile_structured.py)、[hybrid_model.py](../../tools/hcsn/direct_programmed_stem_20261227/hybrid_model.py)、[qualify_structured.py](../../tools/hcsn/direct_programmed_stem_20261227/qualify_structured.py) |

