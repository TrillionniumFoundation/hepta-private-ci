# 实际 Hepta 时序核的隐藏单元复制：函数保持与学习继承的边界

## 研究身份

固定源码：60f4d38498221be8083edd5e7ab19b8c7fcc8de8。
对象是该版本 Python PRED-1 Model 的 GRU、diag_ssm，以及实际 CfCModel。
本研究不修改这些文件，不伪造 TemporalKernel 身份，不调用 owner adoption，
不把一个数值核扩宽等同于软件 CellSplit、七职责分化或 RSI 收益。
所有新产物独立保存，既有 state_migration_research 原件不变。

这是既有函数保持扩宽思想在三种具体 Hepta 递推、实际两层 head 与优化器上的
接口和数值核验。Net2Net 的 Net2WiderNet 已提出复制单元并按复制数分摊输出权重；
不能把这项原理申报为本轮新发明。[Chen、Goodfellow、Shlens，ICLR 2016](https://arxiv.org/pdf/1511.05641)。

μP 研究宽度变化下的参数化、特征学习尺度及超参数迁移；它并不自动保证任意
有限宽度、已训练网络和 Adam moments 的逐步轨迹完全保持。这里只引用这个
范围区别，不声称实现了 μP。[Yang、Hu，ICML 2021](https://proceedings.mlr.press/v139/yang21c/yang21c.pdf)；
[Tensor Programs V，NeurIPS 2021](https://proceedings.neurips.cc/paper_files/paper/2021/file/8df7c2e3c3c3be098ef7b382bd2c37ba-Paper.pdf)。

## 1. 复制矩阵及其必要条件

窄隐藏宽度为 h，宽隐藏宽度为 H。行向量约定下取

\[
C\in\{0,1\}^{h\times H},\qquad
C_{i,j}=\mathbf1[g(j)=i].
\]

C 每列必须恰好有一个 1，且每个原坐标至少出现一次。令

\[
r_i=|\{j:g(j)=i\}|>0,\quad D=\operatorname{diag}(r_i),\quad
A=C^\top D^{-1}.
\]

于是 CA=I_h。h'=hC 把旧状态复制到新坐标；A 把一个复制组取平均。
对逐坐标函数 σ、tanh，以及逐坐标乘法，均有

\[
\sigma(zC)=\sigma(z)C,\quad
\tanh(zC)=\tanh(z)C,\quad
(uC)\odot(vC)=(u\odot v)C.
\]

一般稠密矩阵不满足这些性质，不能将以下公式扩大为任意线性扩维。
在要求同一个 C 对所有输入同时与 tanh、sigmoid 交换的这个限定类中，
one-hot 条件还可以反推：tanh 三阶 Taylor 项要求每列 c 满足
(Σc_i z_i)³=Σc_i z_i³；混合项迫使至多一个非零系数，非零系数只能为 ±1。
再代入 sigmoid 的 z=0 条件得到每列和为 1，故只能为 +1。
这不排除退化参数或对 gate/state 使用不同映射的其他特殊构造。
实验固定 h=4、H=8，g=[0,1,2,3,0,1,2,3]，每个 r_i=2。
因此 C=[I,I]、A=[I;I]/2。比例 1/2 可精确表示，仍不能保证全部浮点运算逐位相同。

## 2. 实际 GRU

源码采用

\[
z=\sigma(xW_z+hU_z+b_z),\quad
r=\sigma(xW_r+hU_r+b_r),
\]
\[
n=\tanh(xW_n+(r\odot h)U_n+b_n),\quad
h^+=(1-z)\odot h+z\odot n.
\]

对 q∈{z,r,n} 定义

\[
W'_q=W_qC,\qquad U'_q=AU_qC,\qquad b'_q=b_qC.
\]

在 h'=hC 上，h'U'_q=hCAU_qC=hU_qC，故 z'=zC、r'=rC。
候选分支必须按源码的 (r⊙h)U_n 处理，不能改为 r⊙(hU_n)。
由逐坐标乘法与复制交换，n'=nC，最终得到

\[
F_{\theta'}(hC,x)=F_\theta(h,x)C.
\]

新初态是旧初态的复制，所以任意固定有限输入历史都保持嵌入状态轨迹。

## 3. 实际 diagonal SSM

源码为

\[
\alpha=\sigma(d),\quad n=\tanh(xW_x+b_x),\quad
h^+=\alpha\odot h+(1-\alpha)\odot n.
\]

定义

\[
W'_x=W_xC,\quad b'_x=b_xC,\quad d'=dC.
\]

则 α'=αC、n'=nC，同样有 h'^+=h^+C。衰减仍然逐坐标，未引入稠密状态矩阵。
不应保留宽模型构造器重新生成的 linspace 衰减；它们必须由旧 decay 参数复制。

## 4. 实际 CfC

该版本是 default CfC、无额外 backbone。令 z=[x,h]，dt 是 x 的最后一维：

\[
f_j=\tanh(zW_{fj}+b_{fj}),\quad
g=\sigma((zW_{ta}+b_{ta})dt+zW_{tb}+b_{tb}),
\]
\[
h^+=(1-g)\odot f_1+g\odot f_2.
\]

令 C_x=diag(I_d,C)、A_x=diag(I_d,A)，其中 d 是外部输入宽度，故 C_xA_x=I。
对 q∈{f1,f2,ta,tb} 定义

\[
W'_q=A_xW_qC,\qquad b'_q=b_qC.
\]

z'=zC_x，故 z'W'_q=zW_qC，各分支和 gate 均为原分支复制，最终 h'^+=h^+C。
dt 与所有外部输入坐标不变。dt=0 不是该实际 CfC 的 identity transition。

## 5. 不能遗漏实际两层 action-conditioned head

三种核都使用

\[
v=\tanh([h,a]W_h+b_h),\qquad y=vW_y+b_y.
\]

实际构造器把 head 内宽也设为 hidden_dim，故 h=4→H=8 同时扩宽 recurrent
hidden 和 head 的 v。为了区分两个角色，先为 v 引入另一复制矩阵
J∈R^{h×H} 及其平均矩阵 B，使 JB=I。实验使用 J=C、B=A。
令 C_a=diag(C,I_a)、A_a=diag(A,I_a)，定义

\[
W'_h=A_aW_hJ,\quad b'_h=b_hJ,\quad
W'_y=BW_y,\quad b'_y=b_y.
\]

由 [hC,a]=[h,a]C_a 得到 v'=vJ，故

\[
y'=vJBW_y+b_y=y.
\]

注意输入 action 的行不乘 1/2；它们只随 head 输出列复制。
state 输入行需要平均补偿。仅复制 hidden、仅扩大 Wh 输入行、或忘记 Wy 的
1/r 补偿都不是完整映射。

历史动作只有在调用者将其放入 x 后才进入递推；candidate action 在这里进入
预测 head。公式不假定 Hepta 所有普通调用已自动完成真实行动反馈装配。

在固定 d=3、a=2、输出维数 k=3 时，实际参数数目为：

| 核 | 窄 h=4 | 宽 H=8 | 受约束独立自由度 |
|---|---:|---:|---:|
| GRU | 139 | 403 | 139 |
| diag_ssm | 63 | 155 | 63 |
| CfC | 171 | 499 | 171 |

参数量是实际 shape 总和，不能按“宽度加倍”假设参数只翻倍。

## 6. 首次函数保持不保证后继 Adam 相同

全部参数映射合成一个固定、单射、非正交线性算子 T，宽参数为 θ'=Tθ。
前向恒等式说明 L_wide(Tθ)=L_narrow(θ)，但不说明普通 wide 更新满足
θ'^+=Tθ^+。

最小反例就在实际 Wy：令一个非零 head activation v_i 复制 r 次，每份输出权重
为 w_i/r。初始 logits 不变。设一个非零梯度 g=∂L/∂w_i，零初始 moments，
全局裁剪不激活，第一步 Adam 保持源码的学习率 η 与 ε=1e-8。
每份宽 Wy 的梯度仍为 g，而不是 g/r。因此每份权重变化为

\[
\Delta w'_j=-\eta\,{g\over |g|+\epsilon},
\]

合并后变化为 -rηg/(|g|+ε)，窄模型只有 -ηg/(|g|+ε)。
这在首次 forward 保持的同时就否定了“简单复制 moments 后仍保持原训练轨迹”
的普遍陈述。可以令初始 Wy=0、head bias 产生非零 activation，使第一步 head
内部梯度为零；by 的相同变化不消除上述差异。

有热 moments 时，还必须区分以下两个不同的错误候选：

1. 仅按复制索引扩展 m/v，不对输入复制组作平均补偿。
2. 将参数的同一个 T 同时用于 m 和 v。

前者没有处理梯度坐标缩放；后者也不代表二阶梯度 moments 的正确变换。
一般的梯度坐标缩放 b 要求 m 缩放 b、v 缩放 b²，且固定 ε、全局 clip 范数
及不同参数块的尺度仍会破坏 naive 等价。只调整一个全局学习率通常也不够：
输出 Wy 的更新需要 1/r，而某些输入/偏置块不需要同样的比例。

“非等价”不等于宽模型一定更差；它说明这是另一条学习轨迹，必须重新评价。
首次输出保持不授予后续能力、保留性、净收益或持续学习资格。

## 7. 有约束的共同窄参数更新

对于相同完整损失、相同标签/mask/样本权重、相同历史及求导边界，有

\[
g_\theta=T^\top \nabla_{\theta'} L_{\rm wide}(T\theta).
\]

这里不能添加只作用在 wide 参数上的 weight decay、参数数量惩罚，或改变 BPTT
初态/stop-gradient 语义后仍套用等式。实际验证使用原共同 coarsened NLL、
完整 batch 从零初态 BPTT、同一数据和 mask，不加额外正则。

对矩阵块 Y=LXR，Frobenius 内积下的 pullback 为

\[
\nabla_X=L^\top(\nabla_Y)R^\top.
\]

因此 GRU U 的 pullback 是 Aᵀ G'_U Cᵀ；输入 W 为 G'_W Cᵀ；
CfC 为 A_xᵀ G'_W Cᵀ；Wh 为 A_aᵀ G'_Wh Jᵀ；
Wy 为 Bᵀ G'_Wy；复制偏置为 g'_b Jᵀ 或 g'_b Cᵀ。

正确的受约束更新顺序是：

1. 宽模型在 Tθ 上计算真实原始 BPTT 梯度。
2. 用 Tᵀ 回传到共同窄参数。
3. 在窄坐标计算原全局 clip 范数。
4. 使用原窄 m/v/step、lr、β1、β2、ε 执行原 Adam。
5. 将更新后的共同参数重新映射为 Tθ⁺。

只要窄坐标更新规则和输入序列相同，实数下可按更新次数归纳得到与原窄训练
一致的 θ、m、v、step，以及宽实现与窄实现相同的 logits。
这叫共同窄参数上的受约束更新，不是 Euclidean wide-space projected Adam。
后者的正交投影涉及 T(TᵀT)⁻¹Tᵀ，不能与本算法的坐标回传混用。

实验复用未修改源码的 Model.fit_step；受约束臂以一个明确的私有
GradientCarrier 对象提供真实 wide BPTT 的 pullback 梯度，
然后由原 Adam 代码更新窄 p/m/v/step。它不会冒称那次梯度调用来自 narrow BPTT，
也不修改 Model/CfCModel 类或 TemporalKernel 身份。

## 8. 扩宽何时才增加可用自由度

始终保持 θ'=Tθ 和 h'=hC 时，函数仍处于旧窄假设类，新增数组和运算不代表
新增智能或任务能力。甚至在完全对称、确定性训练和相同逐坐标超参数下，
未经显式约束的复制模型也可能保留复制组对称，只是以另一种有效学习规则
沿同一个窄函数类运动。不能把 Adam 后继不同直接解释成已经出现新分工。

要利用宽模型的新自由度，必须有允许离开原对称子空间的过程，例如明确的新数据
分工、适当的非对称约束或扰动；分工必须实际使 clone 的输入、掩码或梯度不同，
给所有 clone 更多相同样本仍不破坏对称。那之后原轨迹等价不再成立，需要另做旧能力保留、
信用分配和任务收益实验。本研究不安排该阶段。

## 9. 预定核验与严格范围

固定 3 kernels×2 seeds，共 6 案例。每例 2 个真实 warm Adam steps，
然后四臂各 2 个 continuation steps：原窄 reference、wide 原样复制 moments、
wide 的 Tm/Tv、共同窄参数 pullback。总计 60 个真实 Adam steps。
初次前向/中途 hidden 复制，以及每步之后 fresh replay 的输出保持分别检查。

负控包括忘记 Wy 的平均补偿、错误的 hidden（新增坐标清零）、
两种标准 wide Adam moments 方案。原始所有 seed 结果均保存；
不挑 seed、不改容差、不过门也保留数组和失败记录。

每次更新后的能力比较从相同历史完整 replay 开始，不偷换为跨参数变化 carry
旧 hidden 已经合法。任意参数改变下的状态迁移信息限制仍然适用。
初次 midstream 映射只针对已经证明函数保持的扩宽。

实数证明和有限浮点检验分开：C-order 原始字节比较、数值精确比较、
预先冻结绝对/相对容差均单独报告。测试数据是固定温和数值域，
不是所有浮点输入的舍入包络。测试不会产生独立任务效用样本，
不会验证整个软件 cell 分裂、消息转移、owner 权限或七职责必要性。

## 10. 静态复核

另一个审阅者独立检查了复制矩阵的 one-hot/满覆盖条件、实际 head 内宽、
相同完整损失与 BPTT 初态条件，以及 pullback 与正交投影的区别。
当前文档已写入这些条件。该复核未执行模型或训练。
