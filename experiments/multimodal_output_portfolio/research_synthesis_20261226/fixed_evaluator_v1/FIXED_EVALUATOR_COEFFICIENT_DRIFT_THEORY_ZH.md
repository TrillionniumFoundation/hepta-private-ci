# 固定参考 evaluator 与可变 C0 系数：有限树误差界

## 结论与范围

冻结 \(\psi:\mathrm{state}\mapsto(\rho,\kappa,A)\) 的源码，只保证同一数值映射被调用，不能单独证明跨 owner 比较使用了同一有语义的偏好尺度。可训练执行器改变 \(\psi\) 的输入后，即使终端输出、实际策略概率、事件概率和费用完全相同，内部递归 NDU 仍可能变化。

下面对每个 owner 比较两次评价：一次使用实际状态产生的系数，一次使用预先固定的参考系数。两次评价共享该 owner 的实际终端值、动作概率、事件概率和费用。由单节点系数偏差，沿同一有限树传播，再经过外层 entropic CE，得到候选与基线改进量的双侧误差带。

本片没有读取目标、调用模型、求解新 C0 或修改冻结源码。结论仅覆盖声明并验证的有限共同域，不是全部 owner 可达域或新数据泛化的证明。

## 1. 精确定义比较对象

固定 owner \(\theta\) 在节点 \(h\) 的实际动作概率为
\(\pi_{h,E}^\theta+\sum_{a\in\mathcal A_h}\pi_{h,a}^\theta=1\)。
细化动作 \(a\) 的实际两点 law 为 \(q=1-p\)，后继值为 \(v_-,v_+\)。保留原 C0 约定：
\[
 m=qv_-+pv_+,\qquad z=\sqrt p\,\sqrt q\,(v_+-v_-),
\]
\[
 F_c(u)=(1+\rho)u+\kappa u^3=m-A\tanh^2z,\qquad H_c(v_-,v_+)=u. \tag{1}
\]
这里 \(z\) 没有额外因子 2；也没有将其他方差归一化或一般 native \(\Sigma\) 隐含设为 1。下文 \(c\) 表示系数三元组，费用另记 \(f_{ha}\)。

令 Emit 值 \(E_h\) 已含应付终端费，则
\[
 V_h^\theta=\pi_{h,E}^\theta E_h^\theta+
 \sum_a\pi_{h,a}^\theta
 [H_{c_{ha}^\theta}(V_{ha,-}^\theta,V_{ha,+}^\theta)-f_{ha}^\theta]. \tag{2}
\]
参考值 \(\bar V_h^\theta\) 仅将系数改为预注册的
\(\bar c_{ha}=(\bar\rho_{ha},\bar\kappa_{ha},\bar A_{ha})\)；
同 owner 的这对评价保留同一 \(\pi^\theta,p^\theta,E^\theta,f^\theta\)。

“同一 policy”若只指同一网络函数，而状态变化后实际概率也变了，并不足以满足上述条件。本证书固定这一对评价的实际概率数值与归一化语义。候选和基线可以有不同物理状态、输出、概率和费用；这些真实差别保留在各自参考评价中，不归入系数偏差。

## 2. 必须明确的共同域

对当前有限比较集合要求：

1. 相关后继值处于共同凸矩形；两套算子及传播中的混合比较点，其隐式解均满足 \(|u|\le U\)。费用保持原位置，不移入隐式反解。
2. 对两套算子及有关解之间的整个区间，
   \[
   F'_c(u)=1+\rho+3\kappa u^2\ge d_{\min}>0. \tag{3}
   \]
   在常用 \(\kappa\ge0,\rho\ge\rho_{\min}\ge0\) 下，
   可取 \(d_{\min}=1+\rho_{\min}\)，有更紧严格下界时可取更大的 \(d_{\min}\)。仅 \(\rho_{\min}>-1\) 仍可有逆 Lipschitz 界，但未必有小于 1 的折扣。
3. 每个 C0 算子在共同后继矩形上对每一后继分别单调不减；只检查两个实际端点不替代整个比较域。
4. 动作、事件、外层 context 权重均非负且真实归一化。保存的未归一 F64 mass 不能直接代入概率论的平移、单调或 Jensen 结论。
5. 参考系数、终端评分、费用表、外层风险参数、支持与归一化规则都在候选评价前固定，不能由当前优化重新选择。

共同域须包含 \(H_{c^\theta}(\bar V^\theta_{\rm children})\) 等混合比较点。仅观察各自完整树的实际根值在盒内通常不够。条件失败应记为未认证，不能通过剪裁值或放宽盒来改写原结果。

## 3. 单节点系数偏差

固定同一后继，因此 \(m,z\) 不变。记 \(t=\tanh^2z\in[0,1]\)，
\(\Delta\rho=\rho-\bar\rho\)、\(\Delta\kappa=\kappa-\bar\kappa\)、\(\Delta A=A-\bar A\)。
两方程相减：
\[
 F_c(u)-F_c(\bar u)
 =-\Delta\rho\,\bar u-\Delta\kappa\,\bar u^3-\Delta A\,t. \tag{4}
\]
由中值定理及 (3)，
\[
 |u-\bar u|
 \le {|\bar u||\Delta\rho|+|\bar u|^3|\Delta\kappa|+t|\Delta A|\over d_{\min}}
 \le b:={U|\Delta\rho|+U^3|\Delta\kappa|+|\Delta A|\over d_{\min}}. \tag{5}
\]
第一式保留实际 \(t\) 与更紧参考解范围时更紧。该结论是有限变化界，不是省略高阶项的一阶近似。

隐式导数为
\[
 \partial_\rho u=-u/F'_c(u),\quad
 \partial_\kappa u=-u^3/F'_c(u),\quad
 \partial_A u=-t/F'_c(u). \tag{6}
\]
在 \(u>0\) 时，降低 \(\rho,\kappa\) 可提高内部值；降低 \(A\) 也可提高内部值。负 \(u\) 时前两者方向相反，不能声称全域同向。

一个不依赖模型的反例：两个后继均为 \(x>0\)，故 \(z=0\)。令 \(\kappa=A=0\)，参考 \(\bar\rho=r>0\)，候选 \(\rho=0\)，则
\[
 \bar u=x/(1+r),\qquad u=x,\qquad u-\bar u=xr/(1+r)>0. \tag{7}
\]
终端输出、概率、费用未变，C0 值却上升。固定一条可把内部 state 映到不同 \(\rho\) 的 \(\psi\) 不消除此可能性；这不证明现有 owner 的参数盒实际可达该例。

## 4. 后继误差的传播常数

固定系数与 \(p,q\)。设 \(s=\sqrt p\,\sqrt q\)、
\(\tau(z)=2\tanh z\,\mathrm{sech}^2z\)，则
\[
 \partial_{v_-}H_c={q+A s\tau(z)\over F'_c(u)},\qquad
 \partial_{v_+}H_c={p-A s\tau(z)\over F'_c(u)}. \tag{8}
\]
两者之和恰为 \(1/F'_c(u)\)。在共同矩形上两者均非负时，
\[
 |H_c(v)-H_c(w)|\le L\|v-w\|_\infty,\qquad
 L\le1/d_{\min}\le1/(1+\rho_{\min}). \tag{9}
\]
单调性不可删：若一个偏导为负，绝对偏导之和可能大于 \(1/F'\)。一个充分但可能保守的单调门为
\(A s|\tau(z)|\le\min(p,q)\)
在整个比较域成立；也可按实际受限 \(z\) 区间核更紧条件。

误差传播权重不能直接写成物理概率 \(p,q\)：当 \(A\ne0\) 时，(8) 有差异惩罚的导数项。下面用单调算子的 sup 范数界，避开把非线性传播误称为原物理期望。

## 5. 有限深度递归证书

取 \(B_h^\theta\ge|V_h^\theta-\bar V_h^\theta|\)。强制终止节点 \(B_h^\theta=0\)，因为同 owner 两次评价的终端值相同。一个细化动作上，
\[
\begin{aligned}
&|H_{c^\theta}(V^\theta_{\rm children})
 -H_{\bar c}(\bar V^\theta_{\rm children})|\\
&\le |H_{c^\theta}(V^\theta_{\rm children})
 -H_{c^\theta}(\bar V^\theta_{\rm children})|
 +|H_{c^\theta}(\bar V^\theta_{\rm children})
 -H_{\bar c}(\bar V^\theta_{\rm children})|\\
&\le L_{ha}^\theta\max_j B_{ha,j}^\theta+b_{ha}^\theta .
\end{aligned} \tag{10}
\]
Emit 和费用在同 owner 配对内相同。因此逆深度定义
\[
 B_h^\theta=\sum_a\pi_{h,a}^\theta
 (b_{ha}^\theta+L_{ha}^\theta\max_j B_{ha,j}^\theta) \tag{11}
\]
即给出有效证书。这用实际节点和 action mass，不为已停止路径补虚构后续误差。

统一粗界：令
\[
 \beta=\max_h\sum_a\pi_{h,a}^\theta b_{ha}^\theta,\qquad
 \lambda=\max_h\sum_a\pi_{h,a}^\theta L_{ha}^\theta .
\]
若从根最多余 \(D\) 个 C0 层，
\[
 B_{\rm root}^\theta\le\beta\sum_{j=0}^{D-1}\lambda^j
 =\begin{cases}
 \beta(1-\lambda^D)/(1-\lambda),&\lambda\ne1,\\
 D\beta,&\lambda=1.
 \end{cases} \tag{12}
\]
在 \(\rho_{\min}\ge0\) 时有 \(\lambda\le1\)。若所有非终止节点均有 Emit 下界 \(e>0\)，则
\(\lambda\le(1-e)/(1+\rho_{\min})<1\)。
旧 profile 的 floor 只有当前比较确实采用它时才可使用，不能移用于去 floor 的新策略。

(11) 更适合实现，保留逐节点真实差异。若同 owner 配对内叶值、概率或费用也变了，必须另加相应误差项；它们不由系数偏差公式自动覆盖。

## 6. 外层 entropic CE 的 1-Lipschitz 性

固定归一化 \(\mu_i\ge0,\sum_i\mu_i=1\) 和 \(\eta>0\)，令
\[
 \mathrm{CE}_\eta(x)=-\eta^{-1}\log\sum_i\mu_i e^{-\eta x_i}. \tag{13}
\]
该算子单调且满足
\(\mathrm{CE}_\eta(x+c\mathbf1)=\mathrm{CE}_\eta(x)+c\)。
若 \(\|x-y\|_\infty\le B\)，则
\(y-B\mathbf1\le x\le y+B\mathbf1\)，从而
\[
 |\mathrm{CE}_\eta(x)-\mathrm{CE}_\eta(y)|\le B. \tag{14}
\]
不额外乘 \(\eta\) 或支持数。固定加权平均也有同样性质。

逐 context 界可保留为
\[
 \mathrm{CE}_\eta(\bar V-B)\le
 \mathrm{CE}_\eta(V)\le
 \mathrm{CE}_\eta(\bar V+B). \tag{15}
\]
设 \(\tilde\mu_i=\mu_i e^{-\eta\bar V_i}/
 \sum_j\mu_j e^{-\eta\bar V_j}\)，则评价误差下、上界为
\[
 a=-\eta^{-1}\log\sum_i\tilde\mu_i e^{\eta B_i},\qquad
 b=-\eta^{-1}\log\sum_i\tilde\mu_i e^{-\eta B_i}. \tag{16}
\]

这里应区分两个 CE。固定策略终端硬 payoff law 的外部 CE 不含 C0 的 \(\rho,\kappa,A\)，所以仅重估系数时它完全不变；(13)–(16) 则处理对递归根值做 entropic 聚合的稳定性。外部硬 CE 门不能自动证明内部 NDU 的评价尺度固定。

## 7. 候选与基线改进量的双侧界

设实际可变系数评价为 \(J_\theta\)，固定参考评价为 \(\bar J_\theta\)，基线 owner 为 \(0\)。若
\[
 J_\theta-\bar J_\theta\in[a_\theta,b_\theta],\qquad
 J_0-\bar J_0\in[a_0,b_0],
\]
记实际改进量 \(\Delta=J_\theta-J_0\)，则
\[
 \boxed{\Delta-b_\theta+a_0
 \le\bar J_\theta-\bar J_0
 \le\Delta-a_\theta+b_0.} \tag{17}
\]
对称界给出
\[
 \Delta-(B_\theta+B_0)
 \le\bar J_\theta-\bar J_0
 \le\Delta+(B_\theta+B_0). \tag{18}
\]
因此 \(\Delta>B_\theta+B_0\) 足以推出固定参考下严格改善。若要求参考改善大于 \(\tau\)，充分条件为
\(\Delta>B_\theta+B_0+\tau\)。
这是误差带，不是把 observed NDU 乘一个经验折扣率。

若参考表按预注册规则取基线的实际系数，则 \(B_0=0\)；若采用其他外部参考，两侧均要计入。各自真实费用必须已包含在值中；未扣入的根入口/setup 费用先扣真实差值，再用 (17)。费用不能移入 C0 反解，也不能把新 shadow 估值的计算从研究账本剔除。

## 8. 保存 F64 字不等于整个 IEEE 图

以上是对声明实数算子的证明。若将保存 F64 字当作实数参数，应精确解码并明确保存权重的实数归一化规则；它不等于重放旧 IEEE 图。

若实际标量 \(\widehat J_\theta,\widehat J_0\) 另有可靠误差界
\(|\widehat J_\theta-J_\theta|\le\varepsilon_\theta\)、
\(|\widehat J_0-J_0|\le\varepsilon_0\)，则 (18) 两侧还需加入
\(\varepsilon_\theta+\varepsilon_0\)。
这些误差还须覆盖旧计算与新声明 law 归一化语义之间的差，不只是 exp/log 舍入。没有该界，只能报告保存字下的诊断或条件性数学结论，不能声称机器图增益已经严格认证。

单根可用严格残差包围和 \(d_{\min}\) 得到 \(|r|/d_{\min}\) 的误差界，但 \(r\) 本身须可靠包围，包括 \(\tanh\) 与系数运算。普通 F64 残差小不自动构成严格证书；可以复用已有向外区间工具。本文没有运行任何新数值或扩大已资格输入域。

## 9. 固定 evaluator 的实现选择

| 选择 | 固定内容 | 用途与局限 |
|---|---|---|
| 预注册常数或外生参考表 | 系数只依赖固定 context/time 等不由候选内部表征控制的量 | 最直接隔离内部尺度移动；不声称它已是最真实的物理风险模型 |
| 冻结基线历史系数表 | 同一 episode、可见 history、action 的实际系数及 evaluator identity | 适合当前有限树，可令 \(B_0=0\)；不外推到新 context 全域 |
| 独立校准的物理风险映射 | 风险语义、校准数据、参数和测量/稳定性合同独立冻结 | 可允许真实物理风险变化进入效用，但需要额外校准证据；冻结源码本身不够 |
| 固定硬 payoff 外部 CE | 终端评分、费用、law 归一化、\(\eta\) 和 context 权重 | 独立外部底线，不能替代递归 NDU 的固定 evaluator 比较 |

最小后续实现是在 retained-tree evaluator 中加入显式、不可训练的 coefficient provider，复用现有物理和递归接口：

1. 输入绑定完整原终端值、实际 \(\pi,p\)、费用、可见 history 索引及 evaluator identity。同 owner 配对只切换系数 provider。
2. 同时保存实际/参考系数的原字、来源和语义。没有历史系数字时，不能从 Step 返回值唯一反推“原字”；若需新系数调用，须预先声明、计费和保全。
3. 分别返回原系数与参考系数评价；按 (11) 逆深度生成界，保留共同域、单调性及数值包围证据。
4. 独立报告原改进量、参考实际改进量、证书上下界、硬 CE 与完整费用。只有通过相应门的字段才标为 certified。
5. 旧源码、原收费、旧记录和旧分数保持自身身份。shadow 的新 C0 计算另列，不混作既有首跑，也不是免费部署推理。

evaluator identity 至少绑定：参考系数规则/表 SHA、C0 算子源码、终端评分、费用 profile、外层 \(\eta\)、支持与归一化规则、context 权重、共同域和单调性证书版本。owner 更新不能隐式改写这些内容。

## 10. 物理风险 state 与内部表征

driver_raw 是 QVI 输入执行器参数，不应仅凭名字就称为偏好参数。它改变物理推进后，状态依赖 \(\psi\) 可以变化；这种变化是否代表固定偏好，取决于 state 的含义和校准合同。

如果 state 是具有独立测量定义的财富、损失暴露或风险状态，预先规定的 state-dependent utility 可以具有合法的固定评价意义。若它仅是可自由重参数化的内部表示，同一终端 law 下换一套坐标就改变 \(\psi\)，则固定函数源码没有证明固定的偏好语义。需要额外的不变性、校准或外部锚定证据。

本文既不把所有系数变化一概判为作弊，也不把它们自动计为效用改善。应分别报告输出/law/费用改善、物理风险状态变化和内部尺度敏感性。证书仅覆盖实际声明并检查过的有限比较域，不扩展为所有 owner、新自然总体或样本外泛化结论。
