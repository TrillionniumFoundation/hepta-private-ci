# M02：参考收益转移到部署模型的充分误差条件

日期：2027-01-02。本文件是条件性数学推导，没有新模型调用、求解、训练、实验或验证/测试数据读取。

## 对照与范围

参考旧/新质量为 \(Y_0,Y_1\)，部署旧/新质量为 \(\widetilde Y_0,\widetilde Y_1\)。四者采用同一输入、目标、有效长度掩码、样本权重，并位于 \([-4,0]\)。当前共同输出增益的参考旧端是**零输出／零头**。任意部署 checkpoint 或 full-fit 头不能替代这个旧端而沿用原下界。

令
\[
F(Y)=\mathbb EY-\beta(\sqrt{1+\operatorname{Var}Y}-1),\quad K=1+4\beta,\quad\beta\ge0.
\]
已知 \(F(Y_1)-F(Y_0)\ge B>0\)。选择实际浮点质量为参考时，误差与相应实际质量字比较；实数参考则使用实数口径。

## 质量误差转移

若 \(\mathbb E|\widetilde Y_b-Y_b|\le D_b\)，则
\[
F(\widetilde Y_1)-F(\widetilde Y_0)\ge B-K(D_0+D_1).
\]
额外成本 \(c\ge0,\ \mathbb Ec\le C\)，且扣费后质量仍在 \([-4,0]\) 时，
\[
F(\widetilde Y_1-c)-F(\widetilde Y_0)\ge B-K(D_0+D_1+C).
\]
所以 \(D_0+D_1+C<B/K\) 是严格正净收益的充分条件。

证明：令 \(X_t=X+t(Z-X)\)、\(\mu_t=\mathbb EX_t\)、\(V_t=\operatorname{Var}X_t\)，微分得
\[
\frac{dF(X_t)}{dt}=\mathbb E\left[\left(1-\beta\frac{X_t-\mu_t}{\sqrt{1+V_t}}\right)(Z-X)\right].
\]
由 \(|X_t-\mu_t|\le4\)，积分可得
\[
|F(Z)-F(X)|\le K\mathbb E|Z-X|.
\]
分别用于旧端、新端及成本即可。有界性保证微分积分交换；有限样本亦可逐项求导。右端不为正仅表示此门不能保证正收益，不代表实际收益必为负。

## 预测误差与实际浮点求值

对有效长度 \(n_i>0\)，定义 \(\|v\|_i^2=n_i^{-1}\sum_jv_j^2\)。参考预测 \(p_{b,i}\)，部署预测 \(\widetilde p_{b,i}\)，目标 \(t_i\)。记
\[
\rho_{b,i}=\|t_i-p_{b,i}\|_i,\qquad
\varepsilon_{b,i}=\|\widetilde p_{b,i}-p_{b,i}\|_i.
\]
实数质量为 \(Y^{\rm real}_{b,i}=-1/4-\|t_i-p_{b,i}\|_i^2/2\)。平方展开与 Cauchy 给出
\[
|\widetilde Y^{\rm real}_{b,i}-Y^{\rm real}_{b,i}|
\le\rho_{b,i}\varepsilon_{b,i}+\varepsilon_{b,i}^2/2.
\]
若使用实际质量字，还须加参考和部署的损失求值误差
\(\zeta^{\rm ref}_{b,i}+\zeta^{\rm dep}_{b,i}\)，包括实际减法、平方及累加误差。每个误差量须绑定同一样本、有效掩码、归一化及其实际损失求值管线；不同管线分别界定。

来源 \(g\) 内令
\[
R_{b,g}=\mathbb E_g\rho_{b,i}^2,\quad
E_{b,g}=\sqrt{\mathbb E_g\varepsilon_{b,i}^2},\quad
Z_{b,g}=\mathbb E_g(\zeta^{\rm ref}_{b,i}+\zeta^{\rm dep}_{b,i}).
\]
再次用 Cauchy，
\[
D_{b,g}\le\sqrt{R_{b,g}}E_{b,g}+E_{b,g}^2/2+Z_{b,g}.
\]
语音概率总权重为 \(m\)、内部来源混合任意，且其余模态在每一个对应端 \(b\) 都满足参考质量等于部署质量时，
\[
D_0+D_1\le m\max_g\sum_{b=0}^1
(\sqrt{R_{b,g}}E_{b,g}+E_{b,g}^2/2+Z_{b,g}).
\]
旧端逐字一致时可直接取该端差为零。新来源必须提供自己的误差界，不能由“混合任意”代替验收。

## 误差半径与未闭合条件

当 \(m>0\)、旧端一致、新端各组 \(R_{1,g}\le R,E_{1,g}\le e,Z_{1,g}\le Z\)，令 \(d=(B/K-C)/m-Z\)。若 \(d>0\)，充分严格条件为
\[
e<\sqrt{R+2d}-\sqrt R
=\frac{2d}{\sqrt{R+2d}+\sqrt R}.
\]
若旧、新两端各有同一 \(R,e\)，两端 \(Z\) 总和仍不超过 \(Z\)，则充分条件为
\[
e<\sqrt{R+d}-\sqrt R
=\frac{d}{\sqrt{R+d}+\sqrt R}.
\]
后者需控制两端。\(m=0\) 不使用除法形式；未知 \(E,Z,C\) 没有赋零。

实际下界的显示近似为 \(B\approx4.1363831820687803\times10^{-10}\)，对应 \(m=1/2\)、不变图像和四个固定来源律。比例扩展的系数显示近似为 \(B(m)/m\approx6.0711338218516514\times10^{-10}\)（\(m>0\)），须整套使用同一 \(m\)。严格阈值和比较必须读取冻结 RESULT 中的 exact Fraction；显示小数不用于恢复阈值。

尚无完整16个折内头到单一部署模型的已验证映射，也无真实部署成本。本命题不新增部署、新来源或消费结算通过记录。HIA 路由与绑定测试不自动提供误差量。

来源：[hepta-private-ci PR #8963](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8963)，固定提交 102326e6db365b1a9f82b51e33a34775e3ccbdbc 的 common_output02 冻结结果与报告；零头对照由同一冻结源的独立映射审阅确认。
