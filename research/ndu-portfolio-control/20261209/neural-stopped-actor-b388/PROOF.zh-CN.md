# 实际随机 STOP 树的递归 NDU 与 actor 首阶梯度

本文说明本目录实际神经接线的目标、无偏性所需前提，以及有限树目标与人口目标的差距。纯数学基础 `stopped/` 保持原封 `e2058a43e6b18e8a71094bce8ccbb5b909c25206fbae7a828b174b1aee97a8aa`；新增组件把该原组件的全部 3468 个精确世界映射到实际 adapter 使用的 dict 拓扑后，重新验证递归值、完整 actor score、整子树基线和归一叶法权重。组件无神经调用。

## 1. 目标及真实信息集

输入为原完整有限公共人口的固定三个 mask 输入。模型由相同 `hepta-17-32` 祖先导入，所有生成器、编码器、发射头、critic 及缓冲值固定；本资格只请求原四个 actor 参数块的偏导，不更新任何参数。原 forward 必须保留 59 个 `requires_grad` 块，这是父数值合同的要求，不能据此声称本资格计算或优化了全网梯度。

actor 在动作抽取前消费原 `live_state` 特征、完整已执行离散行动历史、公开 VERIFY 结果、整数预算和合法 mask。它不读取本路径未来噪声、终端发射、另一条研究分支、私有目标或全 Q。编码、转移、VERIFY、STOP、真实四模态 codec 均执行封存父 API。每条真实服务路径的预算是 190 credits；研究用的多分支树计算量另计，每个共享前缀只计一次实际转移。

在 active 决策节点 d，偏好系数在抽动作前固定：

\[
c_d=1/16,\quad \beta_d=1,\quad f_d(z)=\frac{z}{\beta_d+c_dz}.
\]

所选择动作包含随机 STOP。停止动作及其实际终端发射处在当前节点的条件均值内部。STOP 之后是吸收状态，偏好为 identity `c=0,beta=1`；不补未来收入，也不生成虚假后续节点。第 3 个 nonSTOP 决策后执行父 API 的强制 STOP；这不是额外随机 actor 行，也不增加偏好时钟。

完整交付 Y 的终端逆值为

\[
g_x(Y)=\sum_{t\in Q(\cdot\mid x)}\frac{Q(t\mid x)}{1+k_{\rm native,joint}(Y,t)}\in[1/2,1].
\]

这里 Y 是实际交付并重新读取的图像、声音、视频和实际采样文本；没有把期望文本头或平滑 proxy 当成实际交付值。全 Q 只在一个 case 的所有真实叶已交付后读取。数据构造器验证整个数据目录的全部字节，不等于操作系统阻止研究进程访问目标；本目录声明的是数据流合同，不虚构 OS 隔离。

人口逆 NDU 满足 active 节点的

\[
W_d(s)=f_d\{\mathbb E[Z_{d+1}\mid s]\},\qquad
Z_{d+1}=\begin{cases}g_x(Y),&\text{本动作 STOP 或到达终端},\\W_{d+1}(S'),&\text{继续}.\end{cases}
\]

NDU 为 `U=1/W`。固定正收入是本次明确的资格偏好选择，尚未证明它奖励有用计算；它也不同于另一个“固定三时钟、数值拒绝后吸收”的候选 law，不能未经重新定义互换。

## 2. 有限树目标不是人口梯度

本资格在三个 active 深度采用 `n=(4,2,2)` 个独立子创新，遇到实际 STOP 就吸收。每个 active 节点对实际完整孩子的递归值取均值，再施加 f。设完整随机树为 T，有限实现值为 `F(T)`，本次首阶目标为

\[
J_{4,2,2}(\psi)=\mathbb E_\psi F(T).
\]

随机行动改变实际拓扑及叶数，不能在看到 STOP 后补齐固定最大树再称为同一目标。人口 W 把每一层的精确条件期望放在 f 内，有限 J 把随机子树均值放在 f 内后再取总期望；两者一般不同。原精确组件明确保留 `grad J != grad W` 的反例。

实际数值实现另须区分 `J64`：终端使用原生全 Q 核的 outward Q64 区间中点，再以 binary64 执行谐和递归。score 的实际系数来自这个数值实现，逐 case 检查其 primal 距完整根外包区间不超过 `1e-12`。理想首阶恒等式针对相应理想 law 的有限目标；小值误差和直接 logit 偏导门不能推出 exact finite J 的统一梯度误差界，更不能推出人口 W 梯度相等。值证书始终使用整个 outward 端点，而不使用中点代替真值，因此保留自己的区间方向与覆盖前提。

在本 profile 中，active 根的值界是 `[16/35,16/17]`。因为早停叶保留原 g，后继孩子的上界应当包含 1，不能仅使用下一 active 节点的 `16/17` 上界。

令末端孩子下界 `m_3=1/2`，倒推

\[
m_d=\min(1/2,f_d(m_{d+1})),\quad
L_d=\frac{\beta_d}{(\beta_d+c_dm_{d+1})^2},\quad
A_d=\frac{\beta_dc_d}{(\beta_d+c_dm_{d+1})^3}.
\]

`A_d` 是二阶导数绝对值上界的一半。由单调性、凹性、条件独立孩子均值的方差界，有

\[
0\le W_d-\mathbb E\widehat W_d\le B_d,
\qquad B_3=0,\qquad
B_d=L_dB_{d+1}+\frac{A_d(1-m_{d+1})^2}{4n_d}.
\]

本次真实停止 profile 的精确根界为

\[
B_0=1584923/362208000\approx0.0043757.
\]

该界对立即 STOP 的孩子偏差取零、对继续孩子使用下一层的统一界，因此仍覆盖状态与拓扑由随机行动决定的情况。它是假设同一完整 law 可定义、期望存在后的值界；它本身不保证梯度接近，也不把一次通过资格的浮点程序提升为全域可定义的 law。

每个固定输入保留 8 个完整独立 PRIMARY 树。采用预定一次查看的 Hoeffding 界，每输入 alpha 为 `1/60`，三输入联合为 `1/20`；先对有限 J 的均值取区间，只将 B 加到人口 W 上端，再反转端点得到 U。两个强制 control 以及旧 stream parity 都不进入这 8 根人口。它不是模型改进的 fresh OS 确认检验。

## 3. 完整实际 actor score

固定生成器后，在给定实际离散行动历史时，转移与终端发射 law 不依赖 actor 参数 ψ。树的 likelihood 对 ψ 的变化只来自每个实际唯一 actor 事件的被选动作概率。令 E(T) 为实际存在的 actor 事件，包含被采样的 STOP，排除强制 STOP，则

\[
\nabla_\psi J=\mathbb E\left[F(T)\sum_{e\in E(T)}\nabla_\psi\log\pi_\psi(A_e\mid\mathcal F_e)\right].
\]

一个实际共享前缀的事件只计一次，不能按后代叶数重复。合法 mask 由原离散历史、整数预算、freshness、有限 horizon 决定；它不通过另一个学习阈值改变动作支撑。全部合法动作参与 log-softmax 归一化，不能只保留被选 logit。硬动作不做未经定义的路径导数。

成立条件包括理想条件创新 law、可微归一化 actor 概率、固定动作支撑、可交换导数及期望、完整实际生成 law。有限 PRNG 的分段常数程序导数与理想 categorical score 不是同一对象。当前源不忽略这些边界，也不把原 v5 的数值拒绝自动替换成新 failure payoff。

## 4. 整个受影响孩子的条件基线

对事件 e，将其选中孩子的整个子树换成一个固定包络中点，再从剩余树重算完整根值 B_e。替换发生在读取孩子的 status、后继偏好、任何后代值之前，所以不读取本动作、它产生的状态、后续拓扑或交付噪声。

在给定事件之前的完整前缀及其他独立分支后，事件存在可测，B_e 对本孩子的整个创新独立。由条件归一化得

\[
\mathbb E[B_e\nabla\log\pi(A_e\mid\mathcal F_e)]=0.
\]

因此把每个 F 系数换成 `F-B_e` 保持上述有限 J 的理想首阶期望。对完整树逐事件使用不同条件基线合法；相反，读取本孩子的终端值、只移除其叶而保留受本动作影响的后继偏好，不享有这个结论。

实际 Torch surrogate 保持原生 F 的数值完全不变，只加入

`stop_gradient(F-B_e) * (log_probability - stop_gradient(log_probability))`。

每个实际 actor logit 行的直接偏导必须与 `(F-B_e)*(onehot-selected_probability)` 一致，完整四参数块及所有实际 logit 偏导均保留，门限为 `1e-10`。这里没有 Gaussian media CV；冻结生成器后，先前全生成器的 Gaussian 方差收益不能迁移成 actor 组的同等收益。

## 5. 停止树的交付 law、proper risk 与目标 guard

对每条实际叶，使用沿访问过的 active 节点的 `1/n_d` 连乘权重。每个节点孩子权重和为 1，故整个树叶质量为 1；STOP 不继续除以后续不存在的分支数。条件塔表明此加权随机测度的期望等于原单路径输出 law。随机叶数的平权平均一般有 length bias；3468 个映射世界保留这个反例。

四个第一层孩子分别产生归一随机测度 `mu_hat_i`。给定固定输入，四个完整子树相互独立，虽同一子树内叶共享随机前缀。完整 proper risk 统计量为

\[
\widehat R=\frac1{6}\sum_{i<j}\langle\widehat\mu_i,\widehat\mu_j\rangle
-\frac12\sum_i\langle\widehat\mu_i,\mu_Q\rangle+\|\mu_Q\|^2.
\]

只使用不同首簇之间 PP；保留完整 PQ 和 QQ。核非负、PSD 且对角不超过 1 时，各测度对应的特征向量范数不超过 1，同样给出 `U4 in [-1/4,2]`。81 个完整随机测度世界精确验证实际共享的 coefficient helper，以及删掉 QQ 会改变总体目标的反例。该风险只是本资格的实际交付诊断，不被塞进当前 NDU actor loss 后仍声称目标未变。

原 full_targets 要求四条独立完整交付。新 adapter 在四个不同首簇中分别固定沿 child0 直到 STOP，保证每条遵从原单路径 law，且四条条件独立。它先完成所有真实叶，再向父 guard 传入这四条回执；不选择叶数最多、值最好或最先成功的路径。三条 parity 只比较原路径，不读取 Q。

## 6. 完整人口和执行边界

24 个 PRIMARY 树各计算 raw/centered 两个四块 actor 梯度，共 48 向量。另有 3 个 branching111 候选和 3 条同 seed 原完整路径参考，以及两个强制最大树和立即 STOP control。总计 29 个候选树、32 次 encoder；完整输出介于 122 与 410，core 介于 28 与 718，实际 actor draw 介于 102 与 690，媒体数始终是完整输出数的四倍。强制 control 从不当作随机 actor law 梯度样本。

全部实际路径预算最高 190；本次可行行动路径实际最高 185。分叉研究的总实际 tariff 范围为 8150 至 51590，另报告真实 wall/CPU。失败保留已发行 case、状态、原生 packets、操作日志和完整已完成前缀；不补 seed，不把失败替成祖先或新 failure atom，不对成功子集签发完整资格。

本资格若成功，只闭合这个明确停止 profile 的实际第一梯度接口及有限样本方差/值证据。训练、相对强固定策略的动态收益、全网络联合优化、自然数据泛化、全局最优 portfolio、数值拒绝的 totality 都不由本资格自动闭合。
