# 联合训练接口全文独立复审

## 1. 结论与范围

全文复审主稿739行、推导附录77行，逐项核对37个编号公式、十项附录推导、设计JSON及相关保存源码。没有导入候选或执行forward、gradient、FD、interval、ODE、模型、native、H；没有修改作者冻结文件。

**核心CE、隐式步、BSDE/HJB与确定性saltation推导在所列条件下成立；一般连续控制/可变时长的完整VJP须补两条边，附录D10的一般alias命题须收紧前提。** 三项应以独立更正与V1一起引用。它们不是旧固定动作/固定步长程序的新增实际失败，也不否定已有Portable独立严格alias见证。

| 编号 | 位置 | 性质 | 最小处理 |
|---|---|---|---|
| JTI-01 | 主稿(18)/(20) | 一般连续控制全微分漏项 | 加显式\(Q_a\,da\)；固定枚举标签才可设\(da=0\) |
| JTI-02 | 主稿(16)/(17) | 可变时长VJP接口漏项 | 加\(\bar h=\lambda(r-F_h)/F_y\)，再累加其他显式输入对h的链 |
| JTI-03 | 附录D10 | 现前提不足，有反例 | 最优动作集合不相交，或仅有两个动作且严格翻转 |

主稿的条件理论与设计接口可保留。未补齐的一般接口不能当作完整联合adjoint，source-only文稿不能取得自然任务适定性、机器梯度或泛化结论。

## 2. 固定来源与阅读边界

作者包：repo_audit_joint_training_interface_v1。

| 原件 | 字节 | SHA256 |
|---|---:|---|
| JOINT_TRAINING_INTERFACE_ZH.md | 46345 | 87a21f70c8cc1b29846d5e0d76b4bed2f24a574e8f3bf5db925cffc5144a30c5 |
| DERIVATIONS_ZH.md | 5326 | 6fd7cffa831c6ef63fe846905044672d63e5d531980625d14151df54672bab0d |
| MANIFEST.json | 3645 | e539c0ad5af2bcaa8bb78ffdf5a22e8dc4f049c28a2cbfa67935285afaba3c34 |
| COMPLETE.original.zip | 101691 | e41ef63c7c944dbdfc3a05bf519a5d86ee7745a22b86bf22903c709e067b8cc0 |

全文语义读取还包括INTERFACE_CONTRACT、AUTHORING_SCOPE、SOURCES、OBSERVED_STATUS、README，保存的gain_primitive、h2_contract、Joint接线评估和50/90原peer。全部manifest成员及ZIP原字另由独立metadata脚本核对；全字核对不是重跑其中reader。

两篇背景论文未在本次重新取回或作全文书目复核。本报告直接复核作者给出的代数与条件推导，不借论文名替代BSDE、反馈存在性或硬codec的缺失假设。

## 3. JTI-01：连续控制的直接聚合器边

主稿(18)给出\(Q=\mathcal A_\nu(s,a,Y,s',k)\)，(20)的transition又允许\(T_a\,da\)。若a为可微连续控制，完整微分应为

\[
dQ=Q_YdY+Q_sds+Q_{s'}ds'+Q_a da
 +Q_\theta d\theta+Q_\nu d\nu+Q_kdk,\qquad
ds'=T_sds+T_\theta d\theta+T_a da+T_\xi d\xi .
\]

\(Q_a da\)不能一般从\(T_a da\)补回：聚合器可在转移之外直接依赖控制，如running reward、控制相关inverse系数或risk。

纯符号反例：\(T(s,a)=s\)，其余输入常量，\(Q=a\)。原(20)给零，实际\(dQ=da\)。没有运行此例。

对父seed \(\bar Q\)，两路应合并：

\[
\bar a\;{+}{=}\;Q_a^\top\bar Q+T_a^\top\bar s' .
\]

再加actor/logit、费用、时长、law等其他实际使用路径。若Q的a依赖已展开到k/r/ν独立输入，则这里的\(Q_a\)固定那些输入，不能将其总导数再算一次。

**合法缩窄：** a仅为固定枚举动作ID时，\(da=0\)，原微分可用于该分支。下一接口应区分action_id、连续control和policy logits，不让一个a同时表示三种对象。

## 4. JTI-02：可变时长的VJP

对显式独立输入
\[
F(Y+c;s,u,\nu,h)=C+hr,\qquad F_y>0,
\]
原(16)正确。对\(\lambda dY\)收集系数，原(17)之外还须

\[
\boxed{\bar h\;{+}{=}\;\lambda(r-F_h)/F_y}.
\]

这保持C/r/c/s/u/ν独立。若这些量依赖h，再经原bars传播，例如\(C_h\lambda/F_y\)、\(r_hh\lambda/F_y\)、\(-\lambda c_h\)和偏好/状态链。不得先将这些总链并入\(F_h\)后再回传一次。

纯符号见证：\(F(v)=v,C=c=0,r=1\)，则\(Y=h\)，h-bar为λ。原(17)若作为全部输入VJP便遗漏它。固定h的旧程序不必消费该bar，但应声明duration_fixed，不能称可变时长也完整覆盖。

后置现金直接bar仍为\(-\lambda\)；若改为inverse内扣费，直接系数为\(-\lambda/F_y\)，这是另一目标。资源预算影响未来状态/可行性，不能由直接现金系数代替。

## 5. JTI-03：排序翻转不足以证明最优冲突

附录D10仅给a/b在两历史上严格翻转，就推出同观测策略不能同时最优。相同可行集\(\{a,b,c\}\)、同费用下，取
\[
Q(h_1)=(3/4,1/4,1),\qquad Q(h_2)=(1/4,3/4,1).
\]
a/b严格翻转，但固定选c两处都最优。这是纸面反例，不是新数据或数值资格。

最小正确命题：两个可达历史具有相同actor观测与可行集，记\(A_i^*=\arg\max_aQ(h_i,a)\)。若\(A_1^*\cap A_2^*=\varnothing\)，则同观测确定策略不能同时取得两个最大值。

对固定有限\(\eta>0\)的归一CE，\(M=\max_aQ_a\)时，
\[
-\eta^{-1}\log\sum_a\pi_a e^{-\eta Q_a}=M
\iff \operatorname{supp}\pi\subseteq\arg\max_aQ_a .
\]
每个指数项至少\(e^{-\eta M}\)，等号只能把非最优动作概率置零。因此最优集合不相交也排除同一随机law两处取等。强制全正概率且有严格次优动作时，单个历史就不能达到max；应与bounded-logit comparator区分。

仅有两个动作且严格翻转时，不相交自动成立。Portable已保存alias另有严格gap证据，不以本附录较弱措辞替代；本更正不推翻那份实际见证。

## 6. 三十七式逐项结论

“成立”均指声明的实数、固定支持及适定性条件，不是新机器资格。

| 式 | 结论 | 必须保留的条件或解释 |
|---:|---|---|
| 1 | 条件状态定义成立 | 操作闭包与任务belief充分性不同；同态须保留联合law、可行性与聚合器 |
| 2 | 条件SDE成立 | 连续坐标、渐进控制、唯一解、预算可行；离散metadata/guard另处理 |
| 3 | 条件标量BSDE成立 | 唯一可比较解、可积性；三次driver先建立有界域 |
| 4 | Itô项完整 | B无扩散；随机预算扩散需联合Hessian项 |
| 5 | HJB符号正确 | 固定θ/φ/ν；光滑候选、可测选择、可容许闭环 |
| 6 | deficit比较符号正确 | 非负deficit加入反向driver给V上界；不是神经类已达上界 |
| 7 | 独立clock正确 | diffusion为sqrt(rate)，协方差对rate线性 |
| 8 | 共享amplitude正确 | 固定噪声维数/坐标；交叉项保留 |
| 9 | 效用自由平移例成立 | additive a未独立校准且可无界增加 |
| 10 | 折现解/退化成立 | 真martingale与可积；非平凡初态需相应条件期望 |
| 11 | 归一负指数CE正确 | 有限非空支持、有限logits、η>0 |
| 12 | q/logit/η全微分正确 | 显式输入独立；共享路径另加 |
| 13 | 三偏导正确 | 固定其他显式输入 |
| 14 | \(-KL/\eta^2\)正确 | 固定logits/q，不能替代logits=ηm的总导数 |
| 15 | 隐式层定义合法 | \(F_y>0\)、原费用位置与实际源绑定 |
| 16 | 全微分正确 | 在\(Y+c\)取F偏导，hr含r dh |
| 17 | 需JTI-02 | 六类原bar正确，一般可变h漏一条 |
| 18 | 有限图接口可用 | 分清枚举ID、连续控制与π；不替代未执行T |
| 19 | 局部CE VJP正确 | seed穿inverse只乘一次；η边沿(12)另留 |
| 20 | 需JTI-01 | 连续a的显式聚合器依赖缺\(Q_a da\) |
| 21 | raw/output合并正确 | direct raw bar不再穿tanh |
| 22 | raw-flow局部链正确 | candidate额外依赖继续回传；不等于按gain少执行算力 |
| 23 | 初态encoder链正确 | 所有φ依赖仅在初态时才够 |
| 24 | 共享参数累加正确 | 真实使用位置；同tape先合seed，不重复同一路 |
| 25 | score分解正确 | 共同支持、密度可微、交换微分积分；不与等价重参数边双计 |
| 26 | 单个path CE梯度正确 | η固定；一般nonlinear NDU不因此塌成terminal CE |
| 27 | 近似actor全链正确 | envelope另需精确优化/约束正则；可行集依参数有乘子项 |
| 28 | 形式QVI符号正确 | reward-max两个obstacle/PDE均非正；不含一般存在唯一证明 |
| 29 | 即时reset算子正确 | 零时长、同单位、加法现金、可行预算 |
| 30 | 局部继续展开正确 | 光滑可行短步、同现金定义、余项可控；固定entry费不藏进O(h) |
| 31 | 确定性event time正确 | 横截、固定事件顺序、名义时刻对齐 |
| 32 | saltation正确 | 含\(-b^+\delta\tau\)，不适用于普通Brownian首达 |
| 33 | 紧域不取最大反例正确 | 缺上半连续性；box不自动给硬目标max |
| 34 | surrogate uniform下界正确 | 跳差Δ要求误差至少Δ/2 |
| 35 | 质量可行集定义正确 | 不证明可行/可达；scalar floor不保护逐模态 |
| 36 | 联合目标定义正确 | 同context law/偏好/tariff及位置；hard不保证普通梯度 |
| 37 | critic residual定义正确 | 小训练residual不是统一value/gradient/regret保证 |

D1–D9全部代数未见确定错误；D10按JTI-03修正。D2的m=q总bar为π，是共参actor/value的必要见证；不能据此断言任意耦合actor也单调/非扩张。

## 7. CE与状态依赖偏好的实施边界

令\(\omega=\widetilde\pi\)，父seed λ。完整局部输出至少为
\[
\bar q_i=\lambda\omega_i,\quad
\bar\ell_i=\lambda(\pi_i-\omega_i)/\eta,\quad
\bar\eta=\lambda(\mathbb E_\omega q-C)/\eta .
\]
若\(\ell=\eta m+\log p^0\)，继续\(\bar m=\eta\bar\ell\)、\(\bar\eta{+}{=}\bar\ell\cdot m\)及prior边。q/m/prior共用θ或φ时全部累加。

固定π/η的非扩张性只用于该固定策略的值误差比较；π=π(V)的全Jacobian还含logit边，不能从正posterior推出全映射收缩。源已区分这两问题，下一实现应保留。

建议把外部\(\nu_0\)与节点\(\chi_n=\Psi_{\nu_0}(s_n)\)显式分型：
- 外生固定系数：候选与state变化中χ不变；
- 固定状态映射：χ可变，须加\(D_s\Psi^\top\bar\chi\)。

如果原native/full_state已含Ψ链，coefficient bars只作诊断，不能再加。效用校准参数不可同时通过同一J任意自增；critic拟合不能成为可操纵的效用定义。

同收费表不等于同一次实际总额：真实skip可按同tariff减少实际消费；全算四candidate的gain0不能少收费。公共preparation/readout/actor、child、emit各有唯一位置。现金与resource budget的bar分开，路径费用不能跨nonlinear inverse任意挪动。

## 8. HJB、Stop/QVI与event的可检验条件

固定控制u下，(6)减真实BSDE，可在Lipschitz域写
\(dD=-(aD+\gamma\cdot\Delta Z+\delta)dt+\Delta Z\,dW,\ D_T=0\)。
若相应指数martingale及积分合法，变换测度后
\[
D_t=\mathbb E_t^{\mathbb Q}\int_t^T
 \exp\!\left(\int_t^s a_rdr\right)\delta_s\,ds\ge0 .
\]
这核对deficit的符号，不给未经验证的critic免费附一个真实上界。可测argmax仍需闭环解，shared网络并不因此已最优。

完整impulse/Stop实现应给有限干预数、最短等待或其他排除无限瞬时循环的条件，预算/终端兼容以及相应comparison/可容许策略类。原文不声称一般QVI theorem，这些是实施前提，不是新发现的符号错误。

对deterministic transversal event，令
\(D_g=g_t+g_xb^-\)、\(d=R_t+R_xb^- -b^+\)，则
\[
\Xi=R_x-dg_x/D_g,\quad
\Xi_\vartheta=R_\vartheta-dg_\vartheta/D_g,\quad
\bar x^-{+}{=}\Xi^\top\bar x^+,\quad
\bar\vartheta{+}{=}\Xi_\vartheta^\top\bar x^+ .
\]
可把budget/累计现金并入增广x，或显式传事件费及其时间边；仅返回\(R_x^\top\bar x^+\)不够。grazing、同时事件、顺序切换、离散tick和Brownian首达都不在该普通局部导数范围。

## 9. 与现有保存源码的对应

| 原件 | 本次核对 | 不包含的结论 |
|---|---|---|
| joint_gain_primitive | 先预留整组成本，range(4)全candidate；gain0仅保留旧词；raw/output分流，四feature合一次readout，physical直接carry另加 | drive/critic/encoder未消费；原失败不是全矩阵或质量训练PASS |
| h2_contract | 固定state-map偏好、normalized retained-logword目标、child-P/C0-R-entry/CE-critic/root-prep | 未消费QVI常量不当新实施身份；不是连续模型自动离散化 |
| 50/90原peer | 固定policy/terminal/费用与可达sign-aligned域 | 不扩到新generator/encoder/support/utility或F64全图 |
| Portable保存RESULT | NDU升与hard-net降并列，schedule免actor，评价已曝光 | 信息消融不等于自然泛化或全模型训练 |
| H2/Joint/Q13状态 | 保留原失败/独读未完成及有限整数join范围 | 某一层PASS不替代全任务或性能 |

metadata报告逐字核来源并匹配保存字段；未执行其中任何函数。已有大归档完整消费仍继承原收据范围，不新增一次验收。

## 10. 下一联合训练接口准入

| 端口 | 必需条件/返回 | 必须拒绝或缩窄 |
|---|---|---|
| ControlSpec | 离散mask/action ID、连续u、时长h、support/law | mask切换当gain普通导数；小gain虚减整块成本 |
| PreferenceSpec | ν身份、χ来源、固定系数或state-map、共同域 | 边比较边改η/risk尺度；漏/双计Ψ |
| ForwardTape | 当前φ/θ/ω、parent400/raw/output/cache、使用ID/账本 | 旧embedding冒当前encoder；偷换owner |
| NodeValue/Pullback | 完整(12)/(16)、\(Q_a\)、h-bar、law/cost/state边 | 只反最后选择层却称全链 |
| Generator/Encoder | 真candidate到八块/readout/state，以及实际encoder tape | fixed-gain当全decoder训练；保存embedding补造encoder梯度 |
| Event | 固定离散分支或已证横截saltation，事件费/预算边 | Brownian hitting或离散guard冒普通路径导数 |
| QualityGate | 固定训练cohort、hard任务/tariff、有限候选、各项H门 | lower升自动当hard升；scalar保护所有模态；评价调门 |
| Acceptance | 明确程序词比较，或可信J/H区间；失败HOLD | 50/90或两FD方向当实数/机器全局保证 |

JTI-01/02补齐后，可先对固定支持、固定校准偏好及平滑proposal链实现局部joint VJP；真实hard约束仍需完整候选前向。增加encoder、变时长、mask或event均须声明新激活参数、重新生成缓存和域条件。不存在从本稿直接得到共享神经参数全局最优的步骤。

本包交条件复审、逐式索引、原件与metadata核对。不创建新候选/训练器，不修改冻结源码或已有实验。

