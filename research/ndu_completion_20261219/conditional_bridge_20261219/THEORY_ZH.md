# 公开边界条件下的 forward 生成：条件桥、误差与 NDU 参数训练

2026-12-19。本补充接续当前 `ascii_mask_decoder/PROOF_ZH.md` 第 5 节明确保留的缺口：局部合法 token 过滤保证格式与终止，却通常没有实现原始生成模型在“完整输出合法”事件下的条件分布。既有 `continuation_theory` 已包含有限 Bellman、动作量化、成本加权改善恒等式与 Merton Hamiltonian；本文不把这些既有结论再次记为新增。

本轮研究对象是有界有限生成模型及二阶 ASCII 字符模型。条件桥是已有概率构造，本文补充其在当前公开 mask、实际生成分布与全局 NDU 梯度中的具体接口，不主张该构造首创。实验支持范围由同目录冻结计划和实际结果决定；字符正确率不等于自然语言语义正确率。

## 1. 公开约束事件、完整状态与基准生成律

给定公开输入 \(x\)，固定有限词表、最多 \(H\) 步的基准自回归生成律 \(P_\theta(\cdot\mid x)\)。令 \(E_x\) 是只由公开输入及生成输出决定的完整可行事件。对于当前任务，它表示输出恰好满足给定 ASCII mask 的位置、已知字节、允许字母表与终止约定。参考 caption 的未知字节不参与 \(E_x\)。

记前缀为 \(y_{<t}\)，基准下一步分布为 \(p_\theta(a\mid x,y_{<t})\)，并定义

\[
h_\theta(x,y_{<t})=P_\theta(E_x\mid x,y_{<t}).
\tag{C1}
\]

若基准使用 EOS，事件须同时明确接受 EOS 的位置、最迟停止步数和提前终止的处理。若基准是恰好生成 \(n\) 个字符的有限长度模型，则其空间是 \(\mathcal A^n\)，不含随机 EOS；两种基准不能混用。长度达到要求后强制 EOS 会改变带随机 EOS 的原基准，应将该改变写进定义或计入事件。

对于一般语言模型，FSA 的字节位置不足以决定 (C1)：相同位置的不同 token 前缀可以有不同的未来分布。缓存必须绑定模型版本、完整生成状态、公开 mask 与剩余预算。只有在基准已知是有限阶 Markov 模型时，才可证明用“位置 + 所需后缀”代替完整前缀；本轮二阶模型使用前两个字符及位置。若 token 序列有不同分词却解码成相同字节，仍先在 token 路径上计算概率，随后才把同一字节输出的路径质量相加。

## 2. 有限条件桥及它实际最优化的对象

在接受终点设 \(h=1\)，拒绝终点设 \(h=0\)。有限树上反向递推

\[
h_\theta(x,y)=\sum_a p_\theta(a\mid x,y)h_\theta(x,ya).
\tag{C2}
\]

当 \(h_\theta(x,y)>0\) 时定义桥接分布

\[
q_\theta(a\mid x,y)=
\frac{p_\theta(a\mid x,y)h_\theta(x,ya)}{h_\theta(x,y)}.
\tag{C3}
\]

**命题 C1（完整条件生成律）。** 若 \(P_\theta(E_x\mid x)>0\)，按 (C3) 生成的完整路径律严格为 \(Q_\theta=P_\theta(\cdot\mid x,E_x)\)。

证明：式 (C2) 保证每步归一化。沿完整路径相乘，所有相邻的 \(h\) 因子消去，得到

\[
Q_\theta(y\mid x)=
\prod_t p_\theta(y_t\mid x,y_{<t})
\frac{\mathbf1_{E_x}(y)}{h_\theta(x,\varnothing)}.
\tag{C4}
\]

右侧就是条件概率。\(h=0\) 的后继不被选择，因此终点必属于 \(E_x\)。若根的 \(h=0\)，条件律未定义，应返回不可行，不能用均匀分布或任意字符串冒充该条件律。

**命题 C2（最小分布偏移）。** 对任意支持在 \(E_x\) 内且对 \(P_\theta\) 绝对连续的分布 \(Q\)，

\[
D_{KL}(Q\Vert P_\theta)
=D_{KL}(Q\Vert P_\theta(\cdot\mid E_x))
-\log P_\theta(E_x).
\tag{C5}
\]

证明：在 \(E_x\) 上代入 \(P_\theta(y\mid E_x)=P_\theta(y)/P_\theta(E_x)\)，对 \(Q\) 积分。KL 非负性给出唯一最小者 \(P_\theta(\cdot\mid E_x)\)，在零质量路径上按通常约定处理。

因此条件桥保留的是基准模型在公开约束内的相对完整路径概率。它没有使用任务回报来选择 NDU 最优分布。即使给回报加指数权重构造另一种倾斜分布，也必须另行说明所优化的目标，不能直接把 Gibbs 倾斜等同于无正则的熵风险最优控制。

## 3. 局部过滤的差异与可核验反例

设结构上可完成且具有正基准概率的下一步集合为 \(K(y)\)。仅局部过滤得到

\[
q_{local}(a\mid y)=
\frac{p_\theta(a\mid y)\mathbf1_{K(y)}(a)}{\sum_{b\in K(y)}p_\theta(b\mid y)}.
\tag{C6}
\]

在同一有效支持上，(C3) 与 (C6) 相等，当且仅当所有 \(p_\theta(a\mid y)>0\) 的合法后继具有相同 \(h_\theta(ya)\)。证明直接比较二者除以 \(p_\theta(a\mid y)\) 后的比值。只有一个有效后继时自然相等；“可达”为真并不表示这些未来概率相等。

两步反例：根选择 A 或 B 的概率各为 \(1/2\)。A 后合法完成概率为 \(9/10\)，B 后为 \(1/10\)；其余结果非法。两个根动作均可完成。整体合法概率为 \(1/2\)，条件桥的两条合法路径概率为 \((9/10,1/10)\)，局部过滤为 \((1/2,1/2)\)，总变差恰为 \(2/5\)。

若合法 A 路径回报 1、B 路径回报 0，条件桥比局部过滤有更高的固定正风险系数熵 CE；交换这两个回报后顺序反转。两种情况均保持同一个合法集合与同一个基准生成律。这同时证明合法性、条件分布正确性和 NDU 最优性是三个不同性质。

## 4. 近似未来完成概率的动作与路径误差

使用近似 \(\widehat h\) 时，运行时应定义

\[
\widehat q(a\mid y)=
\frac{p_\theta(a\mid y)\widehat h(ya)}
{\sum_b p_\theta(b\mid y)\widehat h(yb)}.
\tag{C7}
\]

不要直接除以一个独立预测的 \(\widehat h(y)\)：神经预测未必满足 (C2)，可能导致概率和不为 1。硬约束中不可能完成的后继仍须具有零权重；有效后继的估计须正且有限。若运行时还作 top-k、top-p 或温度变换，应重新定义基准或记录其额外分布变化。

**命题 C3（后继对数误差的振幅界）。** 固定有效前缀，令

\[
r_a=\widehat h(ya)/h(ya),\qquad
\omega=\max_a\log r_a-\min_a\log r_a.
\]

若所有有效后继的比值正且有限，则

\[
\operatorname{TV}(\widehat q,q)
\le\tanh(\omega/4).
\tag{C8}
\]

特别地，若 \(|\log\widehat h-\log h|\le\epsilon\)，则 TV 不超过 \(\tanh(\epsilon/2)\)。共同乘上一个正数不改变 \(\widehat q\)，因此振幅比绝对标度误差更贴近执行。

证明：在精确动作律 \(q\) 下，\(\widehat q/q=r/\mu\)，其中 \(\mu=E_qr\)。设 \(a\le r\le b\)。固定均值 \(\mu\) 时，凸函数 \((r-\mu)_+\) 的期望不超过端点分布给出的值，故

\[
\operatorname{TV}(\widehat q,q)
=\frac{E_q(r-\mu)_+}{\mu}
\le\frac{(b-\mu)(\mu-a)}{(b-a)\mu}.
\]

右侧对 \(\mu\in[a,b]\) 在 \(\mu=\sqrt{ab}\) 处取最大，最大值为
\((\sqrt b-\sqrt a)/(\sqrt b+\sqrt a)=\tanh(\log(b/a)/4)\)。当 \(a=b\) 时两分布相同，按连续延拓取 0。

该界可以达到：令精确下一步概率为 \((2/3,1/3)\)，精确后继 \(h=(1/4,1/4)\)，近似后继 \(\widehat h=(1/8,1/2)\)。归一化后 \(\widehat q=(1/3,2/3)\)，实际 TV 与 (C8) 都为 \(1/3\)。

若只知道后继绝对误差 \(|\widehat h-h|\le\epsilon\)，且保留正确零支持，归一化权重的三角不等式给出较粗的

\[
\operatorname{TV}(\widehat q,q)\le\min\{1,\epsilon/h(y)\}.
\tag{C9}
\]

这里 \(h(y)=\sum_a p(a\mid y)h(ya)\)。当合法完成很稀有时，平均绝对拟合误差很小也不足以保证生成律接近。

若每个相同公开前缀上的动作误差统一不超过 \(\delta_t\)，既有最大耦合证明给出完整路径误差

\[
\Delta\le1-\prod_{t=0}^{H-1}(1-\delta_t).
\tag{C10}
\]

对同一完整回报 \(R\in[L,U]\)、固定 \(\rho>0\)，既有熵 CE 连续性界于是给出

\[
|CE_{\widehat Q}(R)-CE_Q(R)|
\le\rho^{-1}\log\{1+\Delta(e^{\rho(U-L)}-1)\}.
\tag{C11}
\]

若动作还被整数化，先用三角不等式将桥接误差与取整 TV 相加并截到 1，再代入 (C10)。不能无条件把两项动作误差的成功概率相乘。计算 \(\widehat h\) 的真实额外费用必须进入成本；相同回报的分布界不会自动支付新增推理费用。有限模型已知的统一误差可用于此界，留出均方误差并不是该前提。

## 5. 条件生成器的 NDU 训练必须包含两个配分函数

固定公开任务 \(i\)，设 \(E_i\) 固定且不依赖参数，基准条件密度为 \(P_\theta(y\mid x_i)\)，实际部署生成律为 \(Q_{\theta,i}=P_\theta(\cdot\mid x_i,E_i)\)。定义

\[
H_i(\theta)=\sum_{y\in E_i}P_\theta(y\mid x_i),\qquad
Z_i(\theta)=\sum_{y\in E_i}P_\theta(y\mid x_i)e^{-\rho R_i(y,\theta)},
\]

\[
M_i(\theta)=Z_i/H_i,
\qquad J_i(\theta)=-\rho^{-1}\log M_i.
\tag{C12}
\]

在共同正支持、\(H_i>0\)、密度与回报可微并可交换微分求和的条件下，令
\(s_i(y)=\nabla_\theta\log P_\theta(y\mid x_i)\)，
\(\widetilde Q_i(y)=P_\theta(y\mid x_i)\mathbf1_{E_i}e^{-\rho R_i(y)}/Z_i\)，则

\[
\nabla J_i
=E_{\widetilde Q_i}[\nabla R_i]
-\rho^{-1}\left(E_{\widetilde Q_i}s_i-E_{Q_i}s_i\right).
\tag{C13}
\]

证明：对 \(J_i=-\log Z_i/\rho+\log H_i/\rho\) 求导，再分别将两个配分函数的导数写为其归一化分布下的期望。

第二个分布的 score 期望来自合法性归一化，不能遗漏。若 \(R_i\equiv c\) 是参数无关常数，则两种分布完全相同，梯度恰为 0。省略 \(+E_{Q_i}s_i/\rho\) 会给出非零伪梯度，将提高基准合法概率与改善条件输出混为一谈。若目标确实希望奖励合法概率，应显式添加对应项并单独报告。

对固定输入混合权重 \(\mu_i>0\)、\(\sum_i\mu_i=1\)，全局目标为

\[
J_{global}=-\rho^{-1}\log\sum_i\mu_iM_i,
\quad \omega_i=\frac{\mu_iM_i}{\sum_j\mu_jM_j}.
\tag{C14}
\]

最小化 \(\mathcal L=-J_{global}\) 的梯度为

\[
\nabla\mathcal L=\sum_i\omega_i
\left\{\rho^{-1}(\nabla\log Z_i-\nabla\log H_i)\right\}.
\tag{C15}
\]

这里 \(\nabla\log Z_i\) 已包含回报的直接参数导数。均匀平均每个输入的 CE 梯度对应另一目标，不能代替 (C15)。本轮字符准确率回报由固定目标及生成字节决定，在固定路径坐标下没有显式参数导数。

训练标签只在训练配分函数 \(Z_i\) 的回报项中使用。实际推理必须使用目标无关的 \(H_i\) 条件桥，不能用风险倾斜的 \(Z_i\) 反向消息生成测试答案。测试时另行计算 \(Z_i\) 是评分运算，必须与生成接口分离。

## 6. 二阶 ASCII 模型的可实现占用梯度

设每个上下文 \(c\) 是前两个字符或显式起始符，下一字符概率为

\[
p_\theta(a\mid c)=\frac{e^{\theta_{ca}}}{\sum_b e^{\theta_{cb}}}.
\]

对长度固定的字符串 \(y\)，记转移次数为 \(N_{ca}(y)\)、上下文次数为 \(N_c(y)=\sum_aN_{ca}(y)\)。则

\[
\frac{\partial\log P_\theta(y)}{\partial\theta_{ca}}
=N_{ca}(y)-p_\theta(a\mid c)N_c(y).
\tag{C16}
\]

在配分函数对应的完整路径律 \(\nu\) 下取期望，即得到

\[
\frac{\partial\log Z_\nu}{\partial\theta_{ca}}
=E_\nu N_{ca}-p_\theta(a\mid c)E_\nu N_c,
\tag{C17}
\]

其中权重不能另有未计入的显式参数依赖。本轮固定字符准确率满足这一条件。代入 (C15)，得到两套条件占用之差：

\[
\frac{\partial\mathcal L}{\partial\theta_{ca}}
=\rho^{-1}\sum_i\omega_i\left[
E_{\widetilde Q_i}N_{ca}-E_{Q_i}N_{ca}
-p_\theta(a\mid c)(E_{\widetilde Q_i}N_c-E_{Q_i}N_c)
\right].
\tag{C18}
\]

只相减字符转移计数而遗漏最后的行归一化项，会改变目标梯度。即使所有轨迹长度相同，各上下文的访问次数仍会随路径改变，故该项一般不为零。

设第 \(j\) 个位置的合法字符集合为 \(K_{ij}\)。公开已知位置只有一个合法字符，未知位置使用预定字母表。对准确率
\(A_i(y)=m_i^{-1}\sum_{j\in U_i}\mathbf1\{y_j=y^*_{ij}\}\)，风险权重分解为逐位置的
\(\exp[-\rho\mathbf1\{j\in U_i,y_j=y^*_{ij}\}/m_i]\)。因此 \(H_i\) 与 \(Z_i\) 都可在“位置 + 二字符上下文”的有限状态图上用 forward/backward 动态规划计算，并求条件占用。若 \(m_i=0\)，须明确固定回报约定，不能除以 0。

本轮实现将没有未知位置的任务的准确率回报约定为 0；这时合法集合只含固定输出，NDU 对模型的梯度为 0。实际自然 caption 比较须另核对是否存在这类任务。这个记账约定不把完整已知输入视为语义失败。

本模型只因有限阶结构及可加回报而可合并状态。它不是将相同 FSA 位置的任意神经前缀合并的依据。计算应使用 logsumexp 或经过检查的缩放；理论递推精确不表示浮点实现没有舍入误差。

未按长度归一化的条件 NLL 为

\[
\mathcal L_{NLL}=-\sum_i\mu_i\left[\log P_\theta(y_i^*\mid x_i)-\log H_i\right].
\tag{C19}
\]

当目标满足公开 mask 时，它是实际条件生成律的负对数似然。本轮 `bridge.py` 实际对每个输入的括号项再除以 \(\max(m_i,1)\)，使用按未知字符数归一化的条件 NLL。这一约定会改变不同长度任务之间的训练权重，须如实保留，不能把实现结果说成未经归一化的 (C19)。相比未条件化 NLL，这个对照控制了边界归一化的影响。NDU 与 NLL 的预定训练步数、参数初始化、模型容量、公开输入和最终评估应一致；NDU 每步多出的动态规划计算成本仍要如实报告。

## 7. 推理分布、MAP 与任务质量的分开报告

(C3) 规定的是采样律。求 MAP 则在合法路径上最大化 \(P_\theta(y)\)，可用相应的 max-product/Viterbi 递推；因为 \(H_i\) 对固定输入是常数，它也是条件律的 MAP。使用 MAP 输出会改变实际部署分布，不能把采样律的 NDU 分数当作确定 MAP 的 NDU 分数。

应分别报告精确条件分布的预期缺失字符准确率与熵 CE、冻结随机种子的真实采样输出、MAP 的缺失字符准确率与整句正确率、公开边界有效性以及计算耗用。采样命中整句的期望概率可直接按 \(Q_\theta(y_i^*)\) 计算；一个具体样本是否整句命中是另一个观测。

本模型的成功最多表明：公开初值和边界进入一个实际生成分布，参数更新确实改变该分布，而且对应 NDU 梯度可以独立核验。它尚未提供可训练神经 encoder、音频/图像/视频生成器、跨模态语义、动态算力 portfolio 或原始 NDU 偏好形成的证据。它为这些接口提供可审计的训练基线，而不代替这些目标。

## 8. 核验要点与已有文献

关键数学与功能核验应包括：有限小例全路径枚举与两套动态规划配分函数一致；(C18) 与中心有限差分一致；事件全合法时 \(H=1\) 且其梯度为 0；事件内固定常数回报时 NDU 梯度为 0；局部过滤反例的路径 TV 为 \(2/5\)；(C8) 的双分支例达到 \(1/3\)；推理接口只收到公开 mask 与模型，不收到未知目标。

这些检查不构成未知自然数据上的泛化保证。已经用于早期结果解释的旧 cohort 可以再次用于开发比较，但不能重新命名为从未使用过的独立最终测试集。自然语义改进应另外设置固定语义指标与新样本。

已核验的相关正式发表文献：

- Zhang, Dang, Peng and Van den Broeck (2023), *Tractable Control for Autoregressive Language Generation*, ICML, PMLR 202:40932–40945：<https://proceedings.mlr.press/v202/zhang23g.html>。其 GeLaTo 采用可处理约束条件概率的概率模型指导自回归语言生成，说明未来约束概率是现有研究对象。本文没有把一般神经语言模型的未来条件概率当作已可高效精确计算。
- Zhang, Kung, Yoshida, Van den Broeck and Peng (2024), *Adaptable Logical Control for Large Language Models*, NeurIPS 37：<https://proceedings.neurips.cc/paper_files/paper/2024/hash/d15c16cf5619a2b1606da5fc88e3f1a9-Abstract-Conference.html>。Ctrl-G 将 HMM 与 DFA 约束连接到语言模型，是后续近似 \(h\) 与约束执行比较应覆盖的正式基线。满足逻辑约束本身仍不等于本项目的全局效用最优。

上述文献用于定位已有方法；(C8)、两个配分函数梯度及有限阶实现是针对当前接口写出的显式推导和核验目标。是否在本轮实际实现与通过检查，以代码和执行结果为准。
