## 二十三、完整固定 Emit 训练、风险证明与原生接线复核

本节更新至研究提交 [b08e0987](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b08e098717d2bcffe206ab271e772c04bba8f51c)，已原样整合 main `ccc1d00d`。第1至22节保留各自历史时点；本节替换其中“成本测量待完成”“Tree400待执行”“固定Emit实现中”“向量风险仅有证明”等进度描述，不改写原失败或原研究结论。

### 23.1 固定初态与 Emit 的真实32次更新已全部完成

本研究固定 encoder、adapter、head、actor、body尾部8个初态坐标和外部联合目标律，只更新 body前68个坐标及2×5个driver，共78坐标。完整九块梯度仍沿真实400状态和全部QVI树回传，再投影到这78维；冻结某个参数块不允许删除它对状态的导数。独立Emit旁路费用3，动态根Emit为4，一层和两层refine终止为22、40，每单位价格仍0.0005。完整路径费用进入指数矩，没有在CE之外减平均成本。

续跑源在 [2552ae17](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2552ae17837f4bed220e63d180e86c56d2c9bd08/experiments/multimodal_output_portfolio/frozen_emit_segmented_20261225) 冻结后，完成唯一新资格、8×4次真实更新、训练封存、选择和评价。二次函数续跑夹具与真实训练分别记账。真实训练32次候选全部首步接受，共1次anchor、32次完整梯度评估、32次候选评估，即65次不同完整树评估；最多12次试探的上限未改。fit16、selection32、evaluation64沿用预先固定的三个seed；后两组输入分别在训练和选择封存之后生成。

| 固定评价64行 | 递归NDU | 外部净CE | 平均工作 |
|---|---:|---:|---:|
| Emit3 | 0.5150817078 | 0.5150817078 | 3.0000000000 |
| 动态anchor | 0.4506597091 | 0.5040891100 | 24.4627733202 |
| update8 | 0.4509331233 | 0.5043391621 | 24.4468291055 |
| update16 | 0.4510828709 | 0.5044468270 | 24.4309116091 |
| update24 | 0.4511817823 | 0.5044971170 | 24.4156492199 |
| update32 | 0.4512593718 | 0.5045246840 | 24.4011707206 |

update32比动态anchor的CE增加0.0004355740、NDU增加0.0005996627，但CE仍低于Emit3约0.0105570237。选择集上五个动态候选均未满足原绝对准入门，最终选Emit3；评价保持同一选择，未重新挑选。fit外部CE逐步不降也未达到Emit3，故“能学习动力学”与“动态策略净收益优于低费用基线”目前有明确距离。

root独立核对11个新阶段原ZIP的全部payload SHA，资格原ZIP身份与上一轮已完成的逐字核对衔接；八段累计history与65条操作账逐项一致。另用stdlib重算selection/evaluation的10,080条保存路径CE、概率、费用及工作量，核对路径数据与保存的terminal/log-reach/actor数组，并对20个初态和Emit输出数组、212,160个F64字作精确比较。此核验不导入模型、不重新训练，也不声称重新执行了terminal质量公式或隐式核。root读取器的两次字段假设错误及原版本保留，修正的是读取器，原科学结果未改。[完整结果、全部小收据和root复核](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b08e098717d2bcffe206ab271e772c04bba8f51c/experiments/multimodal_output_portfolio/frozen_emit_complete_20261225)。

真实训练phase共52.865秒；资格、八段训练、封存、选择、评价的12个phase累计67.451秒，受监督进程组累计93.748秒。它们是实际计算和执行耗时，不是研究持续时长。完整训练记录332,800个step-example、10,240个reverse-segment-example；离线枚举全部分支的成本与在线单路径费用分开。

评价科学子程序exit0、结果完整，但36,974,549字节原ZIP超过原32MiB运输门，外层因此exit1。原门未改、没有删文件缩包、没有重跑评价；完整原ZIP与73,435,468字节失败前缀均已存Library。十二个科学phase通过，十一个运输门通过，一个运输门失败。完整档案定位见同目录 `ORIGINAL_ARCHIVES.json`。本轮是本地CPU，不是Colab/Kaggle执行；未读取旧517行确认集，也没有实际PNG/音视频codec。

### 23.2 下一方法缺口是外部约束梯度，不是多跑相同更新

完整源审计确认旧梯度对应非熵递归NDU。外部CE只用于相对当前点的不降过滤；初始点低于Emit门时，更新可以始终在不可行区改善。新的外部函数必须直接对完整终止路径积分。令 \(P_{ih}\) 为输入i的第h条终止路径概率，\(G_{ih}\) 为同一联合token/图像目标律的条件terminal CE，\(c_h\) 为完整路径费用，则

\[
Z(\theta)=\frac1n\sum_{i,h}P_{ih}(\theta)e^{-\eta(G_{ih}(\theta)-c_h)},\qquad
J(\theta)=\eta^{-1}\log Z(\theta)=-CE_{ext}(\theta).
\]

全体n×21条路径的倾斜权重 \(w_{ih}\) 归一到1，满足

\[
dJ=\sum_{i,h}\left(\frac{w_{ih}}\eta d\log P_{ih}-w_{ih}dG_{ih}\right).
\]

这要求完整floor-actor score、状态相关创新概率score、terminal头、400状态carry、held input、唯一初态、encoder和目标law-map输入链。外部目标没有原cubic偏好项，不能只替换NDU的根权重后复用其全部credit。静态Emit对这78参数恒定，但对输入不恒定；若输出约束差的input VJP，必须减同输入Emit的梯度。[独立完整源审计与公式](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b08e098717d2bcffe206ab271e772c04bba8f51c/experiments/multimodal_output_portfolio/frozen_emit_external_gradient_audit_20261225)。

接续实现采用明确的可行性恢复与NDU优化阶段，并在每个真实候选上检查绝对CE门；源、梯度资格和执行协议尚在独立实现中。本节不将其计为已执行收益。单纯NDU方向加拒绝过滤可能在约束边界停住，后续还需研究两梯度的可行方向。有限步未找到可行点不等于整个78维盒不可行；候选池有独立Emit也不意味着带正探索floor的动态类本身可达该门。旧selection/evaluation现已成为已见开发证据，后续方法必须另定数据身份。

### 23.3 固定隐藏law的向量承诺首次实现已通过，扩展性仍有明确边界

冻结的固定law实现首次完成14个小模型、148个根策略、248条记录。精确Fraction风险及work与独立完整原子展开一致；Decimal参考与F64的最大缩放差1.6653e−16。37种前置拒绝、8项绑定、3个伪造承诺、不可能事件、原记录上限失败及真实后kernel失败均保留。root另从保存原子和公开共同plan重算648条原子路径，覆盖全部148根策略，未重新调用kernel。[首次结果及独立保存原件核验](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a8fc65a902e21f5ea7864321f83d09b89d6122c0/experiments/multimodal_output_portfolio)。

实现保留“同一个未知law贯穿整条请求”、同一可见历史使用共同策略、逐law风险向量、实际posterior、work余额及原parent/event来源。初始混合风险的CE不等于各law CE的均值；名义概率为零但某law可能的分支仍存在。它关闭受限有限树接口与承诺传递的首轮资格，不覆盖真实后验学习或400物理状态接线。

新的支配证明区分实数与机器实现。在原盒和 \(2AR<1\) 下，weighted implicit备份对child单调且sup范数收缩；相同历史、posterior、共享policy条件下可作实数Pareto替换。当前128次F64求根没有全域机器单调性证明，所以安全首片采用同一完整输入字节的数值缓存，以及完整枚举结束后的选择索引。索引保留原Record对象和早ordinal平局规则；构建期删枝还必须证明被跳过的资源/失败门与原虚拟ordinal，不能据实数单调性删掉实际检查。

同时给出解析反链：两law、31节点、深度4、16个叶，每叶两种共同STOP，其逐law风险互相权衡；根有65,536个互不支配策略，已超过旧20,000逻辑记录上限。所有策略可有相同NDU字和相同work，故utility缓存不能消除风险frontier的指数规模。新的缓存与索引代码正在独立版本中实现。[完整证明、源码交叉核对与实施合同](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b08e098717d2bcffe206ab271e772c04bba8f51c/experiments/multimodal_output_portfolio/fixed_law_vector_dominance_20261225)。

### 23.4 连续时间：预算边界、外部风险状态和有界表示

连续B族补齐了具体预算边界合同：B为已经预留物理解码开销之后的继续余额，终止g包含效用费用；运行消费率有严格正下界，空间紧、系数有界一致Lipschitz，终止/障碍连续。B=0与t=T的统一终止模数、强闭域相对jet的Bmax条件及comparison证明已独审。普通“内部subsolution、闭域supersolution”不足以排除上边界跳值，文中保留反例；不能省掉强边界合同。

对正插值格式还明确区分期望退出时间与路径退出时间，给出 \(E\tau_h\le B/c_{min}\)、统一稳定性，以及空间和预算网格二阶误差相对h趋零的条件。该比较/收敛结论属于声明的B族；固定floor、固定每步费和当前400状态离散核不自动满足这个连续尺度。[完整边界推导和独立审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5dbcac4447ebdc32f49aa542b20b71cb3868412b/experiments/multimodal_output_portfolio/continuum_budget_boundary_20261225)。

root另推导外部指数风险预算与递归NDU联合控制的桥接。对完整终止净回报的条件矩 \(L_\tau\)、累计费用 \(C_t\)，辅助过程

\[
dM_t=-(\eta c_tM_t+\kappa_t)dt+\Gamma_t\,dW_t,
\quad\kappa_t\ge0,\quad M_\tau\ge L_\tau
\]

在声明的可积性/停止条件下给出外部风险上界；反过来，用完整信息过滤下的条件期望可构造这样的过程。状态扩展必须保留物理扩散与风险扩散的交叉项，以及 \(Z=\sigma^\top V_S+\Gamma V_M\)。它把外部净CE约束和原非熵NDU目标同时保留，不能把后者改名为CE。[桥接证明](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a8fc65a902e21f5ea7864321f83d09b89d6122c0/experiments/multimodal_output_portfolio/continuous_risk_budget_bridge_20261225)。

进一步，在有限时域、费用非负且有界、终止矩上下有界时，令 \(R_t=e^{-\eta C_t}E[K\mid\mathcal F_t]\)、\(U(t)=e^{\eta\bar c(T-t)}L_{max}\)，可用固定初始可测系数构造 \(M=(1-\lambda)R+\lambda U\)。这使风险状态与松弛消费κ有界，保持相同物理可行策略投影和NDU上确界；还得到Γ的条件L²界。证明和独审均已完成，但L²界不是逐点控制界，尚不能据此获得扩展风险HJB的一般comparison或所有Markov实施结论。[有界风险状态证明](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5dbcac4447ebdc32f49aa542b20b71cb3868412b/experiments/multimodal_output_portfolio/continuous_risk_budget_compactification_20261225)。

### 23.5 Tree400和硬件成本已经实测，HIA边界保持准确

Tree400首次执行完成9个新测试、356个旧测试过滤；16条Rust和16条NumPy实际树路线对照，15,248个比较坐标最大缩放误差3.7985e−15。Rust真实执行34个predicate、384个tick、16次初态和终止头；这是同一完整状态owner的树遍历与账本，cap39。原递归错误首编译失败、29字节修复和原回执保留；最终格式化不冒称又做了一次科学资格。[Tree400来源及结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a8fc65a902e21f5ea7864321f83d09b89d6122c0/experiments/multimodal_output_portfolio)。

硬件成本study完成全部5,632次模型资格、123,904条warmup/formal计时；连同资格共有129,536次模型调用和70,656次PNG/解码/token调用。同一AI MAX CPU、单线程、固定affinity，完整测量原件入Library；root重核10,905个payload、全部计时矩阵与316分布×8统计。示例Python warm模型中位数：Emit约168.785μs、一次细化约2122.662μs、两次约4108.545μs；相应Rust完整API约5.64/36.49/67.17μs。Python与Rust测量接口和边界不同，不能把这些比值称为架构或HIA收益。旧0.0005效用价未因此改写，单独Rust encoder/初态/actor/head分段计时仍未完成。[完整成本来源和结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f2744208ea40a056303bd1c8832b9bad3752b00e/experiments/multimodal_output_portfolio/hardware_cost_20261225)。

并行HIAFull400的实际接线是**HIA整数floor actor + NumPy全400演化**。独立审计核验2个已知合成上下文、172路线、348次真实ELF返回、176次创新核、2816tick；348个边界状态与172个head共520数组、146,424个F64字与保存NumPy参考逐字一致。未检查所有tick中间数组。已知状态精确key准入不是已学习的全状态policy，旧HIA trap超时与v1 fcntl常量失败均保留。

该HIA v2实际运行前有本地源身份，观察到的Git发布在运行后，因此正确表述为“本地冻结后运行，再Git发布”，不能改写为Git先于执行。其费用为4/22/40，cap40；与旧Tree cap39分别保留。真实HIA→Rust全400 owner的独立新接线正在实现，不能把当前NumPy版本冒称已完成Rust或完整HIA浮点训练。[独立审计](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5dbcac4447ebdc32f49aa542b20b71cb3868412b/experiments/multimodal_output_portfolio)。

### 23.6 main新增40文件已审阅和原样整合

main从2700b04b至ccc1d00d的4提交、40文件、490,390字节已全部逐Git blob核对，8份Python、全部推导/协议/结论/失败记录全文阅读。独立stdlib核验覆盖272个ACT保存不等式、48个norm结果行及1488组合汇总、170个底座张量统计与11个旧SHA、Pythia6×6方法输出。root全文读13,115字节独审报告并核对17项交付身份；没有再次执行科学模型。[完整增量审计](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b08e098717d2bcffe206ab271e772c04bba8f51c/research/wsp_continuation_20261225_3b67/independent_main_delta_audit_29c216)。

两项数值命题在声明的算术条件下未见阻断错误。merged-F32改动为零仍能产生未合并rank-one margin变化的反例保留；pow误差合同不能自动用sqrt正确舍入替代。实际Torch/BLAS、加载libm及IFUNC、同一未改激活和base logit绑定仍待闭合。170张量全有限不等于任意输入的模型输出有限。Pythia直接编辑仍0/6、同支持BP1/6，扰动L2不同，不能作为同预算通用胜负。

17:32:54 UTC对b08e0987的check-runs观察为5项queued、无conclusion；这是该时刻的检查快照，不是CI成功。最近有效云资源发现仍为Colab0/3 ready（AUTH_KEYRING_LOCKED）、Kaggle0/3 ready（HTTP_ERROR）；本地推进没有解除认证。持续研发目前并行推进外部VJP与可行优化、精确向量缓存/索引、HIA→Rust完整owner接线；自然条件律、独立未见数据、基础模型规模、完整浮点HIA和普通产品入口继续开放。没有创建定时续研任务，也没有把短计算计为二十小时持续研究完成。
