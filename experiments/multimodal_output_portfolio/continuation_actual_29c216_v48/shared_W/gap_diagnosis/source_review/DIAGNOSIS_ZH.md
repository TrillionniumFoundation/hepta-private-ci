# 三臂实际端点与条件伴随：一个可核查的三角分解

## 1. 已观察结论与主目标

本片只读取六份已经保存的 PROJECT/TRIAL RESULT 原字；完整来源及 SHA 见 metadata/ORIGINAL_SOURCE_PINS.json，原文在 originals。独立 TRIAL 全档 reader 由另一个代理编写，本片不冒称已经取得其实际 PASS。下列是生产者保存的实际端点字比较，不是本片重跑所得。

| 原臂 | 保存 J 的变化 | 四 H 的关键变化 | 原规则结论 |
|---|---:|---|---|
| equal-five | +3.206324e−13 | H_A 减少1个原F64 ulp | HOLD |
| J-priority | +2.028515e−5 | H_I −2.136797e−7 | HOLD |
| NDU-only | +5.196266e−5 | H_I +3.569059e−6；H_A −2.279051e−6；H_V +1.367613e−6 | 本J-only规则ACCEPT |

三个 J/四H 的原 before 相同。三份 TRIAL 均重新生成同两行、18完整bundle/72payload，在全批seal和读回之后才读原三份已曝光export并进行18次实际硬评分。三份 RESULT 的 native 成功矩阵均为 HELLO+8LINEARIZE+QUIT，8contexts、39callback、无VJP。完整费用行必须等于原baseline费用行。源：provenance/sw_trial.py、gc_objective.py、gh_terminal.py，原实际计数仍保留在六份RESULT。

原用户目标是最大化给定偏好的全局NDU；四H逐项不降是两臂另加的规范约束，不是NDU普遍必要定理。NDU-only接受同时出现某项H下降，是该规则允许的取舍，不足以宣告NDU框架错误。外部偏好是否正确代表用户需求、质量约束是否需要、优化器是否遵守已定规则是三个不同问题。本片不更改三份原决策，不把1ulp事后改为容忍区间，也没有外部安装/采用新的W。

## 2. 源码确实计算了什么导数

provenance/gh_terminal.py 的 hard_provider 返回五个实际硬值，但 derivatives=(None,)*5，kind都是 retained_hard_constant。eg_point 明确声明 terminal_words_held_fixed_for_adjoint。gc_reverse 正确消费这个契约：J仍沿当前policy、条件事件p、状态相关固定psi及真实物理/读出路径反传；四H沿其policy/event-log CE路径反传。终端输出端的五组seed均为零。底层生成器VJP即使被调用，也不会从这个硬terminal获得新的输出回报seed。

所以当前保存g是“硬回报固定时，既定连续计算表达式在同点原值上的条件伴随”。它不是完整硬codec的导数，也不是整个IEEE程序的经典导数。固定塔共享W改变embedding后，TRIAL会重新生成所有输出；硬评分随之可能改变。条件导数与实际端点变化不能仅凭同一个列名合并成同一对象。

J-priority的保存原词斜率已经以实际F32落点Delta W为输入，H_I精确值为1226774625198771/649037107316853453566312041152512，约1.89e−18；实际H_I字差为−1924655697/9007199254740992。这里不能仅用“计划步被F32舍入”解释：记录的dot本来就是对实际落点算的。剩余差额仍可能含条件链本身的有限步非线性、原数值伴随误差、重新生成的硬值变化和不同数值语义；现小RESULT尚未分开它们。

H_T在三份实际端点字上均不变，不等于邻域内一定不变。完整强制文本族的结构不变证明只属于另一个94bias受限族，不能直接移植到改变所有模态embedding的共享W。

## 3. 三个新数学点的精确定义

把完整已保存控制/状态数值表记为s：每行policy-log词、四事件raw q/p和increment词、rho/kappa/A词、用于H的实际event-log词、原费用和context-log词。把18节点的五个硬回报记为q。基线和试验分别为(s0,q0)、(s1,q1)。

V(s,q)是一个新明确的exact-word-real递归定义：使用原f3148 Q192库，a取由rho词按RN64得到的1+rho系数，再按该词精确实数解释；rho/kappa/A、route/event/context词及硬Fraction/原数值atom按输入的既定来源解释。J保留raw action/context CE，四H保留normalized event/action/context CE。terminal fee在C0子值内，current/dynamic在外，critic在action后；不能换成旧cf764 normalized-J再声称同目标。额外J_normalized只作参照。

固定三个新数学调用是：

1. V00=V(s0,q0)：基线；
2. V10=V(s1,q0)：真实试验控制、基线硬回报的显式counterfactual；
3. V11=V(s1,q1)：真实试验数值表。

V10不是生成过的模型端点，不伪造target、codec、native或旧normal。counterfactual.py先完整保留两个literal输入，再用独立namespace将trial的terminals替成baseline对应有序terminals。两个来源、控制来源、硬值来源在完整返回里同时保留。没有通过修改旧生产者label把混合表宣称成actual。

本轮固定选择已观察到的J-priority用于事后诊断，原因和数据曝光公开。这不是未见数据检验，也不用于事后修改该臂的步长或通过门。

## 4. 恒等式与区间证明

对每一列令实际保存的F64输出为Vhat0、Vhat1，已保存条件原词dot为d。定义：

A = V11−V10；
B = V10−V00−d；
C = (Vhat1−V11)−(Vhat0−V00)。

则严格代数恒等式是 Vhat1−Vhat0−d = A+B+C。

A是“固定trial控制时，替换18个硬回报”的有限差；B是“固定baseline硬回报的控制有限步”减保存条件dot；C是两个端点各自F64与新word-real定义差的差。B不是自动的曲率项。原伴随在舍入过的primal上计算、以及从W到保存s的机器路径与理想连续扩张之差，都可能进入B。C也不是经证明的通用IEEE误差界；它只是在这两个已明确输入上的数值定义差。

设三个严格区间Ii包住相应Vi，原F64词和d按整数精确解码。区间减法[Alo−Bhi,Ahi−Blo]逐次得到A/B/C包围，求和必包住精确保存word mismatch。interval_split.py对固定J-priority两原RESULT完整SHA后读取decision.before_words/after_words及exact_original_word_slopes，不用JSON显示小数重建值。对每一列独立保留全部项，绝不把宽区间中点当已判明的主因。

分解依赖先固定trial控制再替换硬值的顺序，不是唯一因果归因。另一个顺序会涉及第四角V(s0,q1)；其相互作用项为V11−V10−V01+V00。本轮没有预注册第四角，也不伪称已经分开相互作用。

## 5. 哪些后验界可以安全使用

固定log-law时，raw或normalized entropic CE对payoff的梯度均为非负、和为1的risk-tilted posterior，所以在共同盒上对最大范数1-Lipschitz。四H是有限同定义嵌套CE，因此 |A_Hm| 不超过18个对应硬quality的最大绝对变化。若每个对应硬atom完全相同，则A_Hm在实数定义上恰为0；输出字节变化不自动意味着评分变了，评分端点相同也不自动证明整条参数线段恒定。

J还有C0。给定固定q/p归一权重、increment跨度d>0和同terminal fee，F(y)=a y+kappa y^3、a>0、kappa>=0。令z=(u+−u−)/d、r=2A tanh(z)sech²(z)。两个child偏导为(w−+r/d)/F'(y)及(w+−r/d)/F'(y)。有限差界须用整个共同盒上的范数上界，不可把某个观测点的范数当全盒常数。

当前父profile含原ContinuationBox/whole_box正性门。只有把其前提落实到本次exact-word-real定义后，才可用两个child bar非负且和=1/F'(y)<=1/a。此时固定trial控制的J图也非扩张。若尚未核共同域或改变了law/系数定义，保持一般全盒sup界或不报告这个界；不得泛称当前已准入八个C0有负child bars。

费用行值和位置在本包装配门中逐项相等；直接现金费变化为0。但状态变动造成原固定psi(state)取值改变仍在s1中，属于B的一部分，不是“偷偷改utility权重”。外部偏好校准是否成立另有规范与统计问题，本片没有解决它。

## 6. codec-cell命题和反例

文本当前固定缺失窗、固定长度，输出ASCII=33+argmax94。若某点最大logit唯一，第一与第二差为gamma>0，且整个参数邻域每logit扰动小于gamma/2，winner恒定。numeric在实际pre-round坐标z处取ties-to-even；若该坐标在邻域内的变化半径严格小于其距最近半整数的距离，量化值恒定。由整个未观察输出的这些条件，可证明完整序列化payload及硬评分在邻域不变，此时才可将硬端条件伴随解释为该连续扩张在邻域内的导数部分。

codec_cells.py仅计算上述精确word margin，半径必须由独立整段上界提供。它不读取目标、不从两端相等推出邻域不变。numeric输入必须是实际F64加乘之后送入round的词；若只有理想127.5(y+1)或32767y的实数界，还须覆盖原加乘舍入。文本tie或量化半整数处没有正的这个充分半径。本库没有给全网络Jacobian或区间传播器。

一个严格反例说明为何正条件方向仍可跨硬边界下降：取两动作，概率p(w)=sigmoid(w)，q0=0、q1(w)=1_{w<0}，eta>0。w<0时CE=−log(1+p(w)(exp(−eta)−1))/eta，其条件导数严格正。对任意小epsilon，从−epsilon跨到+epsilon后两个payoff均为0，CE变为0；原CE严格正，因此真实值下降。全部payoff在[0,1]，没有F32舍入可供归因。另一方面在不跨0的邻域q1恒定，条件导数就是该真实实数CE的导数。故本反例既不证明“任何条件梯度无效”，也不证明“只要缩步必定获得收益”。

## 7. 下一方法的选择

第一步是完成固定三角诊断，不新增任何模型端点。若严格包围证明A_H的负贡献足以解释下降，优先研究实际硬输出变化/量化margin；若A严格为0但B明显负，则检查conditional VJP同点误差、law/psi曲线与有限步控制，而不是凭名称归咎codec。区间交叠时结论保持未分辨。

原始NDU-only目标可以继续用任意预声明proposal加完整新J端点验收；不要求先拥有全局Hessian上界。可选四H门必须另外声明并保持不变。对于近零的条件H斜率，弱一阶可行不提供正二阶余量；严格四H可行步若要先验保证，需要共同段内梯度/曲率/舍入余量，或直接独立包围新端点再接受。当前三臂只给本两开发输入、固定一次方向、规范费用下的有限点观察，不给全局Bellman最优或encoder状态充分性。

输出律LR是另一条精确参数化路线：固定支持且每个payload的硬回报相对于所训练law参数结构性恒定时，归一CE的log-probability bar是风险倾斜链式权重，完整枚举可求精确条件律梯度。已封full94只训练固定slot0的94bias族，具有自己的结构不变证明；它不自动补齐共享W改变图像/音频/视频时的硬生成梯度。若另引入随机量化/全输出分布，必须新定义law与训练/部署目标，不能把平滑后的问题改名成原确定性hard目标。

## 8. FULL94读回瓶颈的源码边界

已静读ascii94_codec、ascii94_lanes和原gh_retention。主Store在before seal、after seal各全读，最终close再全读。每个generate lane也先全读→分页保全，再close全读；36个generate合计72次局部全读，36个score各close一次。已关闭lane不会被主Store当作其所有原图再次物化，但主图仍重复扫描root/forward/伴随。

分页修复了单个报告形状上限，不消除GraphView.validate/materialize、Word逐字hash和I/O成本。它说明存在同类扩展风险，不说明FULL94必超时，也不把B的7200秒wall归因成7200秒读回CPU。根已报告B还含CPU争用；本片没有运行或改变现有FULL94。
