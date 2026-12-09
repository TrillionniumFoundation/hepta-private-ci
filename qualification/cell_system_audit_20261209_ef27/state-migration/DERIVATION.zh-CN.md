# Temporal Cell 跨参数版本的状态迁移：可证明边界

## 范围与已有工作

本推导对照实际仓库源码 `60f4d38498221be8083edd5e7ab19b8c7fcc8de8`：

- [PRED-1 Model](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/60f4d38498221be8083edd5e7ab19b8c7fcc8de8/scripts/hepta_pred1/models.py)
- [CfC](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/60f4d38498221be8083edd5e7ab19b8c7fcc8de8/scripts/hepta_cells/cfc.py)
- [TemporalKernel](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/60f4d38498221be8083edd5e7ab19b8c7fcc8de8/scripts/hepta_cells/temporal.py)

精确字节与 Git blob、SHA256 在 `source_manifest.json`。这是一份固定研究源码，不声称它已合并到 main，也不声称包含之后所有优化器修复。测试使用温和数值域，不重新研究此前极端数值反例。

审阅 `FULL_AUDIT_2347.zh-CN.md` 第 9.5–9.8 节后明确已有边界：

- #8211 已比较真实 GRU/diag/CfC 的 RTRL、BPTT 与有限差分。
- #8221（`94cdb50...`）已区分新参数全历史 replay、旧状态 stop-gradient、encoder 字节不变的 readout-only rebind；readout-only 的 h/E 保留不是本研究新发现。
- #8227（`1aea731...`）已验证优化器完整 p/m/v/steps 身份及其消费。

本研究的新切片是：**原生 GRU/diag/CfC 的隐藏坐标置换、相应 Adam moments 传输、多步轨迹保持及一般参数漂移的可计算误差界**。不增加产品迁移 API，不修改 owner 权限，也不伪造 wrapper 的 state identity。

## 1. 状态迁移的真正条件

以行向量表示实际代码的状态。旧版本为

\[
h_{t+1}=F_\theta(h_t,x_t),\quad y_t=G_\phi(h_t,a_t).
\]

如果存在迁移 M，使得在声明域内

\[
M(F_\theta(h,x))=F_{\theta'}(M(h),x),\qquad
G_{\phi'}(M(h),a)=G_\phi(h,a),
\]

并且新初态等于旧初态经 M 的像，则对同一外部输入/action 序列，归纳立即给出完整轨迹等价。这个条件叫动力系统共轭；只让切换点的输出相同，不能推出后续等价。

状态迁移也可以只保证新版本的条件初态合法，而不保持旧函数；这时必须明示新目标。旧历史在新参数下 replay 得到的状态一般不等于保留的旧状态。若 action 反过来影响环境，本推导的固定输入结论不能自动推广到政策改变后的环境轨迹。

## 2. 线性系统：相似变换成立，但有表示域条件

对于真正的仿射线性状态模型

\[
h^+=hA+xB+b,\quad y=hC+d,
\]

取任意可逆 T，设 h'=hT，则

\[
A'=T^{-1}AT,\quad B'=BT,\quad b'=bT,\quad C'=T^{-1}C.
\]

这在实数下严格保持轨迹。它并不要求 T 正交，但浮点误差会受 T 和 T^{-1} 的条件数放大。若只允许对角 A，普通 T 可能使 A' 稠密，已离开允许的模型族。

实际 `diag_ssm` 为

\[
\alpha=\sigma(d),\quad n(x)=\tanh(xW_x+b_x),\quad
h^+=\alpha\odot h+(1-\alpha)\odot n(x).
\]

它对 h 线性，对输入具有 tanh 非线性。不能把任意线性系统相似变换直接套用到其参数：一般的 \(n(x)T\) 不存在等价的同宽 tanh-affine 表示。即便对角 T 与衰减矩阵交换，tanh 也不与一般缩放交换。具有特殊退化参数的额外对称性需另证。

## 3. 三种真实内核的 permutation 共轭

令 P 为置换矩阵，代码的 `perm=[2,0,3,1]` 表示 \(h'=hP=h[:,perm]\)。所有输入和输出类别、action、时间 dt 坐标保持不变。

### GRU

真实代码为

\[
z=\sigma(xW_z+hU_z+b_z),\quad
r=\sigma(xW_r+hU_r+b_r),
\]
\[
n=\tanh(xW_n+(r\odot h)U_n+b_n),\quad
h^+=(1-z)\odot h+z\odot n.
\]

注意这里是 z 插值到 n；不要误用另一个 GRU 约定，也不要把 `r*h` 移到 `h@Un` 后。

对 q∈{z,r,n} 取

\[
W'_q=W_qP,\quad U'_q=P^TU_qP,\quad b'_q=b_qP.
\]

逐坐标非线性和 Hadamard 乘法与 permutation 交换，所以 z'=zP、r'=rP、n'=nP、h'^+=h^+P。

### diagonal SSM

取 \(W'_x=W_xP,b'_x=b_xP,d'=dP\)，则 \(\alpha'=\alpha P\)，同样得到 h'^+=h^+P。这里衰减仍为对角，未离开原模型族。

### CfC

真实代码取 s=[x,h]，dt=x 的最后一维，

\[
f_j=\tanh(sW_{fj}+b_{fj}),\quad
g=\sigma((sW_{ta}+b_{ta})dt+sW_{tb}+b_{tb}),
\]
\[
h^+=(1-g)\odot f_1+g\odot f_2.
\]

令 \(R=\operatorname{diag}(I_d,P)\)。对 q∈{f1,f2,ta,tb} 取

\[
W'_q=R^TW_qP,\quad b'_q=b_qP.
\]

于是 f'_j=f_jP、g'=gP，轨迹共轭成立。dt 坐标不置换；dt=0 在这个实际方程中也不是 identity transition。

### 共享 action-conditioned head

真实 head 是

\[
v=\tanh([h,a]W_h+b_h),\quad y=vW_y+b_y.
\]

令 \(S=\operatorname{diag}(P,I_a)\)，只改 \(W'_h=S^TW_h\)，其余 head 参数保持原值，就能保持 logits。head 内部 v 的坐标没有置换，不能把 Wh 的输出列也随意置换而不同时变换 bh/Wy。

## 4. Adam 迁移：置换可行，一般坐标变换不能只搬 diagonal moments

上面的所有参数映射整体构成扁平参数空间的置换 Q。相同数据、目标和求导语义下，实数梯度满足 \(g'=Qg\)。取

\[
p'=Qp,\quad m'=Qm,\quad v'=Qv,\quad t'=t.
\]

真实代码的全局 L2 裁剪范数在实数下保持不变；beta1=.9、beta2=.999、epsilon=1e-8、lr 和 clip 不变时，逐坐标 Adam 下一步满足 \(p'^+=Qp^+\)。因此必须一并搬运 m、v、step；只搬权重和 hidden 不足以保持训练轨迹。清零 m/v/step 定义了另一个优化过程，不具有此等价性，也不必然总比保留 moments 好或坏。

若扩展到 signed permutation，m 与梯度带符号迁移，v 只置换而不带符号；本实验仅测试普通 permutation，不偷换成 signed 版本已经验证。

一般线性重参数化 \(p'=Rp\) 的梯度为 \(g'=R^{-T}g\)。一阶矩可线性变换，但二阶矩的正确对角为

\[
\operatorname{diag}(R^{-T}\,\mathbb E[gg^T]\,R^{-1}),
\]

通常需要旧梯度的交叉二阶矩；普通 Adam 只保存逐坐标 v，信息不足。即便能重建该矩，逐坐标预条件和裁剪也通常不保持任意线性坐标等价。最简单的一维缩放 p'=cp，m'=m/c，v'=v/c²，在相同 lr、固定 epsilon 下已经不满足 \(\Delta p'=c\Delta p\)；不能仅凭状态系统相似变换就宣布 Adam 轨迹也等价。

## 5. 一般参数更新的误差界

在共同可达域上，假设新核对状态的 Lipschitz 常数为 L_t，且

\[
\|F_{\theta'}(h,x_t)-F_\theta(h,x_t)\|\le\epsilon_t.
\]

旧/新完整 replay 的误差满足

\[
e_{t+1}\le L_t e_t+\epsilon_t,
\quad
e_T\le\left(\prod_{j=0}^{T-1}L_j\right)e_0+
\sum_{s=0}^{T-1}\epsilon_s\prod_{j=s+1}^{T-1}L_j.
\]

若 L≤rho<1、epsilon_t≤epsilon，则 \(e_T\le rho^T e_0+epsilon(1-rho^T)/(1-rho)\)。实际 GRU 和 CfC 并不自动满足 L<1。GRU 的 sigmoid/tanh 有界只保证状态有界，不保证状态收缩；CfC 的状态敏感性还受 dt 和 time-gate 权重影响。

对于本实验的 diagonal 核，h0=0 时状态处于[-1,1]，新核具有 \(rho=\max_i\alpha'_i<1\)。记 Delta 表示新减旧，可取

\[
\epsilon_t=2\|\Delta\alpha\|_\infty+
\|x_t\Delta W_x+\Delta b_x\|_\infty.
\]

这由 tanh 的 1-Lipschitz 性和 |h_i−n_i|≤2 得出。还可用 \(\|\Delta\alpha\|_\infty\le\|\Delta d\|_\infty/4\) 变成纯参数界。

切换之后，carry 旧 h 与新参数完整 replay 的 h 走的是**同一个新核**，所以两者满足更强恒等式

\[
\Delta h_{t_0+k}=\Delta h_{t_0}\odot(\alpha')^k.
\]

因此可以检查逐坐标真实误差，而不只检查一个宽松上界。对相同新 head，logit 差有

\[
\|\Delta y\|_\infty\le
\|(W_h)_{state}\|_1\|W_y\|_1\|\Delta h\|_\infty,
\]

其中矩阵1范数是最大列绝对和，适用于这里的行向量 infinity 范数。对 softmax probability 还可另行给出 Lipschitz 界；本研究只检查实际 logits。

## 6. 实数等价不等于逐位一致

置换输入到稠密矩阵乘法会改变求和顺序，BLAS、FMA、线程数和向量化也会改变舍入。真实 GRU/CfC 的 permutation 共轭和 Adam 范数相等都是实数陈述。实验同时输出最大误差、相对误差、数值精确相等 `numeric_exact_equal = np.array_equal`，以及检查 dtype、shape、C-order bytes 的真正逐位比较 `bitwise_equal`。这两种精确比较不同：例如正零和负零数值相等但字节不同。只用预先固定的误差门验收，不把 tolerance 内结果表述为 bitwise exact。此观测字段澄清已在云端首跑前完成；未执行 v1 和修改记录保留在 BUILD_REVISION.json。

有限精度递推可写作上述误差界再加逐步实现误差 r_t。没有对 NumPy/BLAS 和超越函数建立严格舍入包络时，实验中的容差通过只是该固定域的数值证据，不能被包装为所有浮点输入的定理。

## 7. 为什么 head-only 更新通常不该清空 hidden

若真实 encoder 的全部参数字节、预处理、时间编码、状态布局和算子代码都未变，且输入历史未因 policy 改变而改变，那么 head-only 版本使用完全相同 F，旧 hidden 对新版本仍是相同历史的充分运行状态。新的 logits 应用新 head 在旧 h 上计算；没有数学理由重置 h。

但是 `kernel_sha256` 当前只覆盖非-head参数，不覆盖算子源码、预处理和时钟，所以这个 hash 单独还不构成完整兼容性证明。当前 wrapper 绑定全 weights_sha256，会保守拒绝旧 state。产品若以后增加 rebind，应保留旧owner/run/cursor和原始历史绑定，并由实际 owner验证这种兼容性，而不是研究脚本改一个hash绕过。

head-only 梯度也不等于 encoder 未变化：旧 Adam m 可能继续驱动 encoder 更新。已有 #8221 已真实验证这个边界。本研究只复用该结论，不重复申报。

## 8. 本研究验收与剩余边界

固定 3 kernels × 5 seeds，3次真实热Adam之后在第4事件切换；比较 4步后缀 hidden/logits、完整replay、原BPTT梯度和真实Adam后继。保留错误hidden、reset、错误moments及清空moments的全部结果；另外1个新参数漂移例检查上述误差恒等式与上界。

所有迁移都在私有 model 副本上完成，直接调用固定源码的方法。未修改 TemporalKernel state 身份，也未增加 adoption API。未经迁移的 wrapper state 在新参数上仍须拒绝。实验不承诺原生Rust daemon状态迁移、真实owner事务、跨进程 exactly-once、实际任务质量或RSI收益。
