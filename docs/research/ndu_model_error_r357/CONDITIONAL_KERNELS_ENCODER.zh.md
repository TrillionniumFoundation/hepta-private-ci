# R357：条件联合律误差、encoder充分性与可交付控制

状态：本轮新推导，独立逐式复核已完成，已纳入必要STOP规则和完整锚定反例；没有新增模型执行或修改旧实验。本文件采用R356 STOP锚定偏好，建立从模型误差到控制值误差、从初态表示到动态充分性的条件。

## 1. 固定合同

有限状态与有限动作；每个状态已有合法可交付incumbent，外生STOP质量 $g\in[-B,0]$。固定 $\rho>\lambda\ge0,\beta\ge0,\beta B\le1$，行动前确定的持续时间 $\delta(s,a)\ge\delta_{\min}>0$，非负总费用 $c(s,a)$。核集合非空紧并满足已声明的history/action矩形性。比较两个模型时，状态、动作、$g$、时间与profile合同相同。

定义
\[
R_{\delta,P}(V)=E_PV-\delta\beta\bigl(\sqrt{1+\operatorname{Var}_P(V)/\delta}-1\bigr),\quad
H_\delta(u)=(1+\delta\rho)u+\delta\lambda\log\cosh u,
\]
\[
\psi_\delta(x)=\max(0,H_\delta^{-1}(x)),\quad
(TV)(s)=g(s)+\max_a\inf_{P\in\mathcal P(s,a)}
\psi_{\delta(s,a)}(R_{\delta,P}(V)-g(s)-c(s,a)).
\]
无继续动作时直接STOP。$\mathcal D=\{g\le V\le0\}$，共同收缩常数为
\[
\alpha=(1+\delta_{\min}\rho)^{-1}<1.
\]
STOP截断可以与已取得的有限max和紧集min交换。任意固定坏策略的无截断递推不自动是这个域上的算子。

## 2. 联合核误差的显式模数

总变差按 $d_{\rm TV}(P,Q)=\sup_A|P(A)-Q(A)|$ 定义。对同一函数 $V\in[-B,0]$，若 $d_{\rm TV}(P,Q)\le\varepsilon$，则
\[
|E_PV-E_QV|\le B\varepsilon,\qquad
|\operatorname{Var}_P(V)-\operatorname{Var}_Q(V)|\le B^2\varepsilon.
\]
均值界由函数值域长度给出。方差用
\[
\operatorname{Var}_P(V)=\min_{a\in[-B,0]}E_P(V-a)^2.
\]
每个平方函数值在 $[0,B^2]$，两期望差不超过 $B^2\varepsilon$；固定集合上的极小保留统一误差，故得方差界。

记 $v_P=\operatorname{Var}_P(V)$。有理化给
\[
\delta\left|\sqrt{1+v_P/\delta}-\sqrt{1+v_Q/\delta}\right|
=\frac{|v_P-v_Q|}{\sqrt{1+v_P/\delta}+\sqrt{1+v_Q/\delta}}
\le\tfrac12 B^2\varepsilon.
\]
因此
\[
|R_{\delta,P}(V)-R_{\delta,Q}(V)|
\le L_B\varepsilon,\qquad L_B=B+\tfrac12\beta B^2. \tag{M1}
\]
这个界对所有 $\delta>0$ 及整个 $\mathcal D$ 一致。它要求完整条件核误差；只校准某个固定critic的均值/方差不会自动给出总变差前件。

## 3. 不确定核集合、费用与最优值

用总变差定义两非空紧核集合的Hausdorff距离。若每个 $(s,a)$ 的真集合与模型集合距离至多 $\varepsilon$，两非负费用满足 $|c-\widehat c|\le\chi$，固定其余合同，则
\[
\|TV-\widehat TV\|_\infty\le e_T:=\alpha(L_B\varepsilon+\chi),\qquad V\in\mathcal D. \tag{M2}
\]
对真集合任意核取模型中距离不超过 $\varepsilon$ 的核，M1给一个方向；交换集合给另一方向，再扣费用、应用 $\psi$ 的Lipschitz界及动作max。未假设极小位于多面体顶点。

若另有统一风险/内层score误差 $\zeta$ 和逆函数/最终截断误差 $\xi$，可扩为 $\alpha(L_B\varepsilon+\chi+\zeta)+\xi$；须证明全域误差与返回值仍在 $\mathcal D$。

两个精确算子的不动点满足
\[
\|V^\star-\widehat V^\star\|_\infty
\le\alpha\|V^\star-\widehat V^\star\|_\infty+e_T,
\quad
\|V^\star-\widehat V^\star\|_\infty\le e_T/(1-\alpha). \tag{M3}
\]
共同初值的 $n$ 步递推误差至多 $e_T(1-\alpha^n)/(1-\alpha)$。若 $\widetilde V\in\mathcal D$ 的模型Bellman residual有真实上界 $r$，同一三角不等式给
\[
\|V^\star-\widetilde V\|_\infty\le(e_T+r)/(1-\alpha). \tag{M4}
\]

### 保留STOP的动作约简

在 $\widehat V^\star$ 处为每状态选一个达到模型最大值的继续动作，形成只保留该动作与STOP的子问题；无继续动作则只保留STOP。其模型不动点仍为 $\widehat V^\star$。M2对受限动作集成立，故其真实最优停止值 $V^\star_{\rm restricted}$ 满足
\[
0\le V^\star-V^\star_{\rm restricted},\qquad
\|V^\star-V^\star_{\rm restricted}\|_\infty\le 2e_T/(1-\alpha). \tag{M5}
\]
这是固定推荐动作、仍优化STOP的受限控制值界。一个从模型冻结出来且可能永不停止的任意执行策略，不自动具有同一性能界。

## 4. 近似控制器的可检查交付条件

给定固定势函数 $\widetilde V\in\mathcal D$，记 $\widetilde A=\widetilde V-g$。控制器只在 $\widetilde A(s)\ge a_0>0$ 且所选行动满足以下统一下界时继续：
\[
\inf_{P\in\mathcal P(s,a)}
\{R_{\delta,P}(\widetilde V)-g(s)-c(s,a)\}
\ge H_\delta(\widetilde A(s))-\eta,\qquad
0\le\eta\le\bar\eta<\delta_{\min}\rho a_0. \tag{M6}
\]
其他状态STOP并交付既有合法incumbent。M1–M2可把模型score下界转成真核下界；必须包含实际模型/数值误差。

因为 $\beta,c\ge0$，每个真实允许核都满足
\[
E_P\widetilde V(S')-\widetilde V(s)
\ge\delta\rho\widetilde A+\delta\lambda\log\cosh\widetilde A+c-\eta
\ge\kappa:=\delta_{\min}\rho a_0-\bar\eta>0.
\]
对首次STOP的 $\tau\wedge n$ 累计条件漂移，用势函数范围长度 $B$ 得 $\kappa E(\tau\wedge n)\le B$。单调收敛给
\[
E\tau\le B/\kappa<\infty. \tag{M7}
\]
不要求势函数精确最优，也不预先假设停止时间可积；要求每个实际继续步都有M6。该条件保证交付与决策次数，不独自保证输出最优。物理时长界另需单步时长上界。

## 5. 初态encoder何时足以支持全局控制

令有限完整可观察状态为 $s\in\mathcal S$，编码为 $z=\phi(s)\in\mathcal Z=\phi(\mathcal S)$。控制器只读 $z$ 的一个充分条件是同一编码纤维内：

1. STOP质量相同：$g(s)=\bar g(\phi(s))$。
2. 合法行动标签、费用、持续时间相同且只依赖 $(z,a)$。
3. 完整条件核经 $\phi$ 推前后的集合都等于同一个 $\overline{\mathcal P}(z,a)$。
4. 原信息与矩形性允许这些压缩条件核逐历史拼接。

第三条是受控分布保持条件，保留之后会影响价值的全部状态信息。令 $(Jv)(s)=v(\phi(s))$，推前分布定义给
\[
E_P[Jv]=E_{\phi_\#P}v,\qquad
\operatorname{Var}_P(Jv)=\operatorname{Var}_{\phi_\#P}(v).
\]
结合前三条，完整算子与压缩算子满足
\[
T_{\mathcal S}J=JT_{\mathcal Z}. \tag{M8}
\]
终端为 $g=J\bar g$ 时，有限期后向归纳给 $V_{\mathcal S,t}^\star=JV_{\mathcal Z,t}^\star$。无限期将压缩不动点提升，M8使其成为完整算子不动点；唯一性给相同结论。压缩状态上的Bellman最大动作可提升为完整问题的合法反馈。若还要求实际交付，有限期保留终端强制STOP；无限期明确在 $V^\star=g$ 时选择STOP，仅在正优势处选择最大继续动作。有限状态下，若继续状态非空，$a_\star=\min\{V^\star(s)-g(s):V^\star(s)>g(s)\}>0$，M6–M7以 $\eta=0$ 给 $E\tau\le B/(\delta_{\min}\rho a_\star)$；若无继续状态则立即STOP。任意总在零优势平局处继续的selector不自动交付。

这给encoder一个明确目标：对任务价值相关的受控联合转移充分。重建输入好、embedding相似或单模态loss下降，都不单独证明M8。部分观测问题须用合法公开历史或充分belief表示；不可读取未来目标或隐藏真状态。

### 近似压缩

保留质量、行动与时间条件；若各完整状态的推前核集合与模型 $\widehat{\mathcal P}(\phi(s),a)$ 的总变差Hausdorff误差至多 $\varepsilon$，费用误差至多 $\chi$，则对所有压缩 $v$，
\[
\|T_{\mathcal S}Jv-J\widehat T_{\mathcal Z}v\|_\infty\le e_T.
\]
令 $\widehat v^\star$ 为压缩模型不动点，完整算子收缩性给
\[
\|V_{\mathcal S}^\star-J\widehat v^\star\|_\infty
\le\alpha\|V_{\mathcal S}^\star-J\widehat v^\star\|_\infty+e_T,
\quad
\|V_{\mathcal S}^\star-J\widehat v^\star\|_\infty\le e_T/(1-\alpha). \tag{M9}
\]
这是近似Markov表示的定量充分条件；不假设统一误差可从当前少量样本无条件获得。若STOP质量、clock、行动集或必需输出被压缩掉，必须增加误差和可行性分析。

## 6. 全部一阶、二阶输出矩仍可能不够

三位向量 $X\in\{0,1\}^3$，令 $P_{\rm even}$ 在 $\{000,011,101,110\}$ 上均匀，$P_{\rm odd}$ 在 $\{111,100,010,001\}$ 上均匀。两者都有
\[
EX_i=1/2,\quad E(X_iX_j)=1/4\;(i\ne j),\quad
\operatorname{Cov}(X)=I_3/4.
\]
但对非线性继续值 $V(X)=-\mathbf1_{\{X=111\}}$，
\[
E_{\rm even}V=0,\quad\operatorname{Var}_{\rm even}V=0;\qquad
E_{\rm odd}V=-1/4,\quad\operatorname{Var}_{\rm odd}V=3/16.
\]
两者风险backup不同，即便 $\beta=0$。若要明确分离完整STOP锚定值，可取根的 $g=-1,c=0,\lambda=\beta=0,\delta\rho=1$，得到 $-1/2$ 与 $-5/8$；若取 $g=0$ 则STOP可能把差异截平。令 $Q_i=X_i-1\in[-1,0]$ 不改变协方差；再加入独立公平第四位，得到四模态、同全部一阶二阶矩但不同非线性继续值的例子。

所以固定线性暴露 $w^\top Q$ 可由 $\mu,\Sigma$ 决定本风险值；任意动态继续值不能只靠它们识别。这也是M8/M9使用完整条件推前律的原因。

## 7. 对当前实现的作用

R355初态实验的body仍逐步接收原序列。若把完整观测缓存为持久context $c$，状态写 $(c,z)$ 且 $c'=c$，可以在接口上使未来仅依赖初态与新外部观测；但复制原输入不证明压缩、泛化或M8。真正压缩的encoder需要条件转移与可交付质量合同。

当前固定critic的E+区间和16个初始化候选，不构成M1–M9所需全域条件核误差。训练模块应分别记录外生质量、模型校准、策略选择和真实执行结果，避免让预测模型通过自报质量/成本改写目标。

本文件全部结论是条件化解析推导。R356源包、同行复核与固定数据实际分别保留；没有新的科学调用或采用。独立复核应特别检查Hausdorff量词、受限STOP策略解释与近似encoder提升算子。
