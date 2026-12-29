# 有限时域正核 NDU：critic、积分误差与实际策略损失

这是独立的新理论接口，不修改四模态 B2/N7、正核标量原型或任何冻结费用。没有运行模型、目标、原生算子、FD、VJP 或新的数值资格。源码对照和完整身份另见 SOURCE_PINS.json；所给 Fraction 传播器仅 source-only。

## 1. 比较对象和信息域

固定有限时域 \(t=0,\ldots,N\)，状态 \(s\in S_t\)。有限状态可取完整可达历史，不必假定22维 critic 特征已经是充分状态。状态须含决定后继分布、收益、偏好、费用和动作可行性的必要信息，尤其剩余预算、已生成输出和已观察内容。

每个状态有非空有限可行动作集 \(\mathcal A_t(s)\)，可包含静态 subset、Stop、生成、获取信息。动作名称不自动证明其物理实现。实际策略必须只用当前可见信息，并执行相同的操作和成本。比较时固定生成器、目标条件律、预算规则和偏好。

以下比较同一新正核有限控制问题的最优可测策略值 \(V_t\) 与已固定可执行策略 \(\pi_t(s)\) 的递归值 \(W_t\)。它们不是旧外部 CE，也不是将旧直接 \(Q-h\nu R(Z)\) 自动替换后的值。真实物理过程若不同于所用核，必须另证模型误差并加入下文；否则结论仅属于明确的参考控制问题。

## 2. 单动作正核和费用位置

继续动作 a 的局部算子为
\[
\mathcal T_{t,a}v(s)=F_{t,s,a}^{-1}(\mathcal G_{t,s,a}(v))-c_{t,s,a},
\quad F(y)=y+h(\rho y+\kappa y^3),\quad h,\rho,\kappa\geq0.
\]
c 是此节点反解后费用。child 终端费用保留在 child value 内；更外层入口和 critic 费用保留在各自层级。

内层 \(\mathcal G\) 可以是
\[
\min_\alpha\max_\beta\{\int v(s')K_{t,s,a,\alpha,\beta}(ds')+
r_{t,s,a,\alpha,\beta}\},
\]
或固定网格、固定正温度的双层 softmin/softmax。每个 K 是正的归一概率核；r、K、网格、温度、F、c 在比较 v/w 时固定。完整 Gaussian 漂移核和有限正归一离散核都符合；不要求硬 decoder 或终端质量光滑。

定义 \(\ell_t(s,a)=(1+h\rho)^{-1}\leq1\)。正核与 F 逆给
\[
v\leq w\Rightarrow\mathcal T_av\leq\mathcal T_aw,\qquad
|\mathcal T_av-\mathcal T_aw|\leq\ell_t(s,a)\|v-w\|_\infty. \tag{1}
\]
若 \(|v-w|\leq e\)，则更细的界为
\[
|\mathcal T_av(s)-\mathcal T_aw(s)|
\leq\ell_t(s,a)\max_{\alpha,\beta}\int e(s')K_{t,s,a,\alpha,\beta}(ds'). \tag{2}
\]

Stop 或无未来值的直接输出写成固定净值 \(d_t(s,a)\)，其 continuation 灵敏度为0；当前输出质量/费用误差直接计入，不能省略。

有限时域下终端值、r、c 有界即得到有界值，因为 \(|F^{-1}(q)|\leq|q|/(1+h\rho)\)。新正核的比较性不需要旧 C0 的 whole-box 门。继续使用旧 C0 时仍须独立证明其全域/全盒单调性，不能挪用本片前提。

## 3. 时间一致与 Bellman 递推

令 \(V_N=g\)，
\[
V_t=\mathcal B_tV_{t+1},\quad
\mathcal B_tv(s)=\max_{a\in\mathcal A_t(s)}\mathcal T_{t,a}v(s).
\]
固定策略满足 \(W_N=g,\ W_t=\mathcal T_{t,\pi_t}W_{t+1}\)。立即输出分支不用下一层值。

条件集和核逐状态固定，控制可当前选择并与任意 admissible 后继策略拼接。全局资源约束通过剩余预算落实；跨分支耦合、未建模的长期承诺、随求值函数重新拟合偏好都会破坏该条件。有限动作可用固定 tie-breaking；逆深度归纳和 (1) 证明 Bellman 值等于这一有限策略类的最优递归值，且 \(V_t\geq W_t\)。

这是本片的时间一致条件，不依赖同 η 指数矩的 tower collapse，不声称 NDU 现金可加，也不证明共享参数网络能实现逐状态 Bellman 最优。

内层漂移博弈的有限控制也按当前节点独立取min/max（或固定平滑）；若把它们跨时刻/跨状态绑定为同一个未建模参数或承诺，就改变了该递归目标，须重新建立相应状态和策略类，不能沿用逐节点最优解释。

## 4. 积分、内层、反解和费用的局部误差

给定固定 critic \(U_{t+1}\)，每个近似动作值 \(\widehat Q_t(s,a)\) 须有可信证书
\[
|\widehat Q_t(s,a)-\mathcal T_{t,a}U_{t+1}(s)|\leq\epsilon_t(s,a). \tag{3}
\]
这是同一 U 的算子误差，不预先假定 U 接近最优值。

所有核积分误差至多 \(\epsilon_K\)，payoff 常项误差至多 \(\epsilon_r\)，内层数值/网格/平滑 score 误差至多 \(\epsilon_G\)，计算根对真实 F 的残差至多 \(\epsilon_F\)，后置费用误差至多 \(\epsilon_c\)，则
\[
\epsilon_t(s,a)=\ell_t(s,a)(\epsilon_K+\epsilon_r+\epsilon_G+\epsilon_F)+\epsilon_c \tag{4}
\]
有效。各来源只计一次。目标若已是 soft 游戏，平滑不是误差；hard 目标与本次 soft 实现之间可取 \(\epsilon_G=h^2/100\)。

残差若按近似 \(\widehat F\) 算出，还须加入
\[
h|\widehat\rho-\rho||\widehat y|+
h|\widehat\kappa-\kappa||\widehat y|^3
\]
和 h 误差对应项，或直接对真实 F 给严格残差。普通 F64 residual=0 不是这样的实数证书。

Stop 证书直接界定净值误差。式 (4) 的后置费用误差系数为1；只有传播到祖先时才乘祖先收缩率。

