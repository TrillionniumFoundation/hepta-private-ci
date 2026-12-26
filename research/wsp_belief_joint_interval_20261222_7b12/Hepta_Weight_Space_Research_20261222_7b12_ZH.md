# Hepta Weight-Space Programming：实机权重、严格消融与 HIA 原生接入

日期：2026-12-22；用户时区：America/New_York。

## 研究结论与交付

Hepta Neuron 的解析结构可以把部分权重编辑变成有明确语义的约束规划。本次完成真实checkpoint分析、64开发/128确认世界的12臂实验、精确约束诊断，以及真实HIA区间运算与拒绝后参数恢复。最明确的发现是：Belief、停止边界与Call/Put符号必须联合处理；局部拟合目标已求到最优附近，仍可能无法实现端到端行为目标。

当前证据不支持“GPT直接理解全部权重、无需梯度即可普遍取代训练”。本次LP与同参数域Adam的模型质量接近，二者都有真实退化；在线联合守卫较好，但带来额外父策略参考和运行成本。Pocket4的市场未来评价被数据链路阻塞，不能用研究模型仿真收益替代。

| 仓库 | 已推送内容 | 入口 |
|---|---|---|
| heptatrader | 实际base/adapter、有效低秩变化、训练状态、原部署C++行情源诊断 | [PR546](https://github.com/TrillionniumFoundation/heptatrader/pull/546) |
| hepta-private-ci | 冻结实验、12臂双law结果、精确界、负例、独立FOSD、开发union研究 | [PR8790](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8790) |
| hepta-runtime | HIA区间核、49词修改域、质量拒绝与196词恢复、冷重放 | [PR558](https://github.com/TrillionniumFoundation/hepta-runtime/pull/558) |

交付为已推送的研究分支和草稿PR；不合格候选没有推广到生产，失败结果与未闭合事项均保留。

## 一、Pocket4：真实模型和当前训练状态

本次直接读取Pocket4。首次观察20:05:31，刷新21:06:54；两次base与adapter内容哈希相同。

| 对象 | 实际身份 |
|---|---|
| base | 643,835,514 bytes；SHA-256 `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204` |
| adapter | 9,988 bytes；SHA-256 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` |
| candidate | `8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a` |
| base revision | `e4e9ddf21a7b1903b7acffd8814ad4307bf63a67` |

实际base来自`convaiinnovations/laya-multilingual`，配置encoder为`jhu-clsp/mmBERT-base`：22层ModernBERT、hidden768、12注意力头、vocab256000。按固定descriptor读取的17,504B safetensors目录含170个张量、321,908,998个存储元素，其中321,908,995个为F16、3个为F32，偏移连续覆盖载荷。配置dtype=float32不能替代磁盘载荷dtype；运行时转换另行核验。上游配置里的15,987 updates/4 epochs/4.97h不是本机训练回执。

adapter有6个有限F32张量、2,379个存储系数；历史清单报告2,251个改变。形状为scorer1 A[2,768]/B[4,2]、scorer3 A[1,768]/B[1,1]、ACT A[1,64]/B[2,1]。PRICE与ACT目标分开：ACT是本地回答/升级，不是买卖动作。既有64个PRICE、80个ACT更新属于历史，`pnl_reward_used=false`。

### 活动加载路径和掩码已经核实

| 模块 | 完整基座形状 | 实际可写支持域 | A/B形状 |
|---|---|---|---|
| scorer.1 | 768×768 | 输出行0–3、全部输入列 | 2×768 / 4×2 |
| scorer.3 | 1×768 | 完整输出行 | 1×768 / 1×1 |
| act_head.2 | 2×256 | 两输出行、仅输入列0–63 | 1×64 / 2×1 |

因此小adapter形状是掩码设计，未发现形状错配。3,968是允许受影响的矩阵位置数，不是3,968个独立自由度；各低秩更新仍受rank≤2、1、1约束。

活动systemd drop-in、/proc、包装配置、内部source pins、launcher及train/predict调用链均已追踪。磁盘主unit指向566298...，实际controller指向08082d...；两个drop-in解释差异。活动model.py为64bfa801...，变化限于tokenizer加载；两个adapter类AST保持相同，resident_model.py字节相同。已核installed Laya CODE_BLOBS与实际文件一致。

磁盘F16载荷在实际loader中转换为FP32参数；已追踪Python路径未显式进入autocast，配置amp_dtype=bf16不能当成本轮观察的BF16执行。HIP是PyTorch下层runtime，保持同一adapter映射。本轮没有活动GPU worker前向，未声称所有GEMM算术均为FP32。

[活动源码、配置与精度溯源](https://github.com/TrillionniumFoundation/heptatrader/tree/e31163ceb49199346218e75420b298063c46b17d/docs/research/wsp_checkpoint_20261222_7b12/model_mapping)。


精确因子乘积比较显示：scorer1的3,072个有效坐标均改变，增量Frobenius范数约0.006038993；scorer3的768个均改变，约0.001952419。ACT当前128个有效坐标非零，但父工件没有对应ACT因子，未擅自把父ACT当零。这是加到base和运行时F32舍入之前的因子乘积分析，非质量提升证明。

21:49:57 America/New_York的新只读观察确认：controller记录时点21:49:26，ADMITTED=0、RUNNING=0、COMPLETED=114、FAILED=2。常驻controller不等于训练worker；历史作业从固定parent开始并重置optimizer，不能解释为同一模型累计训练114轮。

首次观察等待新的成熟标签；21:06刷新为`HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE`，原因`HOST_FULL_MEMORY_PSI_PRESSURE`，full-memory PSI avg10=12.06、avg60=5.95，admit_new_worker=false。同期MemAvailable约13.07GB，PSI停顿不等于可用内存为零。hold下未返回的mature字段保留null。21:49新观察仍为同一hold原因与admission=false，两控制服务active/running、采样无直接worker子进程；evaluator准入文件为11月3日旧证据，不用于声称当前准入。采集器最新段209次SOCKET_CONNECT_FAILED、0有效quote，candidate仍要求独立未来评价。

### 行情源已经定位到具体终态缺口

21:16只读扫描原OMS journal的47,519行、53,092,563 bytes；固定descriptor前后稳定，SHA为`1ca0aac88a70ba36cac799b2e6b91805f2a08ab2debc5cf0682a8048a04a2e80`。检查点之后只有3条匹配的生命周期事件：

| 原行 | 事件 | 状态 |
|---:|---|---|
| 47,511 | broker_order_accepted | Accepted |
| 47,512 | place_sent | submitted |
| 47,513 | broker_order_status | PreSubmitted |

后缀没有匹配execution，也没有有效Cancelled/ApiCancelled零成交终态。部署release为9682cca；原catch-up C++文件与所读main逐Git blob相同。离线编译未改动的原函数，去身份化实际输入复现`IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID`，定位到“已受理但没有完成或零成交取消”的最终分支。

合成控制仅在离线内存运行：增加broker_error仍拒绝；身份完整的合成零成交取消可通过；错误correlation再次拒绝。它们不是订单真实终态，未写生产journal。原数据提取用Python JSON，没有冒称运行生产journal parser；C++业务判定函数本身未改。

必须由原broker/session权威记录确定终态并走既有reconciliation，不能从PreSubmitted推断零成交或清空日志解除检查。执行服务启动拒绝、gateway未就绪和quote缺失的链条，解释了为何重复训练不能补出未来标签。本次0 broker调用、0服务变更、0模型参数写入。[现场证据与复核代码](https://github.com/TrillionniumFoundation/heptatrader/tree/3576ba394b3847255ccec79c718216edf4df91b2/docs/research/wsp_checkpoint_20261222_7b12)

## 二、最新论文：能迁移的方法与实际复现边界

本次核验一手论文、作者网页和官方仓库；论文报告与本次自行执行结果分开。

| 工作 | 与Hepta相关的内容 | 实际边界 |
|---|---|---|
| [MIT Sparks WSP](https://rikiyat.github.io/blog/weight-space-programming/) | LLM编写参数修改程序，结合结构与有限前向反馈 | 无梯度仍有数据、模型调用和候选选择，不是只观察静态权重 |
| [WSP vs GRPO](https://arxiv.org/abs/2612.25872v1)，12-16 | 区分格式/终止恢复与已可解析样本上的内容能力 | 特定编辑器、模型和预算，不能推广为所有WSP均无效 |
| [Sim-to-Real Policy Repair](https://arxiv.org/abs/2612.17806v1)，12-11 | 通过部署轨迹定位观测/动作尺度和接口不一致 | 使用100条训练与20条部署轨迹；修改幅度错误仍会退化 |
| [Contrastive Covariance Filtering](https://arxiv.org/html/2612.31817v1)，12-19 | 用任务/通用输入协方差闭式修复LoRA漂移，保持输出因子B | 有[官方代码](https://github.com/SoheylM/ccf-lora)与adapter；需要激活数据，不是权重外观分析 |
| [ModelRx](https://arxiv.org/html/2612.32829v1)，12-20 | 失败/健康激活诊断、条件干预编译、能力底线和落盘复验 | probe依赖激活数据，部分acceptance重用；本次未找到可核官方代码/checkpoint |
| [R³](https://arxiv.org/abs/2612.35479v1)，12-21 | 对编辑器演化和可迁移修改程序提供线索 | selection panel与fresh-seed结果不同，选择增益不等于泛化 |
| [SAND](https://arxiv.org/abs/2612.35187)，12-21 | 研究WSP与test-time reasoning的差距和组合 | 额外推理预算不应计作同成本纯权重收益 |
| [Theta](https://arxiv.org/abs/2612.25075)，12-15 | 学习权重潜空间与参数生成 | 依赖预训练权重模型，潜变量精炼仍有梯度，完整成本不能归零 |
| [WeightBench](https://arxiv.org/abs/2611.18553) / [WeightCode](https://github.com/Gen-Verse/Weight-Intelligence) | 权重任务、数据角色与统一比较 | toy植入缺陷不替代真实checkpoint；原仓已有SCAN回放，不重复计本轮贡献 |

[REA](https://github.com/morluto/rea)提供工件调查、工具调用和证据组织流程。Hepta可借鉴“固定工件—定位机制—提出补丁—验证—回滚”，但REA不是已经验证的神经语义编辑算法。

ModelRx在SwiGLU类槽位编译条件响应，典型形式为\(\tfrac12s^2\sigma(\kappa s)\)。E6是tanh结构，没有相同gate×up乘法结构，不能直接拷贝公式声称复现。神经元排列或表征基变化也可保持函数而改变权重外观；GPT需要架构、输入语义、激活与受控干预证据，单个“大权重”不是因果缺陷。

### 本次真正复现的外部部分

固定官方WSP-vs-GRPO commit `a9cfdb72605d3ad4230113fa683582ed620ce9b9`，核验10个MIT文件字节/Git blob，复算40行聚合数据；恒等式最大残差3.55e−15。317条合成协议行与未改动的官方固定有效组诊断一致，16项协议测试通过。

按作者报告，总体改善设置数GRPO18、WSP12；固定基线已可解析组GRPO12、WSP1。公共仓库未提供原始逐样本预测，所以这里没有重新计算原论文p值，也没有重新运行这些LLM。ModelRx/R³等缺少可核完整实现时，本次是方法和公式复核。下述真实E6实验是Hepta自己的实验，不冒称这些论文的完整能力复现。[复现记录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4253035475e993f35d92d43e6a8b6a18d34f1e70/research/wsp_belief_joint_interval_20261222_7b12/literature)

### 新增CCF与实际低秩工件的对应

CCF使用

\[
A'=A(S_c+\varepsilon I)(\mu S_g+S_c+\varepsilon I)^{-1},
\]

以FP64 Cholesky求解并保持B。它是激活分布加权的局部二次目标最优解，不自动保证完整模型质量或NDU。[方法来源](https://arxiv.org/html/2612.31817v1)

对Pocket4，两个768维PRICE输入若处于不同激活位置，不能仅凭维度相同就共用协方差；64维ACT又是另一接口。以冻结base为参考时可过滤当前A；若以父adapter为参考，真实增量为\(B_cA_c-B_pA_p\)，不能只过滤当前A并声称已约束父差分。组合表示可能增加rank，需核实际loader与可写域。此映射是本次对实际参数结构的分析。

固定官方 CCF commit `ee379b9b6b6df4d8bc97606008e8b8ae14998131`，原样封存10个源码/许可文件共65,190B。现成环境没有Torch，因此执行的是独立NumPy算法验证：34项检查、31次小矩阵算子调用，0模型前向/梯度/生产参数写入；没有冒称官方PyTorch路径或论文LLM质量复现。

正确Cholesky解与独立公式误差约2.03e−16；错误乘法顺序误差约.02579。μ=0在F16/F32/F64均逐字节保持身份。已核验LoRA内部基变换、父差分组合rank与dtype恢复；反例还显示滤波器欧氏算子范数可达1.312645，不能把广义协方差收缩解释为所有扰动或端到端损失下降。

新增实际接口缺口：Hepta wrapper是`.A/.B`，官方CCF自动发现寻找`lora_A[adapter]/lora_B[adapter]`。需要显式参数与激活桥接。PRICE两个层不能共用统计；ACT只能用所选64个输入坐标的二阶矩。当前没有这些层的冻结实际激活，没有生成或评价真实CCF候选。[独立算法复现与原始代码](https://github.com/TrillionniumFoundation/hepta-runtime/tree/6adc43a4d692ad51d59304566194496f6c468318/experiments/weight/ccf_core_math_20261222_7b12)

## 三、解析算子正确为何仍不能保证收益

研究对象为仓库真实E6 renewal checkpoint，结构85→48 tanh→4。最后196个F64为4×48 readout权重与4个bias；可写Belief索引144–191、195，共49词，其余147保护。

六动作分数为

\[
[0,Q_1,Q_2,Q_3,1-2p,2p-1],
\]

最后两项是Put/Call，decoder选择第一个合法最大值。Belief既影响概率评分，又影响终端相对continuation Q的排序，小参数变化可能改变调用次数、费用或终端符号。

### Brier、停止和符号需要联合约束

父概率\(p_0\)、候选\(p\)、真实后验\(q\)的Brier差为

\[
\Delta B=(p-p_0)(p+p_0-2q).
\]

对全体\(q\in[L,U]\)不恶化的概率域是

\[
\mathcal B=[0,1]\cap
\begin{cases}
[p_0,2L-p_0],&p_0<L,\\
[2U-p_0,p_0],&p_0>U,\\
\{p_0\},&L\le p_0\le U.
\end{cases}
\]

但p0=.4、q=.48、p=.55时，校准误差平方从.0064降到.0049，Put期望+.04却变成Call期望−.04。简单夹到.5又可能在first-legal平局中选择STOP；严格Put区间需要处理nextafter(.5,−∞)。联合域还需保护停止动作，Put→Call要求整个区间支持q≥.5，Call→Put要求q≤.5。

若状态、转移、费用、合法掩码、Q与停止路径均保持，且每个可达状态真实posterior都被区间覆盖，安全符号变化将终端二点payoff质量移向较好结果，得到一阶随机占优。因此期望payoff不降、loss-CVaR不升，调用/费用/完成率不变。

本次bank[7]±1e−10只是learned law的数值包络，不是independent law统计置信区间。若完全未知q∈[0,1]，鲁棒Brier域只剩父概率单点，unknown_joint因此为identity。

### 逐状态可行不等于共享权重可实现

466个开发状态共用49个参数。每行都能投影到安全概率，并不意味着同一参数向量能同时实现。原规划器还提前固定teacher选择的单一动作分支，进一步缩小可行域。逐行controller、共享权重和全局策略目标必须分别核验。

## 四、真实checkpoint的冻结消融实验

### 数据和信息顺序

- 科学source：`f3f73e2a24371ddea2d72e50733649bb4c50d298`；协议SHA：`f91d69794557cf03fefc9e21ecf1289c5221ca29ed18e612e687a97ca57d74b8`。
- 64开发世界，IID/OOD各32；128确认世界，各64。
- 确认排除6,032个历史语义世界与64开发世界；独立核实交集为0。
- 候选字节先冻结，再抽确认；全部确认动作先封存，再计算两个law。
- 12臂×2law×128世界，共3,072个完整payoff PMF；无轨迹采样，不因亏损排除样本。
- loss-CVaR95取所有world等权混合PMF的最坏5%损失，不是单world CVaR均值。
- OOD相对原E6训练域；编辑器已见该域32个开发世界，不称编辑器零样本迁移。

LP和Adam同49坐标、同±1/16 box、同数据和目标：

\[
f(\delta)=\frac{\|\Phi\delta-t\|_1}{n}
+\frac{100}{m}\sum_i\max(0,(A\delta-b)_i)
+\frac{10^{-6}}{49}\|\delta\|_1.
\]

Adam冻结8,192步、lr=.01，无确认后调参。这是有限单配置同参数域比较，不是全网络BP或计算量匹配竞赛。

### 全部12臂结果

以下为相对parent的变化，mean越大越好，loss-CVaR变化越小越好；单位是研究任务payoff，不是货币收益率。

| 方法 | learned Δmean | learned ΔCVaR | independent Δmean | independent ΔCVaR |
|---|---:|---:|---:|---:|
| parent | 0 | 0 | 0 | 0 |
| old49 | +.002814650 | −.001143763 | +.004771515 | −.001881903 |
| old_gradient49 | +.002926700 | −.001143763 | +.004993915 | −.001881903 |
| lp49 | +.000768041 | −.004664197 | +.000774799 | −.004763904 |
| adam49 | +.000788179 | −.004598209 | +.000788262 | −.004682564 |
| brier_only | +.001262969 | −.000135307 | +.003098764 | −.000916670 |
| stopping_only | +.005704338 | −.000529521 | +.007144172 | −.000735130 |
| joint_no_sign | +.005709624 | −.000533023 | +.007153895 | −.000741571 |
| joint | +.005732196 | −.000533023 | +.007186776 | −.000741571 |
| joint_gradient | +.005886677 | −.000533023 | +.007451565 | −.000741571 |
| unknown_joint | 0 | 0 | 0 | 0 |
| analytic_joint | +.011950857 | −.002299072 | +.016034329 | −.002947997 |

parent learned mean=.200030422、CVaR=1.278303224；independent mean=.212557319、CVaR=1.275605114。前五臂为父/纯参数候选，后七臂含在线controller。完整Brier、calls、fee、分域和逐world值均已发布；科学图按此分类，没有伪造统计误差棒。

LP与Adam总体接近：LP尾部风险略好，Adam均值和Brier略好。IID的LP−Adam均值差两law均−9.765625e−5，OOD分别约+5.7380e−5、+7.0731e−5，四个诊断95%区间都触及0。LP代理目标较低不等于模型质量更优。

### 聚合增益掩盖的退化

| 方法 | learned退化world数：mean/CVaR/Brier | independent退化world数：mean/CVaR/Brier |
|---|---:|---:|
| lp49 | 1 / 1 / 22 | 1 / 1 / 22 |
| adam49 | 1 / 1 / 28 | 1 / 1 / 25 |
| brier_only | 7 / 3 / 0 | 7 / 3 / 7 |
| joint_no_sign | 2 / 1 / 0 | 2 / 1 / 7 |
| joint | 0 / 0 / 0 | 0 / 0 / 7 |
| joint_gradient | 0 / 0 / 0 | 0 / 0 / 7 |
| analytic_joint | 0 / 0 / 0 | 2 / 0 / 16 |

分母均128；world聚合Brier与逐可达状态Brier是不同层级。独立审阅完成1,280项精确CDF比较：learned下joint、joint_gradient、analytic_joint均128/128 FOSD，去掉sign则126/128。independent下joint、joint_gradient经验128/128，但后验覆盖前提不成立；analytic_joint只有126/128。

learned覆盖57,579/57,579全状态及961/961父结构可达状态；independent对应均为0，每个world都有正占用漏覆盖，最大bank/posterior偏差约.05371557。

### 三个真实负例

**停止边界，case37。** 父p=.3795485998→LP .3807193363，Put分数从.2409028004降到.2385613274，跨过固定WAIT分数.2390520025。Put→WAIT使两law均Δmean=−.00625、ΔCVaR=+.00625、calls1→2、fee0→.00625。这是Belief编辑改变停止行为，不是解析首达算子被改坏。

**符号约束，case42。** 去掉sign时p从.4813586493升到.5046309910，Put→Call；learned posterior=.4929948203确在包络内，仍使mean下降.0022416575。Brier加停止保护不足。

**后验错设，case34。** analytic_joint使用bank=.4979586210，把Call改Put；independent真实q=.5087860261在包络外，mean下降.0351441043。模型自身的解析后验不能自动给环境后验担保。

全部失败保留在[正式结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4acf99f7cf893c11dbf13492137ce833e5225fd4/research/wsp_belief_joint_interval_20261222_7b12/RESULTS_ZH.md)和[独立审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c2ad5d7d00fdab450c67c275f89348b89103017d/research/wsp_belief_joint_interval_20261222_7b12/literature/RESULTS_REVIEW_ZH.md)。

## 五、怎样避免无效反复训练

### 精确界区分“没优化够”与“目标有问题”

将保存F64矩阵按有理数解释并合法化对偶变量，LP的固定凸代理目标全局gap≤4.835754437e−16，Adam gap≤.005745043391。继续优化该LP目标几乎没有空间，却仍有47个开发interval失败、44个Brier失败、3个teacher动作不符；Adam分别71、68、3。

另对923条固定teacher分支约束最小化平均hinge，得到严格正下界

\[
h^\star\ge0.00031267046820913224>0.
\]

即使每条右端放宽1e−8，下界仍≥.0003126698023844158。每条约束单独均在box内可行，冲突来自共享49参数。该结论限定于保存数值特征、指定teacher分支和±1/16 box，不证明所有参数域或完整动作union均不可修复。

3个teacher动作不符中，2个是Put→WAIT的真实停止破坏，1个是安全保留父Put而非teacher选Call。后者不能归类为真实联合退化；下一轮应修分支规划，不能只追加同目标训练步数。

### 完整安全union

每行允许域应保留

\[
\mathcal S_i=\bigcup_{a\in T_i}(\mathcal B_i\cap\mathcal J_{ia}),
\]

其中\(T_i\)包含父动作和整个posterior区间支持的终端翻转。466行均包含父概率，7行有两个非空分支；可用7个二元选择或最多128个LP组合。父identity在同一实际producer语义下必须是可行点。

F64反函数、sigmoid平台差异与GEMV归约不能由求解器容差代替。旧δ=0在选定分支有4条大于1e−12的残差，在原union数值构造中只剩≤6.66e−16反演/归约差异；后者不自动证明完整硬件浮点合同通过。

独立审阅还发现解析动作区间不一定等于实际F64动作域：p0=.01、fixed=[0,.98,−1,−1]时，真实1−2p0恰等于.98，first-legal选continuation；实数解析区间的下界却可能比p0略大，错误排除identity。因此新开发规划先修正真实F64 decoder原像，再由完整原Actor复核，不依赖解析区间近似宣布可行。

新开发union-r2确实枚举了128个组合：1个optimal、119个infeasible、8个numerical/unknown。后8个以同输入、同目标、同约束改用highs-ds且关闭presolve，再做8次求解，均返回infeasible。全部136次LP只保留了一份与父body逐字节相同的1568B候选，没有非零编辑。

完整原Actor在相同producer下运行父/候选各466次前向：联合合同466/466通过，但参数、概率、动作和严格Brier改善全部为零。该轮不读取原128确认世界，也不以已曝光确认集重新择优。首个缺少threadpoolctl的环境失败在数据读取/求解之前发生，按0LP/0forward保留；没有覆盖失败回执。

保存特征规划与完整前缀重算存在数值producer差异：当前完整Actor相对归档父概率有119行、相对规划概率有115行ULP差异，最大3.33e−16；相应严格固定参考Brier失败62/60行，而同producer身份对照失败为0。三种父动作全部相同。原始完整Q快照没有保存，重构Q明确不称原始快照。

这仍不是整个实际F64参数域无非零可行解的证明。实数仿射union代理中的identity有45行≤2.79e−16的正残差，而实际同producer identity完全通过。必须区分代理反演、浮点GEMV和真实Actor。

记录的三阶段应用CPU合计6.733秒：128次LP及准备/头验证5.664秒、8次数值诊断.578秒、完整Actor复核.492秒。保存特征head-matvec为1,864次，完整Actor前向为932次，梯度/新确认/生产修改均0。[开发结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d1f3293277d26b6a3076785c4322074a202e417d/research/wsp_belief_joint_interval_20261222_7b12/union_r2)

### 精确结果：当前逐状态Brier合同只允许零改动

令保存特征含bias为φᵢ，实数父概率为σ(φᵢᵀθ₀)。对同一实数父预测，各状态Brier均不变差的必要条件为Cδ≤0，C的行是按父概率位于后验区间哪一侧选择的±φᵢᵀ。sigmoid严格单调，所以这对任意幅度有限δ成立，并非仅无穷小近似。

已精确验证

\[
\lambda_i>0,\quad C^T\lambda=0,\quad\sum_i\lambda_i=1,
\quad\operatorname{rank}(C)=49.
\]

因此λᵀCδ=0且每项非正，只能Cδ=0；满列秩给出δ=0。最小λ约.0003358469834533732。独立核验从固定父body、保存φ和48阶有理指数包络重新推导466个方向，不读取LP数值提议或缓存p；它逐项验证精确整数等式，并以独立49×49子式证明满秩。最小父概率与q区间间距约6.48345e−6，sigmoid包络宽≤3.63e−51。

**唯一性结论属于固定特征、精确实数仿射头与一致实数sigmoid的49参数模型，不依赖原box或动作分支。** 实际硬件F64的舍入不变区域、GEMV归约和完整Actor仍需分别验证；该结论不排除扩大表示域，或按预登记全局NDU预算允许局部损失。

继续增加同一表示和逐状态Brier合同下的LP/Adam/GPT搜索预算，无法在这个实数模型中得到非零可行改动。有效的后续研究应改变表示/可写域，或明确全局效用允许的局部权衡，再使用新的独立确认集。

### 数学记录r2与工作环境恢复

第一次本地数学记录完成了1次提议LP、精确修正和独立核验；主执行环境离线并重建后，原完整proof字节与NPZ没有恢复。ROG保存的8份v1独立审阅/包装记录作为历史保留，不冒称完整v1可重放。

当前交付是另行冻结的ROG r2：原开发rows与父body哈希保持9ab31699... / f51f3019...，先持久化完整输入与新源，再新增1次LP，用整数Bareiss作精确校正，并完成一次独立Fraction/int核验。新proof的JSON SHA为dbecd1fe0c601a935b27f0f3d299d8317d3619c2ca0135ed7656c97076cf6bef，gzip SHA为5d9a6f5e1a433faf65502bc051b4dfe4b504f93d69d8cd55c506920eab3df24c。

r2生成总CPU约.88241秒，其中新增LP约.09384秒、精确校正约.29355秒；独立核验约.75301秒。所有数学恢复步骤均0模型前向、0确认读取、0梯度、0生产修改。原64/128科学实验与136次union求解保持原封存记录，没有重跑。完整可重放r2进入tangent_cone_r2/。


## 六、HIA原生子系统的实际完成范围

本次发布恢复版r2。早期scratch目录被并发清理，新增r1源码未能逐字恢复；r2使用新源码、新hash和新的功能资格。原科学归档、候选、随机性与统计方案没有重跑。ROG持久副本和Git交付均已保存。

新HIA核编译为34,216B实际ELF，处理Brier/动作区间求交、开闭端点、实交为空或无可表示F64，以及坏输入拒绝后输出保持。编译器为逐Git blob核验的Hepta `329f2fa161091262ae6f24bff91256a66047e4f5` 源子集，不冒称丢失环境已原样恢复。

| 项目 | 新r2真实结果 |
|---|---|
| 原生调用 | 20次通过 |
| 数值输入 | 2,500条合成数据、6条浮点边界 |
| 坏输入 | 16次调用均保持输出 |
| 策略负控 | .55/.5/nextafter(.5,−∞)分别Call/STOP/Put |
| 真实开发数据 | 32/32与冻结host guard概率逐位一致 |
| 正式HIA worker | 19次API，3个qualification workload |
| 参数owner | 3次native调用；49允许词修改、147保护 |
| 拒绝后恢复 | 同code lease，完整196词恢复 |
| 冷重放 | 0新增native、0证据读取、0质量callback |
| 新模型前向/梯度 | 均0；质量复核使用原封存512个PMF |

HIA源SHA为`5d1a23c9f16c4a0f5933737b597604d0f2417fd46ba80c20494abd6c071109e3`，ELF SHA为`14497f3b257ec3658f0688985c04d7be129e4602632baa17c69746796018d5a8`。

真实LP49被质量回调拒绝，完整父参数恢复；no-op按完整字节同一性接受。组件质量、逐world退化与“冻结研究不自动推广/全局NDU未定价”分开记录，避免把政策拒绝写成所有指标恶化。

实现分三层：HIA承担区间数值和参数word操作；宿主持久owner承担代际、工件身份、质量回调与逆操作；宿主planner/evaluator承担Python/SciPy规划、原Actor、DAG/PMF/CVaR。已经有可审的原生编辑与恢复接入，自主电路解释、全局规划和持久控制栈尚未全部HIA化。[r2源码与资格](https://github.com/TrillionniumFoundation/hepta-runtime/tree/051c65b399d7d84e370b48868f0ebc1cd36b34f5/experiments/weight/hia_brier_joint_owner_20261222_7b12_r2)

## 七、六个模块与全局NDU的接入

| 模块 | 本次实际结论 | 后续有效工作 |
|---|---|---|
| 状态表示 | 本轮固定85→48表示，未证明没有混叠或信息缺失 | 失败/健康轨迹因果替换，核单位与归一化；可逆变换可折叠到首层，缺失信息需补状态 |
| First-Passage/Reset | 解析结构保护；真实负例来自Belief跨Q边界 | 保留首达、费用前缀、终止和reset轨迹合同；实现错误需修实际状态机 |
| Call/Put | Brier+停止仍可选错符号，sign消融有真实反例 | 保护互补通道、first-legal tie-break、全posterior区间支持 |
| Belief | 逐行投影与共享49参数有可实现性差距，固定teacher分支不可行 | 完整union、真实F64producer验证；有证据后再扩大可写域 |
| Continuation Q | 三个Q头未改，Belief仍可跨终端/Q边界 | 同时改Q时重新绑定父动作、Bellman/真实payoff和停止路径 |
| NDU价值控制 | 混合mean/CVaR改善与个别world退化并存，物理计算未定价 | 声明单位、风险预算、成本、uncertainty和可信owner贡献 |

现有Rust NDU evaluator支持utility、risk、resource、uncertainty贡献、风险/资源上限、Pareto和已登记标量化；planner要求候选、policy和owner观测完整绑定，返回建议而不自行授予生产效果权限。[evaluator](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3f73e2a24371ddea2d72e50733649bb4c50d298/codex-rs/hepta-ndu/src/evaluator.rs)、[planner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3f73e2a24371ddea2d72e50733649bb4c50d298/codex-rs/hepta-control-plane/src/planner_ndu.rs)

所核Hepta 1e72的HIA Agent objective schema只列latency_ns、artifact_bytes，不能把未登记收益字段当成已有原生NDU。[合同](https://github.com/TrillionniumFoundation/Hepta/blob/1e72dae6b52f52ff2fe67fdc3dbd02d76e54fcfa/hepta/hia_agent_contract.py)

**逐world非退化是本次冻结的保守采用合同，不是所有全局NDU优化的数学必要条件。** 全局目标可按明确风险预算权衡局部损失，但必须对完整收益分布、尾部风险、评价不确定性、一次编辑成本和持续部署成本定价。不能在看过失败后改合同，再用原确认集宣布通过。

Agent应固定模型及失败轨迹，提出可解释参数程序，在隔离工件执行，冻结候选后独立评价，再按预登记NDU合同选择或回滚。不可行的指定参数域应输出具体冲突与扩大域理由；未知posterior、费用和数据状态应保留未知，不能靠空修改或重复训练改成完成。

## 八、算力与资源状态

正式实验使用HeptaRuntime Colab，科学submit_attempts=1，32项声明产物全部回收，3,735归档成员核验，云作业已停止。资源inventory观察到0个runtime assignment与每小时消耗0，但原release账本仍为RELEASE_PENDING、effect unknown，错误FIXED_RUNTIME_NOT_FOUND。库存为空不等于release成功回执；本次没有修改record、lock或allowlist。

| 工作 | CPU秒 | wall秒 |
|---|---:|---:|
| 约束准备 | .019672 | .029037 |
| LP求解/预检 | .352764 | .376962 |
| Adam 8,192步 | .649516 | .650017 |
| 完整科学流水线 | 188.771073 | 203.271745 |
| r2 HIA功能资格 | 自身.147485+子进程.026240 | .281637 |
| r2 owner功能资格 | 自身.486201+子进程6.345383 | 7.705755 |

科学时间不含打包、工具/Agent推理、传输、后验分析或后续开发。每个新确认head有57,579次原Actor前向，联合guard本身另约9.6 CPU秒，还依赖父/proposal数据。LP亚秒求解不能称端到端训练加速近两倍；未知物理资源价格保留Unpriced。

本次持续进行了推导、实现、正式实验、精确诊断、独立复核与恢复，没有用定时续研或空挂长实验替代。实际时间按回执记录，不宣称已完成20小时运行。

### 资源缺席诊断的源级修正

在Runtime研究分支增加了只读诊断：绑定原账户、profile、endpoint/kernel/session，核终末执行和停止回执、完整manifest与缓存字节、读取前后文件稳定性。即使这些快照检查通过，仍明确返回COMPLETED_ABSENCE_REQUIRES_FENCED_EVIDENCE，并保留release effect unknown及reservation。

97/97隔离资格通过，包含新Colab22项、新router1项、旧unstarted/scoped28项与旧router46项。实际复现了SQLite并发反例：读取快照期间，已载入旧profile的进程可以继续enqueue，因此不能把单次缺席观察升级为排他完成证据。代码已推，未部署；0真实云调用/现场账本读取/生产变更。源级诊断完善不代表现场账本已闭合。[修正与完整资格](https://github.com/TrillionniumFoundation/hepta-runtime/tree/96726dd887ce0ef497ea0af6fb980afbbf0152ec/experiments/cloud/completed_absence_diagnostic_20261222_7b12)

## 九、仍未闭合的条件

1. Pocket4需要权威broker终态reconciliation与新quote，之后才能取得独立未来标签并评价完整Laya候选。
2. 新共享权重候选必须通过真实producer；已曝光128世界不能再当作它的未见测试。
3. learned bank的窄数值包络不覆盖independent law，需要可验证的后验不确定性与覆盖评估。
4. 表示、Reset与Q的更大写入域仍需独立因果定位和消融，Belief实验不能替代。
5. 完整NDU需登记单位、成本、风险预算、owner贡献与独立效果门，尚无生产全局NDU增益结论。
6. 自主电路理解、整个规划/持久控制栈HIA原生化仍未完成；当前通过的是具体原生组件。
7. Colab缺席诊断已修正并通过97项隔离测试，现场账本仍缺原owner的持久排他完成记录和身份绑定的分隔缺席观察，不能手改为released。

已证明指定分支下不可行的同一拟合问题，不值得继续堆训练步数；真实数据缺失也不能靠参数编辑补齐。后续工作应由这些明确缺口和NDU成本收益决定。

## 十、复核和交付索引

完整原科学证据在ROG `/home/qian-qi/hepta-belief-joint-7b12-v1.verified/full_scientific_evidence`。仓库保存源码、协议、统计、精确分析和图。原冻结发布没有包含完整checkpoint、随机tape、完整私有source closure及大型云shards；后续union-r2另行发布与父相同的1568B readout body，作为明确限定的开发复核输入，不是完整模型工件。

综合报告与科学图另作独立交付。科学图存储到Library时收到library_storage_limit_exceeded，尚未存入Library。随后主执行环境离线；已完成结果仍保存在ROG与GitHub。r2的ROG包与逐文件hash保持完整；scratch消失没有改变原Colab实验、候选或确认数据。新增开发研究的来源、调用数、结果与失败另行记录。

### 固定源码与结果提交

以下固定到实现或证据提交；综合报告自身的后续提交由所在Git URL标识。

| 内容 | 固定提交 |
|---|---|
| Pocket4 checkpoint、状态、有效加载器与掩码 | e31163ceb49199346218e75420b298063c46b17d |
| 冻结实验正式结果 | 4acf99f7cf893c11dbf13492137ce833e5225fd4 |
| 完整union与原Actor验证 | d1f3293277d26b6a3076785c4322074a202e417d |
| 完整数学r2、历史记录与研究索引 | e25b970b58469ef8c3089a3de2b1d08360444295 |
| HIA/owner、CCF与资源诊断源码 | afe5365a0f21b9175c641c9ca5d23ce53da6a53d |
| 原最终科学图与其provenance | c2ad5d7d00fdab450c67c275f89348b89103017d |

[完整r2证明及独立核验入口](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e25b970b58469ef8c3089a3de2b1d08360444295/research/wsp_belief_joint_interval_20261222_7b12/tangent_cone_r2)。

数学r2完整归档为tangent_cone_r2_publication.tar.gz，634,138B，SHA-256 5ba7c5e93454a64513a38597c6f45ea8a1e7646e59391cae95eb03e9552ca210。固定输入与标准库核验器可独立重放，不需要再次LP求解或模型前向。


交付阶段再次读取main：hepta-private-ci为4307050c1f77e61b3a24312d446b7212f2ce0a62，hepta-runtime为194bcc3b06db77e7f5fe63d76e3e29d566bc7430，heptatrader为f897bdb82071939c530e5c3c55ccadcbcb97a6b6。NDU evaluator、planner及待修manager的Git blob与本次所核基线完全一致；这项检查限定于这些关键文件，不冒称对期间全部main改动做了重新审计。

### 科学图

下图完整显示12臂在两个law下的均值、loss-CVaR及Brier。数值区间不是统计置信区间；聚合改善与合同失败同时展示。

![E6 128-world质量比较](analysis/visuals/e6_confirm128_quality.png)

PNG：607,420B，SHA-256 b9bce302aa57f7bb40814bd76cb676eeb93f60d03bb612bfda754ec064b0b515。

SVG：99,304B，SHA-256 fb122ef7ddc297d3f9270c8ff9f16a2230bc9e7f0b4bbd79683f8f36103f2c59。

环境重建后，两图从上述固定Git对象按原字节恢复，没有重新绘制、改动图注或重新运行科学实验。
