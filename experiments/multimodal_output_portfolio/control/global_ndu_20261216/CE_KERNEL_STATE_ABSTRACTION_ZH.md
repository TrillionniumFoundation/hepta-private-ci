# CE 核扰动、近似充分状态与部署策略的误差合同

## 1. 两种稳定性必须分开

本稿修正 TECHNICAL_NOTE 第 2 节近似 encoder 充分性公式的适用范围。对
\(E_P[\Psi(V(X))]\)，若 Psi 为 q-Lipschitz、V 为 L_V-Lipschitz，则核 W1 误差
确实至多 \(qL_VW_1(P,Q)\)。这来自在同一个耦合下比较 integrand。

条件 entropic CE 则有两种不同结论：

- 固定同一个 law P，\(|CE_{\eta,P}(V)-CE_{\eta,P}(\widetilde V)|\le\|V-\widetilde V\|_\infty\)。这是由单调性和现金平移性质得到的 sup-norm 非扩张。
- 固定同一个 payoff V、改变 law P/Q，需要下面的 TV 或 W1 modulus。前一条不能把这个系数自动设成1。

以下 eta>=0 固定，V 的共同值域为 \([v_-,v_+]\)，幅宽 \(W=v_+-v_-\)。eta=0 单独按期望定义。

## 2. 精确的 TV 模量与反例

采用 \(\delta=\sup_A|P(A)-Q(A)|\in[0,1]\) 的 TV 约定。eta>0 时

\[
|CE_{\eta,P}(V)-CE_{\eta,Q}(V)|
\le \kappa_{\rm TV}(\delta)
:=\frac1\eta\log\{1+\delta(e^{\eta W}-1)\}. \tag{1}
\]

证明：\(f=e^{-\eta V}\) 位于 \([a,b]=[e^{-\eta v_+},e^{-\eta v_-}]\)。
两个 partition 的绝对差至多 \(\delta(b-a)\)，较小 partition 至少 a，
故较大/较小的比值至多 \(1+\delta(b-a)/a\)，取 log 即得结论。

此界可达：以 payoff 值为状态，取 \(P=\delta_{v_+}\)、
\(Q=(1-\delta)\delta_{v_+}+\delta\delta_{v_-}\)，上述各步均取等号。
eta=0 的极限为 \(\delta W\)。

具体地，V(x)=x，状态为0、1，eta=ln4，
\(P=\delta_1,Q=(3/4)\delta_1+(1/4)\delta_0\)。
这里 \(W_1(P,Q)=TV(P,Q)=1/4\)，但

\[
CE_P-CE_Q=\frac{\log(7/4)}{\log4}>\frac14. \tag{2}
\]

因为两个 partition 分别为1/4和7/16。该反例直接否定将 CE 的 sup-norm 系数1
当作 law W1 系数1；它不否定固定 law 下的非扩张性。

## 3. 同一状态度量下的 W1 模量

若 V 在同一个状态度量 d 下为 L_V-Lipschitz，P/Q 的 W1 有限，则

\[
|CE_{\eta,P}(V)-CE_{\eta,Q}(V)|
\le \kappa_{\rm W1}(w)
:=\min\left\{W,\frac1\eta\log(1+\eta e^{\eta W}L_Vw)\right\},
\quad w=W_1(P,Q). \tag{3}
\]

证明：指数 integrand 的 Lipschitz 常数至多 \(\eta e^{-\eta v_-}L_V\)。
对任意 coupling 比较两个 integrand，取 coupling 成本的 inf，得到 partition
差至多 \(\eta e^{-\eta v_-}L_Vw\)。再除以 partition 下界 \(e^{-\eta v_+}\)
并取 log。两个 CE 本身都在共同值域中，因此还可截取 W 上界。
eta=0 时单独使用 \(\min(W,L_Vw)\)。

如果 payoff 也有模型误差，先按固定 law 的 sup-norm 稳定性分开：

\[
|CE_P(V)-CE_Q(\widetilde V)|
\le\|V-\widetilde V\|_\infty+
\kappa(P,Q;\widetilde V). \tag{4}
\]

kappa 要使用所比较的同一个 payoff 的有效范围/Lipschitz 合同。
其他外层 aggregator 还需乘它自己的 Lipschitz 常数；风险参数或效用尺度改变
也不能隐藏在 kernel discrepancy 内。

## 4. 单步 CE backup 中实际应比较什么

本节 beta_k>=0、eta_k 固定；递推风险日程不在这里学习或重新设定。

对确定即时净奖励、声明的递推
\(Q_kF(h,a)=r_k(h,a)+CE_{\eta_k,P_k(\cdot|h,a)}(\beta_kF)\)，
将真实下一历史经 encoder 映到共同抽象状态后，若奖励差至多 e_r，
下一状态核误差为 delta_TV，则可用

\[
b_k\le e_r+
\frac1{\eta_k}\log\{1+\delta_{\rm TV}(e^{\eta_k\beta_kW_F}-1)\}. \tag{5}
\]

W1 版本为 e_r 加 (3)，其中幅宽和 Lipschitz 常数分别用
\(\beta_kW_F,\beta_kL_F\)。这是 beta 乘
\(CE_{\beta_k\eta_k}(F)\) 的等价写法，不能混用风险下标。
eta=0 或 beta=0 使用对应的期望/无 continuation 分支。

如果净奖励 R_k 与下一状态一起随机产生，必须比较
\(R_k+\beta_kF(Z_{k+1})\) 的整个联合 pushforward law，或者比较完整
\((R_k,Z_{k+1})\) 联合核。仅比较 marginal next-state kernel 不足以覆盖
reward/continuation 相关性的误差。

例如在 outcome 度量
\(d_\Omega((r,z),(r',z'))=|r-r'|+\lambda d_Z(z,z')\)、固定lambda>0 下，
integrand \(r+\beta F(z)\) 的 Lipschitz 常数至多
\(\max(1,\beta L_F/\lambda)\)，幅宽至多 \(W_R+\beta W_F\)。
将这些合同放入 (1)/(3) 才得到合法的 joint-kernel 误差。

## 5. 近似充分状态与可实施 action lift

令 h 为完整可观测历史，\(z=E_k(h)\)，其中 encoder E_k 与下述 action lift Lambda_k
均为可测映射。真实 backup 在历史上定义；抽象模型在 z 上定义。使用历史无需先假定 encoder 已经 Markov 充分。真实与抽象目标都采用已声明的单调、
时间一致递归，可行策略允许逐历史拼接，使其 Bellman operator 确实代表同一个
可行策略类的最优值。另需所用可测选择存在；有限动作及固定 tie-break 是直接例子。

为比较抽象策略与真实部署，要求：

1. 对每个抽象动作 \(\hat a\in\widehat A_k(E_kh)\)，存在实际可实施的
   lift \(\Lambda_k(h,\hat a)\in A_k(h)\)。预算、STOP 和资源可行性属于这个条件。
2. 对所用的抽象 continuation \(F_{k+1}\)，在全部相关可行历史/动作上一致有
   \[
   |Q_k(F_{k+1}\circ E_{k+1})(h,\Lambda_k(h,\hat a))
   -\widehat Q_kF_{k+1}(E_kh,\hat a)|\le b_k. \tag{6}
   \]
   对 CE，b_k 使用合法 TV/W1 模量或直接验证的 backup 误差。
3. 未被 lift 覆盖的真实动作另有单侧 coverage residual：
   \[
   0\le T_k(F_{k+1}\circ E_{k+1})(h)
   -\sup_{\hat a}\,Q_k(F_{k+1}\circ E_{k+1})(h,\Lambda_k(h,\hat a))
   \le\alpha_k. \tag{7}
   \]
   相同且全部覆盖的动作集给 alpha=0。没有这个条件，比较对象应限制为被覆盖的策略类。
4. 所有用到的 value 位于使真实/抽象 backup 单调且
   \(\beta_k\)-Lipschitz in sup norm 的共同域；条件对相关策略能到达的状态域闭合。
   只在一批已见状态上的误差不等于此 uniform 合同。

关键核条件是
\(E_{k+1\#}P_k(\cdot|h,\Lambda(h,\hat a))\)
与 \(\widehat P_k(\cdot|E_kh,\hat a)\) 接近，并且在所有被 alias 到同一个 z 的
历史上统一成立。输入重建误差小、latent 欧氏距离小或平均预测 MSE 小，
都不能单独证明这个条件。若状态丢失预算导致 action lift 不合法，任何 value
误差公式也不会修复非法动作。

## 6. 有限 horizon 的部署 regret

先令 F_k 为抽象模型的精确最优值：
\(F_H=\widehat G,\ F_k=\widehat T_kF_{k+1}\)。
假定终端误差 \(\|G-\widehat G\circ E_H\|_\infty\le\delta_H\)。
抽象策略 \(\hat\pi_k\) 选择可测确定动作，并且在抽象 Q 上 uniform epsilon_k-greedy；
其真实部署通过上述可行 lift 执行。若采用随机动作，须将 action-law 折入同一个
one-step backup，明确相应 greedy gap 和 (6) 对该联合核的适用性。

记真实最优值 V*、真实部署策略值 \(V^{\rm dep}\)，并定义

\[
e_k^*=\|V_k^*-F_k\circ E_k\|_\infty,\qquad
e_k^{\rm dep}=\|V_k^{\rm dep}-F_k\circ E_k\|_\infty.
\]

则

\[
e_k^*\le\beta_ke_{k+1}^*+b_k+\alpha_k,\qquad
e_k^{\rm dep}\le\beta_ke_{k+1}^{\rm dep}+b_k+\epsilon_k. \tag{8}
\]

第一式通过插入真实 backup 作用于 lifted F、再使用 (6)/(7) 得到；
第二式通过插入 deployed action 的 lifted F backup，再用 (6) 和 greedy gap
得到。可行 lift 使 full optimal operator 至少包含 lifted actions，故 alpha
只需要单侧一次，不必乘2。

令 \(\gamma_0=1,\gamma_{k+1}=\gamma_k\beta_k\)，于是

\[
\boxed{0\le V_0^*-V_0^{\rm dep}
\le 2\gamma_H\delta_H+
\sum_{k=0}^{H-1}\gamma_k(2b_k+\alpha_k+\epsilon_k).} \tag{9}
\]

若 F 只是近似 critic，但有 uniform Bellman residual
\(\|F_k-\widehat T_kF_{k+1}\|_\infty\le\zeta_k\)，且策略仍对同一 F 的 Q
epsilon-greedy，则两条递推各加 zeta，(9) 另加
\(2\sum\gamma_k\zeta_k\)。终端与全部域条件照旧。
这是一条条件性控制误差定理，不由单点 policy gradient 或训练 MSE 自动给出各常数。

## 7. 部署 encoder 变化如何进入 policy 映射

假定训练编码 z 和部署编码 \(\widetilde z\) 满足
\(d_Z(z,\widetilde z)\le\delta_E\)，且在共同可行动作集上，抽象
\(\widehat Q_kF_{k+1}(z,\hat a)\) 对 z 一致为 L_Q-Lipschitz。
若部署策略在 \(\widetilde z\) 处 epsilon_net-greedy，则在 z 处的 greedy gap
至多

\[
\epsilon_k\le\epsilon_{\rm net}+2L_Q\delta_E. \tag{10}
\]

证明对选中动作和最优动作各使用一次 Q 的 Lipschitz 界。即使 argmax 动作会
跳变，这个 value-gap 推导仍成立；但它不证明动作身份稳定。
若两处可行动作集不同，须提供可行映射及其 Q 损失，不能直接套 (10)。

L_Q 也需要实际合同。例：确定奖励为 L_r-Lipschitz，状态核满足
\(W_1(P_z^a,P_{\widetilde z}^a)\le L_Pd_Z(z,\widetilde z)\)，F 有幅宽 W_F、
Lipschitz 常数 L_F，则对上述 CE profile 可取

\[
L_Q\le L_r+\beta e^{\eta\beta W_F}L_FL_P,
\]

来自 (3) 和 log(1+x)<=x。风险放大项仍在这里。
没有这类 Q/kernel 正则性时，单靠 encoder 的小量化误差不能控制 greedy
部署策略的 value regret。一般非 greedy policy 还需独立的 action-law 稳定性
或可验证的 greedy residual。

## 8. 审阅和执行范围

本稿是对旧概括公式的适用范围修正与条件性扩展，不改旧有限 witness 或任何
冻结科学数据。root 提出 (1)--(3) 的修正；repo_audit 另独立核对这些模量及 (8)--(9) 的常数、
TV 约定、joint-outcome 条件和 action coverage 的单侧项。本稿没有执行新的
数值 oracle、抽样、模型或训练。实际 encoder/部署是否满足这些 uniform 合同，
仍须通过对应实现和数据验收。

