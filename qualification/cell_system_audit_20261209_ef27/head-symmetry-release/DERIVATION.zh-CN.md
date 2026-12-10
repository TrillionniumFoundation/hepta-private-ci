# 保持初始 logits 的 head 副本分化：待执行协议的代数依据

## 研究状态与新增问题

本文件只冻结代数和候选协议，未打包、未执行、未新增远端任务。
原有宽化实验的 `source.py` SHA-256
`9b87ee20c42e12d703a1a09ca78b59c1d2c7d9c49073cdc3fb64565a8bebf52d`
及其输入、门槛和原件均不变。先核验该实验，再决定本候选是否值得执行。

固定数值源码仍为 `60f4d38498221be8083edd5e7ab19b8c7fcc8de8`。
原实验已询问：复制后的初始函数能否保持，普通 Adam 后继是否改变，以及共同窄
坐标更新能否保持原轨迹。本候选新增的有限问题是：**能否在初始输出仍严格保持时，
加入与任务梯度有关的可记录不对称，使实际 head 在一次学习后产生不同副本？**
它检查的是一个可复现数值机制；没有产品接入时，不能宣称完成运行时结构可塑性。

仅修改 head 的 outgoing 权重不能打破 recurrent hidden 副本的置换对称。
因此候选不测试新的循环状态容量，也不宣称增加了可辨识函数族、任务收益、七职责
分工或 RSI。即使全部通过，这些更大的 blocker 仍然开放。

head 路径共用，而原宽化实验已经覆盖三种核。最小候选只在一个固定 GRU fixture
上执行五臂各一步；这足以挑战新的 head 分化机制，不需要重复三核、多 seed、
warm moments 和共同窄坐标臂。以下三种核的 drift 上界均为代数推导。

## 1. 全部 embedded 输入上的初始等式

沿用已审阅的完整映射 T：recurrent hidden 从 h=4 扩为 H=8，head 内宽同样
扩为 8。行向量下 J=[I,I]，B=Jᵀ/2，JB=I。原 head 为

\[
v=\tanh([s,a]W_h+b_h),\qquad y=vW_y+b_y.
\]

完整宽化给出 v'=vJ、W'_y=BW_y。现在增加 E∈R^{H×k}，满足

\[
JE=0,\qquad \widetilde W_y=BW_y+E.
\]

于是对每一个旧状态 s 及 action a 的嵌入状态 sC，均有

\[
\widetilde y=(vJ)(BW_y+E)+b_y=vW_y+b_y=y.
\]

循环参数不受 E 影响，所以相同有限输入历史生成的全部 embedded 状态也满足
该等式。这是实数下 logits 的严格保持，有限精度仍须检查；它不覆盖任意非嵌入
wide hidden，也不授予 TemporalKernel 身份重绑定或 owner adoption 权限。

## 2. 排除 softmax 公共方向

令 Π=I_k−11ᵀ/k。softmax/coarsened NLL 的 logit 梯度 δ 满足 δ1=0。
因此任意 clone contrast 若仅为 c1ᵀ，就不会产生任务相关的 head 梯度差。

取

\[
E=\begin{bmatrix}V\Pi\\-V\Pi\end{bmatrix}.
\]

则 JE=0，E1=0。满足 JE=0 的全部线性扰动空间维数为 (H−h)k；移除公共
softmax 方向后，至多有 (H−h)(k−1) 个任务相关 outgoing 扰动方向。
本例 H=8、h=4、k=3，所以该线性空间维数为 8；这不是新增函数维数或任务
能力维数。本候选只使用其中一个固定方向，不探索或选择全部方向。

公共方向负控 E_public=[γ1;−γ1] 仍满足 JE_public=0，所以它也在初始化
embedded 状态上保持 logits。对一般 wide activations，公共方向可能改变全部
logits 的共同偏移，但仍保持概率和 NLL。不得混淆这两个命题。

## 3. 可辨别的梯度差与 batch 相消

令 φ_b=[s'_b,a_b] 为宽 head 的输入，第 i 个原 head 单元的两个副本为 i 与
i+h。δ_b 包含原损失中的样本归一化权重。相同初始 head activation 下，

\[
\Delta q_{b,i}=(1-v_{b,i}^2)\,
\delta_b(E_i-E_{i+h})^\top.
\]

实际 batch 参数梯度差是

\[
G_{W_h[:,i]}-G_{W_h[:,i+h]}=\sum_b\phi_b^\top\Delta q_{b,i},
\qquad
G_{b_{h,i}}-G_{b_{h,i+h}}=\sum_b\Delta q_{b,i}.
\]

单样本非零不保证 batch 非零；features、标签和权重可使它们相消。
应同时保存每个样本的真实 BPTT 梯度及 batch 梯度，验证归一化关系。

### 固定且可解析的 fixture

使用实际源码初始化 GRU，d=3、a=2、k=3、h=4、seed=41。随后显式设置该
研究 fixture 的窄 readout：W_y[:,0]=W_y[:,1]=0、W_y[:,2]=κ=1/8、b_y=0。
这是冷初始化的机制实验，不冒称保留了某个已经训练过的 readout。所有 m、v
和 step 保持构造器的零初态。再按完整 T 扩宽。

取 γ=1/8，E_i=γ(1,−1,0)，E_{i+h}=−E_i。两条 episode 与 action 完全相同。
由于初始前两类 logits 相同，p_0=p_1；第三类 logit 为 κΣ_i v_i。
由 |v_i|≤1，

\[
y_2\in[-1/2,1/2],\qquad
\frac{e^{-1/2}}{2+e^{-1/2}}\le p_2\le
\frac{e^{1/2}}{2+e^{1/2}}.
\]

正控的两条标签均为类别 0。平均 NLL 下，两个副本的 bias 梯度为

\[
G_{b_{h,i}}=(1-v_i^2)(\kappa p_2/2-\gamma),\qquad
G_{b_{h,i+h}}=(1-v_i^2)(\kappa p_2/2+\gamma).
\]

因 γ=κ>0、0<p_2<1，它们符号相反。实数有限 preactivation 有 1−v_i²>0；
浮点 tanh 可能饱和为 ±1。因此协议要求实际最小 1−v_i²≥10⁻⁶；不满足就保留
失败，不换 seed、不重调扰动幅度或重新构造输入。

batch 相消负控使用同样两条输入，标签改为类别 0 和类别 1。单样本的 E 投影
分别为 −γ 和 +γ，平均后精确相消，副本的 Wh/bh 梯度差为零。同时
G_by[2]=p_2>0，所以不是完全没有学习信号：原 Adam 仍必须实际推进一步。

公共方向负控使用 active 标签，但 E 换为 ±γ(1,1,1)。每一个样本的公共
方向投影均为零，无需依靠跨样本相消。以上零等式均为实数结论；实际有限精度
比较使用预先冻结的容差，并保留原始数值。

## 4. 一步 Adam 及“离开 T”陷阱

原源码对整个参数向量采用共同的正 clip 比例 s，再执行 Adam。
在本候选零 moments、step=0 的冷初始化下，任一坐标的第一步为

\[
\Delta\theta=-\eta\frac{sg}{|sg|+\epsilon},\qquad\epsilon=10^{-8}.
\]

实数函数 u↦u/(|u|+ε) 严格单调。故正控中相反符号的两个 bias 梯度必然
产生相反的参数更新；这不依赖两个不同 arm 的全局 clip 比例相同。
在合法的空历史零状态、action=0 probe 中，head preactivation 就是 bh，
故不同 bias 会形成不同 head activations。该 probe 必须实际记录。

E 非零时，初始参数已经人为离开 image(T)。把这个初始残差称作学习突破是
循环论证。协议必须分别记录：初始 θ' 的残差、去除固定 E 后的残差，以及
一次更新后 R_T(θ'−E)。其中 R_T=I−TT⁺，T⁺ 是该复制映射的 Moore–Penrose
左逆。还要直接比较 Wh 的配对列、bh 配对坐标与 probe 激活，避免以综合范数
掩盖“仅 Wy 被人为改写”的事实。

正控要求更新后 θ'−E 出现非零 residual，且 Wh/bh 或 probe 指标确实分化。
公共方向和 batch 相消负控要求相关差异处于容差内。也报告 recurrent hidden
的复制残差：E 仅作用在 head output 单元，recurrent hidden 的置换对称仍被
模型、输入和确定性 Adam 保持，因此不会自动激活新的 recurrent 自由度。

即使 head activation 不同，特殊输入、退化参数、冗余函数等仍可能压缩它；不能
据此推断已经扩大可辨识函数族。任务收益更需要独立的保持性和成本比较。

## 5. 最坏 logit drift：明确比较对象

定义矩阵范数 ||M||₁=max_j Σ_i |M_ij|，所以行向量满足
||xM||∞≤||x||∞||M||₁。令基线为零 E arm，扰动 arm 的 readout 差分解为
W_y^E−W_y^0=E+R_y。基线仍保持 head clone 对称，所以 v^0E=0。于是

\[
\|y^E-y^0\|_\infty\le
\nu\,\|W_y^0+E\|_1+\|R_y\|_1+\|\Delta b_y\|_\infty,
\]

其中 ν=||v^E−v^0||∞≤2。若 action 有界 ||a||∞≤A，令 F=max(1,A)，则

\[
\nu\le\min\{2,\ d_t\|W_{h,\mathrm{state}}^0\|_1
+F\|\Delta W_h\|_1+\|\Delta b_h\|_\infty\},
\]

d_t=||s_t^E−s_t^0||∞，可由下一节的递推上界得到。初始化时 d_t、ΔWh、
Δbh、R_y、Δby 均为零，所以该界确实返回零，没有把不可见 E 当成初始 drift。

冷 Adam 首步每坐标 |Δθ|≤η。在 η=.003、H=8 下，两个实际学习 arm 之间
每坐标更新差≤2η，因此 ||R_y||₁≤2Hη、||Δby||∞≤2η。
本 fixture ||BW_y+E||₁=1，零 E arm 一步 readout 改变≤Hη，所以

\[
\|y^E_1-y^0_1\|_\infty\le2(1+H\eta)+2H\eta+2\eta=2.102.
\]

若比较扰动 arm 一步之后与完全不更新的旧 parent，更新差上界改为 η，得到

\[
\|y^E_1-y_{\mathrm{parent}}\|_\infty\le2+H\eta+\eta=2.027.
\]

这些是实数下、任意合法有限输入历史上的宽松上界；无需声称输入分布保持。
它们远不足以当作旧能力保留标准。实际有限精度核验会用记录的参数差与下述
有限时域状态界计算更紧的上界，另加冻结的 10⁻¹⁰ 数值核验余量；这也不是
所有 IEEE 输入的舍入误差证明。初始 logits 严格保持与学习后 drift 必须分开。

## 6. 三种真实递推的状态差上界

三种核从零初态出发，在实数合法输入上始终满足 ||s_t||∞≤1，所以总有 d_t≤2。
比较两个参数集，Δ表示参数差，输入完全相同且 ||x_t||∞≤X。下面所有不等式
均可从实际参数范数计算，d_0=0；结果取与 2 的较小值。

### diagonal SSM

令 α^E=σ(decay^E)，ρ=max α^E<1，q=max(1−α^E)，
ε_n=X||ΔWx||₁+||Δbx||∞，ε_α≤||Δdecay||∞/4。则

\[
d_t\le\rho d_{t-1}+q\epsilon_n+2\epsilon_\alpha
\le(q\epsilon_n+2\epsilon_\alpha)\frac{1-\rho^t}{1-\rho}.
\]

数值实现应直接使用 Σ_{j=0}^{t−1}ρ^j，或在浮点计算得到 ρ=1 时使用 t；
不能把实数 sigmoid 严格小于 1 推成浮点保证，也不能在该分支计算 0/0。

### GRU

对 z/r 定义 ε_q=X||ΔWq||₁+||ΔUq||₁+||Δbq||∞，
u_q=||Uq^E||₁。由 sigmoid 的 1/4 Lipschitz 性，

\[
d_z\le\min(1,(\epsilon_z+u_z d_{t-1})/4),\quad
d_r\le\min(1,(\epsilon_r+u_r d_{t-1})/4).
\]

候选实际采用 (r⊙s)Un，故令 ε_n=X||ΔWn||₁+||ΔUn||₁+||Δbn||∞，

\[
d_n\le\min(2,\epsilon_n+u_n(d_{t-1}+d_r)),\qquad
d_t\le\min(2,\max(d_{t-1},d_n)+2d_z).
\]

这是保守递推界，未假设一般 GRU 全局收缩。

### CfC

令 Z=max(X,1)、0≤dt≤D，u_q=||W^E_{q,hidden-input}||₁，明确取扰动参数集
的 hidden-input 行范数（也可以用两模型范数的最大值作更保守上界）；
ε_q=Z||ΔWq||₁+||Δbq||∞。实际 default CfC、无 backbone 时，

\[
d_{f_j}\le\min(2,\epsilon_{f_j}+u_{f_j}d_{t-1}),
\]
\[
d_g\le\min\{1,[D(\epsilon_{ta}+u_{ta}d_{t-1})
+\epsilon_{tb}+u_{tb}d_{t-1}]/4\},
\]
\[
d_t\le\min(2,\max(d_{f_1},d_{f_2})+2d_g).
\]

这里的 dt 是同一观测的最后一维，不对两个模型使用不同时间输入。

## 7. 冻结的最小工程范围与计账

一个 GRU fixture，五臂：active-zero、active-effective、active-public、
balanced-zero、balanced-effective。每臂一次实际原 Model.fit_step，无 warm
update、无 narrow-reference 训练、无共同参数 carrier、无后续自适应轮次。

每臂先实际 BPTT 存原始梯度，原 fit_step 内部再实际 BPTT，共 5×2=10 次；
balanced-effective 另外对两条单样本各做一次真实 BPTT，用于相消核验。
因此一共 **12 次 source BPTT，全部为 wide；5 次实际 Adam 更新**。
直接记录的 loss_and_grads 入口为 7 次，fit_step 内部嵌套为 5 次。
逐样本梯度先按单样本损失求出，二者平均后才与双样本 batch 梯度比较。

前向/streaming probe 不冒充 BPTT，构造器、普通预测、loss-only 计算与归档成本
分别计数。源数据、所有 p/m/v/step、raw gradients、clip 比例、未通过的门、
JSON/stdout 和调用/CPU账均须保留。不得将 5 个工程更新计作 5 个科学样本。

当前判断：若原宽化的双门槛未通过，先处理原问题，本候选不执行。若已通过，
本候选有一个明确新增的可辨别问题，且只需上述 5 个更新；它可以建立“保初始输出
与数据相关 head 分化可以同时发生”的数值原件。是否值得执行由根任务在查看当前
原件后决定，不为累计运行时长扩大核种、seed 或更新步数。

## 8. 既有理论与新颖性范围

[Net2Net，ICLR 2016，§2.3](https://arxiv.org/pdf/1511.05641)讨论复制后的对称性
及 dropout/随机化；其无随机化时的普通小噪声建议只近似保持 teacher 函数。
这里 JE=0 的严格等式由本文件的线性代数负责，不把它说成该文已经给出的完全
相同构造，也不声称本轮已证明这一细化的新颖性。

源码依据为原始 [Model](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/60f4d38498221be8083edd5e7ab19b8c7fcc8de8/scripts/hepta_pred1/models.py)
和 [CfCModel](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/60f4d38498221be8083edd5e7ab19b8c7fcc8de8/scripts/hepta_cells/cfc.py)。
所有公式均按这两个源文件中的矩阵方向、head 与优化器顺序书写。
