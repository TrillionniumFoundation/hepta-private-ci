# 全局有限任务分布上的真实 NDU 更新：方法与证明 V1

当前为SOURCE_ONLY。实际准备、参数更新、环境与结果由另行冻结的RUN及原始回执确定。

## 一、单步目标的等价优化

每个分布含64图像和64语音，固定p_i=1/128；这是外生任务混合，不是共同语义捕获。图像Y=-1/4-MSE，语音Y=-1/4-MSE/2，后者只评价有效PCM样本。原有界decoder给出Y∈[-2.25,-.25]，公共支持[-4,0]。尺度在执行前固定。

取Δ=1、ρ=.02、λ=.005、r=0、β∈{0,.1}：
\[
\mu=\sum p_iY_i,\quad v=\sum p_i(Y_i-\mu)^2,\quad s=\sqrt{1+v/\Delta},
\]
\[
F=\mu-\beta\Delta(s-1)+\Delta r,\quad
h(U)=(1+\rho\Delta)U+\lambda\Delta\log\cosh U,\quad U=h^{-1}(F).
\]
因为D=h'(U)=1+ρΔ+λΔtanh U≥1+Δ(ρ−λ)>0，对任意参数可行集Θ，
\[
\arg\max_{\theta\in\Theta}U(\theta)=\arg\max_{\theta\in\Theta}F(\theta).
\]
这不要求Θ凸或网络线性，也不意味着能求全局最优。ρ、λ在这个单步固定profile问题中不改变最优参数集合；它们改变效用单位及直接优化U时的梯度尺度，一般直接U优化器的轨迹可能随之改变。本实验明确使用D∇U=∇F，并只依据F执行固定方向和Armijo搜索，因此在精确实数算术下，固定β时ρ、λ也不改变本算法的参数轨迹；有限精度差异只能作为数值差异报告。β改变风险项。一次终端训练不能证明递归λ的独立收益。

## 二、完整有限分布的梯度

固定p且Y_i可微，直接求导有
\[
\alpha_i=\partial U/\partial Y_i
=\frac{p_i}{D}\left(1-\frac{\beta(Y_i-\mu)}s\right),
\qquad \nabla_\theta U=\sum_i\alpha_i\nabla_\theta Y_i.
\]
βM≤1、s≥1保证α_i≥0，Σα_i=1/D。M4、β≤.1满足门。

第一遍no_grad以固定B8顺序取得全部128个Y，统一求一次根和α。第二遍在同一参数、输入、长度、布局和RNG下重放各块B，求
\[
L_B=\sum_{i\in B}\operatorname{stopgrad}(\alpha_i)Y_i(\theta).
\]
各块梯度之和恰为完整分布的梯度。块内各求均值、方差与根会改变目标；块间更新参数也破坏等式。同布局Y逐字重放、参数/输入版本和内容摘要、RNG与源身份共同约束代际。覆盖描述符不能代替实际backward完成。

旧核心64原子上限在新训练目录明确扩至128，旧源保留；公式和单调条件不依赖容量。固定16原子各复制8次、概率除以8后，U不变，复制α的组和等于旧α。入口用这条独立不变性检查新增容量路径，0模型调用。

## 三、分组上升方向

按模态将活动参数分为编码器、循环体、decoder及C模型的context head。令g_G=∇_G F=D∇_G U、R_G=max(1,||θ_G||_2)、ε=10^-8：
\[
d_G=\frac{R_Gg_G}{\max(\|g_G\|_2,\varepsilon)}.
\]
任一组梯度非零时，
\[
\langle g,d\rangle=\sum_G
\frac{R_G\|g_G\|_2^2}{\max(\|g_G\|_2,\varepsilon)}>0.
\]
且||d_G||≤R_G。它是一条尺度受限的上升方向，没有Newton、自然梯度或Merton闭式最优的结论。每个试探从同一原θ构造；拒绝后恢复，不能累积拒绝步。

## 四、接受规则与证明范围

固定σ=10^-4、η_j=2^(-6-j)，j=0,…,5。完整128任务上接受首个满足
\[
F(\theta+\eta_jd)-F(\theta)\ge
\sigma\eta_j\langle g,d\rangle+8\times10^{-12}
\]
的候选。额外常数是预先声明的浮点分辨裕量，不是向外舍入误差界或显著性阈值；另记录实际U变化和根残差。

精确实数中去掉裕量，若所考察线段附近∇F为L-Lipschitz，
\[
F(\theta+\eta d)\ge F(\theta)+\eta\langle g,d\rangle-\tfrac L2\eta^2\|d\|^2.
\]
所以η≤2(1−σ)〈g,d〉/(L||d||²)时Armijo成立。固定六个试探不保证覆盖此区间；全拒绝记LINE_SEARCH_EXHAUSTED并保留原θ，不追加调参直到通过。接受步在精确模型中提升F与U；浮点执行只报告观察到的接受及重算。局部上升不推出全局非凸最优或留出泛化。

## 五、对照与递归效用

四组为original_mean、original_ndu、context_mean、context_ndu；mean用β0，ndu用β.1。其余profile、原step100权重、数据、搜索预算一致。C两组共享I3301/S3302的head种子。所有组统一以β.1比较，均值组另保留自己的β0训练指标。

同时报告逐模态MSE/分位数/最大误差、活动参数与变化、前向MAC、backward和时间。C添加参数并改变输入通路；架构差异不能全部归因于单一生物机制。相同最多六次更新不等于等算力。

单步argmax不变不代表递归λ无效。令β=r=0、两个stage。A确定得到Y=-1；B各以1/2概率得到0或-2。λ=0时g=h^{-1}线性，E[g(Y)]相同；λ>0时
\[
g''(x)=-\frac{\lambda\Delta\,\operatorname{sech}^2(g(x))}{[h'(g(x))]^3}<0.
\]
故g(-1)>[g(0)+g(-2)]/2。中间状态先形成g、父节点再聚合时A严格优于B，根的递增g保持排序；足够小的均值扰动还可得到λ0偏好B、λ>0偏好A。后续需实际纳入条件分布、阶段成本、停止/reset边界和每节点图反向传播；单次终端聚合不能替代它们。

## 六、证据范围

原Fashion/FSDD以及validation/test已在项目出现过。本轮留出表示不参与本次更新，并非新确认集。既有静音/均值基线和图像/视频成本负结果保留。

依赖原qualified_implicit_ndu.py（SHA74919dc251b441193f877a6b427ad8e4fbe705b445126327033c7d9b87f52535）、finite_law_cotangents V2（SHAef926648041d4103c2ec5f47b843d79b8424c03a878c1151150c98c59ff784bc）、ContextStream（SHA6de4820634392621a6a8192baaa65345174ee99865b89622f62bfbd8411021f1）和OUTPUT_PORTFOLIO_LAW_THEORY_V2_ZH.md。本稿没有新增科学运行。
