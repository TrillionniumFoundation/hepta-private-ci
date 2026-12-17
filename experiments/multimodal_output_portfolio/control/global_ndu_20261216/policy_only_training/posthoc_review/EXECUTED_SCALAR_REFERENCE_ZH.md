# 保存回报字的严格标量区间与失败时弃权的统计合同

## 1. 本页实际关闭的范围

配套 executed_scalar_reference.py 是一个标准库候选模块，尚未 import、数值执行或接入实际结果读取器。它不调用 actor、sampler、Torch 或 RNG，也不重跑训练。

输入为原完整 cohort 保存的 F64 回报字：candidate 1024 个、incumbent 1024 个、static STOP 16 个。每个字先用 Fraction.from_float 转为它所表示的精确实数。参考目标固定为

\[
u(r)={1-e^{-(7/10)r}\over7/10},\qquad
\Delta J=E[u(R_1)-u(R_0)].                           \tag{1}
\]

eta 精确为 7/10，center 为 0。原代码 float 0.7 的字为 0x1.6666666666666p-1，二者不相同；本模块不声称重建旧 Torch utility 中间字，也不自动修改旧 trial 的 accepted=false。

来源为 A/B 目标分离稿 46d641c69d03f1ba5e813a8e4e72e092f3d6ff4b、原 actor 39a098712a83959c9484a92588299a60b7d1aa37 和 entry f4bb6270d3d64887a20a66021149886129a082c5。回报界必须绑定实际 task_contract 的两个 F64 字及原源码顺序，不能把文本 -.24、实数 -6/25 和相邻 F64 字互换。原顺序 -init-4*(policy+max(refine))-decoder 的 binary64 下界为 -0x1.eb851eb851eb8p-3，即 -1080863910568919/2^52；上界为 1.0。该 word 已用源码顺序和整数舍入代数核对，尚未由本模块读取实际 task_contract。模块仍要求实际原件与它精确匹配；相邻 eb9 以及其他 profile 字均拒绝，不自动扩域或重算新合同。

这里关闭的是观察点的实数标量函数与阈值算术。原件身份、完整性、候选先冻结、外部评分目标、随机源、失败映射及理想连续模型误差均是独立合同。

## 2. exponential 的有理包络

对 |x|<=1，固定 N=32：

\[
T_{32}(x)=\sum_{k=0}^{32}{x^k\over k!},\qquad
B_{32}(x)={3|x|^{33}\over33!}.                         \tag{2}
\]

Taylor 余项和 e^{|x|}<=e<3 给
T_32-B_32 <= e^x <= T_32+B_32。系数、x 和所有运算都是 exact Fraction，没有 libm exp 或“两个高精度结果接近”的假设。

本 profile 的 x=-(7/10)r 满足 |x|<1。若 exponential 区间为 [l,h]，则

\[
u(r)\in[(1-h)/\eta,(1-l)/\eta].                       \tag{3}
\]

单个 utility 的区间宽度至多 6/(eta 33!)，每个 pair 差的宽度至多 12/(eta 33!)。模块也核 exponential 下端严格为正；在合法域中，这由 e^x>1/3 与 6/33!<1/3 保证；这里 T_32-B_32>=e^x-2B_32。

两个回报区间差为 [u_1^- - u_0^+, u_1^+ - u_0^-]。1024 个下端和上端分别以 Fraction 求和、除 1024，不再添加浮点求和误差。static 的第 p 个常数只用于该 prompt 的64个 pair；没有伪造额外 static actor 调用。

所有精确有理输出使用带符号 numerator_hex 和正 denominator_hex。这样即使合法 F64 输入是 subnormal，较大的精确分母也不会触发 Python 的十进制整数转字符串位数限制。此编码不是近似小数。

默认不保存2048份冗长的逐 pair 分数；完整2064个输入回报 hex、方法常量、两组均值端点及共同幅宽/半径端点已经完全确定全部 pair 包络。每个均值仍逐 pair 以精确有理求和得到，没有用摘要近似替换运算。输入值和其 hex 来自同一准入快照。若要独立复算某一 pair，可按 (2)(3) 重建；新输出也不能未经独立大小合同直接嵌入旧2 MiB诊断报告。

## 3. log(40)、平方根与 Hoeffding 半径

单项 delta=1/40。用

\[
\log40=5\log2+\log(5/4),\qquad
\log z=2\sum_{k=0}^\infty {t^{2k+1}\over2k+1},
\quad t={z-1\over z+1}.
\]

两项分别取 t=1/3 和 1/9。固定32项，全部为正；尾部满足

\[
0<\mathrm{tail}
\le {2t^{65}\over65(1-t^2)}.                          \tag{4}
\]

由此得到严格有理 log40 区间，无需执行浮点 log。

对任意非负有理 q，令 S=2^80，

\[
k=\operatorname{isqrt}\!\left(\left\lfloor qS^2\right\rfloor\right).
\]

则 k/S<=sqrt(q)<(k+1)/S；若 k^2 denominator(q)=numerator(q)S^2，平方根恰在格点，上下端相同。floor 和 isqrt 均为整数运算。因此对 log40/(2N) 的上下端分别开方，得到向外平方根区间。

设原回报字界为 [L,U]，由 (3) 给 utility 幅宽 V=u(U)-u(L) 的区间 [V^-,V^+]。单个 pair 的全域幅宽至多 2V。N=1024 时，

\[
r_\delta=2V\sqrt{\log40/(2N)}.                        \tag{5}
\]

所有因子为非负，所以区间相乘给 r_delta 的上下端。模块输出的条件下界为

\[
B=\overline D^- - r_\delta^+.                        \tag{6}
\]

判断 B>0 只比较整数分子符号；没有隐含的 exp/log/sqrt 四舍五入余量。即使 B>0，模块仍固定 accepted=false。

## 4. 概率保证所需的独立合同

给定训练及候选冻结信息 T，要求：

1. candidate、incumbent 和 static 已固定，当前验证数据不参与候选调整。
2. 16 个固定 prompt 各有64个独立完整 world；允许跨 prompt 不同分布，同一个 pair 的两臂可以任意合法耦合。
3. 每个策略在声明的 world 分布下具有事前定义的有界总回报映射。回报界 [L,U] 对全部 world 有效，不只是已保存成功点。
4. 取得的原回报字和 static 常数是这些映射的输出，完整 cohort 和 prompt-major 顺序已由调用者核实。

则独立但不必同分布的 Hoeffding 不等式给

\[
P\{\Delta J<\overline D-r_\delta\mid T\}\le1/40.
\]

由于 (6) <= barD-r_delta，真实 scalar reference 的失覆盖概率也至多1/40。两个预先指定比较的联合失覆盖概率至多1/20；它们不必相互独立。总体是固定16点混合，不是连续 prompt population。

固定 PCG64 seed、两个不同 seed 或保存数组的 SHA 不证明第2项。本模块将实际独立性、完整执行目标与原件来源的验证字段保持为 false；它只提供满足这些条件后可用的严格数值界。

## 5. abort-on-any-failure 的正确子事件证明

设每个潜在 world 的 totalized 回报在看到本批数据前已经定义；失败效用也必须预声明、有界，并只依赖该 world、prompt 和冻结策略。也可以有独立证明说明原映射本身几乎处处有定义。记完整潜在 cohort 的有效数值检验事件为

\[
E=\{\overline D-r_\delta>0\}.
\]

令 S 为实际流程产生并保留全部所需成功原件、数值包络和资源回执的事件。S 可以依赖整个 batch，不要求与样本独立。若流程只在 S 上报告正接受，且成功时保存字与潜在 totalized 映射相同，则

\[
A=\{S\text{ 且 }B>0\}\subseteq E.
\]

在 DeltaJ<=0 的原假设下，

\[
P(A\mid T)\le P(E\mid T)\le1/40.                      \tag{7}
\]

因此“任何失败就弃权”可以保留无条件误接受控制。并不需要把 all-success 条件当成新的采样分布。

不能据此写 P(error|S)<=delta。S 完全可以偏向本来就极端的样本，使报告成功后的条件误差率很高；(7) 只控制事前重复流程中的错误接受事件。也不能因为这次没有失败就推导未来失败概率为零。

整批300秒截止、归档失败或资源检查失败可以作为 S 的 censor 条件；它们不会因此自动变成独立的逐 world 失败回报。若把“前面 world 消耗了时间，后面统一罚分”并入回报映射，world 输出会相互依赖，必须另建适合该部署目标的概率模型。

(7) 评价的是潜在 per-world 执行回报，不包含整批吞吐、完成率或服务可用性的全部业务价值。那些指标须另行评价。原 trial 未预定义的失败效用不能在事后补造、再宣布原来未定义的目标已得到证明；本页不回填当前 accepted。

## 6. 与理想 SDE 目标及实际使用的边界

严格标量包络不需要先证明训练梯度无偏，也不需要旧 Torch expm1 的全域统一误差；候选可以由任何事前冻结方法得到。这使未来“实际执行回报字的实数 CE”目标可以有独立的可靠数值处理。

它仍不证明 A 与理想连续 Brownian/NDU 模型 B 相同。输入随机数的离散 law、F64 状态演化、count cap、数值拒绝和 backend 改变都可能产生模型误差，需要另一份 coupling/TV/失败概率账本。

当前 candidate/source 只准备了标量模块及证明，没有调用该模块读取或计算实际1024个 pair，也没有新 cohort、模型、sampler 或 RNG。下一步若使用，应先冻结模块、读取器身份与概率/totalization 合同，再由 root 决定唯一的有界评估；不能把数值后处理静默升级成自动部署授权。


## 7. 从精确 7/10 转移到原 eta 字的实数目标

这一节只转移标量风险参数，保持同一冻结策略及同一回报 law，不重新训练或改变采样器。原 float eta 字精确等于

\[
\eta_f={3152519739159347\over2^{52}}
={7\over10}-{1\over5\,2^{52}}.
\]

记 delta_eta=1/(5·2^52)。在本页回报域的较宽包络 -1/4<=r<=1、0<eta<1 内，

\[
u_\eta(r)=\int_0^r e^{-\eta t}\,dt,\qquad
-\partial_\eta u_\eta(r)=\int_0^r t e^{-\eta t}\,dt\ge0.
\]

r>=0 时该导数幅度至多 r^2/2<=1/2。r<0 时，改写为
integral_r^0 (-t)e^(-eta t)dt，故至多 e^(1/4)/32<1/24；
这里 e^(1/4)<1/(1-1/4)=4/3 可由正幂级数逐项比较得到。因此

\[
0\le u_{\eta_f}(r)-u_{7/10}(r)
\le \beta_\eta={1\over10\,2^{52}}.                    \tag{8}
\]

每个 arm 的期望偏差都位于同一区间 [0,beta_eta]，所以两个 arm 的 gain 之差满足

\[
|\Delta J_{\eta_f}-\Delta J_{7/10}|\le\beta_\eta,       \tag{9}
\]

不需要再乘2。若第3节给出的条件下界为 B，则 B-beta_eta 是精确实数 J_eta_f 的下界，使用相同概率事件，不增加新的 delta 消耗。

该式不转移到旧 Torch expm1 的舍入输出期望，也不把 J gain 的数值直接当成 CE gain。其严格正性在同一 root、正 eta 下可用于对应 CE 的排序。配套源码仍只计算精确7/10参考，不为这一附录改变算法、工程 cohort 或当前 accepted。


## 8. 预声明的确定 static 辅助界

本辅助分析在尚未读取原 teacher 训练/heldout 数值时冻结。原 trial 接受规则和 d797 源码仍使用共同 2V 半径；附加 static_baseline_auxiliary.py 只读取该严格 scalar 结果，所有 accepted 仍为 false，不改变原报告。

条件于训练/冻结信息，对固定 prompt p，真正 static STOP 的回报 R_0(p) 是确定常数。设 b_p=u(R_0(p))。对 i=(p,m)，

\[
D_i^{\rm static}=u(R_{1,p,m})-b_p
\in[u(L)-b_p,\ u(U)-b_p].
\]

每个变量的区间宽度都是 V，而不是2V；不同 p 的区间位置可以不同。N=16×64 个独立 world 的分层均值满足

\[
P\!\left\{\overline D-E\overline D\ge r\mid T\right\}
\le\exp\{-2N^2r^2/\textstyle\sum_i V^2\}
=\exp\{-2Nr^2/V^2\}.
\]

因此同一 delta=1/40 可取

\[
r_{\rm static}=V\sqrt{\log40/(2N)}
=\tfrac12 r_{\rm original}.                           \tag{10}
\]

candidate/incumbent 两臂都随机时，保留原 pair 幅宽2V和原半径；同一 world 的 coupling 不改变这一一般范围合同。

配套辅助模块从原 d797 结果中取得精确 mean 下端和原 radius 上端：incumbent 不变，static 将 radius 上端精确除2。原 mean 下端已经同时扣入 candidate 与 baseline 的 exponential 包络误差，不再重复加一遍两臂数值误差。原 radius 上端也已经包含 utility 幅宽、log 和 sqrt 的向外包络，除2保持向外性。

两项 eta=7/10 的辅助下界，再分别减第7节同一个 beta_eta，即为相同实数 eta_f 目标的条件下界。该转移复用原概率事件，不另分 delta。两个预先指定的 arm 比较仍各用1/40，联合预算1/20；原 static 较宽半径给出的正事件包含于新的较窄半径正事件，保留旧描述结果不会产生第三个更强检验。源码中 schema/数值一致性检查不证明原 scalar 程序已真实执行，实际文件与来源身份须由读取器独立绑定。

这个减半只因当前 static 在每个 prompt 下确定。若自然 MUNI FINISH 依赖尚未固定的 initial noise、posterior draw 或随机 decoder，即使每个 world 内可确定重算，它仍可能在 prompt 条件下随机；不能直接使用 (10)。条件化已见世界再得到较窄区间也不能自动升级为其原 world population 的保证。

这里没有把解析基线称为必然降低实际方差。训练时可另预声明独立于当前动作的 baseline b(H) 并利用条件 score 均值0，但其方差需按 E[(u-b)^2||S||^2] 另核，部署计算费用也必须记账。当前训练 gradient、模型、种子和样本均保持冻结。
