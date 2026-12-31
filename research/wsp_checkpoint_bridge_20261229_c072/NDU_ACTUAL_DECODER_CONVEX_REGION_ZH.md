# 真实 HCSN sigmoid/tanh 解码器的精确凸编辑域

本稿将已有固定分布 NDU 凹性结果接到实际训练源码中的末层解码器。它给出条件成立时可保留原重建 MSE 的凸参数域，没有新增模型前向、张量反序列化、求解器运行、参数修改或质量实验。现有 checkpoint 是否属于该域、预算与该域的交集是否非空，均须由另行冻结的实际诊断确定。

## 1. 实际对象与固定来源

来源为 `82655405824dbd8bd56d55fd86ae0d11ae35d849` 的 `global_ndu_training_round_v1/sources/science_repo/`。`NDU_DECODER_SOURCE_BINDINGS.json` 逐件核对六份源文件与原 `sources/metadata/SOURCE_FREEZE.json`，保留执行相对路径、发布路径、大小、SHA-256 与 Git blob SHA。正文采用这些源文件定义的 HCSN 模型，不将 Laya 的 RowLoRA 支持或预算移植到此模型。

实际图像、语音模型都将两层 HCSN 的 boundary 与 ready 末状态拼成 128 维向量，经过 `Linear(128,64)` 和 tanh，再进入最终仿射层。图像末层输出 784 维并接 sigmoid；语音末层输出 4096 维并接 tanh。语音从最后一个有效帧取状态；损失仅计算有效 PCM 前缀。context 架构改变上游轨迹，仍调用同一模型的 decode。

记固定上游 64 维隐藏向量为 \(h_i\)，仅编辑最终仿射层 \(W,b\)：

\[
z_{ij}=W_jh_i+b_j,\qquad
\widehat x_{ij}=\sigma(z_{ij})\quad\text{或}\quad\tanh(z_{ij}).
\]

原图像目标 \(x_{ij}\in[0,1]\)，语音 PCM 目标包含于 \([-1,1]\)。原训练的单样本终端量为

\[
Y_i^{\rm image}=-\tfrac14-\mathrm{MSE}_i,\qquad
Y_i^{\rm speech}=-\tfrac14-\tfrac12\mathrm{MSE}_{i,\rm valid}.
\]

代码逐样本检验 \(Y_i\in[-2.25,-.25]\)，NDU 公共域为 \([-4,0]^{128}\)，概率各为 \(1/128\)，\(\delta=1,\rho=.02,\lambda=.005,r=0\)，\(\beta\in\{0,.1\}\)。因此该实际 profile 已满足旧充分门 \(\beta M\le1\)。新的尖锐箱域条件扩大可证明的 profile 集合，但不自动改善这四个训练臂的质量，也不能将它们的失败解释为原标量单调条件失效。

## 2. sigmoid 加原平方误差的最大逐点凸区间

固定目标 \(t\in[0,1]\)，令 \(s=\sigma(z)\in(0,1)\) 与 \(f_t(z)=(s-t)^2\)。直接微分得到

\[
f_t''(z)=2s(1-s)\left[-3s^2+2(1+t)s-t\right].
\]

外因子在有限 \(z\) 下严格为正，括号是开口向下的二次式。故原平方误差对预激活凸，当且仅当

\[
s\in[a(t),b(t)],\qquad
a(t)=\frac{1+t-\sqrt{t^2-t+1}}3,\quad
b(t)=\frac{1+t+\sqrt{t^2-t+1}}3.
\]

这是固定目标的最大凸区间；映射回预激活是 \([\operatorname{logit}a(t),\operatorname{logit}b(t)]\)，端点 0、1 采用延拓值 \(-\infty,+\infty\)。其中 t=0 的输出区间为 \([0,2/3]\)，t=1 为 \([1/3,1]\)。

若希望同一个区间对所有 \(t\in[0,1]\) 都成立，则括号对 t 仿射，最坏值在目标端点取得。当 \(s\le1/2\) 时最坏 t=1，要求 \((1-s)(3s-1)\ge0\)；当 \(s\ge1/2\) 时最坏 t=0，要求 \(s(2-3s)\ge0\)。因此最大目标无关凸区间恰为

\[
\boxed{s\in[1/3,2/3]\quad\Longleftrightarrow\quad |z|\le\log2.}
\]

在该区间外总存在合法目标使二阶导为负。因此不能声称 sigmoid 后 MSE 在所有末层权重上凸。

## 3. tanh 加原平方误差的最大逐点凸区间

固定 \(t\in[-1,1]\)，令 \(v=\tanh z\in(-1,1)\) 与 \(g_t(z)=(v-t)^2\)。有

\[
g_t''(z)=2(1-v^2)\left[1-3v^2+2tv\right].
\]

故原平方误差对预激活凸，当且仅当

\[
v\in[c(t),d(t)],\qquad
c(t)=\frac{t-\sqrt{t^2+3}}3,\quad
d(t)=\frac{t+\sqrt{t^2+3}}3.
\]

对应预激活区间为 \([\operatorname{arctanh}c(t),\operatorname{arctanh}d(t)]\)，端点 \(-1,1\) 同样采用无穷延拓。为同时覆盖全部目标，括号最小值为 \(1-3v^2-2|v|\)。因此最大目标无关区间恰为

\[
\boxed{|v|\le1/3\quad\Longleftrightarrow\quad |z|\le\operatorname{arctanh}(1/3)=\tfrac12\log2.}
\]

实际 PCM 的半开支持若为 \([-1,1)\)，闭区间是有效包络。有效长度和 mask 固定时，正权重求和、归一化不改变凸性；无效 padding 不必加入损失凸域约束。

## 4. 与实际固定分布 NDU 的组合

令 \(\theta\) 为末层 W、b 的有效参数，\(C\) 是预先声明的非空紧凸预算与保护集合。冻结全部 \(h_i\)、目标、长度、mask、任务概率、成本和 NDU profile。以训练样本构造仿射预激活 slab：

\[
D=C\cap\bigcap_{i,j}\{\theta:\ell_{ij}\le z_{ij}(\theta)\le u_{ij}\},
\]

其中图像可用统一 \([-\log2,\log2]\)，语音有效位置可用统一 \([-\tfrac12\log2,\tfrac12\log2]\)；也可用第 2、3 节仅由训练目标得到的较大区间。所有约束是线性不等式，因而 D 是凸闭集并被 C 界定。若 D 非空，则它紧；每个原 MSE 在 D 上凸，\(Y_i(\theta)\) 在 D 上凹。

固定 \(p_i>0,\sum p_i=1\) 时，记

\[
F(Y)=p^TY-\beta\delta\left(\sqrt{1+\operatorname{Var}_p(Y)/\delta}-1\right)+\delta r.
\]

\(\sqrt{1+\operatorname{Var}_p(Y)/\delta}\) 是 \([1;BY/\sqrt\delta]\) 的 Euclidean 范数，其中 \(B=\operatorname{diag}(\sqrt p)(I-\mathbf1p^T)\)。故 \(\beta\ge0\) 时 F 对 Y 凹。在实际 \([-4,0]^{128}\) 及原固定 profile 下，F 又逐坐标不减。更一般的 profile 可用已证明的尖锐门

\[
\frac{\beta M(1-p_*)}{\sqrt{1+p_*(1-p_*)M^2/\delta}}\le1,
\qquad p_*:=\min_i p_i.
\]

对 \(\theta_0,\theta_1\in D\) 及 \(a\in[0,1]\)，逐坐标凹性给出 \(Y(a\theta_0+(1-a)\theta_1)\ge aY(\theta_0)+(1-a)Y(\theta_1)\)。先用 F 的坐标单调，再用 F 的凹性，即得

\[
F(Y(a\theta_0+(1-a)\theta_1))\ge aF(Y(\theta_0))+(1-a)F(Y(\theta_1)).
\]

因此 \(\max_{\theta\in D}F(Y(\theta))\) 是凹目标最大化的凸优化问题；连续性与紧性保证存在最优解。由于 \(h(U)=(1+\rho\delta)U+\lambda\delta\log\cosh U\) 严格递增，最大化原 U 与最大化 F 的解集合相同。这里不需要声称 U 对参数本身凹。

若父 checkpoint 属于 D，则该问题的最优值不低于父模型在同一固定训练分布上的值。若父 checkpoint 不属于 D，此比较不成立；即使 D 非空，强行投影到 D 也可能先损害原目标。保护约束必须定义在实际被保护的对象上：若是非线性输出误差带，其凸性不能由线性参数预算自动推出，须另行证明或使用确为凸的充分约束。

## 5. 可实施含义与边界

这给出保留原非线性输出和原 MSE 的一个精确凸子问题。它与此前仿射输出或仿射误差平方的精确 SOCP 不同；本稿没有给 sigmoid/tanh 加平方误差新的 SOCP 表示、闭式最优解或免迭代算法，也没有运行凸求解器。

把目标先做 logit/arctanh 再求线性最小二乘，会改变原重建损失与 NDU 优化问题；目标处在 0、1 或 ±1 时逆映射还可能无穷。裁剪这些目标又引入另一个目标。它们可作为另外声明的候选构造，但不能冒充原问题的全局最优编辑。

若更改 HCSN encoder、boundary/reset、ready、context head 或 decoder 第一层，则 \(h_i\) 不再固定，以上对末层参数的仿射 slab 与凸性结论不能直接沿用。编辑 W 与 b 的有效参数可以保持凸性；同时编辑 LoRA 的两个因子、限制固定低秩或引入离散路由时，也不能自动保留该凸问题。

源代码允许缓存 reconstruction。读取保存的输出可诊断父模型是否满足目标无关区间，并在拥有匹配训练目标时检查二次式符号。该诊断尚不证明浮点输出恰等于实数 sigmoid/tanh，也不证明整个编辑预算内都满足凸域；真正的参数约束还需要匹配的隐藏状态、末层权重、预激活和误差约定。

下一实际步骤应先固定已保存产物、其输入与代际身份，检查这些条件，再决定是否构造新候选。所有曾用于模型选择的数据继续标为已暴露开发数据；不能通过重新命名 validation/test 获得新的确认集。本稿自身新增实际前向、求解、编辑和收益测量均为 0。
