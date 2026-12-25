# 三条 canonical 完整策略、两输入：有限区间 LP 合同

## 1. 固定问题与尚未取得的数据

策略顺序固定为 initial_baseline、mean600、full_root600；输入顺序固定为原训练行 0/1、identity 1059/205。参数、buffer、单路径算子、Q52 内部选择、真实目标字节及 scorer profile 均沿已冻结来源。不重新训练、不选择新输入、不运行模型或重放资格。

Root 已报告六组 canonical reward fold 的 H 为 0，并报告 full_root600 在这两输入上 moment 改善而 pixel/negative_quality 支持值为正；完整结果仍在 Root 收验中。本合同不把暂报小数写入求解输入，不据此预选权重。实际输入槽待完整原件接合。

当前成本是每叶实际 single-path linear-MAC，按物理叶概率计期望。root 抽签、Q52 sampler、非线性/标量、decoder、交付完整费用仍未知。结论只名为“保存 canonical linear-MAC 目录上的两输入有限组合”；未知费用不填 0。

eta=5，fee 为原 binary64 5e−6 的精确比值 5902958103587057/2^70。每叶先算 Q−fee·C 再 exp；不能将 exp 的期望换为 exp(期望 reward)。

## 2. 完整策略先抽签

设 a=0,1,2 指三条完整策略。采用与输入无关的常数概率
\[
 \pi=(1-u-v,u,v),\qquad u\ge0,\quad v\ge0,\quad u+v\le1.       \tag{1}
\]
给定公开输入，先抽一次完整 policy，再执行它的整个内部 Q52 路径，保留输出与费用。root ticket 条件均匀、内部各次 ticket 条件均匀以及输出执行合同仍是物理解释前提；枚举保存 law 不证明随机源。

逐输入有
\[
 m_{\pi x}=\sum_a\pi_a m_{ax},\qquad
 f_{\pi jx}=\sum_a\pi_a f_{ajx}.                              \tag{2}
\]
m=E exp[-5(Q−fee·C)]，其余三分量为 −E Q、E pixel、E raw_linear_mac。式(2)来自完整联合 law 混合；不能混局部 CE、参数或叶图像。

CE=−log(m)/5，m>0，所以固定均匀根 CE 最大化等价根 moment 最小化，不是条件 CE 的算术平均。

新增 dispatcher 必须先进入各列。输入/列内确定附加费 k_ax 将 moment 乘 exp(5 fee k_ax) 并增加成本；分支相关费必须在原叶上重折，不能只改平均成本。同列公共但输入相关的 k_x 即使逐输入 CE 平移抵消，仍改变跨输入根风险权重。未闭合这些费用，保存目录解不成为物理执行证书。

## 3. 固定两个同 μ 顶点

保留 epsilon=1/512，但 n=2：
\[
 \mu_0=(513,511)/1024,\qquad \mu_1=(511,513)/1024.             \tag{3}
\]
W=(511/512)U_2+(1/512)Delta_2 恰为这两点凸包。不能沿用旧 C512 行式或补零。

保留 moment、negative_quality、pixel、raw_linear_mac 四项不增门。normalized_linear_mac 与 raw/18000 精确交叉乘接合后不重复添加不同约束。每列全部正质量路径的已知 linear 预算必须通过；期望小不能代替路径帽。

定义 baseline 差
\[
 \Delta_{ajx}=f_{ajx}-f_{0jx}\ (a=1,2),\qquad
 g_{jk}(u,v)=\mu_k\cdot[u\Delta_{1j}+v\Delta_{2j}].             \tag{4}
\]
要求八条 g_jk<=0，另有(1)三条，共 11 行。所有同 mu 增量不增等价于这两顶点都不增。质量取负号；费用用物理概率，不用 entropic 倾斜概率。

均匀主目标为
\[
 D(u,v)=\tfrac12\sum_{x=0}^1
       [u(m_{1x}-m_{0x})+v(m_{2x}-m_{0x})].                 \tag{5}
\]
与绝对根 moment 相差固定 baseline，最优权重相同。严格改善须 D<0；非零 u+v 本身不证明收益。主目标、硬门和完整物理准入分别报告。

## 4. 已支付的 exp160 与精确期望

只消费六组既有 canonical_reward_fold 摘要的 reward_moment160、expectations 的 −Q/pixel/raw/normalized exact 比值、policy/index/identity/binding/profile/fee/eta、路径预算，以及实际 RESULT/MANIFEST/六组完整来源。profile 必须为 hepta.canonical-reward.exact-dyadic-linear-mac-eta5.v1。

同输入三列的 target/label/public/header 来源必须一致；不从终端小数或旧 3234 表反造输入。physical_cost/decoder 等 null 原样保留。无新 exp/log/CE、模型、AD、外部 LP 或抽样调用。

令 G=2^160，moment 正端点 L_ax=lo_ax/G、U_ax=hi_ax/G：
\[
 d^-_{ax}=L_{ax}-U_{0x},\qquad d^+_{ax}=U_{ax}-L_{0x}.         \tag{6}
\]
其余 exact 有理差直接向外投影：
\[
 d^-_{ajx}=\lfloor G\Delta_{ajx}\rfloor/G,\quad
 d^+_{ajx}=\lceil G\Delta_{ajx}\rceil/G.                      \tag{7}
\]
先做完整差，再投影；负整数必须 floor/ceil，不能向零截断。每端投影误差 <1/G，恰落格时为 0。

baseline 自身差固定为 0，不能以 U_0−L_0 替代。相同原 moment 在新旧比较中的相关性由 baseline 消去保持，零步不会因 exp 包络被误拒。

## 5. 两个 LP 与结论边界

所有 upper 系数给保守可行集 F_U，所有 lower 系数给乐观 F_L；均含 simplex 与 baseline。精确数学 exp 对应真实有限目录 F_* 满足
\[
 F_U\subseteq F_*\subseteq F_L.                             \tag{8}
\]
证明：u,v 非负，各行 upper 组合不小于实际，lower 不大于实际；对全部行同时成立。

moment 均匀差分别给 d_U、d_L。令
\[
 L=\min_{F_L}d_L\cdot(u,v),\quad
 U=\min_{F_U}d_U\cdot(u,v),\quad
 V_*=\min_{F_*}D(u,v).
\]
则
\[
 L\le V_*\le U.                                             \tag{9}
\]
左式在真实最优点上先用 d_L<=d_* 再放大可行集；右式在保守最优点上用 d_*<=d_U。无需假定误差为独立随机变量。

两套边界 LP 各自 exact primal/dual 完成后，才称 bound-LP optimum。保守权重是数学目录可行候选，真实目标增量<=U；U−L 是有限目录目标差距上界，不等于真实唯一最优证明。

固定状态语义：
- U<0：保守可行候选有严格均匀根改善；
- L>=0：结合 baseline=0，目录无严格均匀改善；
- L<0<=U：当前包络不足以判断，保留 unresolved；
- 身份/算术/资源失败：证书未完成，不能借近似 solver success 放行。

若某 moment 顶点仅等于 0，只证该顶点不下降；均匀严格改善与所有 mu 严格改善分开。

## 6. 最小精确有限求解

二维有界非空多面体在顶点取得线性最优。11 行最多 55 个行对；每对精确算 2×2 determinant，非零时构造 Cramer 交点并完整核 11 行。平行/重合行对记 skipped；baseline 来自两个非负边界，必在候选集。

两套 LP 至多 110 个交点尝试。固定行顺序，同目标按有理坐标字典序及行索引 tie-break，不看结果改规则。

对最优顶点搜索最多 55 个 tight 行对，解
\[
 d+A^\top\lambda=0,\qquad\lambda\ge0.                         \tag{10}
\]
未选行 multiplier 为 0。独立核全部 primal 行、dual 非负、stationarity、gap=0。由 Ay<=b 得 d·y>=−b·lambda；gap=0 证明边界 LP 全域最优。退化顶点允许零 multiplier；未取得证书即 incomplete。

总上限 220 个 determinant 尝试（含 dual）、1,210 次枚举点行检查，再加末端证书检查。exact 输入比值分子/分母<=3,584 bit、文本<=900字符；先转160格。hard 行系数绝对值<2^186、目标<2^166；二阶 minors<2^373，后续交叉乘保守<2^1,100，投影前比值乘法<2^7,400。固定8,192 bit运算帽、200,000算术调用、64 KiB小摘要输入、1 MiB输出；每次操作计费，无浮点搜索/不受控 fallback。

核心只收完成来源接合的六组小摘要。大原件运输沿已有 reader，由 Root 固定 actual plan；不另造 Owner、网络或 NPZ loader。

## 7. 同 μ ratio 与 CE

给定权重及同一个 mu，记 A_a=mu·m_a：
\[
 r_\mu=\pi_0+(uA_1+vA_2)/A_0.                              \tag{11}
\]
安全包围：
\[
 r^-_\mu=\pi_0+(uL^\mu_1+vL^\mu_2)/U^\mu_0,\quad
 r^+_\mu=\pi_0+(uU^\mu_1+vU^\mu_2)/L^\mu_0.                 \tag{12}
\]
必须 L_0^mu>0、pi_0,u,v>=0。baseline 权重1时两端恰为1；分子分母独立粗化会丢失这个相关性。

正分母线性分式在 W 的顶点取得最大：mu 的顶点凸组合使 ratio 成为以 baseline moment 加权的顶点 ratio 凸组合。两顶点 lower 的最大与 upper 的最大包围真实最坏 ratio；不能先各取不同策略最坏再平均。

不新增 log：
\[
 (1-r^+_{\max})/5
 \le\inf_{\mu\in W}[J_\mu(\pi)-J_\mu(0)]
 \le(1/r^-_{\max}-1)/5.                                    \tag{13}
\]
由 log r<=r−1 和 log r>=1−1/r 得证。均匀根另在 U_2 单独计算。主目标仍(5)，不擅改为此下界。

## 8. 输出与下一步

保存原六摘要/pins、两套11行、全部有限交点状态、primal/dual、实际gap、权重、八hard值、均匀及同mu ratio/CE包围、失败与费用。actual 权重/结果在数据接受前为 null。

本包没有新 root RNG 或票量化。一般有理权重非 Q32 可实现；后继若取 Q32 必须固定候选再核全部行/ratio，或证明相应舍入余量。不能贴用旧七列/conditional12的证书。

这个有限完整列原语只有在共同可见状态、续行核、可拼接性、风险/预算状态、成本单位均认证后才可动态拼接。它不证明 encoder Markov 充分、共享 NN 全局最优、P1078/C512 可行、heldout 泛化或一般 recursive NDU。

新报告的负例要求同时保留目标改善和硬门失败，不倒改 full_root600、不删掉不利列。最小下一实际工作是原件接合后的这一固定有限求解，无额外模型/AD/样本或训练。
