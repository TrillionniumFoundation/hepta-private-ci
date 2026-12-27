# 只有被选教师反馈时：有限条件的 IPW 选择界

## 结论与出处

只观察用户选中的一个教师结果，并不满足此前的 full-information 选择定理。若改为**已知概率、覆盖全部候选教师的随机记录机制**，并取得被选教师的可比较损失，则可用逆概率加权（IPW/IPS）估计每域每位固定教师的平均风险，再得到有限候选选择界。它估计的是总体风险，不会补出同一事件未发生的反事实轨迹。

这属于既有的 logged-bandit/off-policy 学习方法。本补充为当前有限 \(K\) 域、\(M\) 教师问题展开假设与证明，不声称发明 IPW、Bernstein 界或 counterfactual risk minimization。[Dudík、Langford、Li，ICML 2011](https://icml.cc/2011/papers/554_icmlpaper.pdf)讨论部分反馈下的 IPS/DR 估计；[Swaminathan、Joachims，ICML 2015](https://proceedings.mlr.press/v37/swaminathan15.html)研究 logged-bandit 反馈、propensity 加权及方差感知的风险控制。以下常数由本节证明直接给出，不冒称为这些论文某一定理的原文。

本交付只有证明、解析反例和适用合同。没有新采样实验、训练、外部付费教师调用或部署接线。

## 1. 必须冻结的统计合同

固定有限 \(K\ge1\) 个可观察任务域和 \(M\ge1\) 位教师。域划分、教师版本、评分规则和数据采集方案均在观察本批损失之前冻结。目标域权重 \(p_k\ge0,\sum_kp_k=1\) 已知。

对纳入本定理的每个域 \(k\)，预先固定样本数 \(n_k\ge1\)；零权重域可在采集前剔除。第 \(s\) 个独立 component 具有预行动上下文 \(X_{ks}\) 和潜在损失向量
\(\mathbf L_{ks}=(L_{ks}(1),\ldots,L_{ks}(M))\in[0,1]^M\)。
域内这些向量与上下文独立同分布；同一个 component 的不同教师损失不必独立。

潜在向量只是定义目标量的数学对象，采集端并不观察它。采集端只观察

\[
 O_{ks}=(X_{ks},A_{ks},\pi_{k,A_{ks}}(X_{ks}),L_{ks}(A_{ks})).
\]

固定记录策略 \(\pi_{km}(x)\) 必须满足：

\[
 \sum_{m=1}^M\pi_{km}(x)=1,\qquad
 \pi_{km}(x)\ge \rho_{km}>0
\]

对目标分布支持上的上下文几乎处处成立。概率及正下界由真实随机分配方案已知，不是从已选记录中猜测的概率。更关键的是，

\[
 \Pr(A_{ks}=m\mid X_{ks},\mathbf L_{ks})=\pi_{km}(X_{ks}),
\]

即实际分配遵守该随机机制，不额外依赖未记录的潜在结果；各 component 的分配随机性独立。此处不覆盖根据历史损失改变策略或样本量的自适应采集。

还需满足：

- 观测损失确为所选教师在该 component 上的损失，使用同一冻结、可比较、落在 \([0,1]\) 的评分规则；单有输出文本或用户点击不自动满足任务损失定义。
- 未来风险评估仍来自相同域内分布，教师版本和损失规则不变；本批数据不再改变被比较的教师。
- 独立计数单位是 component。复制日志、同一轨迹的多步、同一事件的多个结果或重复回放，不能自动增加 \(n_k\)。
- 若 component 是完整 agent episode，可在 episode 开始时随机选定教师，评价其完整终局损失。逐 token、逐 action 的自适应教师切换不由下面的一步分配证明覆盖。
- 缺失所选结果不能按“只保留成功返回记录”忽略；要么预先把失败定义为损失，要么另行证明缺失机制及修正。

跨域之间无需独立，下面只用域内独立性和有限 union bound。若某正权重域没有样本，它只能使用预先指定的 fallback，并在总风险差中保留至多 \(p_k\) 的未知贡献，不能使用含 \(1/n_k\) 的公式。

一种满足支持覆盖的**设计示例**是
\(\pi_{km}(x)=(1-\gamma)\pi^{\rm base}_{km}(x)+\gamma/M\)，固定 \(0<\gamma\le1\)，由此 \(\rho_{km}=\gamma/M\)。这只是可实施的采样前提，不是本项目已经部署该机制的事实。

## 2. 估计器与有限样本结论

令真实域风险 \(\mu_{km}=\mathbb E[L_{ks}(m)]\)。使用普通 IPW：

\[
 Z_{ksm}
 =\frac{\mathbf1\{A_{ks}=m\}L_{ks}(A_{ks})}
        {\pi_{km}(X_{ks})},\qquad
 \widehat\mu_{km}=\frac1{n_k}\sum_{s=1}^{n_k}Z_{ksm}.
\]

实现时只在 \(A_{ks}=m\) 时使用日志里的所选概率；其他教师的贡献为零，并非观测到了其零损失。

原始估计可能大于 1。令
\(\widetilde\mu_{km}=\Pi_{[0,1]}(\widehat\mu_{km})\)，即仅将最终均值投影到 \([0,1]\)。每域按预先固定的 tie-break 选择
\(\widehat m_k\in\arg\min_m\widetilde\mu_{km}\)。

给定预先固定的失败概率 \(0<\delta<1\)，设

\[
 t=\log\frac{2KM}{\delta},\qquad
 r_{km}=
 \sqrt{\frac{2t}{n_k\rho_{km}}}
 +\frac{t}{3n_k\rho_{km}},\qquad
 \beta_{km}=\min\{1,r_{km}\}.
\]

**定理。** 以至少 \(1-\delta\) 的概率，所有域和教师同时满足

\[
 |\widetilde\mu_{km}-\mu_{km}|\le\beta_{km}.
\]

因此，取任何真实最优教师 \(m_k^*\in\arg\min_m\mu_{km}\)，有

\[
\begin{aligned}
 R(\widehat m)-R_{\rm oracle}
 &=\sum_kp_k(\mu_{k,\widehat m_k}-\mu_{k,m_k^*})\\
 &\le \sum_kp_k\min\{1,\beta_{k,\widehat m_k}+\beta_{k,m_k^*}\}\\
 &\le
 \boxed{\displaystyle
 B_{\rm IPW}:=\sum_kp_k\min\{1,2\max_m r_{km}\}.}
\end{aligned}
\]

其中 \(R_{\rm oracle}=\sum_kp_k\min_m\mu_{km}\)。这是固定域中选择固定教师的界；不涉及学出新的潜在表示、训练教师或证明 Circuit 组织自发出现。

### 证明 A：无偏性与方差

条件于 \(X,\mathbf L\)，按真实分配概率求期望：

\[
 \mathbb E[Z_m\mid X,\mathbf L]
 =\sum_a\pi_{ka}(X)\,
   \frac{\mathbf1\{a=m\}L(m)}{\pi_{km}(X)}
 =L(m).
\]

故 \(\mathbb E Z_m=\mu_{km}\)。此外

\[
 0\le Z_m\le1/\rho_{km},\qquad
 \mathbb E Z_m^2
 =\mathbb E\!\left[\frac{L(m)^2}{\pi_{km}(X)}\right]
 \le\frac{\mu_{km}}{\rho_{km}}\le\frac1{\rho_{km}}.
\]

所以方差不超过 \(1/\rho_{km}\)。独立性用于对不同 component 的矩母函数相乘，不要求同一 component 各教师结果独立。

### 证明 B：Bernstein 常数

暂省 \(k,m\)，令 \(b=1/\rho\)，\(Y=Z-\mu\)。有
\(|Y|\le b,\mathbb EY=0,\mathbb EY^2\le1/\rho\)。
对整数 \(j\ge2\)，

\[
 \mathbb E|Y|^j\le b^{j-2}\mathbb EY^2,\qquad
 j!\ge2\,3^{j-2}.
\]

后一个不等式在 \(j=2,3\) 等号成立，以乘上 \(j+1\ge3\) 归纳即可。将指数级数逐项上界，并用 \(\log(1+u)\le u\)，对 \(|\lambda|b<3\) 得

\[
 \log\mathbb E e^{\lambda Y}
 \le\frac{\lambda^2\mathbb EY^2}
           {2(1-|\lambda|b/3)}.
\]

令 \(W=\widehat\mu-\mu\)，独立性及缩放给出

\[
 \log\mathbb E e^{\lambda W}
 \le\frac{v\lambda^2}{2(1-c|\lambda|)},\qquad
 v=\frac1{n\rho},\quad c=\frac1{3n\rho}.
\]

取 \(q=\sqrt{2t/v}\)、\(\lambda=q/(1+cq)\)。
令 \(a=\sqrt{2vt}+ct\)，直接代入有

\[
 \lambda a-\frac{v\lambda^2}{2(1-c\lambda)}=t.
\]

Markov 不等式于是给出
\(\Pr(W\ge a)\le e^{-t}\)。对 \(-W\) 同理，故
\(\Pr(|W|\ge a)\le2e^{-t}\)。
对 \(KM\) 个估计 union bound，失败概率至多
\(2KM e^{-t}=\delta\)。

投影不增加到任意 \(\mu\in[0,1]\) 的距离，且两个 \([0,1]\) 数的差至多 1，故最终置信半径确为 \(\beta=\min\{1,a\}\)。这里 \(t/(3n\rho)\) 的常数来自上面的矩母函数代入；没有把另一个 Bernstein 尾界的近似反解混入证明。

### 证明 C：从同时估计到选择风险

在同一高概率事件上，

\[
 \mu_{k,\widehat m_k}
 \le\widetilde\mu_{k,\widehat m_k}+\beta_{k,\widehat m_k}
 \le\widetilde\mu_{k,m_k^*}+\beta_{k,\widehat m_k}
 \le\mu_{k,m_k^*}+\beta_{k,\widehat m_k}+\beta_{k,m_k^*}.
\]

每域风险差另有平凡上界 1，再按 \(p_k\) 加权即得定理。因为选择问题按冻结域可分离，逐项的 \(KM\) 个事件已同时控制全部 \(M^K\) 个这种有限路由组合；这不覆盖额外学习域划分或复杂隐藏路由器。

## 3. 截断最终均值，与截断重要性权重不同

上一节只投影最终均值，不改变 IPW 无偏性证明所用的原始估计。若另外把权重截断到预先固定的 \(C_{km}>0\)，定义

\[
 Z^C_m=\mathbf1\{A=m\}L(A)\min\{1/\pi_m(X),C_m\},
\]

则其期望为

\[
 \mu^C_m=\mathbb E[L(m)\min\{1,C_m\pi_m(X)\}],
\]
存在向下偏差
\[
 d^C_m=\mu_m-\mu^C_m
 =\mathbb E[L(m)(1-C_m\pi_m(X))_+]
 \le(1-C_m\rho_m)_+.
\]

同时 \(0\le Z^C_m\le C_m\)，且
\(\mathbb E[(Z^C_m)^2]\le C_m\mathbb E[Z^C_m]\le C_m\)。
复用上面的证明，改用 \(v=C_m/n\)、\(c=C_m/(3n)\)，可得相对真实风险的保守半径

\[
 \beta^C_{km}
 =\min\!\left\{1,\,
 \sqrt{\frac{2C_{km}t}{n_k}}+
 \frac{C_{km}t}{3n_k}+
 (1-C_{km}\rho_{km})_+\right\}.
\]

用这个半径替换 \(\beta\) 才能合法复用选择证明。省去偏差项会出错。若 \(C\ge1/\rho\)，实际没有截断，可直接使用上一节较紧的范围界。截断方案与阈值应在本批数据之前选定；事后从多个方案中挑选，需另做同时控制或使用独立数据。

明确的解析反例：两教师的真实损失恒为 \(1/5,9/10\)，选择概率为 \(9/10,1/10\)，权重统一截到 \(C=1\)。截断估计的期望为 \(9/50,9/100\)，从而在大样本下选择真实损失更高的第二位教师。全部概率都为正，错误来自未补偿的截断偏差。

## 4. 没有条件 positivity：无限日志也无法识别

令 \(K=1,M=2\)，上下文 \(X\in\{0,1\}\) 各以 \(1/2\) 出现。固定 logger 在 \(X=0\) 时只选教师 1，在 \(X=1\) 时只选教师 2。两位教师的**总体选择率均为 \(1/2\)**，但条件概率存在零。

构造两个世界：

| 上下文、实际选择 | 世界 W：\((L(1),L(2))\) | 世界 V：\((L(1),L(2))\) | 两世界可见损失 |
|---|---|---|---|
| \(X=0,A=1\) | \((1/2,1)\) | \((1/2,0)\) | \(1/2\) |
| \(X=1,A=2\) | \((0,1/2)\) | \((1,1/2)\) | \(1/2\) |

两世界每条可见记录，包括上下文、选择、所选真实概率 1 和观测损失，都有完全相同的分布。然而：

\[
 (\mu_1,\mu_2)_W=(1/4,3/4),\qquad
 (\mu_1,\mu_2)_V=(3/4,1/4).
\]

最优教师相反。任何仅依赖这些日志的算法，在两个世界选择教师 1 的概率都是同一个 \(q\)。其期望超额风险分别为
\((1-q)/2\) 和 \(q/2\)，至少一个不小于 \(1/4\)，对任意样本数都成立。

因此，更多用户、每位教师在日志里“都出现过”，或更好的回归器，都不能单靠这些可见记录消除这个不可识别性。需要额外的支持覆盖、可验证结构假设或新的反馈，不能把缺失的反事实填成已观测事实。

## 5. 成本与“综合教师长处”的条件

本界的关键量是 \(n_k\rho_{km}\)。均匀随机选择时 \(\rho=1/M\)；混合探索时可取 \(\rho=\gamma/M\)。每条 component 只观测一个教师，减少同一 component 上的教师调用数，但置信半径会承担覆盖稀有教师的代价。这不是比 full-information 免费获得同样信息。

采集成本至少包括

\[
 C_{\rm collect}
 =\sum_k n_k\,\mathbb E[
 c_{\rm context/log}
 +c_{\rm teacher}(A,X)
 +c_{\rm verify}(A,X,L(A))].
\]

若还调用用户原本选定的 agent，再额外做随机 shadow call，两部分调用都应计入。若探索结果会实际服务用户，还需单独衡量探索导致的任务质量和延迟成本。验证器、人工终局判断、环境执行和结果缺失处理也不是免费资源。shadow 输出若只用代理评分，就只能支持该代理损失的风险界。

令 \(R_{\rm global}^*=\min_m\sum_kp_k\mu_{km}\)，
\(\Delta=R_{\rm global}^*-R_{\rm oracle}\ge0\)。
受控部分反馈并不自动保证“综合长处”：仍需域间存在可利用的互补性，并且 \(\Delta>B_{\rm IPW}\) 才能由此界保证所选路由优于最佳单教师。

还可给出数据内可计算的充分条件。令
\(U=\sum_kp_k\max_m\beta_{km}\)，
\[
 \widehat\Delta
 =\min_m\sum_kp_k\widetilde\mu_{km}
  -\sum_kp_k\min_m\widetilde\mu_{km}.
\]
同一同时事件上，
\[
 R_{\rm global}^*-R(\widehat m)\ge\widehat\Delta-2U.
\]
证明只需分别以 \(U\) 控制最佳全局教师风险估计和已选路由风险估计。若要宣称净收益，右侧还必须大于单独证明的同单位费用上界；前期采集费用需要在明确的未来服务量上摊销，不能直接把货币金额与 \([0,1]\) 风险相加。

## 6. 对真实用户自然使用场景的含义

自然用户选择不自动提供已知 propensity：用户可能依据未记录的任务难度、个人经验或预期结果选择 agent。把“这次用户选了它”写成概率 1，或用模型拟合一个选择概率，并不能自动满足这里的真实随机分配、无偏性和 uniform positivity 条件。

普通使用日志仍可作为模仿学习数据，但这本身不能支持“已公平比较所有教师并选择出其长处”的风险保证。要用本补充的定理，需另行接入可记录真实概率的分配、满足支持覆盖的候选调用、同一评分协议、独立 component 的识别及固定批次合同，并验证未来同分布条件。

本补充没有证明上述机制已部署，也不覆盖未知/估计 propensity 的误差、反馈驱动的自适应采集、漂移教师、学出的域、序列决策的多步重要性比、foundation 表示学习或持续在线训练收敛。它补上的是一个有限统计合同中的 partial-feedback 缺口。

## 交付说明

- README.md：自包含证明、截断偏差与不可识别反例。
- CONTRACT.json：机器可读的范围、必须具备的前提与不予外推的结论。
- SOURCES.json：两篇已核对的原始论文及来源链接。
- DELIVERY_INVENTORY.json：交付文件身份。
- 本批没有实验结果文件。解析表格和等式不冒充实际运行记录。
