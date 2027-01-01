# 从隐状态概率误差到决策风险：Hepta 质量诊断的条件界

审阅日期：2026-12-29，America/New_York。本文是基于固定源码的新解析推导与测量合同，未运行 filter、模型、训练、provider 或旧 panel；不把解析反例登记为自然样本。当前原质量门的阴性结果保持。

## 1. 这项推导解决什么

Hepta 已有两个不同读出：forecast_plus 给下一观察的概率；固定 compile_bank 的 outputs 给当前隐符号的边际。panel.consume 在观察前计算 forecast 损失，在吸收最后一条观察后使用当前 state 的 outputs，末端没有额外隐藏态推进。因此，“增加两个头”不能修复一个已经分开的接口。

新的 [PRED 审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/cell_system_review_20261231/PRED_CALIBRATION_GAP_REVIEW_ZH.md) 指出，下一观察 NLL 与终端分类可以向不同方向变化。本文补齐：哪一种概率误差确实控制分类风险、什么时候下一观察误差可以转成该控制，以及一般混合隐藏模型为什么缺少这种保证。

根完整读取 [原来源索引](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/cell_system_review_20261231/PRED_CALIBRATION_SOURCE_INDEX.json) 的五份固定 9e729709548e47714dac2fb6bd0cd24b0893f2f8 正文，长度、SHA256 和 Git blob 全部匹配，共 31,907 B。源码读取不等于数值执行或原 panel 重跑。

## 2. 直接控制分类风险的是当前隐状态概率

在同一个任务分布和信息集 F 下，令 Z∈{−1,+1} 是当前待判别的真实隐状态，
\[
\eta=P(Z=+1\mid F),\qquad \widehat\eta\in[0,1].
\]
估计值须是 F 可测；初始化、已训练权重及允许的历史信息应纳入 F。令阈值分类器 g=+1 当且仅当 \widehat\eta≥1/2；Bayes 分类器 g* 用 η 的同一规则。定义错误率 R(g)=P(g≠Z)。

逐个 F，选择正确 Bayes 动作时的超额损失为零；选择相反动作时为 |2η−1|。在相反阈值的一侧，|η−1/2|≤|η−\widehatη|。包括 η=1/2 的并列情形，得到
\[
R(g)-R(g^*)
=E\!\left[|2\eta-1|\,1_{\{g\ne g^*\}}\right]
\le 2E|\eta-\widehat\eta|.
\]

这里的 η 是真实条件概率，不是模型仅凭归一化就获得的真实性。源代码保证 posterior 数组规范、有限、身份相符，不保证候选观察律等于真实任务律。

进一步，以自然对数定义 Bernoulli KL：
\[
d(p\Vert q)=p\log(p/q)+(1-p)\log((1-p)/(1-q)).
\]
对 0<q<1，函数 f(p)=d(p∥q)−2(p−q)^2 满足
\[
f''(p)=\frac1{p(1-p)}-4\ge0,\quad f(q)=f'(q)=0.
\]
所以 d(p∥q)≥2(p−q)^2。对 p 取边界由连续极限延伸；q=0 或1 而真实分布在其零概率事件上有质量时 KL 为 +∞，该界仍成立但没有有限数值信息。结合 Cauchy–Schwarz：
\[
\boxed{\quad R(g)-R(g^*)\le
\min\{1,\sqrt{2E\,d(\eta\Vert\widehat\eta)}\}.\quad}
\]

这是解析条件界，没有拟造新的数值资格。若给真实当前隐状态打分，同分布的期望 log-loss 与理想 η 的差恰为 E d(η∥\widehatη)。仅比较候选与一个非理想基线的 NLL，不能直接得到这个 KL 的绝对值；一个上界变小也不必然证明候选优于具体基线。

## 3. 下一观察的概率通常不是上述 η

在已吸收当前观察、尚未吸收下一观察的 cursor>0 时点，按固定概率编译器的理想语义，记假设质量 w_m、条件隐态均值 μ_m、下一观察可靠性 p_m、每观察翻转概率 h_m，并令
\[
\bar\mu=\sum_m w_m\mu_m=2\eta-1,\qquad
\gamma_m=(2p_m-1)(1-2h_m).
\]
原 regime 模型先以概率 ρ 重抽样假设且保留当前隐符号，再按新假设推进并发出观察；重抽样先验为 π。由条件期望：
\[
2a-1
=(1-\rho)E_w[\gamma\mu]+\rho E_\pi[\gamma]\bar\mu
=\left((1-\rho)E_w[\gamma]+\rho E_\pi[\gamma]\right)\bar\mu
 +(1-\rho)\operatorname{Cov}_w(\gamma,\mu),
\]
其中 a=P(Y_{\rm next}=+1∣F)。

这个恒等式针对对称概率编译器的语义。一般 Belief 接受其他有界 readout，不能将任意输出当 η。首条观察没有这次推进，也须按实际源码单列。F32 存储、Q16 参数网格和 F64 运算另有数值误差；精确概率恒等式不宣称浮点逐位相等。

### 同一个 forecast 也可对应相反的当前分类

以下是手工给定的合法概率 joint 状态，证明单步 forecast 不能一般确定当前隐态；它不是原冻结初态的已发生或已证明可达轨迹。

取 ρ=0，两个假设权重为 (1/10,9/10)，(p,h) 分别为 (9/10,0) 与 (3/5,3/10)，所以 γ=(4/5,2/25)。

真实 joint 的条件均值为 μ=(4/5,−1/5)，有
\[
\bar\mu=-1/10,\quad \eta=9/20,\quad
E_w[\gamma\mu]=31/625,\quad a=328/625.
\]
另一个估计 joint 保持同一 w、p、h，但取
\[
\widehat\mu=(53/100,1/10).
\]
其加权隐态均值为 143/1000，即 \widehatη=1143/2000；同样有
\[
E_w[\gamma\widehat\mu]=31/625,\qquad \widehat a=328/625=a.
\]

因此该条件点的下一观察 KL 恰为零，但 η<1/2、\widehatη>1/2，当前分类超额损失为 1/10。两组 joint 的每项质量均为正；反例没有用非法负概率。数值为理想有理数，没有冒称是原 Q16/F32 编译后的实际参数。

此例排除了“只要下一观察预测准确，终端分类就一定正确”的一般推论。它不证明协方差应被清零，也不证明这是旧 Markov/high-hazard 退化的真实原因。

## 4. forecast 可以传递风险保证的附加条件

如果真实与估计模型确实共享同一个已知非零 γ，并且在同一时点同时满足
\[
a-\tfrac12=\gamma(\eta-\tfrac12),\qquad
\widehat a-\tfrac12=\gamma(\widehat\eta-\tfrac12),
\]
则
\[
|\eta-\widehat\eta|=\frac{|a-\widehat a|}{|\gamma|},
\]
从而
\[
R(g)-R(g^*)\le
\min\left\{1,\frac{\sqrt{2E\,d(a\Vert\widehat a)}}{|\gamma|}\right\}.
\]
对已知、F 可测的 γ(F)，若 |γ(F)|≥γ_min>0，则以 γ_min 替换分母仍成立。

例如同一个已知对称单通道、同一 hidden-state transition、同一 cursor 合同可能满足该前提。一般 regime mixture 的 γ 加权与协方差项不会自动消失，未知 hazard、错误时点、重置机制或不同目标也不会自动满足。γ 很小时界会放大；γ=0 时该映射丢失当前隐态信息，不能除零后声称可识别。

这是新增解析条件，既不是对当前普通模型的实测保证，也不是可以据此移除终端准确率门的理由。

## 5. 对下一轮诊断和原 Owner 的具体要求

原 completed panel 已保存观察串、最终 label、终端 score 和累计观察预测损失；它没有完整逐步 joint。补算 joint 需要另一次明确的 filter 执行，不能把它称为读取已有字段，不能产生新的 holdout 身份。

有效诊断应在运行前固定以下资料：

| 信息 | 作用与归属 |
|---|---|
| 原 episode／mirror-pair／family／输入身份 | 保留原独立统计单位及全部失败族；模型只接收允许的观察 |
| 观察前 forecast 与 cursor | 核下一观察 proper score 的时点 |
| 观察后完整 joint、当前 ηhat 与 cursor | 核当前隐状态 readout 与下一 forecast 的差别 |
| 实际被采用的权重/runtime/Owner revision | 绑定真实消费版本，避免把候选文件当已采用模型 |
| 独立评分器的真实 label／已知生成律 oracle | 仅评分；真实 latent、p/h 不进入 actor 或训练选择 |
| 真实费用、保留量、pending/unknown 和结算引用 | 输出正确率与有效计算净收益分开，沿原 Owner 续接 |

当前状态概率的 log-loss 若要采用有界集中界，需要事前定义预测裁剪 ε 或其他合法尾部条件；不能看结果后裁剪、重加权或更换 baseline。裁剪后的界应使用实际裁剪的 ηhat，不把它冒充原输出。成对镜像仍作为同一个独立 cluster；十族门与原多重比较口径保持。

正确律 oracle 若也不能解释当前隐态退化，或 joint 分解与错误没有预注册关联，应否定该归因。相关性本身不能替代机制因果证据。已有两个读出、有限 quota 数学资格、数值精度或 source hash 都不能替代真实质量门。

最后，上面的界针对分类错误率。业务净价值还须逐项计入实际求解、观察、通信、验证、保管、采用、失败和恢复费用。较低概率误差不自动闭合 B09 的下一请求净收益，更不关闭 B29 的多轮去中心化持续改进。

## 6. 已核源与实现范围

五份固定源码为 numeric_belief 的 compiler.py、model.py，regime_belief 的 model.py，以及 regime_belief_evaluation 的 historical.py、panel.py；完整 pin 见随附 SOURCE_INDEX.json。根读取了全部正文，未执行其顶层或函数。

另外可直接观察到一个输入边界：两种 weights loads 均先构造 ZIP reader，再核目录声明的未压缩总量；numeric restore 在 JSON 解码前没有原始字节上限。它们是上述固定研究 profile 的实现事实，不能凭此推断已部署普通入口可被远程触达；后续不可信文件接入仍须在最外层按真实字节预算准入。本文没有改动这些源码、制造耗尽样本或把旁路原始输入门当作已完成修复。

本交付新增的是完整条件证明和可审阅的下一步测量要求：0 filter/候选/模型/训练/native/Owner/云执行，原退化与未闭合条件保持。
