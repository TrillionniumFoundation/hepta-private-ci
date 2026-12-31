# inverse-half-clock 算子与强迫低通解释的独立审阅

审阅者：四状态联合反馈模块代理。方式：只读源码、完整正文、独立推导，并检查已经落盘的结果记录；没有重新运行科学网格。数学审阅结论：单日期均值、参数 Jacobian、共同 clock 联合 ready law 和低通强迫解释在各自声明的前提下相符。资格入口发现的两处记录/有限性门问题已由 root 加固，并保留原执行身份，见第 7 节；本次实际结果未发现非有限值。

## 1. inverse-half-clock 的归一化与单日期核

采用标准归一化 $\mathbb E e^{-\lambda D_u}=e^{-u\sqrt\lambda}$，令 $E_t=\inf\{u:D_u>t\}$。因为

$$\int_0^\infty e^{-\lambda t}P(E_t>u)\,dt
=\lambda^{-1}e^{-u\sqrt\lambda},$$

对 $u$ 求导得到密度的时间 Laplace 变换 $\lambda^{-1/2}e^{-u\sqrt\lambda}$，对应

$$g_t(u)=\frac1{\sqrt{\pi t}}e^{-u^2/(4t)},\quad u\ge0,\ t>0.$$

于是 $\mathbb EE_t=2\sqrt{t/\pi}$、$\mathbb EE_t^2=2t$，并且

$$r_s(t)=\mathbb E e^{-sE_t}
=e^{s^2t}\operatorname{erfc}(s\sqrt t)
=\operatorname{erfcx}(s\sqrt t).$$

该密度只是每个日期的边际；不能每个日期重新抽取独立半正态值并声称保留了完整 inverse clock 的多时刻 law。源码仅提供从日期零出发的单日期接口，范围限定正确。

## 2. ready 与计数均值，以及 Jacobian

固定物理率 $h,\rho$，令 $s=h+\rho$、$e=\rho/s$、$\delta=a_0-e$。普通 renewal 过程在运行时间 $u$ 的 ready 均值是 $e+\delta e^{-su}$，计数均值是 $h[eu+\delta(1-e^{-su})/s]$。当初始状态、整个 renewal 噪声与完整 clock 过程联合独立时，条件化并积分给

$$m(t)=e+\delta r_s(t),\qquad
n(t)=h\left[e\,2\sqrt{t/\pi}+\delta\frac{1-r_s(t)}s\right].$$

这与 `one_time_mean` 等价。令 $z=s\sqrt t$、$r=\operatorname{erfcx}(z)$、$g=1-r$、$R=r-1+2z/\sqrt\pi$、$\mu=2\sqrt{t/\pi}$，源码使用

$$m=a_0-\delta g,\qquad n=h(a_0\mu-\delta R/s).$$

这个改写保留了初始 inactive 时的非零小计数：$R(z)=z^2+O(z^3)$，所以 $a_0=0$ 时 $n(t)=h\rho t+O(t^{3/2})$。若直接相减两个 $O(\sqrt t)$ 项，反而可能丢失这个 $O(t)$ 信号。

对参数顺序 $(h,\rho,a_0)$，记 $e_a=(0,0,1)$、$e_h=(1,0,0)$。有

$$\nabla e=(-\rho/s^2,h/s^2,0),\quad
\nabla\delta=e_a-\nabla e,\quad\nabla s=(1,1,0),$$

$$\nabla m=(\nabla e)g+\delta\sqrt t\,r'(z)\nabla s+r e_a,$$

$$\nabla n=e_h(a_0\mu-\delta R/s)
+h\left[e_a\mu-(\nabla\delta)R/s
-\delta\left(\sqrt tR'(z)/s-R/s^2\right)\nabla s\right].$$

逐项与源码一致。小 $z$ 的 Taylor 系数递推 $c_k=2c_{k-2}/k$ 来自 $r'=2zr-2/\sqrt\pi$；大 $z$ 的导数展开也具有正确的 $(2k+1)$ 因子。代码没有用差分作为生产 Jacobian。

日期导数在 $t=0$ 一般具有平方根奇性，源码明确不返回该方向，因此没有漏报一个已经承诺的普通光滑时间导数。参数导数在 $t=0$ 正常，ready 对 $a_0$ 的导数为 1，其余应为 0。

## 3. 共同 clock 的相关性

`common_clock_pair` 的两细胞在运行时间中不通过 hazard 相互耦合；它们的初始 Bernoulli 状态与 renewal 噪声跨细胞独立，并与完整共同 clock 联合独立。令 $e_i=\rho_i/(h_i+\rho_i)$、$\delta_i=a_i-e_i$、$s_i=h_i+\rho_i$。条件化于同一个 $E_t$ 后，两 ready 变量条件独立，故

$$\operatorname{Cov}(R_1(E_t),R_2(E_t))
=\delta_1\delta_2\bigl[r_{s_1+s_2}(t)-r_{s_1}(t)r_{s_2}(t)\bigr].$$

方括号是两个同向单调函数 $e^{-s_iE_t}$ 的协方差，为非负；最终符号仍取决于 $\delta_1\delta_2$。共同 clock 并不意味着 ready covariance 总为正，初态处于平衡等退化情形还可使其为零。

源码的 `both_kernel` 是

$$\mathbb E[(1-e^{-s_1E_t})(1-e^{-s_2E_t})]
=1-r_{s_1}-r_{s_2}+r_{s_1+s_2}.$$

再对独立初始 Bernoulli 状态作混合，得到完整四格概率；与上述协方差式相符。小 $z_1+z_2$ 分支利用 $R(z_1+z_2)-R(z_1)-R(z_2)$ 消去线性项，避免直接相减四个接近 1 的数。

此处状态顺序是 $(0,0),(0,1),(1,0),(1,1)$。联合反馈模块使用 $(0,0),(1,0),(0,1),(1,1)$；若未来对接两个 API，应显式置换中间两格。当前各自文档和实现内部一致，没有跨模块调用错误。

## 4. one-time map 不能当作可重启半群

一般 $r_s(t+u)\ne r_s(t)r_s(u)$，故把第一个日期的 ready 均值作为新的初态，再调用相同单日期函数，会隐含重新启动 clock。仅传递 ready 状态不足以恢复完整 inverse-clock 历史。

同样，$\mathbb E e^{-sE_t}$ 一般不等于 $e^{-s\mathbb EE_t}$；取平均运行时间改变了 law。源码将这两种操作作为负对照而不是可用捷径，处理正确。

本模块没有把四状态反馈算子的 $T\le20$ 数值域用于无界随机运行时间积分。单细胞闭式本身在全部有限运行时间成立；独立参考也直接积分本模块的三维 ready/count 线性系统。

## 5. forced Caputo-half 与低通 bank 的关系

对归一化方程

$$D_C^{1/2}x(t)+x(t)=u(t),\qquad x(0)=x_0,$$

令 $r(t)=\operatorname{erfcx}(\sqrt t)$。其 Laplace 变换为 $\widetilde r(\lambda)=1/[\sqrt\lambda(\sqrt\lambda+1)]$，而

$$\mathcal L[-r'](\lambda)=\frac1{\sqrt\lambda+1}.$$

因此解是 $x=x_0r+(-r')*u$。forcing kernel 是 $-r'$；原始 reciprocal convolution 的 kernel $r$ 对应另一个输入方程。

对于跳跃时刻 $t_k$、分段常数值 $u_k$，

$$x(t)=u_0+(x_0-u_0)r(t)
+\sum_{k\ge1:t_k\le t}(u_k-u_{k-1})[1-r(t-t_k)].$$

`forced_bank` 中使用的闭式与此相符，采样日期包含所有输入跳点，区间更新使用左端点之后的正确常值。固定正权重 bank 的 `lowpass_step` 满足 $q_j'=\lambda_j(u-q_j)$，权重和为 1，因此同一表达式只需把 $r$ 替为 $r_m=\sum_jw_je^{-\lambda_jt}$。

若 $\sup_t|r_m-r|\le\varepsilon$，则

$$\sup_t|x_m-x|\le\varepsilon\bigl(|x_0-u_0|+\operatorname{TV}(u)\bigr).$$

这是源码所用的误差系数，优于忽略初始项抵消的粗略界。它依赖确定性 BV forcing 和实数算术的均匀 kernel 误差；数值舍入必须由实际记录另行报告。正权重、凸组合更新还保证初态和输入在 $[0,1]$ 时每个 mode 及输出均留在该区间。

这些结论没有从原始 recoil 方程机械推出 theta 记忆律，也没有证明随机反馈或非线性 HJB 在同一 clock 下自动闭合。

## 6. 既有资格记录的只读核对

审阅时已经读取 `RESULTS.local.v1.json`，没有重新计算科学案例。文件记录 **1713 个检查、0 失败**，包括 243 个单细胞点、243 个共同 clock 对、6 个独立矩阵积分点及强迫/负对照检查。原始结果 SHA256 为

`fb180bebdf2e474c7cda040a3609064a3fbeece9b16a11d88ec2714c5cf773af`。

记录的最大值误差为 $6.201\times10^{-16}$、非零 count 相对误差为 $1.432\times10^{-14}$、缩放参数 Jacobian 误差为 $7.254\times10^{-15}$。共同 clock 概率与 covariance 最大绝对误差分别为 $3.331\times10^{-16}$ 与 $2.543\times10^{-16}$。这些是固定网格观测，不是整个声明数值域的统一浮点证明。

151 个正模态的强迫输出最大观测误差是 $3.918838792360546\times10^{-8}$，实数算术误差界是 $2.347311628870036\times10^{-6}$；记录中箱约束违反为 0。四个负对照的 gap 分别为共同 clock 边际乘积 $0.033592876046796956$、平均 clock $0.0916928459026849$、错误重启 $0.1014684565651146$、错误 forcing kernel $1.1610531454697708$。

独立矩阵积分采用 $u=2\sqrt t\,z$，密度权重为 $(2/\sqrt\pi)e^{-z^2}$。省略 $z>8$ 的 ready 尾部不超过 $\operatorname{erfc}(8)$，count 尾部不超过 $2\sqrt{t/\pi}e^{-64}$；源码将两者相加作共同上界是有效的。

另外只读递归检查了原 JSON 的全部数值记录，未发现非有限浮点数。这是对已保存工件的审计，没有增加或重跑上述 1713 个科学检查。

## 7. 资格入口问题及其修复复核

审阅版本 `qualify.py` 的固定 `write_text(RESULTS.local.v1.json)` 会在复跑时覆盖旧结果；应拒绝覆盖或选择新的版本文件。其单细胞值/完整 Jacobian 也没有整体有限性检查：NaN 的 `error > tolerance` 为假，会造成资格门盲区。paired probability 已另有有限性门，但不能替代单细胞值、Jacobian 和 covariance 的明确检查。

这两点已优先报告 root，并已核对后续修复。原始 JSON 的只读有限性审计没有发现 NaN/Inf，root 的严格回读另记录 7,213 个浮点字段均有限。原执行源码被逐字保存为 `archive_v1/qualify.py`，哈希仍为原结果记录的 `979e5b3f342317f5e8592840cc6270de5b4452805c7c02f1407d3dd13069ce5a`。

新入口在比较前检查单细胞值与完整 Jacobian 的有限性，补查 covariance、独立积分和负对照 gap，并以新版本文件及 exclusive 打开防止覆盖。其 SHA256 为 `00b3482819eda1b813eac79da766a8e9d956e42be3647f2311e4c1f469b18456`。`RUNNER_HARDENING_V2.json` 的 SHA256 为 `1c686099c2205cd1d62defbaa287af151e3232cb9a7eb925b72878a61b591bbd`，明确新入口未执行、生产模型未改、原 1713 个检查数不变。上述保留关系与实际文件相符。

因此这次是入口加固和既有工件的审计，不是模型公式修复，不需要把有效结果改写成科学失败，也没有用修订后的额外门冒充已执行证据。

## 8. 审阅源身份

| 对象 | SHA256 |
|---|---|
| `theta_clock_20261229_r2/PROTOCOL.json` | `2991f124a88f69332232004748ecf5c3e3e068be96ca95e87011959779f456d4` |
| `theta_clock_20261229_r2/model.py` | `81fe12685ffec6edddfc2d9a4d7988d722f9461ed5ca55fbee36a1012646b1c9` |
| 原执行入口，现为 `theta_clock_20261229_r2/archive_v1/qualify.py` | `979e5b3f342317f5e8592840cc6270de5b4452805c7c02f1407d3dd13069ce5a` |
| 固定 `theta_memory_20261229/memory.py` | `e976e759765940cd8b17fc862a07604adf380b96c06a233eac315334e29bee5b` |

## 9. 完整正文补充审阅

已读完整 `THETA_CLOCK_ZH.md`，SHA256 为 `392954075609712e759c981760078fc92609b4db5fa4df3c4ab2b765619318b1`。其一般有限状态式

$$p(t)=\int_0^\infty e^{uA}p_0f_t(u)du,\qquad
\widetilde p(s)=s^{-1/2}(\sqrt s I-A)^{-1}p_0$$

与 Caputo 方程 $D_C^{1/2}p=Ap$ 相符；对原操作时间最优初始耦合使用独立共同 clock，积分指数收缩界可得到 $W_1$ 系数 $r_\gamma(t)$，不需要错误地假设物理日期半群性。

有限状态的时间齐次 Markov 反馈若已完整编码进联合生成元 $A$，也属于这一理论式的适用对象；这不等于现有单细胞数值 API 已覆盖了任意反馈。未纳入 $A$ 的外部输入、连续历史或非线性边际闭合，不能在不扩展状态和不重证的情况下与 clock 混合交换。

正文的一般 forced 公式是 $D_C^{1/2}y=-\gamma(y-u)$，与 $-r_\gamma'$ 驱动核匹配；第 5 节的 $\gamma=1$ 是实际资格采用的归一化实例。对 BV 输入的分部积分式和误差系数正确。其白噪声范围限定也成立：$-r_\gamma'(t)\sim\gamma/\sqrt{\pi t}$，平方在原点不可积，因此普通确定性 Itô 卷积不满足通常的二阶可积条件；光滑有限 bank 并不能自动补上原奇异核的同一随机极限。

文稿同时保留机械源未导出、多日期 API 未提供、参数导数不等于样本路径可微以及有限网格资格等限制，未发现与实现相冲突的数学声明。共同 clock 下的 count MGF、计数之间的完整协方差和一般多日期反馈控制仍不由当前 ready-pair API 提供。
