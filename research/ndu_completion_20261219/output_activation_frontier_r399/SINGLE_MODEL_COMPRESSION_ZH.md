# 从输出组合到单模型：可检验的压缩条件

状态：数学推导。当前冻结双前向仍独立执行；本文不修改其权重、测试策略或成功标准。下一候选的问题是保留组合收益，并降低实际分支执行成本。

V2 增补：一般风险平滑参数、无单调前件的 L2 转移界和一致费用单位。没有执行新候选。

## 1. 输出组合与参数编辑

同一输入、同一初始随机状态和同一完整前向合同下，定义旧新模型 f_0(x)=f(theta_0,x)、f_1(x)=f(theta_1,x)。固定 validation 权重 w∈[0,1]，令

z_p=(1-w)f_0+w f_1，theta_w=(1-w)theta_0+w theta_1，z_m=f(theta_w,x)。

一般神经网络并不满足 z_p=z_m。参数编辑不能直接继承输出组合的质量最优结论，须单独评价新输出。

本轮图像/语音参数块独立，可以分别使用已冻结的两个 w。若未来共享 encoder/stem，同一个共享参数块不能同时套两个不同权重，须指定共同编辑或保留不同分支。

## 2. 沿参数线段的误差

对固定样本，以有效元素定义 RMS 范数 ||v||_x=(sum_valid v_j²/n_valid)^(1/2)。令 g(t)=f(theta_0+t(theta_1-theta_0),x)。若 g' 绝对连续且 ||g''(t)||_x≤M_x 几乎处处，则积分余项给

g(w)-(1-w)g(0)-w g(1)=-integral_0^1 G(w,t)g''(t)dt，
G(w,t)=min(w,t)[1-max(w,t)]≥0。

积分 G 得 w(1-w)/2，因此 ||z_m-z_p||_x≤M_x w(1-w)/2。若已知完整参数 Hessian 算子范数上界 L_x，可取 M_x=L_x||theta_1-theta_0||²。完整前向包括 encoder、状态推进和输出头；只验证最后一层不足以给整个模型同一界。

若只有参数化 t∈[0,1] 下的 Lipschitz 常数 K_x，即 ||g(s)-g(t)||_x≤K_x|s-t|，两端三角不等式仍给

||z_m-z_p||_x≤(1-w)K_x w+w K_x(1-w)=2K_x w(1-w)。

若使用参数空间距离下的模型 Lipschitz 常数 Lpar_x，应取 K_x=Lpar_x||theta_1-theta_0||；不能遗漏线段长度。

首达/reset、量化、离散路由或浮点分支不能默认满足二阶前件。当前尚无完整路径的已核数值曲率界，不能把条件公式填成实际误差；固定样本可直接比较真实输出。

## 3. 输出误差转成 NDU 损失

终值 y(z)=-1/4-alpha||z-target||_x²。记 e=z_m-z_p、delta_x=||e||_x、R_x=||z_p-target||_x。精确展开为

y(z_m)-y(z_p)=-alpha[2<z_p-target,e>_x+||e||_x²]，

故绝对值至多 epsilon_x=alpha(2R_x delta_x+delta_x²)。当前解码域给图像 R_x≤1、alpha=1；语音 R_x≤2、alpha=1/2。实际逐样本残差可给更小界。

对同一个固定样本 law，明确采用
\[
F_d(Y)=EY-\beta(\sqrt{d+\operatorname{Var}Y}-\sqrt d),\qquad d>0,\quad\beta\ge0.
\]
当前实际评分是 d=1；这里 d 是风险平滑参数，不自动等于推进时间步。

令 Delta=Y_m-Y_p。由标准差的 L2 三角不等式，
|sd(Y_m)-sd(Y_p)|≤||Delta-E Delta||_2；函数 s→sqrt(d+s²) 在 s≥0 上是 1-Lipschitz。因此无需单调支持条件就有
\[
|F_d(Y_m)-F_d(Y_p)|
\le |E\Delta|+\beta\|\Delta-E\Delta\|_2
\le E\epsilon+\beta\sqrt{E\epsilon^2}.
\]
最后一步只用 |Delta_x|≤epsilon_x。这个界对共同 law 上二阶可积的两个输出成立。

如果两个终值向量及其连接线段处于同一支持区间，直径为 L，且 beta L≤sqrt(d)，则
\[
\partial_{Y_i}F_d=p_i\left(1-\frac{\beta(Y_i-EY)}{\sqrt{d+\operatorname{Var}Y}}\right)\ge0,
\qquad \sum_i\partial_{Y_i}F_d=1.
\]
沿连接线段积分，得到更紧的 |F_d(Y_m)-F_d(Y_p)|≤max_x epsilon_x。一般 d 下不能遗漏 sqrt(d) 条件。

固定 H(u)=C u+ell logcosh(u)、C>|ell|，令 U=H^{-1}(F_d)，以上任一 F_d 误差界再除以 C-|ell|，就是对应的 U 差距界。

这些是实数函数结论。机器参数编辑、前向和终值归约的舍入误差必须另记。若比较对象就是已经产生的输出 words，可以把这些 words 当精确二进有理数评价同一 F_d；这不宣称机器执行等于理想实数网络。

## 4. 成本条件

固定质量坐标 Q，可以是 F_d 或 U，但价格必须以相同的 Q 单位表达。设双分支与压缩候选的确定性完整资源为 r_p、r_m，价格 lambda≥0。若共同质量 law 上已知 Q_m≥Q_p-epsilon_Q，则

(Q_m-lambda·r_m)-(Q_p-lambda·r_p)≥lambda·(r_p-r_m)-epsilon_Q。

资源节约价值超过质量损失界时，新候选净值至少不退化。预算仍逐分量核验；价格比较不能替代硬准入。F_d 单位的价差不能直接称为物理效用价差。若费用与结果相关或随机，应比较完整终值/费用联合 law，不能先把费用换成均值再套此式。当前费用价目尚未绑定。

r_m 包括参数构造、校验、加载和前向。本轮 w 是验证集冻结的模态常数，可预先物化 checkpoint，但准备成本只能按明确使用次数摊销。未来若 w=w(state) 每次改变，参数编辑随请求发生，不能沿用免费准备假设。

## 5. 下一次有限实验

唯一候选使用现有两份完整48张量 checkpoint 和既定两个 w，逐张量执行独立 float64 sub/mul/add，保存原身份和新 generation。不搜索学习率，不新增反传，不从 test 改 w。

先在原 validation 评价固定候选，与已保存的输出组合及单分支基线比较；按预声明价格/预算规则冻结采用决策，再一次报告 test。原 cohort 已被研究观察，继续按开发集报告，负结果保留。

分别报告构造成本、实际前向计数、同输入输出差异、原 mask 下 MSE、全任务与条件模态 F、费用价目状态。当前样本相近不能代替完整输入域的等价界。

这一候选给 HIA/WSP 一个具体接口：绑定旧新 generation、显式参数混合、检查48张量域及布局、产生新版本，按实测收益选择或回退。HIA负责编辑与执行的可追踪操作，质量判定仍须接合真实模型结果。
