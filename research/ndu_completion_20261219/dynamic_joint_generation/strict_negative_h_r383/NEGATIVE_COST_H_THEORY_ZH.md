# 原费用不重标的负半轴 H 严格逆：证明与确定性控制接合

状态：SOURCE_ONLY。未执行新 H、风险、sqrt/isqrt、模型、AST、provider 或普通 Git ref。
本稿接固定 strict_h.py da0c7c5c9488d27120fac8bf7d05471ca9c89efd 和 dyadic_interval.py fa8030f29bbe551d74c92cfac28b42a519d48af9 的原字。新模块单独扩展，旧 [-4,0] 拒绝门不改。

## 1. 系数勘误与明确目标

原 handoff 50件包 7eb79b1ef2bf8dbfb057e570faaa1258f35d24d7 第4节，以及作者其后一条口头“a=1+lift(.02)”简写，把两个原目标混用了。原文、口头更正与新文均保留，不能以覆盖旧文抹去错误。

HProfile.fixed(target) 是唯一系数入口，target 必须显式给出：

- SOURCE_COEFFICIENT_REAL_LIFT：a 是 binary64 word 3ff051eb851eb852（原机器复合系数 1.02）的精确提升；b 是 word 3f747ae147ae147b 的精确提升。
- PROFILE_PARAMETER_REAL_LIFT：delta 是 word 3ff0000000000000，rho 是 3f947ae147ae147b，lambda 是 3f747ae147ae147b；a=1+delta*rho，b=delta*lambda，全部提升后按实数精确运算。
- 两种 a 不相同。源码没有默认 target、没有把 binary64 .1 换成十进制精确 1/10，也没有偷偷改目标来适配大费用。

以下证明统一以固定 a,b 条件化。原两目标均满足
m=a-b>1，a<2，0<b<1/128。
原 F 的 delta=1、beta=word 3fb999999999999a 仍不变；本求逆源不计算 F。

## 2. 全实数可逆与负 RHS 的代数初括区

H(v)=a v+b logcosh(v)，所以 H'(v)=a+b tanh(v) 属于 [a-b,a+b]。
H 严格递增，且两端分别趋向负/正无穷。因此任意真实有限账单不会使原数学 H 无逆；旧 [-4,0] 是既有数值实现的范围，不是原目标的全局定义域。

对 v<=0，有 0<=logcosh(v)<=-v，因此
a v <= H(v) <= m v，
并且负半轴导数界更紧：m<=H'(v)<=a。
任意 r<=s<=0 的所有根满足
H^{-1}([r,s]) subset [r/m,s/a]。
特别 r=s=0 时根严格为0，不调用任何超越函数。

新实现只承诺一个明确有界数值域：-2^20<=r<=s<=0。它不宣称已经实现全实数数值求逆；正 RHS 和超出负域的输入按合同拒绝。对应根也在 [-2^20,0]。

## 3. 大负账单的解析有理尾部

负半轴恒等式是
H(v)=m v-b log2+b log(1+exp(2v))。

令 L=-s/a>=0。由初括区 v<=-L。固定正整数 N=64，则
exp(2v)<=exp(-2L)<=(1+2L/N)^(-N)。
最后一步来自 log(1+x)<=x；所有符号方向均不要求数值近似。

设 log2 属于 [ell,u]，E 是上述指数上界的向上有理包围。
由于 0<=log(1+z)<=z 对 z>=0 成立，
根区间可取
[(r+b*ell-b*E)/m, (s+b*u)/m]。
再与初括区相交。该区间在近0也有效，但可能较宽；不能因为一次尾部包围不够窄就声称不存在根。

实现用 dyadic point 包围 N/(N+2L)，六次向外平方得到 N=64 的幂上界，避免直接形成巨大分子分母。每次原始幂区间写进 tail certificate。没有用浮点 exp，也没有把 e^-x 当成0。

log2 用正项级数
2 sum_{k=0}^{K-1} 1/[(2k+1)3^(2k+1)]
及显式余项
0<=R_K<=9/[4(2K+1)3^(2K+1)]。
K=p 是工作精度。每个有理项单独向外取整再相加；既保存部分和区间，也保存 exact tail upper。此式直接由余项分母>=2K+1和几何级数相加得到。

## 4. 近0与中等负区间的真实后继核

新 h(v) 不调用旧公开 h(v) 来绕过其 [-4,0] guard。它单独实现上面的负半轴恒等式，并复用旧已审的有界 exp/log1p 原语：

- amount=-2v。若 amount>=p+8，则 exp(-amount)<=2^{-(p+8)}，因为 e>2；保存 [0,向上dyadic界]，不是错误的精确0。
- 否则 amount<p+8<=168。最多五次除2把 amount 送入旧 _exp_negative 的 [0,8] 合同，旧核的四次平方完成后，再做最多五次向外平方。
- 对所得指数区间两端分别用旧 _log_one_plus，依 log1p 单调性组合外包围。
- 使用 m v-b log2+b log1p(exp(2v))，再以已证明的 [a v,m v] 相交。

设 h=2^-p。旧 exp Horner 每层的区间宽不超过6h；偶/奇两个相邻截断多项式的并包围宽不超过13h。累计至多9次平方且每次 width_new<=2 width_old+2h，得指数宽<=7678h。旧单点 log1p 核宽<=21h，故端点组合宽<=7720h。新 log2 正项和宽<= (p+1)h<=161h；即使用更松的321h仍足够。

因此新 H 宽不超过
h + b*(321h+7720h) +4h < 68h，
源码用1024h作为保守明确门。任何实际预算或宽度断言失败都保留失败，不以宽包围冒称达到目标精度。

这套界覆盖固定 q∈[16,128]、p=q+32∈[48,160]；原 Grid 的1,000,000操作和整数位数门保持，未提高原语上限。新源的第一次保全版及随后仅首错保留修订均保留；该论证不是实际执行成绩。

## 5. 有限斜率收缩，不靠长循环硬凑精度

初括区宽<=2^20。若 tail 尚未达到 tol=2^-q，取当前中点 c，严格 H(c)∈[l,u]。
置 d_low=r-u、d_high=s-l，则新的根包围为

low=c+d_low/(m if d_low<0 else a),
high=c+d_high/(a if d_high<0 else m)。

这是按残差符号分别使用负半轴导数界；不能对负残差误用正残差分母。向外 dyadic 舍入后与旧括区相交，保存每步 before/middle/H interval/residuals/proposal/after。

若当前宽 W、H区间宽 epsilon、RHS宽 w，则
W_new <= [b/(2m)] W + w/m + 2epsilon/m +2h。
b/(2m)<1/256。输入要求 w<=m tol/4；epsilon<=1024h；p=q+32。
迭代 n=ceil((q+24)/8) 后，初宽项至多 tol/16，累计舍入/数据宽项小于0.252 tol。源码上限再留2步，即 2+ceil((q+24)/8)<=21次中点 H。不是靠任意增加超时保证成功。

每次调用 fresh caller-owned journal。已开始步骤及工作计数保留；参数/宽度/操作/位数拒绝不是科学PASS。首次异常优先保留，最终 metadata 保留失败不得把异常前缀改为成功。OOM、硬杀、底层不可恢复写故障仍不具备完整持久化承诺；物理 owner 属后续独立合同。

## 6. 为什么这能接真实费用，且不冒称随机 portfolio 已完成

固定输入、共享 theta、固定 mask/address 和无新增 decoder 噪声时，每动作只有一个原子 p=1。因此 Var(Y)=0，F_p(Y)=Y，导数密度恒1；全实数保序。不同动作的价差不是同一 law 内的随机波动，不能把跨动作费用跨度硬套 beta D<=1。

在全部合法成功路径 guard、费用和终值已定义，且允许按原可见信息作合法历史拼接的范围内，可用
V(s)=max{G(s), max_a H^{-1}(V(child(s,a))-c_a-1/64)}。
STOP 取质量减真实 terminal guard费，不额外套continue H。强制STOP仍保留。

原固定 parent编码费用、handoff费用和预付selector费用合为 C_setup；原研究约定的 mandatory setup 是
H^{-1}(V(root)-C_setup)，rate=0。
这笔账不重计、不缩放。固定外层严格递增变换保持同一个最优动作；把它从动作比较的内层提出不等于删除账单或重定价。

若 G∈[-G_abs,0]，每成功动作c_a<=C_max，剩余tick<=n，则所有合法策略值均可取下界 -B_n：
B_0=G_abs，
B_n=max{G_abs,(B_{n-1}+C_max+1/64)/m}。
粗界 B_n<=G_abs+n*(C_max+1/64) 便于全支出审核。setup后的 RHS 绝对值<=B_2+C_setup；必须先核该值<=2^20才可调用新候选。不能只检查所选最优路径。

真正随机law仍需逐law的净payoff密度非负或共同盒充分条件；本确定性扩域不证明这些条件。跨context经验分布、模型/评价噪声、未知target、环境反馈，都不是本p=1范围自动覆盖的对象。

## 7. 账单输入和机制资格的实际界限

Q2固定价目每工作单位1/1048576。原T0/T1完整费用是
C_T0=84796587/1048576，
C_T1=730767433/524288。
和为1546331453/1048576。两者分别含原八流共同发票分配的1/8份额；只取这两个已分配份额，不能再加一整笔原invoice。

这些值在先前source闭式计数中有原件来源；Root已报告portable V2原字验收191173/191173，正常collection仍25/26。后继实际输入必须绑定父 report 原字和对应portable收据，不以本稿的数字替代来源。

对新机制资格使用同一单位的正工作价目、零新增assigned model share时，可从当前源码逐阶段求费用上界；selector/mask额外费用也必须先冻结。原数据和计算单位不因H扩域改变。新hand-off第一次机制菜单仍不计算target/MSE/F/H，不把此严格逆候选的未来资格混入模型工作计数。

当前保存words的 handoff 是 inference图断点；负账单可逆并不补齐父encoder梯度或训练图。也没有把已有输出控制器重新称为新发明：增量是合法闭合的raw32父状态/完整memory到后续真正decoder生成的handoff，以及真实费用可被原H表达的严格数值桥。
