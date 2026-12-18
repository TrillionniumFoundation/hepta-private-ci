# 全局 NDU 输出组合：当前实物、方法修正和系统连接

更新观察：2026-12-18 11:28:32 EST (America/New_York)；2026-12-18 16:28:32 UTC。本页接续 [AUDIT_AND_DESIGN_ZH.md](AUDIT_AND_DESIGN_ZH.md)，以已保存的源码、实际运行及完整结果为准。研究分支为 `research/ndu-recursive-multistep-20261218-81f0`；本文汇总证据至 `ffe615c3`，CI修复分支另至 `4b00c2af`。源码发布、数学推导、真实执行和独立读者核对分别标明。

## 1. 可行路线与当前判断

可以把 encoder 初始化的共同条件、模态私有随机状态与后续生成过程接到全局递归 NDU 控制器：状态包括可观察历史、生成 latent/cursor、已交付部分、belief、真实预算和交付义务；动作包括各模态计算分配、信息交换、步长/积分方法、reset 与合法终止。encoder 向量是否单独构成充分状态，取决于其能否确定未来受控联合律。

Merton 提供动态规划、资源边际价值和风险管理的建模方式。多模态生成的状态与金融财富不同：独立内部时钟的计算分配产生 sqrt(u) 扩散，随机路由、并行模态和线性输出混合也有不同动力学。只有明确实际联合质量和协方差来源，才有意义讨论内点最优组合。已有条件公式不能替代真实生成器的校准。

本轮实物覆盖有限递归训练、首达联合核及完整敏感性、多次事件/停止控制、真实图像特征前缀/终点和同费用方法、稳定指数critic、独立读者及HIA原生费用门。真实FINISH暴露简单前缀加大终跳的质量弱点，随后已实际完成Euler/Heun同16 NFE比较。Heun改善MSE而匹配条件下余弦略降，进一步要求用明确的偏好、风险和费用定义选择目标。不利结果全部保留。

## 2. 本轮新增的已执行结果

| 组件 | 固定源码/结果 | 实际完成 |
| --- | --- | --- |
| 单cell有限预算首达核 | 源 ff828405；结果16b10b11 | 122/122；CE、物理质量、预算边界及限定导数 |
| 首达完整law/边界/风险导数 | 源9c5125a4；结果4b29ae41、29c6f4c7 | 248/248；175个独立mp80复数步导数，最大差4.44e-16 |
| 多事件控制v1 | 源1f584d82；失败92e63101 | 原94项只完成40项，N=3触及500万节点；失败完整保留 |
| 解析叶节点降维v2 | 源7c1edf4a；结果df92b565、0640ac84 | 70/70准入及原94/94通过；未放宽时限、节点限额或容差 |
| 真实共享前缀V2 | 源764dce2d；独立结果档案 | 12终点逐字节一致、36 checkpoint、600 batch NFE |
| 共享前缀独立读者 | 源268a92e5；结果176ab3ed、cfc8fe55 | 49成员、11旧输入、600×6 trace字段及实际MAC核对 |
| 真实 FINISH | 源5a5f5233；原件58373d5a | 48终止候选；新增72 batch NFE、576 sample NFE |
| FINISH 独立读者 | 源97f64ce1；结果e6056bc8 | 1,248/1,248比较通过；最大差1.4210854715202004e-14 |
| 动态费用HIA门 | 源19b08df6；结果bb7c260f | 6,785次真实native/VM/独立参考逐例一致，零错配 |
| 全局风险时钟 | 源e8278aba；结果f3cc98c7 | 203/203；联合reward/discount/cost及etaD递推 |
| 可选duration网格 | 源ca09d5b5；结果e9c17747 | 34/34；可选时长、固定网格与物理预算 |
| 同16NFE方法 | 源63c8b045；原件36adbc5b | 24路径，384 batch/3072 sample NFE，210,788,941,824 Linear MAC |
| 同16NFE独立读者 | 源6ab34ced；结果36adbc5b | 1759/1759；状态/trace字节吻合，最大标量差7.1054e-15 |
| 共享预算owner | 源8806759c；结果af6ff89e | 12/12进程内别名、恢复、失败与竞争检查 |
| 真实decoder owner接线 | 源fd41e5ea；结果1f3bb0c3 | 3路由，新增4 batch NFE，10项零调用拒绝 |
| 经验效用候选集 | 源5d5b19a0；结果63a6ebe4、18fe7229 | 1218行与6090次CE核对，双路按完整32 NFE计费 |
| 稳定指数critic | 源164420a1；结果1f42c46b | 1048/1048；一次固定特征LS，456项完整策略路径 |
| 真实连续预算轨迹 | 完整结果112e88ab | 同一owner的2+12+2实际调用、128 sample NFE；旧2调用失败保留 |
| HIA门接真实连续owner | 源40c9d14a；完整结果20ef74d9 | 原native真实选1→2→0，16 NFE，最终数组与连续轨迹逐字一致 |
| 旧8真实状态critic拟合 | 源33282776；实际b4353916 | 两次ridge求解、5头60系数；4840/4840独立Decimal核验 |
| 固定策略全域诊断 | 源4025fbf3；实际d7d83193 | 精确Fraction证明全特征域FINISH严格占优；最小分差0.0091754894 |
| 新8独立编码和生成 | 编码0a44c373；全归档66bcfd69 | 一次CLIP/encoder批次，624 batch/4992 sample生成NFE |
| 新8封存决策及独立质量 | 决策c812aa29；seal1a7cc77d；结果af109cd7 | 144/144均FINISH0；随后733/733核对，48项CE等于常量与有限目录事后最优 |
| 共享噪声联合首达 | 源ef4d8534；实际3cc41640 | 315/315，mpmath70参考；严格限定正向比例rank-one共享噪声 |
| 已学习策略native计划语义 | 源6f725900；实际5d21f6f2 | 4/4组、16预算/顺序情形 |
| 已学习策略接真实HIA/owner | 科学173b3411；执行ce777f78；结果a85c68c9 | 1次真实native选择FINISH0，2 batch/16 sample NFE；独立10/10及完整字节复核 |
| 预算势完整独立参考 | 科学a9629157；结果c33a5339 | 240 profiles、2892/2892；16090数值比较、8160完整路径 |
| 新8收益边界诊断 | 科学fc4323f6；结果47ed63e8 | 120/120；36/48质量改善，0/48完整净回报改善；两次方法失败完整保留 |
| 直接CE/logmoment | 科学3ec75bf1；结果36dbfd68 | 872/872；3226数值、1788布尔、2176全路径，完整原始日志无损保存 |

完整law导数的 [RESULT_ANALYSIS_ZH.md](first_passage_sensitivities/RESULT_ANALYSIS_ZH.md) 保留238个数值比较和10个结构/拒绝检查。mu-law遗漏造成0.4318793755的实际差异；固定max-cap模型的负预算边际值是模型行为，不能裁成非负。科学body wall273.019958秒、CPU243.242499秒；外层278.906919秒。该结果验证有限已知law的导数，没有由此训练真实encoder或权重场。

多事件v2的 [结果分析](event_control/RESULT_ANALYSIS_ZH.md) 记录：解析终端叶在适用域内替代嵌套积分，其余情况退回原积分；原94项的body wall39.336857秒、CPU39.088789秒，最大oracle差2.4780177909633494e-13。N=3完成115095节点、116844积分采样。不得拿v1失败的281秒与v2完整39秒直接算加速比。

三个具体控制例的自适应NDU相对最佳固定顺序分别提高0.000300687、0.000112135、0.000223782，同时实际工作下降。两个例子的平均终端回报略低，原数值保留。这些是含费用/迟延/余额项的合成效用，尚不是现实内容质量收益。

## 3. 真实 FINISH：费用核对通过，质量暴露劣势

完整原件在 [terminal_finish/ORIGINAL_RESULTS.zip](terminal_finish/ORIGINAL_RESULTS.zip)，SHA256为8b32290a174f4800b7bc436cb152d8197e9a2214adfe7dac8c6ec959521317a2。HeptaRuntime desktop job `1a28892714e-774e-4e42` 已权威退出0，完整stdout2049字节、stderr0；生成body最终wall59.648258秒、CPU28.834449秒。

独立读者从保存数组重新计算672个指标数组、48个生成身份和528个摘要字段，核对24个历史端点逐字节一致、432个调用trace字段、37层的实际调用和75个保存权重hash。其外层运行2.471629秒、exit0；不重新调用模型。完整结果、逐例文件、源码和退出记录已公开到研究分支。

matched条件下六个cohort均值如下；三seed和两posterior均复用同八张图：

| 路径 | batch NFE/单路径 | 特征MSE | 目标余弦 |
| --- | ---: | ---: | ---: |
| 完整均匀1步/FINISH0 | 2 | 7.514122933 | 0.816412601 |
| 前缀1后FINISH | 4 | 7.792401116 | 0.814410173 |
| 完整均匀7步 | 14 | 1.068381409 | 0.884328005 |
| 前缀7后FINISH | 16 | 1.499548559 | 0.836451931 |
| 完整均匀25步/FINISH25 | 50 | 0.990548720 | 0.884423286 |

全部12个matched/cyclic cohort中，前缀1后FINISH相对完整1步、前缀7后FINISH相对完整7步，各自都多花2 NFE且MSE/余弦同时更差。这个支配关系针对cohort均值；逐图数据及全部不利结果保留。完整分析和图见 [terminal_finish/RESULT_ANALYSIS_ZH.md](terminal_finish/RESULT_ANALYSIS_ZH.md)。

![已核对的费用与质量](terminal_finish/QUALITY_VS_NFE.png)

这轮新增72 batch NFE、39,522,926,592 Linear MAC；共有35×72+2×36=2592次真实Linear调用。共享前缀采集600与FINISH采集72合计672；原Natural36另已花792。单条部署路径的2/4/16/50不能与整个候选采集费用混用。

零标准化向量MSE1.029228218、余弦0.717248036；identity输入MSE0、余弦约1。任务目前是同一图像特征的重建，不能把这些数字写成新的内容生成能力或基础模型优势。原8个预算/重复消费拒绝均未新增调用。随后实现了进程内唯一owner，并已接实际decoder核对跨对象别名拒绝及完成后验证失败不退款。跨进程持久化、崩溃恢复和任意异步取消仍需独立实现。

## 4. 方法正在如何升级

[CONTROLLED_DURATION_AND_BUDGET_ZH.md](CONTROLLED_DURATION_AND_BUDGET_ZH.md) 已证明：强制把最大允许时长用尽，可能导致预算增加而值下降；引入可选时长和预算外固定的嵌套动作网格，才可在明确的law/风险/费用条件下用策略复制证明预算单调。其实现现已实际完成34/34，最大差6.66e-16；N=2、预算2的例子值0.5189957472，期望实际工作1.2065014。联合时长/折扣例子保留原联合事件，不拆分平均。

[可观测控制契约](terminal_finish/policy_contract_v1/OBSERVABLE_FINISH_CONTROL_ZH.md) 将在线可见历史、评分标签和审计身份分开，定义旧有限目录的精确经验CE与actor梯度，并说明新步长立即改变轨迹、旧目录不提供其反事实。局部Euler/Heun误差只能作为已付费观测，不能替代任务质量标签。内容切分须按原内容/近重复/配对依赖组进行；旧八图及所有已查看结果均归开发资料。

相同16 NFE的真实探索已按源码 `63c8b045b4478c9899cd1198a450214af02670c4` 完成：同12cohort分别执行Euler8及Heun4，共24终点、384 batch NFE；原14/16/50 NFE基线保留。每次Heun重新计算predictor斜率，下步在accepted状态重算。独立读者从原始noise及保存field逐运算进行float32标量递推，1759项全部通过，完整状态/trace字节一致，最大指标差7.105427357601002e-15。完整原件、传输失败记录和两次实际进程均在 [equal_nfe_integrators_v1](terminal_finish/equal_nfe_integrators_v1/results_v1/RESULTS_ZH.md)。

matched总体MSE/余弦：Euler8为1.0621468324/0.8845937677；Heun4为0.8836861223/0.8825020564。全部六个matched cohort均为Heun的MSE更好、余弦略差；两方法在全部12个cohort的两项均值质量上均优于同费用prefix7+FINISH。cyclic正确目标recall@1仍为0，积分改善没有修复语义错配。

[经验效用分析](terminal_finish/equal_nfe_integrators_v1/utility_catalogue_v1/RESULT_ANALYSIS_ZH.md) 将每图qM=1/(1+MSE)、qC=(1+cos)/2先变换再平均，对三个配对种子计算经验CE。matched两种posterior的风险中性Euler/Heun交点alpha约0.02117和0.02349；加入费用后Euler7在部分区间更好。独立随机择一路不能凭空改善CE；实际双路必须付32 NFE，联合分数在完整候选集中没有胜出。1218行表与6090次纯方法CE核对、进程原始记录及图已推送。

![明确效用下的真实质量和费用](terminal_finish/equal_nfe_integrators_v1/utility_catalogue_v1/figures_v1/NDU_UTILITY_FRONTIER.png)

固定初始风险下全局折扣回报CE的risk-clock已完成203项：child eta=当前eta乘该原子的实际D，保持reward/discount/cost/successor联合律。实例中正确全局CE为0.05948914803535918，逐状态重置eta所得策略为0.05470989896482035。这两种目标分别定义。

[稳定指数critic](global_ndu_risk_clock_v1/exponential_critic_v1/results_v1/RESULT_ANALYSIS_ZH.md) 使用U=(1-E exp(-eta R))/eta及expm1/log1p，在eta=0连续延拓，保持U Bellman中的D exp(-eta r)和etaD。实际1048项最大恒等误差8.881784197001252e-16。一个64×9设计矩阵、两个Chebyshev头经一次最小二乘求解；safe/risky的全域U误差界分别6.1442e-12、6.8996e-7，来自有理级数及浮点递推包络。注册树CE损失界6.7064e-4，456条独立全路径评价完整保存。负收益实例G=1.46637>1，不宣称一般收缩；D=0也须实际支付交付费用。该已知law线性求解未更新encoder/backbone。

真实owner已完成3路由和10项零调用拒绝，新增4 batch NFE。随后连续轨迹已用同一owner完成continue1、continue6、FINISH的2+12+2真实调用；schema-v2在加载模型前核对清单顶层state_sha256与NPZ。首次远端启动的历史状态仍未知，正式future-fence保留。独立v2因旧清单字段错误实际花费2 batch NFE并失败；失败费用1,097,859,072 MAC不退款，未被后续成功覆盖。修复后完整16 NFE结果已保存到112e88ab。

旧8训练、与新8评价隔离的三节点控制器现已实际完成：12个cohort复用一个8图内容批次，64个风险设计点、固定ridge 1e-3，两个线性求解得到5个头和60个系数。4840/4840 Decimal70检查通过，最大差2.2193e-16。根节点144项全部FINISH0，子节点768项全部FINISH1；48项经验CE与最佳常量FINISH0及该有限树事后最优相同。没有观察到自适应增益；encoder和生成器没有更新。实际冻结策略95a5dde9用于新8，未因后续结果重拟合。

这不只是144个点上的偶然现象。[全域系数分析](terminal_finish/three_node_policy_v1/postfit_dominance_v1/DERIVATION_ZH.md) 对实际binary64系数使用精确Fraction，按phi0=1、其余特征绝对值不超过1，证明三项FINISH差值下界均严格为正，最小0.009175489411233403。共同单调投影及FINISH并列规则保持决定；注册浮点误差包络约2.58e-12远小于该差。它证明当前拟合head在完整注册特征/风险域等价于常量FINISH；不是对未知内容真实质量最优的证明。

新增8个异质内容在固定来源SHA、几何、单帧及旧/新RGB和官方预处理排重后，已实际完成一次CLIP/encoder批次与624 batch/4992 sample生成NFE。编码648,341,225,472 MAC、生成342,532,030,464 MAC，已知两阶段合计990,873,255,936 MAC。生成的115个结果文件及完整127成员原归档17,598,687字节已在66bcfd69发布；原SHA256为81e7ed4d802a1199674d2740d5e68a70babcc5b152183cb8d2abec124734b680。历史未知启动不计为零。新内容包括摄影、纹理和显微图像，不能被写成iid自然照片总体或预训练数据之外的样本。

新8两阶段读者的12件源、输入ABI与协议在任何新质量读取前冻结。Phase A只读取37个index/context/noise/node0文件，144个风险/预算/cohort决定全部FINISH0，并在c812aa29与1a7cc77d封存。随后Phase B于14:03 UTC实际完成733/733：480个逐图指标比较、60个批次质量、144条已封存策略回报、48个CE及1项身份绑定；最大CE差1.76294e-16，统一阈值2e-12。原始结果、逐行记录、失败传输记录和root全部文件/733行复核已发布 [af109cd7](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/af109cd7b848ccc6f82389e1a2f874cf1a64d428)。没有重新运行模型、选择器或拟合。48个评价单元中，冻结策略都与常量FINISH0、有限树及五方法目录事后最优相同；这些不是48个独立内容批次。624次离线采集调用不会因部署选择2 NFE而退款。

[共享噪声联合首达](shared_noise_rank_one_v1/RESULT_ANALYSIS_ZH.md) 已实际315/315完成。对X_m=x_m+a_m Z、a_m>0的同一漂移Brownian路径，首事件由最小归一阈值及全部并列cell决定；超时law是同一存活过程的推前测度，不能拆成独立高斯。所有并列reset费用进入预算预留。共同噪声不改变单cell边际命中率，却会改变组合效用：注册加法质量的风险厌恶CE不高于独立噪声，互补乘积质量则可更高。315项中的最大浮点差2.659e-15，质量守恒高精度差2.201e-67；完整检查和36行组合原件保留。该解析子类没有覆盖一般多维相关噪声或识别现实生成器law。

[预算势变换](budget_potential_v1/DERIVATION_ZH.md) 已完成240 profiles、2892/2892独立全路径验证，结果在 [c33a5339](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c33a5339e6bd39227503cabcfd88769d21b0371c)。16090个数值比较、5535个布尔条件、8160条完整路径全部保留，最大CE差6.8618080e-15；所有初态最优策略不变、独立CE regret为0。原表示有84个profile的续值权重大于1，最大e；变换后最大不超过1。P(B)=lambda B+L、r_tilde=r+P(B)-D P(B')、q_tilde=q+P(B_T)使完整回报恰加P(B0)。在真实费用和质量下界合同内，变换收益非负，续值因子D exp(-eta r_tilde)<=D；严格收缩仍须统一D<=beta<1。完整8,712,013字节案例经无损gzip分为五件交付，root重接、解压并逐字核验原件及全部计数；归档步骤曾发生的TypeError原回执另行保留，没有科学重跑。实际wrapper墙钟8.635秒；这不是大模型训练时间。

### 固定偏好下，为什么质量上升仍选最短交付

[收益边界推导与120项核对](discount_frontier_v1/RESULTS_ANALYSIS_ZH.md) 直接使用已保存的新8指标，保持原alpha=1/2、lambda=1/256、kappa=log(2)/32。设候选比FINISH0多用Delta，完整回报改善要求
\[
q_c>e^{\kappa\Delta}q_0+\frac{\lambda}{\kappa}\operatorname{expm1}(\kappa\Delta).
\]
48个配对候选中36个原质量更高，但48个完整净回报全部更低，差值从-0.08290646至-0.02367123。在两个matched总体中，Heun4的质量约0.69937/0.69395，而相应16 NFE门槛约0.75405/0.75190。逐保存seed的支配进一步使48个有限目录CE单元都选择FINISH0。这里是观察后的方法诊断，不能当成新盲评或推广到未执行动作；没有用此结果调整原费用或迟延偏好。

该诊断第一版因旧方法名不匹配在0案例处退出；第二版完成118项后发现根区间的任意上界不够；第三版由公式证明解析上界，再完成同一组120项，最大差1.7132e-16。失败均保留，容差和数据不变。编码成本也保留：已计数encoder+16 NFE为657,124,098,048 MAC，encoder+2 NFE为649,439,084,544 MAC，差约1.1695%；decoder调用减少87.5%不能称为端到端同幅加速。

### CE坐标与连续时间全局风险

[直接CE/logmoment推导](budget_potential_v1/ce_logmoment_followup/DERIVATION_ZH.md) 进一步得到
\[
(TW)(s,B,\eta)=\max_a-\eta^{-1}\log E_a
e^{-\eta[r+D W(s',B',\eta D)]}.
\]
eta=0使用期望分支。同一联合law及可行动作集下，D<=beta给出supnorm的beta Lipschitz界，与r的符号无关；有限层一致head误差按折扣传播。预算势在CE中只是P(B)平移。数值实现使用准确概率加权的expm1/log1p及大跨度logsumexp，直接保留CE/logmoment，避免大P下U舍入到1/eta后丢失动作差异。原3ec75bf1源码在Python3.12.16/mpmath1.3.0环境唯一实际运行，872/872、3226数值比较、1788布尔、2176完整路径均完成；root以100位Decimal独立重读全部原行，最大误差3.9131477063e-15，阈值2e-12。64个完整profile原/势平移后的实际浮点argmax全部等于独立全路径oracle，策略regret为0。完整2,361,161字节CASES无损gzip为311,320字节，原SHA、归档SHA、执行stdout/stderr与前后源码身份均保存于[36dbfd68](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/36dbfd685819f94a106917543343a6613422175e)。实际wrapper墙钟3.772秒、child CPU1.960秒，无模型/拟合/新增内容。P=65的注册案例中，eta=1、2、16的两个不同CE在U坐标中分别同舍入到1、0.5、0.0625，逆变换发生domain error；eta=16的普通指数矩同时下溢为0，直接CE/logmoment仍保留2^-20动作差。失败坐标的原值完整保留。条件law误差仍可能随风险跨度放大，数值稳定性不替代law校准。

[全局风险时钟HJB](global_risk_clock_hjb_v1/DERIVATION_ZH.md) 已写出连续状态(s,B,eta)下的完整控制算子，其中必须包含-delta*eta*V_eta、entropic扩散项-eta/2*|sigma^T grad V|^2、付费reset的联合跳跃算子和真实FINISH障碍。有限强度跳跃与首达边界分别处理，避免把触阈reset误当独立Poisson到达。条件验证证明以光滑候选、非爆炸、指数可积/一致可积及可达最优控制为前提；Gaussian例中漏掉风险输运项会留下精确非零残差。推导与独立审阅已发布2be9d50c；一般解的存在性、现实生成器law和端到端训练仍需工作。

### 原始NDU偏好、统计误差与可拟合目标

[NDU偏好桥接](ndu_profile_bridge_v1/DERIVATION_ZH.md)及独立审阅已发布[1b96b4a1](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1b96b4a1a8b79b800b909d849daba30fccc67d5d)。原始NDU中的偏好状态P与生成状态X不同，encoder先初始化X；偏好、历史及决定未来联合law的变量应进入共同受控状态。固定初始风险的Profile A使用child etaD；随偏好状态变化的递归Profile B使用rho(P')。两者各有动态规划，确定性折扣1/2的精确反例会选择不同动作。联合扩散的交叉协方差和一般NDU的Z项不能丢掉。独立head残差须覆盖每个被选择动作，才能推出所声明的多步策略损失界。

[条件law校准推导](ce_law_calibration_v1/DERIVATION_ZH.md)及独立数学审阅已发布[063d1b01](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/063d1b0110b9d7246079f614aaf9a83aa14a998d)。对共同支撑跨度L的两个回报law，CDF距离不超过epsilon时，
\[
|\mathrm{CE}_\gamma(P)-\mathrm{CE}_\gamma(Q)|
\le \frac{\log(1+\epsilon(\exp(\gamma L)-1))}{\gamma},
\]
零风险连续延拓为L epsilon。平移势不改变L或此误差。有限固定条件单元可在明确的iid、冻结child和预定样本量条件下连接DKW界；状态/risk改变了回报law时必须重新说明统一性。合并law、拟合、数值误差为每动作delta后，有限深度H的实际greedy损失不超过2[sum beta^j delta + beta^H E0]。稀有坏结果反例保留其(1-p)^n遗漏概率；这项证明没有把旧/新8图像当iid总体。

[凸CE critic](budget_potential_v1/ce_convex_critic_v1/DERIVATION_ZH.md)的完整源码、实际格式化、独立审阅和once wrapper已逐模块复核，科学源按7个小阶段发布并冻结为f24f5f5b。下一步经正常Colab接口执行四个预定profile；此观察时尚未拟合。每样本proper loss为
\[
\ell_\eta(v,x)=\frac{\exp(\eta(v-x))-1-\eta(v-x)}{\eta^2},
\qquad \ell_0(v,x)=\tfrac12(v-x)^2.
\]
条件总体最小值正是CE。固定特征线性head加正ridge后目标严格凸，可用解析Newton或零风险一次线性求解；条件最优点的loss曲率为1，样本梯度方差仍受指数尾影响。注册实验包含两个ridge、两个风险profile，共4次拟合、独立70位目标/导数/求根以及整个风险区间的有理误差界；全部正regret和失败保留。这检验固定特征head求解，尚不是大型encoder/generator的训练结果。

## 5. HIA 的已完成范围

[hia_muni_cost_gate_v1/results_native_v1/RESULTS_ZH.md](hia_muni_cost_gate_v1/results_native_v1/RESULTS_ZH.md) 保存实际x86-64 ELF调用、官方VM与自然整数参考的6785例。输入包含7个ABI参数、所有固定prefix预算边界、signed极值与全宽scores；每例VM102 ticks。251个固定编译器文件在前后hash一致。

本门按真实剩余NFE处理0/1/7/25节点，FINISH费用2或终点0，advance1/7预留FINISH，到25直接交付。外层wall239.341650秒；1GiB为每进程继承的RLIMIT_AS，不能声称整棵进程树RSS限额。所有13原件和6785行原始比较记录已保存，独立保存后复核没有重执行HIA。

此前合成actor与HIA的61440点greedy串联也已完成。现在原13,728字节native ELF已实际接到真实owner和MUNI decoder：原门三次返回1→2→0，同一owner revision从0→2→4→6并完成16 NFE；保存OUTPUTS.npz与不经过native的既有连续轨迹逐字一致。75个参数、生成RNG和forward身份前后不变，旧预算拒绝加两项stale/closed拒绝均没有额外工作。完整35件原件已在20ef74d9发布。这里的三个分数是预定义控制路径，不能说成已由学习head决策。

[学习策略计划接口](terminal_finish/budget_owner_v1/policy_native_plan_v1/DESIGN_ZH.md) 已从语义参考推进到真实执行。冻结的旧8策略95a5dde9通过FrozenPlanner读取实际前向可见状态，以0/1和非候选I32_MIN编码有限binary64分数次序，原13,728字节HIA native实际返回FINISH0；同一owner实际进入并完成2 batch NFE，revision 0→2后关闭，14个未进入额度不能再次消费。终点SHA256为93aa2a3f7d60b266af006d12215d7c605a52762a61fb15daabd9259be32ca87f，与原FINISH0逐字相同，75个权重及RNG/forward身份不变。10/10独立NumPy/Decimal审计、全部36件原件和root逐文件/NPZ核对见 [a85c68c9](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a85c68c9d3e7a2a5765c27620702ddb35c6f404f)。真实源body墙钟36.147秒、CPU19.683秒；此前固定16 NFE路径墙钟24.036秒、CPU18.712秒，环境工作不同，不能据调用数宣称墙钟加速。已知连续轨迹家族含旧失败2、连续16、固定HIA16及学习策略2，共36 batch NFE、288 sample NFE、19,761,463,296 MAC，历史未知执行继续单列。

当前native组件执行有限整数预算合法性和排序。拟合head、NDU指数矩、浮点张量与设备后端仍需各自实现与测量；HIA能落实这些运算和状态契约，原生执行本身不保证目标最优或训练加速。

## 6. 仓库进度、执行资源和修复

全仓盘点基于main `1c9bba2f4add855f5f47bde99d340bad3b7ab731`：12594 tracked blobs、239 Cargo manifests、52 Hepta crates、初始5792 branch refs。范围是全部路径/依赖及相关neuron/NDU/encoder/learning和研究前沿的深入语义审阅，具体见 [AUDIT_INVENTORY.json](AUDIT_INVENTORY.json)。没有把数千历史分支称作逐行通过。

并发controlled-generation前沿已核对到 `88e968f19ef0b35e3acd12ad4e4b4cd619624446`，详见FRONTIER_RECONCILIATION_20261218_ZH.md。Q32生产调制、局部terminal-tabular及owner-derived joint terminal critic有实际源码和有限验收；隐藏风险filter记录6组、134策略、16,402路径。joint_entropic路径仍是有限终端单位质量CE，不能替代含真实费用、etaD和物理decoder的整个训练系统。原54/55 workspace检查中跨进程检查失败及后续修复保留，新的CI状态另行核对；本页Python结果不替代Rust验收。

最早共享prefix job `1a2881ad637-774e-49db` 的历史执行结果仍未知。后续同一身份的正式future fence已经确认，独立V2科学job `1a28849b2e8-774e-4bbb` 随后实际成功。旧unknown没有被改写成未运行，旧请求未重放。V2原件和独立读者已形成完整证据链。

已优先核对正常Colab/Kaggle接口。10:57的Colab CPU配置可用，但正常/研究runner单文件限制为32/128 MiB，现1.315 GB MUNI与932 MB CLIP不能在该已暴露接口直接落地；没有可用的独立预挂载资产参数。Kaggle三个已配置账号正常evaluate均HTTP_ERROR。ROG依赖准备实际遇到Disk quota exceeded。没有改变quota、账号、锁或接口限制。实际图像实验继续使用HeptaRuntime desktop已有CPU参考环境；小型推导验证与独立读者用本地CPU。原始资源证据在runtime_recovery_round4。13:20 UTC对小型共享噪声参考进一步尝试正常Colab plan，实际回报NO_READY_ACCOUNT/ACCOUNT_OR_REQUEST_BUSY；inspect回报REQUEST_NOT_FOUND，未发生科学dispatch。完整失败及随后预先冻结的CPU fallback协议已发布a79c0759。同一科学源在primary CPU唯一执行315项，wall11.757秒、CPU10.932秒、峰值25.76MB，不能写成Colab通过。

15:06:36 UTC新增的普通Colab T4 evaluate已实际返回qiqian ready/authenticated/eligible/profile_binding_ready=true，活动runtime为0且无blocker；原文c0bb754d与请求75f31d1b保留。同轮Kaggle三个配置仍HTTP_ERROR，原文3e8a54bd。该ready状态更新此前13:20的忙态判断，但不是allocation保证，也没有发生科学dispatch。随后正常Colab plan/execute确实启动了唯一环境资格探测，15:41 UTC实际为Python3.13.18/mpmath1.3.0，CPU60秒和512MiB限制读回正确，科学案例/模型/安装均为0。因此它不符合原872的3.12.16执行身份。原资格结果及strict collector的.py内容hash不匹配保留在f408ad6f；六件原始资格文件现已齐备，每件字节数和SHA均与原manifest一致，其中PROBE源码从冻结常量AST恢复，区别于直接云端下载。该owned runtime正常释放的唯一实际请求返回FIXED_RUNTIME_NOT_FOUND/blocked；正在核对正式参数，尚未确认释放。资格原件、恢复过程、释放原错误及root全部六件字节重算已保存于[ffe615c3](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ffe615c3e63a21e82af75edcd25a33e8ba082632)。primary恢复后，原872按预先保存的回退决定使用原3.12.16源码实际完成。新的4head协议独立前瞻指定3.13.18及NumPy2.x兼容域，拟合前持久记录实际包和BLAS二进制身份。

在已命名资产目录的只读盘点中，MUNI已有image/audio/text encoder与部分feature decoder；完整媒体链仍有具体缺口：text checkpoint中的Gemma部分为LoRA而非完整基础模型，audio feature输出还需桥接及AudioLDM波形生成，image feature交付还需外部图像decoder，video不在此次核实的MUNI三模态链内。原venv没有相应依赖，检查的默认缓存未找到这些完整外部资产。不能把此有限目录观察扩写成整台机器都没有文件；也不能把同为768维当作不同encoder语义可互换。媒体decoder接口审阅及41件来源/接口清单已发布cff9d8e8。当前普通Colab provider仍明确拒绝显式网络/输入refs；通用CLI列出参数不表示该provider支持。15:42 UTC desktop资源快照有58,548,170,752字节空闲和44,408,053,760字节可用内存，单文件FSIZE未设限；RTX4060为8GiB，已有Torch为CPU版。官方不可变revision c4fa2c55的Stable unCLIP必要19文件共6,391,916,119字节，包含完整image encoder。[独立一次资产下载源码与协议](multimodal_decoder_admission_v1/renderer_assets_v1/PROTOCOL.json)在34ed6114完成实际格式化并冻结；唯一绑定请求已在desktop实际启动，job为1a289f3e517-774e-5d20；当前尚未收到完整19文件终态，未生成PNG。后续renderer将复用保存的MUNI终点，另立UNet/text/VAE真实预算；已关闭的MUNI owner不会重开。

PR [#8612](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8612) 恢复r19所需四个原r18依赖，并将shard0命令截止6600秒对齐原120分钟job预算，保留全部测试和fail-closed判定。原失败实际为3600秒外层kill，8891条PASS后未形成完整Summary；未把不完整日志当通过。

main已观察到430f7da79585611adc14e192c1c349aa822f37ee。此前head4036f0d5的shard0这次真实跑完20884项，20883通过、1项失败、69跳过；唯一失败为codex-v8-poc的sandbox_feature_matches_linked_v8，已链接库为sandbox=true，而包装crate的Cargo feature=false，命令exit100。根因是生产archive/binding和测试参数不一致。修复4b00c2af只在实际选择该crate的test/clippy命令中传codex-v8-poc/sandbox，保留原断言、canary两种配置、全部测试和时限；同步纳入main一件不重叠文件的四行测试断言。本地76项作用域/依赖/新回归及6项V8环境检查全部通过，just fmt退出0；当前环境没有Cargo，真实链接验证交由必需CI。本次16:14—16:17 UTC回读该head为11项queued，PR仍open、mergeable但blocked，auto-merge保持；排队不计为通过。两个旧Windows作业完整日志有反复BuildBuddy UNAVAILABLE与最终cancelled，不能当通过；没有绕过必需检查。

现有512000字节blob gate已对6ab34ced→acaccea1的4件实际变更运行并退出0；10.24MB不可替代原始结果ZIP采用项目已有精确路径allowlist机制。新critic完整1048行以无损gzip交付，解压与原1,086,660字节逐字一致，没有删案例或更改数值。

仓库要求的just fmt已执行。本轮CI修复工作树的formatter实际整理新Python测试，退出0；研究路径的此前输出为No changed files need formatting。源码身份、独立数值运行及各阶段的具体格式化范围分别记录，不能把未注册路径的fmt退出0当作内容审查。

## 7. 当前系统完成条件

| 连接 | 当前已达到 | 继续闭合的具体判据 |
| --- | --- | --- |
| 全局目标与训练 | H4有限训练、risk-clock、稳定critic、旧8五head实际拟合、完整HJB条件验证 | 未知联合law校准；真实质量/成本收益；encoder与生成器共同更新 |
| 首达/重置事件 | 单cell完整核/导数、多事件、duration、rank-one共享噪声315项 | 一般相关多cell事件核及现实生成器law校准 |
| 真实生成状态 | 连续16 NFE、固定HIA16 NFE、已学策略HIA实际2 NFE均完成 | 跨进程持久化、崩溃、dispatch不确定与异步取消 |
| 真实质量 | 新8完整归档、144决定先封存、733独立核对、120边界诊断 | 更多独立内容与端到端算力质量曲线；当前固定目标下无自适应增益 |
| 全模态 | 图像feature链及部分encoder/decoder参数已查明 | 文字/波形/图像媒体/video交付链，联合质量、同步与费用law |
| HIA接入 | 6785 native/VM对照、固定轨迹、已学head接真实owner | NDU浮点、张量、设备后端及端到端实测 |
| 预算势与CE | 2892项势验证、872项直接CE验证、条件law到策略损失推导已完成 | 未知law实际校准、4head凸拟合和真实训练收益；不能由坐标变换推断训练加速 |
| 仓库修复 | r19依赖、deadline、实际V8配置修复均已推；82本地回归通过 | 修复head的必需CI实际结束、Windows服务故障辨明及受保护合并 |

工作由证明、实现、实际执行、独立读取结果和方法修正连续推进；未创建小时续研任务。当前事实仍不能支持“全模态基础模型完成”“全面替代BP”“全部blocker闭合”或“已完成二十小时主动研究”。
