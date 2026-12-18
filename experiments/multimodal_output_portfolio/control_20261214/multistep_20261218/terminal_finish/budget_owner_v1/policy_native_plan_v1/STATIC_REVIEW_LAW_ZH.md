# Native 计划语义：独立数学静态审阅

被审 DESIGN_ZH.md：Git blob b962a20667d491c2b453b60183f653c769b49c4f；review commit 7b69f6cec19ccdb2322c66b1fc6d468c64df2252。全文阅读，实质核查第3–7节。未导入、执行 reference/native/owner/model，未读取新8质量。这里只核数学与计划语义，不替代真实 owner/cursor/FFI 的集成验收。

## 结论

未见阻断性数学问题。各结论依赖正文明确的六个可达 profile、有限真实投影分数、原 gate 的预算/H语义与最小ID并列规则。它不是任意cap/H上的通用编译等价定理。

## 1. full 计划不是直接到 k7

r(c1)+D(c1)r(c2)=r(c1+c2) 与 g_eta 的分段恒等式正确。root full 列评估先真实付2到S1，再使用实际S1、remaining与eta D2的同一冻结pi1；即时 native ID 必须是1。随后若 pi1选择continue，才由k1给ID2。把root列号2直接当native ID2会跳过实际被估计的子策略。

q0=q7=0、q1=1 的确定性理想价值反例成立：R2(1)>0、R14(0)<0，子动作应FINISH；R4(1)>0而R2(0)<0，根应advance到k1。错误直达k7得到R16(0)<R2(0)。严格递增的g_eta保持上述序。该例是对“列号等于物理动作ID”的反例，不能读作已冻结拟合head真的会在这个人造law选择continue；正文已单列这个边界。

## 2. 有序整数编码

候选为FINISH和当前唯一continue计划；非候选I32_MIN，严格胜者1、另一0，精确并列均0。FINISH总可行且编码非负，故非候选不可能胜出。候选的实际float顺序原样保留，最小ID0并列规则也相同。无需正margin或量化近似；相对同次实际有限binary64分数，额外动作选择损失严格为0。

0/1/I32_MIN只编码次序，不能代替Bellman效用值或CE输入。结论不涵盖NaN/Inf、溢出截断、不一致mask或未准入的native字节；正文已约束这些边界。

## 3. 定点数与策略失配

最近邻量化每分数误差<=Delta/2，所以一次选择的真实分数损失<=Delta；若还存在统一critic误差epsilon，单节点真实U损失<=2epsilon+Delta。margin>Delta保动作，不是margin>=Delta。

若量化改变子pi1，旧head0full继续估计旧pi1，不能把根的局部Delta直接当整条新策略误差。正文要求重新评估、证明pi1不变或另加失配项是必要的。本有序编码保持实际子比较，所以不会引入此失配。

## 4. 与真正最优值的条件界

head1统一真值误差epsilon1给子损失<=2epsilon1。先把根最优子策略替成pi1，full真值下降最多2G2 epsilon1，再对“FINISH/跟随该pi1”的根表应用2epsilon0，得到根U损失<=2epsilon0+2G2epsilon1。短预算强制子FINISH，子误差项0。这里要求head0确实估计同一pi1，不能替换为另一个子策略。

r(c)>=-c/256，因此log G_c=-kappa c-eta r(c)<=(-kappa+eta/256)c。注册eta<=2、kappa=ln2/32给eta/256<kappa，所以c>0时G_c<1；一般负reward配置下不成立，正文已区分。

所有真实完成路径成本<=16且q∈[0,1]，故R∈[-1/16,1]。真实M>=exp(-eta)，真实U值区间上CE导数<=exp(eta)<=e²<8，故CE损失<=8倍前述U界。有限733检查、旧fit残差或已见内容并不提供epsilon0/epsilon1统一估计，正文没有冒充这一点。

审阅通过只说明这些有限树条件命题和整数接口语义自洽，尚不声称本新增接口已经实际执行学习策略或证明全模态连续最优控制。
