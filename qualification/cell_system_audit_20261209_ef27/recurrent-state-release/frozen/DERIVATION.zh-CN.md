# 从头部输入零空间向递归状态克隆传递不同梯度

状态：**纯推导与源代码对应；未打包、未执行、未建立新的冻结实验协议。** 本文件不修改此前 JE=0 头部实验，不把新推导写成其实测结果，也不作首创声明。

## 1. 与此前研究的关系

此前 JE=0 实验扰动的是头部的输出权重 Wy，释放了头部克隆的梯度和参数对称，递归状态克隆仍相同。这里研究另一条明确的链路：在 head 的 **state→head 输入块**中加入 D，满足 `CD=0`，以保留所有初始嵌入状态的 logits，同时让反向传播送到不同 recurrent 克隆的伴随量不同。

本推导得到三个结论：

1. `CD=0` 严格保证初始所有嵌入状态的头部函数保持。它不仅针对零态或有限 probe，也不依赖训练 label。
2. 实际损失下 recurrent 克隆的梯度差是 `q′(D_j−D_j′)^T`。D 不为零并不保证该量不为零；`DJ^T=0` 是一类非零但完全无效的对照。
3. 对源码允许的一个受控、冷矩、单步构造，可以解析证明 GRU、diagonal-SSM 和 CfC 的 recurrent bias 克隆在一次原 Adam 后不同，并在下一次相同零输入时产生不同递归状态。这里证明的是这项机制，不是新增可识别函数维数、学习任务收益或完整 cell 分裂。

数值源固定为 `60f4d38498221be8083edd5e7ab19b8c7fcc8de8`：

- [models.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/60f4d38498221be8083edd5e7ab19b8c7fcc8de8/scripts/hepta_pred1/models.py)：`_head` 第129行，`loss_and_grads` 第221行，`fit_step` 第277行。
- [cfc.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/60f4d38498221be8083edd5e7ab19b8c7fcc8de8/scripts/hepta_cells/cfc.py)：`_step` 第64行，`loss_and_grads` 第79行。
- [temporal.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/60f4d38498221be8083edd5e7ab19b8c7fcc8de8/scripts/hepta_cells/temporal.py)：state identity 检查及 fresh-episode candidate 路径保持有效。

各文件真实 Git blob/SHA256/长度和 AST 定位保存在 `SOURCE_CORRESPONDENCE.json`。没有导入上述模型、生成随机参数、调用 forward/BPTT/Adam 或运行新远端作业。

## 2. 维度、嵌入和初始函数保持

全部状态和激活使用行向量。原 recurrent state 宽度为 h，扩宽后 H；原 head hidden 宽度为 m，扩宽后 M。实际旧源码默认 `m=h`，本次讨论的原代码 4→8 构造取 `m=h=4`、`M=H=8`。区分两组符号是为了不把两种宽度混为同一概念。

令

\[
C\in\{0,1\}^{h\times H},\quad
J\in\{0,1\}^{m\times M}
\]

每列恰有一个 1，且每行至少出现一次。定义

\[
R=CC^T,\quad Q=JJ^T,\qquad
A=C^T R^{-1},\quad B=J^T Q^{-1}.
\]

R、Q 是复制次数的正对角阵，`CA=I_h`、`JB=I_m`。C 和 J 是不同坐标空间的复制矩阵；不能在未检查维度时把二者直接相等。

把原 head 的 Wh 分成 state 块 U 与 action 块 V：

\[
U\in\mathbb R^{h\times m},\qquad
V\in\mathbb R^{a\times m}.
\]

原 head 为

\[
v=\tanh(sU+aV+b),\qquad \ell=vW+c,
\]

其中 W 就是源码 Wy。标准复制后的 head 为

\[
U_0'=AUJ,\qquad V'=VJ,\qquad b'=bJ,\qquad W'=BW,\qquad c'=c.
\]

加入一个固定 D：

\[
U_D'=AUJ+D,\qquad D\in\mathbb R^{H\times M},\qquad CD=0.
\]

对任意嵌入状态 `s′=sC` 和任意相同候选 action a，有

\[
sC(AUJ+D)+aVJ+bJ=(sU+aV+b)J.
\]

one-hot 复制与逐元素 tanh 交换，所以

\[
v_D'=vJ,\qquad \ell_D'=vJBW+c=\ell.
\]

这是对所有嵌入状态与 action 的实数代数恒等式，不需要 s 恰好是某次输入轨迹可达的状态。已有 recurrent 复制映射使相同历史的 state 始终为 sC；因此，在参数更新之前，相同完整历史的初始 logits 也保持。

这项陈述不包括任意非嵌入状态，也不保证 IEEE 浮点密集归约逐位相同。它没有声称参数更新后仍然函数相等。D 一旦把 recurrent 更新推出嵌入约束，之后的 state 通常不再满足 `s′=sC`。

### 对实际三个 recurrence 的复制映射

GRU 对每个 gate `g∈{z,r,n}` 使用 `W_g′=W_g C`、`U_g′=A U_g C`、`b_g′=b_g C`。`r′⊙s′=(r⊙s)C`，所以 candidate、gate 和最终 state 都与 C 交换。

diagonal-SSM 使用 `Wx′=Wx C`、`bx′=bx C`、`decay′=decay C`。扩宽构造函数默认重新生成的八个 linspace rate 必须被真实映射后的旧 rate 替换；直接保留新构造器默认 rate 并不是原函数的继承。

CfC 把输入 `[x,s]` 的右逆扩展为 `L=diag(I_d,A)`，对 `q∈{f1,f2,ta,tb}` 使用 `W_q′=L W_q C`、`b_q′=b_q C`。同一个原输入末列 dt 保持不变，`sigmoid(ta′ dt+tb′)` 与 C 交换。这保持的是源码默认 CfC 方程，不是 LTC 或其他 ncps 模式。

## 3. 递归伴随量如何分化

令 δ 为同一完整损失对 logits 的梯度；若批量损失已按样本权重归一化，δ 已包含该权重。原 head preactivation 梯度为

\[
q=(\delta W^T)\odot(1-v^2).
\]

复制后，由 `B^T=Q^{-1}J`，得到

\[
q'=qQ^{-1}J.
\]

这正对应源码的 `dh=(dl @ Wy.T)*(1-hidden**2)`。源码随后计算 `dfeatures=dh @ Wh.T`，并把前 H 个元素传入 recurrent BPTT。因此初始最终状态的伴随量为

\[
\boxed{\lambda_D'=qU^TA^T+q'D^T.}
\]

若 j、j′ 是同一个旧 state 坐标 i 的两个克隆，A 对应的两行相等，故

\[
\boxed{\lambda_{D,j}'-\lambda_{D,j'}'=q'(D_j-D_{j'})^T.}
\]

这个标量非零才是该样本的真实 recurrent 克隆梯度差。仅有 `D_j≠D_j′` 不够。若 q′ 恰好正交于 D 的 row contrast，仍然没有该梯度差。

与此同时，pullback 回原 state 坐标仍然保持：

\[
\lambda_D'C^T=qU^TA^TC^T+q'D^TC^T=qU^T.
\]

D 提供的是在复制流形的法向方向上的不同梯度，不会凭空增加原损失的信息。若始终先把完整 wide gradient 用原 T 的转置拉回 narrow 坐标，再执行原 narrow optimizer 并重新映射，模型仍留在原受约束函数类。这里要求普通 wide optimizer 允许离开该约束；这与此前已证明的“复制普通 Adam 不等于原学习轨迹”并不矛盾。

### 非零但无效的方向

若同时满足

\[
CD=0,\qquad DJ^T=0,
\]

则 `q′D^T=qQ^{-1}(DJ^T)^T=0`，对所有初始嵌入状态和所有 head cotangent 都成立。其维数为 `(H−h)(M−m)`；D 可以非零且有明显参数差，但对 recurrent credit 没有影响。

在固定 head 激活下，softmax 损失还要求 `δ1_k=0`。令 `Π=I−11^T/k`，D 的某个 row contrast d 是否可能承载任务梯度，取决于

\[
\Pi W^T\operatorname{diag}(1-v^2)Q^{-1}Jd^T.
\]

该量为零，则任意 softmax 有效 δ 都不能通过这条 contrast 产生梯度；该量非零仍需与**实际 δ**的内积非零。在有限实数 preactivation 下，tanh 导数为正，固定激活时的任务方向秩最多为 `min(m,k−1)`；浮点 tanh 饱和则可能进一步降秩。对一个实际非零 q′，所有 D 引起的 state 伴随增量至多覆盖 `ker C` 的 H−h 维；这不是 H−h 个新增任务能力。

一般 batch 的参数梯度还要经过每条历史的 recurrent Jacobian 并相加。单样本伴随差可以在 batch 或多时间步累积中相消，不能把一个局部非零量自动升级为实际参数更新不同。

## 4. 一个能穿过真实 BPTT 与 Adam 的解析构造

下面是纯代数的候选构造，不是已执行的新数据。其目的在于给“某层梯度非零但最终参数仍相同”设置可证明的出口。

取实际默认的 4→8 均匀二复制：

\[
C=J=[I_4\ I_4],\qquad A=B=\tfrac12[I_4\ I_4]^T.
\]

父体是一个明确的受控冷初始化，不是任意训练中 parent：使用原构造器的 recurrent/head 输入参数和 biases，但把原 Wy 的第0、1列设为0，第2列全部设为 `κ=1/8`，by为0，所有 m/v/step 为0。这与先前 JE=0 研究的受控输出 fixture 相同类型；不能把它称为已训练生产父体的无损继续学习。

给一个时间步，x=0，candidate action=0，初始 state=0，单标签允许集合为 `{0}`。原 GRU、diagonal-SSM 和 CfC 都在这个初态得到最后 state=0、head activation=0、logits=0。因此

\[
\delta=(-2/3,1/3,1/3),\quad q_j'=\kappa/6>0\quad(j=1,\ldots,8),
\qquad S=\sum_j q_j'=\frac{8\kappa}{6}=\frac16.
\]

设

\[
L_U=\max_{ij}|(AUJ)_{ij}|,\qquad \rho=1+L_U,\qquad
u=[1,1,1,1,-1,-1,-1,-1]^T,
\]

\[
D_{\mathrm{active}}=\rho u1_8^T.
\]

`Cu=0`，故 `CD_active=0`。对第 i 对 state 克隆，令 `β_i=q′(AUJ)_i^T`，则

\[
\lambda_{i,+}=\beta_i+\rho S,\qquad
\lambda_{i,-}=\beta_i-\rho S.
\]

由于 `|β_i|≤L_U S`，有明确符号余量：

\[
\boxed{\lambda_{i,+}\ge S>0,\qquad \lambda_{i,-}\le -S<0.}
\]

ρ 由同一初始输入权重的固定公式产生，D 此后保持固定。它没有读取 outcome 来选方向；若未来登记实验，仍必须在读结果前固定这个公式和所有门槛。

### 三个原 recurrence 的单步反向传播

| 原 kernel | 这个零输入/零初态的值 | 唯一可能非零的 recurrent 梯度 | 下一次同样零输入的 state |
|---|---|---|---|
| GRU | `z=σ(−1)`，r=1/2，n=0 | `g_bn,j=z λ_j` | `z tanh(bn_j_new)` |
| diagonal-SSM | `n=0`，旧 α 按原坐标复制 | `g_bx,j=(1−α_j)λ_j` | `(1−α_j)tanh(bx_j_new)` |
| CfC | `dt=0`，f1=f2=0，gate=1/2 | `g_bf1,j=g_bf2,j=λ_j/2` | `tanh(bf1_j_new)`，因为两种 bias 的更新相同 |

这里 head Wh 的梯度为0，因为 features=[state,action]=0；Wy梯度也为0，因为 head activation=0。head bh 和 by 的梯度非零。GRU 其他 gate 的梯度因 `n−previous=0`、previous=0、x=0 而为0；diagonal decay 的梯度也因 `previous−n=0` 为0；CfC gate 梯度因 `f2−f1=0` 为0。因此表内 bias 确实是该构造唯一更新的 recurrent 参数。

CfC 原 `_step` 接受非负 dt，所以 dt=0 是其**原数值 kernel**允许的输入。这不表示任意零 elapsed time 都是恒等 transition，也不替代外层 TimeContract 对真实时间、replay 和 cursor 的约束。若目标要求严格正 elapsed time，应另行建立相应构造，不能伪装该零输入 case 已覆盖完整定时 cell。

### 原冷 Adam 确实给不同后态

完整梯度非零且有限时，原 global clip 乘一个共同正数 `c=min(1,5/max(norm,1e−12))`。源码第一步 bias-corrected Adam、原 `lr=η=0.003`、`ε=1e−8` 对一个初始为0的 bias 给出

\[
b^{+}=-\eta\frac{cg}{|cg|+\varepsilon}.
\]

对于上述每个 recurrent bias 对，g 的两边符号相反，故两次更新符号相反。若其正比例因子为 ν（GRU为z，diagonal为1−α_i，CfC每个bias为1/2），则

\[
|b_{i,+}^{+}-b_{i,-}^{+}|
\ge2\eta\frac{c\nu S}{c\nu S+\varepsilon}>0.
\]

下一次相同零输入时，表中的 tanh 严格单调，因此 recurrent states 也不同。该结论包括源码非零 ε 和全局 clip，不需要把 Adam 近似成 sign-SGD。浮点中仍需实际检查有限值、clip比例不下溢和后态差的可辨认余量；不能把实数严格不等式自动当成 IEEE 保证。

还可以给下一次 **fresh 零初态、同一个零输入** 的状态对差一个显式下界。对第 i 对克隆定义

\[
b_{*,i}=\eta\frac{c\nu_i S}{c\nu_i S+\varepsilon}>0.
\]

两边 bias 分别不大于 `−b_*` 与不小于 `b_*`，故

\[
|h^{\mathrm{next}}_{i,+}-h^{\mathrm{next}}_{i,-}|\ge
\begin{cases}
2z\tanh(b_{*,i}),&\text{GRU},\quad\nu_i=z,\\
2(1-\alpha_i)\tanh(b_{*,i}),&\text{diagonal-SSM},\quad\nu_i=1-\alpha_i,\\
2\tanh(b_{*,i}),&\text{CfC},\quad\nu_i=1/2.
\end{cases}
\]

c 是这一次**完整参数梯度**使用的原 global clip 比例，并非预设为1。这里的下一状态来自更新后的模型重新置零状态再输入一个零事件，不是无条件沿用训练结束时的历史状态。CfC 仍采用该原数值核允许的 `dt=0`。这给出了实数机制的辨别余量形式；没有计算其浮点数值、登记未来门槛或增加任何实测 case。

对已有 warm m/v 或非零 step，此符号证明不适用。任意真实 parent 的 optimizer inheritance、旧能力保持、后续持续收益都仍需独立论证和实验。

## 5. 有信息量的负控

### 零 D

普通复制起点和相同数据保持 state clone permutation 对称。它仍会执行真实 Adam，并可能改变等效 narrow 学习轨迹；其作用是核验“普通加宽本身没有释放克隆”这一基线。

### 非零 D，但 head-clone contrast 被回传消掉

令

\[
w=[1,1,1,1,-1,-1,-1,-1],\qquad
D_{\mathrm{null}}=\rho u w.
\]

它和有效 D 使用相同ρ、相同非零元素绝对值与形状，且同样 `CD_null=0`。但 `wJ^T=0`，所以 `D_null J^T=0`，所有初始 embedded state 的 recurrent credit 增量为0。上述单步 fixture 的 by 梯度仍非零，实际 Adam 仍应执行；不是通过全 unknown 标签或零 loss 让更新跳过。

在固定 D_null、相同数据/初态、无额外正则/随机分支、clone-symmetric optimizer 状态条件下，还可按更新归纳：head clone 激活和 cotangent相同，`q′D_null^T=0`，recurrent 更新保持克隆，head输入更新保持复制结构，而固定D_null仍对嵌入状态不可见。这不证明其 nominal wide Adam 与原 narrow Adam 轨迹相同，只说明这类 perturbation 没有给 recurrent 克隆释放有效 credit。

### Batch 相消

再考虑三个完全相同零输入/action样本、labels `[0,0,2]` 的平均 NLL。各自第2类的 δ 分量为 `1/3,1/3,−2/3`，相加为0，故这个受控 Wy 下的 batch q′ 为0。单样本可有相反 recurrent 梯度，实际 batch 却相消。平均 by 梯度为 `(-1/3,1/3,0)`，仍非零，因此它仍是一个真实 Adam 步的非退化负控。

这条 batch 结论是实数代数；原 coarsened-NLL 实现独立形成 log partitions 和权重，有限精度下应按已冻结容差检查残差，不宣称机器位级零。

## 6. 更新后的 drift：可证范围与宽界

初始函数保持不能延续为学习后的普遍等价。下面只针对第4节的一次冷更新，并比较同样的**外部给定 observation 历史与 candidate action**；不覆盖行动改变环境之后的闭环轨迹。

这里两边均从同一 `initial_state=0` 重新播放该外部历史；因此 GRU 的候选与凸组合递推保证两边每一步 `||h_t||∞≤1`。下文 GRU 的 reset 差系数与 `2d_z` 常数使用了这个前提。手工传入任意未界定 hidden 时，不能直接沿用这些常数。

该构造中 Wh 的梯度为0，D保持原值，Wy也保持原值；每个发生变化的 bias 的绝对更新不超过η。比较有效 D 学习模型与零 D 学习模型，写两者 state 差为 d_t。零D基线仍处于复制状态流形，故其 state 乘D为0。设 `Δb_h`、`Δb_y` 为对应head bias差，有

\[
\|\Delta v_t\|_\infty\le\min\{2,\ d_t\|AUJ+D\|_1+\|\Delta b_h\|_\infty\},
\]

\[
\|\Delta\ell_t\|_\infty\le
\|\Delta v_t\|_\infty\|BW\|_1+\|\Delta b_y\|_\infty.
\]

`||·||_1` 是最大绝对列和，适合行向量的∞范数。这个 fixture 中 `||BW||_1=1/2`，保守取 `||Δb_y||∞≤2η`，得到粗略全局 logit界 **1.006**；与冻结 parent 比较时为 **1.003**。这些界很宽，不是 retention 成功门槛，也不是未来实验已经登记的阈值。

### GRU 的逐步界

原 gate/input/recurrent matrices 在该第一步中都未改变，只有 bn 分化。令 `e_n=||Δbn||∞≤2η`、初始 `d_0=0`，可使用

\[
d_z=\min(1,\|U_z'\|_1 d_{t-1}/4),\qquad
d_r=\min(1,\|U_r'\|_1 d_{t-1}/4),
\]

\[
d_n=\min(2,e_n+\|U_n'\|_1(d_{t-1}+d_r)),
\qquad
d_t\le\min(2,\max(d_{t-1},d_n)+2d_z).
\]

这说明即使一次 bias 更新很小，后续固定历史的差仍依赖真实 recurrent 矩阵范数；不能只用 D 的初始零空间条件宣布长期无漂移。

### diagonal-SSM 的较紧界

α和Wx未改变。对各个 wide坐标j，初始零态下有

\[
d_{t,j}\le(1-\alpha_j^t)\min(2,|\Delta bx_j|),
\qquad
d_t\le\|\Delta bx\|_\infty\le2\eta.
\]

这里不需要除以 `1−α`。若将来浮点观测到α恰为1，式子仍可按同一递推解释，不发生几何式的0/0；它也没有恢复被浮点饱和丢失的学习梯度。

### CfC 的逐步界

令 q∈{f1,f2} 的原 hidden-input矩阵块范数为 `u_q=||W_q,hidden′||_1`。本构造只有这两组 bias变化，因此

\[
d_q\le\min(2,u_q d_{t-1}+\|\Delta b_q\|_\infty),
\]

\[
d_g\le\min\{1,(|dt|\|W_{ta,hidden}'\|_1+\|W_{tb,hidden}'\|_1)d_{t-1}/4\},
\qquad
d_t\le\min(2,\max(d_{f1},d_{f2})+2d_g).
\]

以后若允许其他gate/权重更新、warm状态或不同dt输入，该界必须相应补项，不能直接借用当前单步构造。

## 7. head_hidden_dim 的工程作用与不能代替的证据

默认实现把head宽度绑定到recurrent宽度。独立 `head_hidden_dim` 让两种结构成本可以分别研究。对 `input_dim=3,action_dim=2,output_dim=3`，按真实参数shape计数：

| recurrent h | head m | GRU | diagonal-SSM | CfC |
|---:|---:|---:|---:|---:|
| 4 | 4 | 139 | 63 | 171 |
| 4 | 8 | 179 | 103 | 211 |
| 8 | 4 | 347 | 99 | 443 |
| 8 | 8 | 403 | 155 | 499 |

这些是矩阵元素的代数计数，不是本文件新运行的测量。h固定时 `C=I`，`CD=0` 会强制D=0；因此 **只扩head不会凭这个机制释放recurrent复制方向**。扩recurrent而固定head时仍可使用CD=0，但这里方便的非零 `DJ^T=0` 全head-clone对照可能不再存在，需要按实际head宽度重新设计负控。

独立head宽度候选的54例工程契约检查与本推导是两项不同工作。该API扩展不能自动关闭结构继承、真实训练中parent继续学习、跨角色收益或软件cell分裂的研究缺口。

TemporalKernel 将 owner、config、weights、episode、cursor和hidden shape绑定到state，改变head或recurrent权重会改变对应identity。这里没有伪造旧state身份、绕过restore/retime/adoption契约或把原owner的线上state直接换给新参数。

## 8. 新增了什么、还差什么

相对于已完成JE=0研究，本推导新增的是一条**由head输入零空间扰动到recurrent bias/state克隆分化的可证明路径**，并给出非零但无效方向与非退化batch相消的反例。它没有重复“复制初始化保持前向”这一旧结论，也没有把head分化再次记成recurrent分化。

这里选定的 `D_active=ρu1^T` 本身只有秩1：它向不同 state 克隆注入一个固定反对称模式，不能把多个克隆的数值差重新计为多个独立信用方向或新增功能维数。未来如要讨论更高维任务区分，需要另外证明实际数据/损失可激发的独立方向及其可达性。

若要继续实证，最小有价值问题是：原数值代码、原clip/Adam、实际IEEE浮点下，是否按解析预测分化recurrent bias和下一状态，同时负控保持。首先需要单独冻结可辨别门、输入、成本和原件核验方法；当前没有该新协议或job，没有任何新增forward/BPTT/Adam，实测数为 **0**。

即使这一步将来通过，仍需独立处理warm optimizer inheritance、非人工冷fixture、可达任务上的函数差异、retention、受计算预算控制的收益以及跨多个新任务/世代的改进。CD=0只约束初始嵌入函数，不提供这些结论。
