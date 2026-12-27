# HCSN 架构专项审计：共享干细胞与直接权重构造

日期：2026-12-27（America/New_York）。本文件是本轮 GitHub 全仓任务的 HCSN 架构专项，供主审计合并。所有科学数字均注明是仓库保存的历史结果还是本轮验证。本专项没有重新训练模型，也没有取得或重哈希 Pocket4 的 GB 级 checkpoint。

## 1. 结论

**继续推进共享基座时，应继承现有 `rsi_stem_20261227` 的输入条件化 Erlang 两状态 renewal 主体，并将用户此次要求的“CPU 上由 Agent 明确编写知识与算子权重”建立为独立构造模式。** 该选择基于已实现的三档主体、精确条件区间流、完整 latent、多角色共享和显式编辑位置；它是目前最容易落实为可测试基座的候选，仓库尚没有支持全架构族质量最优性的实验。

本次发现最相关工作在活动研究分支，并未合入当前 main。只看 main 的 HCSN 汇总会漏掉已经存在的 0.1B／0.5B／1B 完整模型、其不利评价及后续角色分化。已有三档训练走过 Torch／ROCm，使用显式局部导数和 ridge 解写权重。当前用户要求 GPU 只做测试，因此那些结果只能作为历史基线；新构造必须重新绑定来源、CPU 构造路径和评价身份。

最关键科学缺口是共享主体的有用表示和跨角色正迁移。三档参数物化、很多参数发生改变、局部 loss 下降已分别有历史记录，但首轮独立任务仍输给强简单基线。不能通过再分配十亿个存储元素关闭这个缺口。

## 2. 本轮读取与固定版本

本轮实时查询验证以下 refs，并完整读取了 32 份源码、数学说明、研究报告与原始 JSON 记录。本地副本逐个计算 Git blob，全部与 GitHub 返回身份相同。详见 `hcsn_audit_source_manifest.json`；这些文件中的历史研究均未在本轮重跑。

| 范围 | 本轮固定 commit | 覆盖 |
|---|---|---|
| hepta-private-ci main | `beab161a409ec0c621d016065c632a7af905cae3` | 当前 QVI 源码、12月27日汇总/未闭合项、稳定性、顺序编辑、监督编辑、fixed-H 和 HX 对照 |
| research/hcsn-rsi-stem-20261227-49878 | `143a05e75e0c2bc3bb2b7d23196316dff5968eb0` | 主报告、架构族、真实模型索引、原始冻结评价、model/config/editor、共享分化、理论 |
| research/hcsn-paired-renewal-20261225-bb0f | `26cec04b62cdc4e0b3fc9ac36dfd188e67f01d82` | paired renewal、真实模态编码与时钟比较、双稳态记忆与直接速率写入 |
| research/hcsn-hx-encoder-20261224 | `112f915f670bee4b1bb50156531bdcd006b264ee` | HX strip 路线及 HIA 相关实现说明 |
| research/hcsn-cremad-billion-local-20261128-e0bf | `4fe813c380cfa05013a39e770b0b75477c547b3e` | 旧 1,016,475,200 参数真实 encoder 的前向构造预注册协议 |
| research/hcsn-parameter-partition-20261222-518996 | `1f15243283b0e26380b466642b73bb41bd0153e0` | HCSNPD01 的实际有限参数分区与241项历史检查 |

按 `hcsn` 搜索实时远端分支，依次取得 100、100、48 条，继续页返回空、cursor 为 null，共 248 个命名命中。本专项没有逐个执行或语义审查这248个分支，亦未把分支数量当作独立科学模型数量。主任务的跨仓默认树盘点由根代理另行合并。

## 3. 各架构的实际对象与适用任务

| 架构族 | 数学与实现对象 | 适合的作用 | 关键代价 |
|---|---|---|---|
| HCSNQ001 概率 QVI | 8个cell、每cell 40 active格点＋8 age槽；166参数；Euler/FIFO、真实吸收/重置概率流 | First-passage、reset、等待时间的专门概率动力学基线 | 分布状态与格点推进成本较高；当前Rust源码明确research-only |
| 反射上边界概率网络 | 固定相对宽度，上壁随下壁移动，反射通量与延迟释放 | 需要概率律解释的专用cell | 与固定物理上壁、原吸收模型是不同生成元 |
| fixed-H 两状态相位 | 位置x、恢复v，Call/Risk为解析场，非线性ODE用数值积分 | 周期活动、相位协调、受控振荡 | 解析场不等于解析流；需处理相位/事件导数 |
| moving-boundary 三状态相位 | x、v、b；b指数松弛，x/v完整RK4；可选隐式单步逆解 | 边界控制、状态可达性、条件直接编辑的参考算子 | 逐步求根/场计算；共享权重可达性仍须检验 |
| 有限锚点构造 | n个目标锚点配n−1个cell与线性读出 | 有限规则、有限输入集的确定性知识写入 | 宽度随锚点数扩展；间隔小时大权重与条件数问题 |
| paired renewal 与反馈速率 | 成对群体、压力与相位，金融合同给定速度/边界 | 有限双稳态、时钟/放电率、专用记忆角色 | 长时噪声鲁棒和任务收益未由双固定点自动得到 |
| 输入条件化 Erlang stem | 每通道b/a两状态；每层drive/time/gate/out四dense矩阵；精确冻结率仿射流 | 共享事件/状态主体、多typed role读出，当前最可落实的候选 | 移除同层旧边界到率的反馈；dense成本、短期遗忘、通用表示尚待建立 |

来源：[当前QVI源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-neuron/src/hcsn_qvi.rs)、[架构族复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/ARCHITECTURE_FAMILIES_ZH.md)、[paired renewal](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26cec04b62cdc4e0b3fc9ac36dfd188e67f01d82/tools/hcsn/paired_renewal_20261225/README.md)。

### 3.1 选择 Erlang stem 的具体含义

对输入向量h先做无可训练参数RMS，再产生drive、time和gate。固定当前输入时，c,p,f∈[0,1]，内部时长Δ∈[.05,1]。核心为

\[
\dot a=\tfrac12(1-a)-fa,\qquad
\dot b=\tfrac34\left((3c+9p+4af)/16-b\right).
\]

令λ=.5+f、a*=.5/λ、b*=(3c+9p+4a*f)/16、r=.75。每个区间的精确流为

\[
a'=d_a a+(1-d_a)a_*,\quad
b'=d_b b+g a+(1-d_b)b_*-g a_*,
\]

其中d_a=e^(−λΔ)、d_b=e^(−rΔ)、g=(rf/4)∫₀^Δe^(−r(Δ−s))e^(−λs)ds。实际源码对λ≈r使用expm1和局部级数。输出是h加经过gate与out矩阵的边界残差，层间仍有稠密非线性变换。[model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/model.py)。

不变域为[0,1]²。同一输入率下局部差分的无穷范数因子不超过

\[
\max\{e^{-\Delta/2},\tfrac14+\tfrac34 e^{-3\Delta/4}\},
\]

Δ≥.05时约.9753099。该界只涉及给定相同输入的单元状态，dense层、residual与外部反馈没有包含在界里。局部遗忘性质提示应有多时间尺度和可寻址MemoryRead；不能用单元稳定性代替长时记忆能力。

该时间映射可结合，因此能够扫描。现有Hillis–Steele实现深度O(logT)、工作O(TlogT)，未实证融合线性工作GPU kernel的收益。连续dense模型也没有因为命名spiking而自动跳过静默计算。

### 3.2 为什么不把全局严格收缩作为全部cell的唯一目标

moving相位研究已区分稳定编码器和自主振荡器。严格自治收缩排除持续非平凡极限环，且会消除初态信息。finite-cascade的加权范数可放松小耦合，但历史四层强耦合例子需要约1.28×10¹⁰的范数条件数，原坐标实际瞬态放大18,654.77倍。运行时应同时测幅度、数值精度与外部任务，不只读一个小于1的收缩系数。[理论与记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/research/hcsn_audit_20261227/RESEARCH_ZH.md)。

paired-renewal已有直接写两稳定放电率的窄构造：.38/.62、.36/.64、.34/.66三组192帧误差约10⁻¹⁴；.20/.80在保持合同范围和共用drive时不可达。它是显式标量目标的逆解，可作为专用记忆模块候选；语义标签并不直接给出这些目标。[原记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26cec04b62cdc4e0b3fc9ac36dfd188e67f01d82/tools/hcsn/paired_renewal_20261225/MEMORY_ZH.md)。

## 4. 三档既有实物与质量：必须同时读

活动stem分支记录真实物化、完整前向、整网局部编辑及逐张量差分：

| 档位 | 层×宽 | 实际参数 | 首轮尝试/接受 | last相对初始化净变元素 |
|---|---:|---:|---:|---:|
| 0.1B | 24×1024 | 100,780,041 | 64/46 | 42,867,251 |
| 0.5B | 30×2048 | 503,599,113 | 128/110 | 314,457,142 |
| 1B | 38×2560 | 996,582,409 | 192/156 | 500,835,016 |

以上为保存报告的历史记录。选中best64与更晚last不是同一个制品，报告中的last净差分不能当作best64覆盖率。原始冻结评价JSON明确列出Torch `2.13.0+rocm7.14.0`、AMD Radeon 890M、FP32 state和batch8；本轮读取的JSON与文字表相符。

| best64 | test Prediction标准化MSE，越低越好 | test Value USD² |
|---|---:|---:|
| 100M整网 | .8129912180334482 | 213.16481017673175 |
| 500M整网 | .6680747258224101 | 295.9889817851917 |
| 1B整网 | .7215040383390028 | 154.7618690689938 |
| 100M head-only | .7385967896091028 | 159.43353003750593 |
| Persistence / TRAIN mean | .13410487315511546 | 133.14310175165937 |

Prediction有1261个test窗口、29003个有效行；Value仅9个终值标签。首轮三档Prediction均逊于persistence，Value均逊于TRAIN mean，1B未编辑初始化的Value还优于其编辑后结果。因此不存在“已建立基础智能，只欠继续放大参数”的证据。[原始评价](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/EVALUATION_RESULTS_v1.json)。

后续加入原始观测旁路与增量头，100M dev标准化MSE从persistence .014598458050到.013685464579，但同尺寸初始化主体已达.013694584571；MAE变差，lag1的原单位MSE与MAE更好。worker transfer的100M dev log MSE为1.477938430，初始主体为1.472041948；metadata读出Brier .062108509优于transfer .069526997。历史结果仍未证明主体学习的跨角色正迁移。

另一方面，100M未来207个worker结果中，相对metadata的耗时log MSE改善约1.777%，反变换位置MAE改善约6.837%；概率log loss恶化，Brier优势极小且子群反向。该观察支持窄域advisory用途的继续评估。它是离线future replay，不是已运行的前置调度策略，也没有测全局NDU。[主报告第7至9节](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/HCSN_Stem_Architecture_Audit_20261227_ZH.md)。

模型索引列18份Pocket4完整容器，声明其索引没有重新读取/哈希GB权重；1B initial residual、1B worker、500M/1B initial worker以及1B共享bundle仍有未完成项。当前审计不能把原机存在记录解释为本执行器已加载它们。[模型索引](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/MODEL_ARTIFACT_INDEX.json)。

## 5. 直接权重编辑目前解决了什么

### 5.1 精确有限写入

对固定特征，保留矩阵K、新输入X、目标D、当前Θ，取Q为ker(K)的正交基，在ΔΘ=QZ下求增广最小二乘。精确算术有KΔΘ=0。实际实现必须检查原始锚点泄漏、目标残差、增量范数与真实自由运行。K满秩时只能零更新，增加存储并不改变既定特征的可编辑秩。[顺序编辑器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/tools/hcsn/sequential_preserved_edit_20261227/README.md)。

### 5.2 时序可达性

各时间点存在物理逆解，并不保证同一组共享权重能实现全部目标。所需控制残差必须在X ker(K)的像内。旧报告保留一个真实反例：错误沿用旧轨迹特征时，teacher forcing表面损失改善，但自由运行SSE从.0218984变成.0240121。新方案应在计划状态上重新计算特征，并在实际递归上验收。

固定6控制、64步研究用前向敏感度和Gauss–Newton使总SSE从4.1150到.62969，但Risk通道恶化；这是导数优化且任务很小。后续双目标真实接受改善了两路误差，也未建立全局NDU最优。

### 5.3 当前stem编辑器的实际身份

`weight_edit_train.py`不调用autograd/BPTT，但显式计算CE/MSE局部导数、gate导数、固定入射状态的一步drive/time有限差分，再通过ridge写矩阵列。没有跨层全局BP与没有任何学习计算是两件不同的事实。以本次用户的严格要求，应停止采用该GPU学习路径，保留它作为对照；新权重必须来自CPU显式构造规则与有来源的知识表。[源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/weight_edit_train.py)、[独立审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/WEIGHT_EDIT_REVIEW_ZH.md)。

## 6. 与本次用户目标相符的构造架构

推荐将可直接编程的能力明确分成三块：

1. **解析动力学与确定性算子。** 把已证明的renewal流、状态界、时间尺度、单位变换、稳定滤波、简单逻辑/数值规则写成可审核参数。它们是实际算法先验，能直接通过独立数值问题检验。
2. **有来源的知识与约束写入。** 为明确的符号key、类型化事件/状态、合法目标值建立CPU知识编译器。每次权重写入保留“知识/规则→特征约束→参数块→测试”映射；使用原始锚点检查矛盾、秩耗尽和量化后的保持。自然语言语义编码若未经训练或验证，应维持独立的未完成状态。
3. **可分化的typed角色头与显式MemoryRead。** 同一个完整latent共享给Representation/Predictor/Value等角色；执行提案、风险、资源、概率和confidence必须分别有单位与监督。来源/撤销/版本化长期事实可由MemoryRead维护，短期b/a状态不能承诺无限记忆。

Parameter Field Theory可用于把明确边界条件、任务约束和保持条件转为参数反问题。存在性、可辨识性与条件数仍须检验；一个输入/最终输出约束通常不足以唯一确定全网络参数，也不自动提供未知模态的语义表示。该框架的优势是让显式知识构造可验证，而非把未给出的知识当作已完成的权重。

HIA适合承接确定性数值核、typed ABI、状态和代际检查、显式执行计划。应把Python/NumPy参照、HIA原生内核和完整端到端HIA分别记录。现有Q30边界核或HCSNPD01分区并不表示完整大主体已由HIA原生执行；新编译器应对实际生成字节与数值行为建立独立对照。

### 三档体量的记账

每档报告完整实际存储元素、前向实际访问元素、非零元素、独立构造自由度、数学常数、固定共享矩阵、已写事实/规则数、有效约束秩和未使用容量。确定性正交/傅里叶矩阵可作为有用基底，但不能把其每个稠密元素都宣称为独立学到的知识。复制同一个单元、padding或未使用权重不能算新能力。

## 7. 可验收优势与剩余工作

可立即验证的优势是：非token事件接口；明确状态与reset；受限动力学的精确区间流；同输入latent的多角色共享；语义参数/约束定位；局部写入及版本回滚；CPU上确定性构造。需要新的任务数据支持的优势是：长期记忆、跨模态语义、少样本迁移、优于简单规则/初始主体的额外收益、真正全局NDU和改进器自身RSI。

下一步依次验收：

- 三档CPU直接构造完整权重和来源清单，所有实际权重由声明规则决定；GPU学习更新数严格为0。
- 结构化有限知识/算子集的真实前向正确性、矛盾编辑拒绝、撤销和保持；独立留出组合任务检验可组合性。
- 在所有尺度保留no-change、确定性规则、精确记忆、head-only及同规模初始化主体对照，报告有效约束与净收益。
- 完整latent、scope/owner/generation/单位/schema契约通过后，再接Neuron/Cell canonical consumer；输出提案不自行授予执行权限。
- 将记忆时间常数、显式MemoryRead与相位专用cell按真实长期任务比较，避免把严格收缩和永久双稳态合并成不相容目标。
- 对尚未具备语义前端、真实多角色监督或实际checkpoint访问的项目保留明确状态，用可复核新结果关闭。

本专项完成的是当前源码和证据的实质审阅、发现活动stem主线及其真实瓶颈。历史科学实验和远端模型是否可加载仍需主任务继续执行，不能将本文算作三档foundation能力完成。
