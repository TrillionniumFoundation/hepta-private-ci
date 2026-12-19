# 带内层值误差的权重训练：连续上升方向与真实 NDU 接受

状态：本文给出显式条件下的推导及手工等式，没有候选执行、算术实验、模型或资源调用。冻结四臂源与原 byte 接受门不改。
本次补齐的问题是：连续组合求解器已经返回值上下界，怎样据此生成可靠的训练提案，又怎样避免把局部 Hamiltonian 的改进写成最终多模态 NDU 的改进。

## 1. 对象与条件

令 Q 为非空紧致控制域，本次参数更新内固定；θ 和 θ+Δ 属于参数域且连接线段合法。
f(θ,q) 连续，关于 θ 连续可微，并对每个 q 在这条线段上有同一 L≥0：
\[
f(\theta+\Delta,q)\ge f(\theta,q)+\langle\nabla_\theta f(\theta,q),\Delta\rangle-\tfrac L2\|\Delta\|_2^2. \tag{1}
\]
统一 L-Lipschitz 参数梯度是充分条件；实际只需该下曲率条件。
F(θ)=max_Q f(θ,q)。实际使用的 qhat 必须可行，并有绑定到它的值间隙
\[
0\le F(\theta)-f(\theta,\hat q)\le\eta,\qquad \eta\ge0.
\]
另有实际参数导数近似 gbar，满足 ||gbar−∇θf(θ,qhat)||₂≤ρ，ρ≥0。
η 与ρ分别是值误差和导数误差，不相互替代；未知的 L、η、ρ 保持未知。
所有参数范数、缩放、状态、critic、innovation 坐标、mask、费用及预算均固定到同一目标。

## 2. 有限步上升命题

在上述条件下，只要同一个 qhat 在新旧参数下均可行，
\[
F(\theta+\Delta)-F(\theta)\ge
B(\Delta):=\langle\bar g,\Delta\rangle-\rho\|\Delta\|_2-\tfrac L2\|\Delta\|_2^2-\eta. \tag{2}
\]
证明：新最大值至少为保留旧 qhat 后的新 f；应用(1)，在旧点支付η，再用 Cauchy–Schwarz 支付ρ||Δ||。无需内层凹性、唯一 optimizer 或对解算器迭代反传。

取 Δ=s gbar、s>0、a=||gbar||，得到
\[
B(s)=(s-Ls^2/2)a^2-s\rho a-\eta. \tag{3}
\]
B(s)>0 是该连续 F 的严格改进充分条件；真实实现需向下界，不使用一个正的 F32 点估计充当证明。若实际更新/量化使Δ≠s gbar，应记录实际Δ并回到(2)，不能继承未舍入的(3)。
L>0 且 a>ρ 时，无信赖域限制的最优下界步长和下界为
\[
s_*=(a-\rho)/(La),\qquad B(s_*)=(a-\rho)^2/(2L)-\eta. \tag{4}
\]
若 s≤smax，使用 min(s*,smax) 后重验(3)。L=0 时直接用线性式，但仍受有效域限制。
η>0 时，s→0 给 B→−η；因此无限缩步不是一定成功的策略。可以提高求解/导数精度或保留原参数，不伪造正收益。

若参数域 Θ 非空闭凸，θ∈Θ，取 z=ΠΘ(θ+s gbar)、Δ=z−θ。投影不等式给〈gbar,Δ〉≥||Δ||²/s，因此
\[
F(z)-F(\theta)\ge(1/s-L/2)\|\Delta\|_2^2-\rho\|\Delta\|_2-\eta. \tag{5}
\]
必须检查实际投影后的Δ，不能先用未投影界再 clamp。非凸约束不自动适用该投影推论；可行Δ仍适用(2)。

## 3. 从值区间绑定到 η

若 U 是同一实际目标的全局上界，Lsel 是实际使用 qhat 的下界，则η=U−Lsel可用于命题。
另一可行点的 lower 不能绑定本次导数。求解器只有 valid=true 而 tolerance_met=false 时，也只能使用实际更宽的区间。

若求解的是 fhat，并有对整个同一 Q 的 |f−fhat|≤εmodel，原选择 q0 的间隙≤ηhat，最终可行舍入 qhat 满足 fhat(q0)−fhat(qhat)≤εround，则
\[
F-f(\hat q)\le\eta_{\rm hat}+\epsilon_{\rm round}+2\epsilon_{\rm model}. \tag{6}
\]
证明是在全局 sup 端和最终选点端各支付一次εmodel，中间加入舍入损失。
如果最终 qhat 的真实目标已有定向区间，则直接使用，不对同一误差重复罚项。
可行性独立于低值误差；超预算、过期、错误 mask 或原坐标不符都不能通过该数值界。

## 4. 对项目 signed-sqrt Hamiltonian 的参数界

独立 clock、affine-in-Z 子类在固定状态/critic 下具有
\[
f(\theta,q)=c_0(\theta)+\sum_i h_i(\theta)q_i+\sum_i d_i(\theta)\sqrt{q_i},
\quad q_i\ge0,\quad\sum_i c_iq_i\le C,\quad c_i>0. \tag{7}
\]
此处 q 是 compute rate；不是未经成本换算的投资份额或 token 个数。
若 c0、hi、di 的参数 Hessian 算子范数分别≤L0、Lhi、Ldi，则可取
\[
L=L_0+C\max_i(L_{hi}/c_i)+\sqrt C\left(\sum_iL_{di}^2/c_i\right)^{1/2}. \tag{8}
\]
证明：Hessian 负部由其范数控制，线性预算控制ΣLhi qi，另对ΣLdi sqrt(qi)用加权 Cauchy–Schwarz。
该式不要求 di≥0，因为它限制的是参数方向曲率。
令近似系数梯度在实际 qhat 上先按实数精确组合，再设实际 gbar 与此组合的二范数差≤εacc。εacc须覆盖实际sqrt(qhat)、标量乘法、向量累加及cast；精确实数装配时可为0。若每个系数梯度的完整参数二范数误差≤ρ0、ρhi、ρdi，则可取下式为有效的ρ：
\[
\rho=\rho_0+C\max_i(\rho_{hi}/c_i)+\sqrt C\left(\sum_i\rho_{di}^2/c_i\right)^{1/2}+\epsilon_{\rm acc}. \tag{9}
\]
各系数梯度精确不保证组合精确：在θ=0、qhat=1，f(θ,q)=2^25θ+θq−2^25θsqrt(q)的真参数导数为1，而左结合F32 (2^25+1)−2^25为0；此处不能取εacc=0。该例为手工浮点格式推导，未运行。
真实系数可能包含 critic 高阶导数、成本、reset 和 learned model，必须把它们全部纳入；仅有限权重或 deterministic flag 不能给出(8)所需常数。

若系数值误差用 |δc0|≤ec0、||δh||∞≤eh、||δd||₂≤ed，且Σqi≤R，则
|f−fhat|≤ec0+R eh+sqrt(R) ed。
若 ed 实际是逐坐标∞误差，则应改为 sqrt(mR) ed；不得混用这两种范数。

当 ci=ci(θ)>0 时，原 q 域随θ变，不能直接沿用(2)。
可先在固定份额域 wi≥0、Σwi≤C 上令 qi=wi/ci(θ)，系数相应变为 hi/ci 和 di/sqrt(ci)，再对所有参数依赖求导并定界。
C 也变时可固定Σpi≤1并令 qi=C(θ)pi/ci(θ)；sqrt(C)在0附近的参数导数需单独处理。
动作、missing、deadline 或权限的离散变化不是这种光滑重参数化能自动修复的条件。

## 5. 值间隙小不推出梯度间隙小

取 Q={q≥0:q1+q2≤1}，f(θ,q)=θ(q1−q2)，则F(θ)=|θ|。
任意η>0，令θ=η/2、qhat=(0,1)。值间隙恰η，但近似内层点的参数导数为−1，真实∇F为1，差恒为2。
η→0仍不改变该差；这甚至是凸域上的线性内层，当前θ处真实最大点唯一。
保留idle的实现取q=0也可有值间隙θ→0而导数差恒1。不能用“有全局值界”代替梯度资格。

若额外证明凸Q上μ-强凹、μ>0，则唯一q*有 ||qhat−q*||≤sqrt(2η/μ)。
再假设∇θf关于q为K-Lipschitz，并满足紧致域/联合连续参数导数的 envelope 条件，才有
\[
\|\bar g-\nabla F(\theta)\|\le\rho+K\sqrt{2\eta/\mu}. \tag{10}
\]
强凹性及最大点的一阶变分不等式给距离界，再用K和唯一解的envelope公式即得。
signed di<0时控制目标一般不强凹；q=0附近也不能假设K有限。
若为得到强凹性而改用fλ=f−λR，明确要求λ≥0且Rmax−Rmin≤ΔR，则该新目标η近优点对原目标只保证η+λΔR值间隙。允许任意符号λ时统一使用η+|λ|ΔR；正则化必须显式计入目标和误差。

多最大点时，可用 F'(θ;v)=max_{q∈argmax f}〈∇θf(θ,q),v〉，但随意的平均梯度不自动是实际branch。
主命题(2)避免要求argmax可微；它不提供神经参数全局最优或一般非凸训练收敛。

## 6. r=sqrt(q) 的作用和边界

令ri=sqrt(qi)≥0，(7)精确变成 c0+Σhi ri²+Σdi ri，约束Σci ri²≤C。
这消除表达式中的根号，并允许固定r后求θ导数；它没有把非凹目标变成凹目标。
例f=q、0≤q≤1在r域为r²；r=0梯度为0却不是最大点。初始化0的普通r-gradient不能代替支持集/分支的全局上界。
边界被改写为r≥0的约束，并未证明原∂qf在0有限。
固定实际qhat计算∂θf不需对sqrt(qhat)或求解器路径反传，需要的是系数参数导数及其独立误差。

## 7. 接到全局 NDU，而非停在局部 Hamiltonian

当f是固定(t,x,critic)的Hamiltonian，(2)只限制该局部连续最大值。
权重更新还改变trajectory、decoder、成本、边界与critic residual，不能直接推出真实J改进。
若候选和基线分别有同目标、同预算、同合法信息下的全局区间
Jcand≥ucand−Ecand−、Jbase≤ubase+Ebase+，则
\[
J_{\rm cand}-J_{\rm base}\ge
u_{\rm cand}-u_{\rm base}-E_{\rm cand}^{-}-E_{\rm base}^{+}. \tag{11}
\]
E应按已审global残差定理包含模型、critic、策略求解、时间离散、终值/STOP/reset以及必要的类映射差。未知uniform误差仍未知，且同一误差不重复计入。
也可直接使用两个固定策略的真实价值区间Lcand−Ubase，不要求先拥有最优价值函数。
只提高critic数值而不改善真实策略，不会由(11)自动获得改进资格。

## 8. 当前真实 byte 训练的执行含义

冻结模型含text argmax/EOS、RGB/PCM/AVI量化、整数动作counts和真实decode后的feedback；实际目标可分段常数或在边界跳变。
soft_feedback/soft_quality并非该实际byte目标的真梯度。Q24共同生产profile又增加明确量化边界。
在有可靠L/ρ/η的连续surrogate上，(2)可筛选proposal或设求解精度与步长。
最终仍应执行完整byte生成/解码/全树joint NDU定向区间与既定严格接受门；不能把surrogate通过改写为actual_output_accepted。
直接权重编辑、解析投影、连续shadow反传或其它方法都可以产生proposal；同一接受门并不证明某种方法更快或已取代BP。
保留四臂同初值、同来源、同预算与全部hold/失败/成本；未观测值不补0，不从原支持集中删困难支路。

## 9. 手工等式与后续记录

以下只为(3)的手工化简，不是机器实验：

| a | L | ρ | η | s | B(s) |
|---:|---:|---:|---:|---:|---:|
| 1 | 2 | 1/8 | 1/64 | 1/4 | 9/64 |
| 1 | 2 | 0 | 1/64 | 1/64 | −1/4096 |
| 1 | 2 | 0 | 0 | 3/2 | −3/4 |
| 1 | 2 | 0 | 0 | 1/2 | 1/4 |

第一行的无限制最优s*=7/16、B(s*)=45/256；若smax=1/4，只能使用9/64。
反例η=1/64、θ=1/128、qhat=(0,1)、Δ=−1/128使F实降1/128，(2)下界也恰为−1/128。
后续算术核对须有正常资源与源码绑定；本文未在函数编排或未声明环境执行这些候选。

训练记录应含model/critic/固定域身份、实际qhat与可行性、U/Lsel、η分解、gbar来源、ρ/L有效域、原θ与实际Δ身份、(2)向下界、实际byte/NDU接受及失败成本。
proposal_admissible和actual_output_accepted必须分开；缺必要界则前者未知，绝不默认0。
该记录仅表达数值事实，不授予运行权限，不创建任务或改变生产gate。

## 10. 项目固定来源与已发表原始文献

已审global残差正文：ede6eb63fba6fe03c3bdd53f271d8b64962bb329。
实际连续solver源码：2c5f31352cd41f81212be0cc01a1e033bdf4736b；实际Colab结果：3b2fac261d2118636b94adb8568e51469f87c3ec。其有限解析案例通过，不是本稿所需L、ρ或全局critic误差的观测。
研究model：91620b4daa31f7d36a7846b03a01f93424516f66；tree：15d0c6b38aeb922751cbaf5d9e2ab8a167adfa16；codec：7f2c83f45169bc53bdc63029402d00bc070f9ceb。
共同profile候选：9e3c04deb90fa472a2603af80aaf647602e89ac5；该候选仍未实现/运行。

Duffie and Epstein, “Stochastic Differential Utility,” Econometrica60(2):353–394,1992，作者原文：https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffieepstein1992.pdf 。
其递归效用及适当Markov条件下HJB提供背景；本文公式是针对项目接口的显式推导，不声称该文证明Hepta。
Lin, Jin and Jordan, “On Gradient Descent Ascent for Nonconvex-Concave Minimax Problems,” ICML2020/PMLR119:6083–6093：https://proceedings.mlr.press/v119/lin20a.html 。
该文研究非凸–凹minimax的驻点与不同时间尺度；这里signed内层和最大化训练目标不能直接继承其复杂度或全局最优结论。
