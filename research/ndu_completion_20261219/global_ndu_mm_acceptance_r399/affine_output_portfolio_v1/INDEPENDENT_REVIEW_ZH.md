# 仿射多输出 NDU：独立数学与源码审阅

## 1. 对象、结论与范围

原九节稿192行：12,215 B / cba436af7ec33759216521b32cc34a1210e775cbd115dd43da5cb4a1dc71f165。
作者接受措辞建议后的同稿：12,263 B / c9f065f53ba26963ed92760304bb66a9b8fdf242796c28f2e6a73952fc391a23。
本包保留两份完整原文和精确差分；审阅者没有改作者文件。

另全文读 affine_simplex.py 7,459 B / ad5726b3de9769fe21e71c088f4816cc47e87ab6706d605f9092db5280e5e57e；
test_affine_simplex.py 8,581 B / 4995cc42620a6a73d55f8fe1b759cb4684bfaacde6f615bf10baedeb8dc40e72；
共享 finite_cost_envelope.py 11,818 B / c9f3edb940b6136a35278e0c152815491f4a7a1d55bc24b41f85b7517f9db415。
共享文件全部文字已读；本次接受范围仅新核实际使用的 _Arithmetic、_identifier、_require，
不重新资格化其原有限策略统计 consumer。

结论：在固定联合 law、真实仿射净终值、共同 beta/delta 与合法凸可行集前件下，
未发现九节公式或新核成功路径的确定性阻断。
以下是纸面证明/源码审阅，0 候选导入、0 数值菜单、0 solver/model/Rust/H/CI 调用。
root 报告的新11方法实际不在本 peer 重跑；本报告不把源码计数写成新实际计量。

## 2. 凹性、SOCP 与最优差

令 \(Y=a+R^\top w\)，\(q=\operatorname{Var}Y\)，\(d=c+\Sigma w\)，\(r=\sqrt{\delta+q}>0\)。
由 \(\nabla q=2d,\nabla^2q=2\Sigma\) 得
\[
\nabla J=\mu-\beta\sqrt\delta\,d/r,\quad
-\nabla^2J=\beta\sqrt\delta(\Sigma/r-dd^\top/r^3).
\]
协方差 Cauchy–Schwarz 给 \(dd^\top\preceq q\Sigma\)，所以
\[
-\nabla^2J\succeq
\frac{\beta\delta^{3/2}}{(\delta+q)^{3/2}}\Sigma\succeq0.
\]
于是 J 凹；若 beta>0 且每条非零可行弦方向 u 都有 \(u^\top\Sigma u>0\)，
则每条该弦严格凹。紧性与连续性保证取得，严格性保证唯一。
该充分条件不要求整个 Sigma 正定，也不使用 betaD<=1。

\(\Gamma=BB^\top\) 时 \(q=\|B^\top(1,w^\top)^\top\|_2^2\)，
故原 SOCP 的 norm 正好为 \(\sqrt{\delta+q}\)。
beta>0 时目标对 s 严格递减，最优 s 取等；beta0 时消去 s 即均值问题。
A 自身必须有合法线性/SOC 表示。一般有理矩不保证 Cholesky 因子有理；
数学 SOCP 等价不等于浮点求解器或机器码已获精确资格。

对可行 \(\bar w\)，凹性给
\(J(w)-J(\bar w)\le\nabla J(\bar w)^\top(w-\bar w)\)。
原 F/G 乘子符号和互补条件使右侧非正，故充分性正确且不需 Slater。
对明确 polyhedron，法锥本身还可由活跃线性约束生成；
原稿保守提示另核必要性前件，不影响其充分结论。

simplex 支持函数是 max_i b_i，故全局差不超过
\(\max_i b_i-\sum_i\bar w_i b_i\)。
向外区间给 \(\max_i u_i-\sum_i\bar w_i\ell_i\)，方向正确。
Cov 分量为负时必须比较两个除法端点。新实现确实这样处理。

## 3. 两场景例的精确纸面账

情景为 \(R^-=(9/40,13/20),R^+=(29/40,3/20)\)，各概率1/2。
\[
\mu=(19/40,2/5),\quad
E[RR^\top]=\begin{pmatrix}461/1600&51/400\\51/400&89/400\end{pmatrix},
\quad
\Sigma=\frac1{16}\begin{pmatrix}1&-1\\-1&1\end{pmatrix}.
\]
沿 \(w=(x,1-x)\)，\(M=2/5+3x/40,q=(2x-1)^2/16\)。
原导数两式正确。令 z=2x-1，驻点要求
\(z/\sqrt{1+z^2}=3/5\)，先由符号得 z>0，再平方得16z²=9，
所以 z=3/4、x=7/8；严格负二阶导数保证唯一。

此时情景终值89/320、209/320，均值149/320，
原始第二矩25801/102400，方差9/256，规范根5/4，
扣除风险1/64，J=9/20。
\(\Sigma w=(3/64,-3/64)\)，梯度为
\((19/40-3/80,\;2/5+3/80)=(7/16,7/16)\)，
等式乘子7/16、非负约束乘子0，simplex gap恰0。

菜单三个值依次为
\((37-5\sqrt2)/80,\ 7/16,\ (43-5\sqrt2)/80\)。
端点1优于0的差3/40；优于中点由64>50判定。
连续类差 \((5\sqrt2-7)/80>0\) 由50>49判定。
共同支持[3/20,29/40]、跨度23/40均正确。
这些等式没有通过运行 Fraction/root/oracle 得到，属于独立纸面检查。

## 4. 混合法则、费用和条件二次问题

\(K(v)=\beta\delta(\sqrt{1+v/\delta}-1)\) 在非负域上递增且凹。
完整策略的独立 ex-ante 混合满足
\(v_P=\sum_iw_iv_i+\operatorname{Var}_{w}(\mu_i)\ge\sum_iw_iv_i\)；
Jensen 方向是 \(K(\sum_iw_iv_i)\ge\sum_iw_iK(v_i)\)，
从而 \(J(P)\le\sum_iw_iJ(P_i)\le\max_iJ(P_i)\) 正确。
这个数学不等式即使纯策略预算不可行仍成立；
但不能据此把 max_i 的策略宣称为可行最优。
输入自适应选择 I 时，真实 law 也不能用未选择条件下的固定边际混合替代。

共同随机费用不得删除。例：C为公平0/1，两个质量为R1=C、R2=1/2，
共同费用a=-C。实际净值分别为0、1/2-C，任意beta>0时前者更好；
删掉共同费用后两个均值均为1/2，确定的R2反而更好。
如果共同费用是确定且与w无关的常数，才只是目标平移、不改argmax。
原稿保留 c、v_a 是必要的；未知费用不能填0。

固定全局参数的表示可化为
\[
F=\mu+\beta\delta-\lambda[(m-\mu)^2+\delta+v]
-\frac{\beta^2\delta}{4\lambda}.
\]
先最大化m，再最大化正lambda，得
\[
m_*=\mu,\quad
\lambda_*=\frac{\beta\sqrt\delta}{2\sqrt{\delta+v}},\quad
J-F=\lambda(m-\mu)^2+\frac{\delta+v}{\lambda}(\lambda-\lambda_*)^2.
\]
因此精确旧接触时 \(\Delta J\ge\Delta F\)。
近似时若 \(F_1\ge L_1,F_0\le U_0,J_0-F_0\le A_0\)，
则 \(\Delta J\ge L_1-U_0-A_0\)，评价误差应进入这些界。
beta0须单独均值处理，不能在倒数公式中塞lambda0。

条件 law 固定时
\[
E[Y^2|h]=E[a_h^2|h]+2E[a_hR_h|h]^\top w
+w^\top E[R_hR_h^\top|h]w.
\]
故原稿一次项、原始二阶矩和 Hessian
\(-2\lambda E[R_hR_h^\top|h]\preceq0\) 均正确。
不能以Cov替代原始二阶矩：
确定R=1、a=0、m=0、lambda1、A=[0,1]时，
真实变量项w-w²最大于1/2，误用零Cov后变成w而最大于1。
这个例子展示所漏项，不要求betaD单调门。

已接受的唯一措辞修订把“推理必须沿用…”明确限定为
“在本固定参数辅助控制问题中，推理沿整条轨迹使用初始全局目标的 (m,lambda)”。
新稿与原稿数学公式不变，修订防止被误读为所有等价实现只能如此编写。
每时刻重新优化条件NDU一般不是同一预承诺目标；
当前动作改变后续法则时，仍需完整动态/信息状态模型。

## 5. 无预算 S 边界

确定a、Sigma正定、beta>0且w任意实向量时，
S=muᵀSigma^{-1}mu、z=sqrt(wᵀSigma w)，
有muᵀw<=sqrt(S)z，沿Sigma^{-1}mu取得等号。
一维导数为
\[
\sqrt S-\beta\sqrt\delta\,z/\sqrt{\delta+z^2}.
\]
S<beta²delta时解得原稿
\(w^*=\Sigma^{-1}\mu/\sqrt{\beta^2-S/\delta}\)，
以及 \(J^*=a+\beta\delta-\sqrt\delta\sqrt{\beta^2\delta-S}\)；
mu0使w0、J=a，同一式成立。
S=beta²delta时，每个有限z均因sqrt(delta+z²)>z而严格低于a+beta delta，
但无穷极限趋近，故上确界不取得。
S>beta²delta时渐近斜率正，目标无界。
这一节已明确取消统一有界权重/支持，不能套用紧域取得性或bounded-support consumer。

## 6. 实现域需要保留的边界

原稿假定真实联合矩；新源实际使用完整配对情景，避免接收任意独立Sigma。
若未来接受直接矩，Sigma单独PSD仍不够：
v_a=1、c=2、Sigma=1会给q(w)=1+4w+w²，在w=-2时为-3；
这些数不是合法联合协方差。此例不是原命题反例，是弱化入口的反例。

A中的预算必须说明路径/期待、实际费用单位与激活成本。
双decoder的固定启用成本、输入自适应law、共享参数可达集合都不能默认成同一自由simplex。
当前source仅给声明law的条件算术界，不检查物理预算或结算owner。

第8节的总体误差/评价层条件正确：有限候选统计保证不能自动覆盖全部连续权重。
第9节归属索引保持原字，本peer未重新审其每个旧actual。
没有以此声称新encoder、费用资料、HIA编译/ABI或UNKNOWN任务已闭合。

## 7. 新 affine_simplex.py 成功路径核验

入口只接受精确 AffineSimplexRequest/Scenario 类型、Fraction、tuple；
bool不能充当root precision，float不能充当beta/概率/权重/收益。
维数1..16、情景1..256，标识为1..128位有界ASCII，情景标识唯一。
权重非负且精确和1；概率严格正且精确和1，故零概率行明确不在本入口域。
beta非负、delta正、precision整数0..64；有理精确风险根仅允许beta>0且根>=1。

逐情景先算Y=offset+ΣwR，再归约pY、pY²、pR_i及pR_iY。
所得 covariance=pR_iY−E[R_i]E[Y] 包括offset的交叉项，原始矩使用正确。
它不是仅用各输出边际，也不需要额外接受任意协方差矩阵。

beta>0时根包围的是1+variance/delta。
若s∈[lo,hi]且lo>=1，目标按正风险系数逆序扣除：
J∈[mean−penalty_hi,mean−penalty_lo]。
梯度先计算beta*Cov的两个除法端点，再以max/min逆序从mu扣除，
所以负Cov、正Cov、零Cov均正确。
beta0分支返回精确mean与精确线性梯度；仍计算矩，可能有保守的位宽拒绝，不承诺全部数学合法输入都成功。

gap=max_i gradient_upper_i−Σw_i gradient_lower_i 是整个声明simplex的上界。
返回optimum interval=[candidate lower,candidate upper+gap]也正确。
gap0足以证明该候选最优，即使候选值区间本身因根包围还未塌缩。
该函数不搜索w；它为调用者给定的可行w提供连续类最优性差上界。

physical_law_admitted、paid_cost_admitted、physical_affine_execution_admitted始终false。
“exact_optimality”只指声明固定有限law中的算术结论，不是物理执行已准入。

## 8. 精确 checked-call 与整数界

设情景数n、维数d。check/比较/索引/JSON/循环不计入 _Arithmetic.begin 的计数。

- 入口权重/概率累加：d+n。
- 每情景payoff为2d次；pY、mean、pY²和second为4次；
  每坐标pR、均值及raw_cross为4次，故每情景6d+4。
- variance2次，所有Cov为2d次。
- 最终加权梯度2d次，gap1次，optimum上界1次。
- beta>0额外：radicand2次、root或精确平方见证1次、scale1次、
  两penalty4次、两目标端点2次、每梯度5次。

因此成功调用准确计数为
\[
C_{\beta=0}=n(6d+5)+5d+4,\qquad
C_{\beta>0}=n(6d+5)+10d+14.
\]
最大n256、d16时为25,940或26,030，均小于共享50,000门。
有理root witness的平方和dyadic root各占1个checked call；
isqrt调用数却分别为0和1。beta0也是0。
这些是静态计数，不是总CPU操作数或本peer的新实测。

两个已准入256bit有理数的加减，约分前分子可达513bits、分母512bits；
乘除的约分前分子/分母可达512bits。
result先写operations条目再经256bit结果门，失败结果仍可保大于256bits。
max_fraction_bits只记录通过check的值，不能以此字段断言不存在更大拒绝临时值。

root中scale=2^p最多65bits，radicand分子左移2p后最多384bits，
quotient也最多384bits，isqrt最多192bits，high最多193bits；
约分后的两根端点因此不会因256bit门拒绝。
实际root²*denominator<=scaled_numerator，故该见证乘积亦不超过384bits。
根算法k=isqrt(floor(N/D))正确：k²D<=N<(k+1)²D，
只有k²D=N时上界塌缩。
这些原始整数运算不计入checked_calls，接口不能把计数当所有成本。

## 9. 前缀与测试定义范围

fresh journal在计算前记录原request、状态、physical flags。
_Arithmetic每个运算先记录操作和原操作数，再记录返回值后执行结果位宽门。
完整情景的payoff按顺序保留；最终矩和Cov另挂journal。
后续根、梯度或最终上界若拒绝，完整运算前缀仍在；
但root_interval/gradient_intervals/最终返回字段仅在完整最终update完成时出现，
消费端不能把“这些汇总字段不存在”误当“没有做任何算术”。
不执行候选就不报告新增失败注入结果。

输入拒绝及算术EnvelopeError被except Exception记录first_error；
非空journal在修改前拒绝，原对象保持。
外部OOM、进程终止、完整序列化和文件留存属于外层owner，
不能由本纯函数推成任何异常都已有磁盘完整结果。
raw request是dataclass，外层serializer须按既定规则处理，不能再当dict下标误用。

11个unittest方法的静态调用图为23次入口：
10成功返回、11个invalid-law/witness subcase、1个中间位宽拒绝、
1个非空journal拒绝。成功路径合计7次isqrt，3次无需isqrt。
这只是源级计数；root既有actual保留其原始身份，不重跑。
65个Decimal网格比较是有限诊断，不替代第2节的连续全域证明；
其90位Decimal参考也不是严格向外有理证书。
严格最优性来自纸面定理、精确情景矩及有理KKT例，不把有限网格当全局搜索证明。

## 10. 最终建议

没有需修改算法的确定阻断。唯一建议的§6范围措辞已经由作者接受并独立改成新版。
保留真实law、费用与预算的条件边界；后继可依当前逐字源继续已有流程，
无需为本peer新增菜单或重放任何实际。
