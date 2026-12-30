# 联合输出配置的采样、求解与动态策略误差

状态：SOURCE ONLY。本文补充已审阅的 output_allocation_semantics_source_v1/THEORY_SOURCE_ONLY_V2_ZH.md（SHA256 38ce7b2e11cbdc4420a1303b25c08f78a46431b26233229e430138ca71e8687a）。既有动作随机化、联合份额凹性与 KKT 结论不重复修改。新增内容是从真实共同样本、有限优化精度和标量根误差到 NDU 策略损失的明确连接。没有执行新采样、数值求根、模型、训练或质量实验。

## 1. 固定局部问题与可实现性

固定当前完整信息状态、模型与目标版本、步长 Δ>0，以及 ρ>λ≥0、β≥0。定义
\[
H_\Delta(u)=(1+\Delta\rho)u+\Delta\lambda\log\cosh u,\qquad
g_\Delta=H_\Delta^{-1},\qquad
C_\Delta=\frac1{1+\Delta(\rho-\lambda)}.
\]
因为 \(H'_\Delta(u)\ge1+\Delta(\rho-\lambda)>0\)，且 H 的两端极限分别为正负无穷，g 在实数上存在、严格递增，并满足
\[
|g_\Delta(z)-g_\Delta(z')|\le C_\Delta|z-z'|. \tag{1}
\]

非空紧凸可行集 A 内的每个配置 a 必须能由实际执行层实现。共同场景下的继续值声明为
\[
Y(a)=q_0+a^\top R,
\]
其中 q0 是确定性共同基值，R 是同一条件联合分布上的贡献向量。此形式可包含原稿的 q0=0、simplex 配置，也可包含带完成约束的非负增量份额。保留共同基值是为了避免把每个模态的整项任务价值重复相加；它不能改变未完成任务的原评价。

令 \(\mu=\mathbb E R\)、\(\Sigma=\operatorname{Cov}(R)\)。资源费用折算为在 H 的输入单位中计量的连续凸函数 c(a)，例如 \(c(a)=\Delta c_{\rm rate}(a)\)，固定 rate 常量 r0。预像目标与 NDU 为
\[
F(a)=q_0+\mu^\top a+\Delta r_0-c(a)
-\beta\Delta\left(\sqrt{1+a^\top\Sigma a/\Delta}-1\right),\qquad
U(a)=g_\Delta(F(a)). \tag{2}
\]
所有实际配置还须满足原 NDU 不变域、硬预算及 rate 条件。本文误差界不负责从有限样本推断逐路径硬可行性。后文的数据估计不允许改变 A、模型版本、真实执行语义或费用口径。

若控制改变实际分布、结束时间或非线性继续值，使 \(V_{t+1}(S'(a,\xi))\) 不具备此仿射实现，就需要另行提供一致模型误差界，或使用原一般动作 NDU 求解。把这种结构误差填零没有依据。

## 2. 凸费用下的有限求解误差

当 c 为可微凸函数时，(2) 的 F 连续、凹，并在 A 上取得最优值。原稿的协方差 Hessian 证明直接加上 \(-\nabla^2c\) 即得二阶版本。记
\[
s(a)=\sqrt{1+a^\top\Sigma a/\Delta},\qquad
\nabla F(a)=\mu-\nabla c(a)-\frac{\beta\Sigma a}{s(a)}.
\]
这里没有要求 \(g_\Delta\circ F\) 凹；配置最优点由 g 的严格单调性保持。

对任意可行 a，定义可计算的一阶差距
\[
G(a)=\max_{z\in A}\nabla F(a)^\top(z-a). \tag{3}
\]
由凹函数切平面上界，
\[
0\le F^*-F(a)\le G(a),\qquad
0\le U^*-U(a)\le C_\Delta G(a). \tag{4}
\]
这也是 Frank–Wolfe/conditional-gradient 的标准一阶停止量，见 Jaggi (2013) 第2节；这里按最大化 F 的符号写出直接证明。

### 近似梯度和近似线性子问题

选定一对对偶范数 \(\|\cdot\|\)、\(\|\cdot\|_*\)，令 \(D=\sup_{z,a\in A}\|z-a\|\)。若实际使用向量 d，具有已建立的
\[
\|d-\nabla F(a)\|_*\le\varepsilon_g,
\]
并返回可行点 z0 及线性子问题上界
\[
\max_{z\in A}d^\top z-d^\top z_0\le\varepsilon_{\rm LMO},
\]
同时报告 \(\ell\ge d^\top(z_0-a)\)，则
\[
F^*-F(a)\le G(a)\le
\ell+\varepsilon_{\rm LMO}+D\varepsilon_g. \tag{5}
\]
证明：把每个 \(\nabla F(a)^\top(z-a)\) 分成 d 项与误差项；前者由 LMO 上界控制，后者由 Hölder 不等式至多为 \(D\varepsilon_g\)，最后取最大值。可将右侧与零取最大。

这里的 ℓ 必须是包含点积舍入误差的上界；普通 float 点积和未经验证的梯度差不能自动承担上界含义。simplex 的 l1 直径至多2，此时梯度使用 linf 误差。带耦合预算的 A 通常需要相应线性规划；简单选一个最大梯度坐标未必可行，更未必解出该 LMO。

若 c 的梯度在 A 上具有欧氏 Lipschitz 常数 Lc，则 F 的梯度常数可取 \(L_c+\beta\|\Sigma\|_{\rm op}\)。原因是风险惩罚 Hessian 半正定且不超过 \(\beta\Sigma\)。因此标准精确 Frank–Wolfe 的曲率可用
\[
C_F\le (L_c+\beta\|\Sigma\|_{\rm op})D_2^2
\]
控制。该表达给出迭代复杂度的条件性依据；实际验收优先记录真实最终(3)/(5)、实际 LMO 次数、时间和全部执行成本，不把理论迭代数当成实际耗时。

## 3. 均值和协方差误差如何进入 NDU

令真实与估计目标 F、Fhat 共用同一个 A、Δ、ρ、λ、β。允许确定基值和费用另有一致误差 \(\varepsilon_0,\varepsilon_c\)。如果
\[
\sup_{a\in A}|a^\top(\widehat\mu-\mu)|\le\varepsilon_\mu,\qquad
\sup_{a\in A}|a^\top(\widehat\Sigma-\Sigma)a|\le\varepsilon_v,
\]
且两个协方差均半正定，则
\[
\sup_{a\in A}|\widehat F(a)-F(a)|
\le\varepsilon:=\varepsilon_0+\varepsilon_\mu+\varepsilon_c+
\frac{\beta}{2}\varepsilon_v. \tag{6}
\]
证明使用 \(v\ge0\) 上函数
\[
p(v)=\beta\Delta(\sqrt{1+v/\Delta}-1)
\]
的导数 \(p'(v)=\beta/[2\sqrt{1+v/\Delta}]\le\beta/2\)，再用三角不等式。若误差以 rate 单位给出，则 \(\varepsilon_c=\Delta\varepsilon_{\rm rate}\)。

例如 \(\|a\|_2\le L_2\)、均值欧氏误差至多 e1、协方差算子范数误差至多 e2 时，可取 \(\varepsilon_\mu=L_2e_1,\varepsilon_v=L_2^2e_2\)。这与下节的逐元素、有界共同样本版本是不同的可选误差输入，不可把两者重复相加。

若可行 ahat 对估计目标具有
\[
\max_{a\in A}\widehat F(a)-\widehat F(\widehat a)\le\eta,
\]
则真实局部配置损失满足
\[
0\le \max_{a\in A}U(a)-U(\widehat a)
\le C_\Delta(2\varepsilon+\eta). \tag{7}
\]
证明：真实最优点 a* 与 ahat 两处各付一次(6)，中间付一次估计目标求解差距 η，得到 \(F(a^*)-F(\widehat a)\le2\varepsilon+\eta\)，再用(1)。当估计费用也凸且可微时，η 可以取对估计目标应用(3)或已建立误差项的(5)；否则须另行建立 η。这里无需宣称全局神经网络训练最优。

(7) 是实际采用 ahat 的策略值界，与仅报告某个数值根 Uhat 的误差不同。固定配置 ahat 若另外有实数残差
\[
|H_\Delta(\widehat u)-\widehat F(\widehat a)|\le\tau,
\]
则 \(|\widehat u-U(\widehat a)|\le C_\Delta(\varepsilon+\tau)\)。浮点计算的残差必须先加上对 H、F 评价的舍入误差界，才能作为这里的实数 τ。

## 4. 同一上下文的配对联合样本

固定该局部问题及完整信息条件。假设 \(R^{(1)},\ldots,R^{(n)}\) 是其条件联合分布的 iid 向量，坐标数 d，且已知 \(|R_i|\le K\)。每个向量内不同模态可以任意相关；独立性要求在完整向量的样本之间。定义
\[
\widehat\mu=\frac1n\sum_jR^{(j)},\quad
\widehat M=\frac1n\sum_jR^{(j)}R^{(j)\top},\quad
\widehat\Sigma=\widehat M-\widehat\mu\widehat\mu^\top.
\]
此分母 n 的协方差在实数算术下等于居中样本外积的平均，因而半正定；它不是以 n−1 修正的无偏估计。浮点实现需单独处理和报告 PSD 与舍入误差，不能事后偷偷投影而不计变动。

对预先声明的 \(0<\delta<1\)，令
\[
e_1=K\sqrt{\frac{2\log(4d/\delta)}n},\qquad
e_2=K^2\sqrt{\frac{2\log(4d^2/\delta)}n}. \tag{8}
\]
以至少 \(1-\delta\) 的概率，同时成立
\[
\max_i|\widehat\mu_i-\mu_i|\le e_1,\qquad
\max_{i,j}|\widehat M_{ij}-M_{ij}|\le e_2. \tag{9}
\]

证明：对 R 的每个坐标应用有界独立均值的双侧 Hoeffding 界，区间宽至多2K，失败概率至多 \(2\exp[-ne_1^2/(2K^2)]\)；对每个乘积 \(R_iR_j\) 用宽至多2K² 的同一界。分别对 d 和 d² 项求并集界，各不超过 δ/2。Hoeffding (1963) Theorem 2 给出所用原始不等式。K=0 时全部变量恒零，(9)直接成立，无需在概率式中除以K。

若 \(A\subseteq\{a:\|a\|_1\le L\}\)，则(9)在整个 A 上给出
\[
\varepsilon_\mu=Le_1,\qquad
\varepsilon_v=L^2(e_2+2Ke_1). \tag{10}
\]
证明：二阶矩二次型误差至多 \(L^2e_2\)。真实与样本均值坐标都在[-K,K]，故
\[
|(a^\top\widehat\mu)^2-(a^\top\mu)^2|
\le (2LK)(Le_1)=2L^2Ke_1.
\]
加上两项得到(10)。因为事件(9)同时控制整个 A，ahat 可以用这同一批样本优化后再选择；不需要为 continuum 中每个 a 单独做并集界。

将(8)–(10)代入(6)–(7)，得到明确的高概率局部 NDU 策略损失上界
\[
C_\Delta\left[
2\varepsilon_0+2\varepsilon_c+2Le_1+
\beta L^2(e_2+2Ke_1)+\eta
\right]. \tag{11}
\]
样本数、K、δ、费用误差和求解精度均可被审计；界很宽时必须如实报告，不能以数值求解误差很小代替统计误差。

### 条件不得偷换

图片批次、另一批语音、文本和视频各自的边际指标，不提供同一行 \(R^{(j)}\) 的交叉乘积。独立拼接它们会定义另一个联合分布；(11)不能替原分布恢复被丢弃的协方差。

若 R 的评价器、归一化、模型或 \(\widehat V_{t+1}\) 使用同一批样本事后训练，(8)不自动有效。需要先冻结它们再获取条件 iid 样本，使用合法的独立阶段样本，或另给覆盖该自适应函数类的统一界。局部固定状态的结论也不能直接扩展到无限多个在线访问状态。有限审计状态可预分配各自失败概率并求和；连续状态需要额外统一控制。时间相关样本、分布漂移和选择性缺失也需要独立论证。

## 5. 多阶段 NDU 的策略损失

以下是有限层数的确定性误差定理；采样只负责提供其中的 ε。时刻 t=0,…,H−1，准确备份记为
\[
T_t^a v(x)=g_{\Delta_t}\!\left(F_t^a[v](x)\right),\qquad
T_tv=\sup_{a\in A_t(x)}T_t^av.
\]
假设共同不变域为[-M,0]、\(\beta_tM\le1\)，全部合法动作与终端/rate条件使其不变。原条件风险预像对后继值逐点单调，且其方向导数权重非负、和为1。因此
\[
\|T_t^av-T_t^aw\|_\infty\le C_t\|v-w\|_\infty,\qquad
\|T_tv-T_tw\|_\infty\le C_t\|v-w\|_\infty, \tag{12}
\]
其中 \(C_t=[1+\Delta_t(\rho_t-\lambda_t)]^{-1}\)。有限后继支持可直接由
\[
\frac{\partial\Phi}{\partial y_i}
=p_i\!\left[1-\frac{\beta_t(y_i-\mu)}{\sqrt{1+\operatorname{Var}(Y)/\Delta_t}}\right]
\]
积分证明：在整个凸盒内该导数非负，求和等于1，再用(1)。其他分布须先建立同一单调与 Lipschitz 性质；本文不额外假定任意生成分布都已经合格。

给定已经冻结且留在该域的 \(\widehat V_{t+1}\)，定义估计预像 \(\widehat F_t^a[\widehat V_{t+1}]\)。在全部相关 x,a 上，假设：

1. 预像估计误差一致至多 εt：
   \(\left|\widehat F_t^a[\widehat V_{t+1}]-F_t^a[\widehat V_{t+1}]\right|\le\varepsilon_t\)。
2. 采用的真实可行动作 \(\widehat\pi_t(x)\) 对估计预像的最优差距至多 ηt。
3. 保存的 \(\widehat V_t(x)\in[-M,0]\) 满足
   \(\left|H_{\Delta_t}(\widehat V_t)-\widehat F_t^{\widehat\pi_t}[\widehat V_{t+1}]\right|\le\tau_t\)。
4. 终端误差 \(E_H=\|\widehat V_H-V_H\|_\infty\) 已建立；参考策略与采用策略使用同一真实终端目标。

令 \(V_t^*\) 为准确模型的最优值，\(V_t^{\widehat\pi}\) 为实际采用的反馈策略在同一模型中的值。则
\[
0\le V_t^*(x)-V_t^{\widehat\pi}(x)
\le
\sum_{j=t}^{H-1}\left(\prod_{k=t}^{j}C_k\right)
(2\varepsilon_j+\eta_j+2\tau_j)
+2E_H\prod_{k=t}^{H-1}C_k. \tag{13}
\]

证明：令 \(E_t^*=\|V_t^*-\widehat V_t\|_\infty\)，
\(E_t^\pi=\|V_t^{\widehat\pi}-\widehat V_t\|_\infty\)。
在给定 \(\widehat V_{t+1}\) 时，准确最优预像与采用动作的估计预像之差，绝对值至多 εt+ηt；准确采用动作预像与其估计之差至多 εt。残差再贡献 τt。应用(1)、(12)分别得
\[
E_t^*\le C_t(E_{t+1}^*+\varepsilon_t+\eta_t+\tau_t),\qquad
E_t^\pi\le C_t(E_{t+1}^\pi+\varepsilon_t+\tau_t).
\]
从共同终端误差向前展开并相加，利用
\(V_t^*-V_t^{\widehat\pi}\le E_t^*+E_t^\pi\)，即得(13)。真实最优性给左侧非负。

这里 εt 可包含统计、非仿射结构近似和费用误差；ηt 可来自(5)，τt是完整实数残差上界。对有限状态集合，若每个必要误差事件失败概率总和不超过 δtotal，则(13)同时具有至少 \(1-\delta_{\rm total}\) 的置信度。不满足这些一致条件时，(13)仍是条件性定理而非已取得的运行结论。

若将连续配置四舍五入成可执行离散动作，必须把舍入后的动作重新验收，或加入相应预像损失。参数在线更新、controller改变目标、隐藏状态遗漏或恢复时换模型同样会改变参考问题，不能沿用旧界。真实完整成本已进入 F；将 planner 成本留在账外时，(13)只覆盖那个不完整目标。

## 6. 工程落地要求

资格包应分别保存：共同场景/目标与模型身份、原始配对贡献或其可复核汇总、硬可行集、费用、μ与居中协方差、实际配置、真实线性子问题上界、梯度和舍入误差界、NDU根残差，以及采用动作后的真实输出与资源记录。记录数据样本数和配对单位，保留协方差退化、弱统计界、不满足可行性和负结果。

HIA 可承载预算/epoch/owner接线、配对记录身份及受支持数值核。实现(5)、(11)、(13)还需要相应浮点上界或明确区间语义；语言本身不会补上不存在的配对数据或误差界。本稿未执行这些实现，未给现有四独立模态批次增加联合统计含义。

## 原始参考

- Hoeffding, W. (1963). Probability Inequalities for Sums of Bounded Random Variables. Journal of the American Statistical Association, 58(301), 13–30. Theorem 2，论文印刷页16。原文扫描：https://userpages.cs.umbc.edu/lomonaco/f08/643/hwk643/Hoeffding.pdf
- Jaggi, M. (2013). Revisiting Frank-Wolfe: Projection-Free Sparse Convex Optimization. Proceedings of the 30th International Conference on Machine Learning, PMLR 28(1), 427–435. 第2节的一阶差距与第3节的近似子问题。官方原文：https://proceedings.mlr.press/v28/jaggi13.pdf ，元数据：https://proceedings.mlr.press/v28/jaggi13.html

概率不等式与条件梯度的一般背景来自上述原文；(1)、(6)–(7)、(10)–(13)是在本项目已声明 NDU profile 上逐项给出的误差推导。所有数学论证使用实数算术；实际浮点、联合数据与部署资格仍需各自的真实证据。
