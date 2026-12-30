# 固定效用规范与可训练 critic 的边界

SOURCE_ONLY：解析命题，无模型、求根或训练。当前冻结实验不改变风险参数。

固定回报 Y∈[-M,0]、步长δ>0、费用c≥0及λ,β≥0，记
\(s=\sqrt{1+\operatorname{Var}(Y)/\delta}\)，
\(a=-EY+\beta\delta(s-1)+c>0\)。
若ρ>λ，NDU根满足
\[
(1+\rho\delta)U+\lambda\delta\log\cosh U=-a .
\]
严格单调及h(0)=0给U<0。负半轴上
\(1+\delta(\rho-\lambda)\le h'(u)\le1+\delta\rho\)，所以
\[
-\frac{a}{1+\delta(\rho-\lambda)}
\le U\le-\frac{a}{1+\delta\rho}<0 .
\]
保持模型、输出、回报与费用不变而令ρ→∞，就可使U→0。因而直接让最大化器无约束训练折现偏好，可以逼近目标上确界，却没有质量改善。有限ρ时不能声称取得该上确界；a=0时直接有U=0。

令D=1+ρδ+λδtanh(U)>0，隐函数求导给
\[
U_\rho=-\delta U/D>0,\quad
U_\beta=-\delta(s-1)/D\le0,\quad
U_\lambda=-\delta\log\cosh U/D\le0 .
\]
这些是固定其他量的偏导。偏好变更与同一偏好下的生成改善是不同问题。

生成参数θ决定真实输出，控制参数决定合法动作，critic参数ψ估计固定规范下的条件价值。评分单位、缺失惩罚、费用单价、交付要求和偏好定义被优化的问题。训练critic应由固定任务反馈、条件矩或一致Bellman目标锚定；直接最大化自己的预测值，并不证明预测对真实价值的误差界。

若偏好需要从用户选择或外部评价学习，应明确估计新问题版本，再在该固定版本内比较模型与策略。不能把不同目标版本的日志值代入同目标的G−ε改进定理。

参数化λ=softplus(b)、ρ=λ+softplus(r)+ε、β=sigmoid(d)/M（ε>0）可以保持ρ>λ≥0、βM<1，却不会消除上述退化。形状约束有助于单调性和收缩；偏好识别及有限精度范围仍需各自依据。

现有固定profile、score/objective digest和完整Binding可执行版本分离：旧请求绑定旧问题，更新模型时保持共同评分、偏好与费用并重算outputs/law/bank；新偏好有新objective身份。HIA代际准入guard可执行这项规则，其整数正确性不能替代critic的统计正确性。
