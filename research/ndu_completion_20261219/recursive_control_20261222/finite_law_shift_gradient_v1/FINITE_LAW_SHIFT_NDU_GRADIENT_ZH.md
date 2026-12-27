# 完整 law-shift 下有限合法程序的递归 NDU 训练梯度

v1，source-only 推导和固定数学 fixture 候选。没有运行本文候选 JS、模型、拟合、H 或新的科学数据。本文接续连续／混合稿 V2（自然 bundle 034ba694ed7781d427509268ecb8717d4f8a6102），补其 §9.2 共同-filtration 梯度与 §9.3 有限 score 项之间的接口；不重封、重跑已有结果。

## 1. 合法参数化程序及适用域

外部输入／任务 law \(\rho\)、assessment、风险定义、费用单位和观察权限固定。参数 \(\theta\) 可以改变实际 encoder、forward、decoder、合法随机 actor，以及它们诱导的观察／转移 law；不能自由改变外部标签分布或评价标尺。点表示一个给定方向的总导数。

取有限公开历史树 \(\mathcal H\)，含全部结构上的成功、失败、取消和停止。对参数邻域 \(U\) 要求：

- 公开历史分区、共享 key 等价关系、合法菜单及拓扑在 \(U\) 不变。所有 physical/paid/held/commit/clock 约束仍成立；零频分支的硬可行性也保留。
- 可用状态由已执行服务更新：
  \(x_\emptyset=\operatorname{Enc}_\theta(I_0)\)，
  \(x_{hb}=R_{hb,\theta}(x_h,u_h)\)。
  \(u_h\) 只用实际公开信息、已可用特征及共享参数。encoder/critic/selector 的计算时间和费用属于完整程序。
- 条件概率 \(p_{hb}\)、状态 reset、已承诺 \(a_h,d_h\)、终端与边界算子可微，相关总导数有界，\(\sum_b p_{hb}=1\)；显式边界 \(J\) 保序，故 \(J_y\ge0\)。score 形式另外需要对应概率严格正及支持稳定。
- 段开始时 \(a_h,d_h\) 已知，段内不产生未建模的信息／控制。若动作先随机公开且不同动作具有不同 flow，必须先建选择节点，再进入各自的段；不能使用一个虚假的共同 \(E\)。随机完成时长须通过真实 survival／揭示节点处理，不换成期望时长。
- 终止 assessment 按真实公开信息条件化。hidden label／world 的 posterior 导数需保留，但不能把 hidden 状态泄露给 actor。

固定拓扑本身不保证硬 argmax、threshold、停止或 quantization 可微：需要局部严格 margin 使选择稳定，或者用实际平滑随机 policy 的概率描述。跨边界只能另作单侧／边界分析。本文也不将有限 actor 类当作可任意 Bellman pasting 的类。

## 2. 全部参数路径进入总导数

### 2.1 初值、共享 actor 与 forward

\[
\dot x_\emptyset=D_\theta\operatorname{Enc}_\theta(I_0),\qquad
\dot x_{hb}=R_x\dot x_h+R_u\dot u_h+R_\theta.
\]
若 \(u_h=\pi_\theta(k_h)\)，则
\(\dot u_h=\pi_k\dot k_h+\pi_\theta\)。
\(\dot k_h\) 含当前已计算 encoder/forward 特征的导数。所有历史对同一个共享参数累加贡献，不把相同 key 的各节点变成独立参数。

### 2.2 节点递推

设边界 \(J_{hb,\theta}\) 保持同一任务语义；主 profile 可取 identity。定义
\[
m_h=\sum_b p_{hb}J_{hb,\theta}(y_{hb}),\qquad
y_h=F_{E_h}(m_h),\quad
F_E(m)=\frac{4Em}{4+(1-E)m},\quad E_h=e^{4a_hd_h}.
\]
所有 continuation 在共同盒 \([-4,0]\)。写 \(D_h=4+(1-E_h)m_h\)，则
\[
L_h=\partial_m F_{E_h}(m_h)=\frac{16E_h}{D_h^2}>0,\qquad
H_h=\partial_E F_{E_h}(m_h)=\frac{4m_h(m_h+4)}{D_h^2}\le0,
\]
\[
\dot E_h=4E_h(d_h\dot a_h+a_h\dot d_h).
\]
完整递推为
\[
\boxed{
\dot y_h=
L_h\!\left[
 \sum_b p_{hb}(J'_{hb}\dot y_{hb}+\dot J^{\rm exp}_{hb})
 +\sum_b\dot p_{hb}J_{hb}(y_{hb})
\right]+H_h\dot E_h .
} \tag{G1}
\]
这里 \(\dot p,\dot a,\dot d,\dot J^{\rm exp}\) 是沿 encoder、状态、actor 和参数的总导数；显式 \(J\) 导数只排除已由 \(J'\dot y\) 计入的 child-value 导数。terminal 从真实 \(\dot\xi_h\) 开始。费用若累计入 \(G(x,K)\)，则
\(\dot G=G_x\dot x+G_K\dot K+G_\theta\)，不可在 \(J\) 重复扣费。外部固定 \(a\) 的显式参数导数为零；只允许预先声明的受控机制改变它。

**证明。** 对有限条件求和作乘法微分，再对二元函数 \(F_E(m)\) 作链式微分，自 terminal 逆向归纳即得。没有假定 law 固定，没有省略概率、duration、费用或 child 的参数路径。□

### 2.3 score 与零支持

当 \(p_{hb}>0\)，令 \(s_{hb}=\dot p_{hb}/p_{hb}\)，则
\[
\sum_b\dot p_{hb}J_{hb}(y_{hb})
=E_\theta[J_{hb}(y_{hb})s_{hb}\mid h],\qquad
E_\theta[s_{hb}\mid h]=0. \tag{G2}
\]
所以可减去只依赖当前公开历史的 baseline。这一 score 乘的是完整 continuation value，一般不是裸 terminal reward。

若 \(p=0\) 而单侧 \(\dot p\ne0\)，(G1) 仍含 \(\dot p\,J\)，但原 law 采不到它。需要该完整合法分支的已知 continuation、合法模型／枚举或新的采样支持，不能做 \(0/0\) 或以零样本删掉。双侧可微非负概率在 interior 零点的导数为零，也不消除该分支的硬预算要求。后文运输系数是在当前同一 \(\theta\) 点的导数；不能把两个旧策略之间的有限 secant 直接当作它。


## 3. Hidden belief 与 observation law 也要微分

以有限 hidden state 为例，当前 belief 为 \(b(w)\)，合法共享动作为 \(u\)，转移为 \(T_\theta(w'|w,u)\)，联合观察核为 \(O_\theta(o|w',u)\)。令
\[
N_o(w')=\sum_w b(w)T_\theta(w'|w,u)O_\theta(o|w',u),\quad
p(o|h,u)=\sum_{w'}N_o(w'),\quad b_o(w')=\frac{N_o(w')}{p(o|h,u)}.
\]
当 \(p>0\)，
\[
\dot N_o(w')=\sum_w[\dot b(w)TO+b(w)\dot T\,O+b(w)T\dot O],
\quad \dot p=\sum_{w'}\dot N_o(w'),
\]
\[
\dot b_o(w')=\frac{\dot N_o(w')-b_o(w')\dot p}{p}. \tag{G3}
\]
\(\dot T,\dot O\) 含 state、encoder、actor 与共享参数的影响。若动作按公开概率 \(A_\theta(a|k_h)\) 选择，完整分支概率是
\(A_\theta(a|k_h)p_\theta(o|h,a)\)，导数须包括两因子；actor 不得依赖 hidden \(w\)。

terminal 若为
\(\xi_h=\sum_w b_h(w)G_\theta(w,x_h,K_h)\)，则
\[
\dot\xi_h=\sum_w[\dot b_h(w)G_\theta(w,x_h,K_h)
                    +b_h(w)\dot G_\theta(w,x_h,K_h)]. \tag{G4}
\]
只在终点给 assessment，也不能删掉 posterior 导数。多个输出的 \(T,O,b,G\) 来自同一联合 law，未知跨模态相关性不能被边缘乘积代替。

这些量可以来自一个预先给定的完整有限模型。若只有 logged partial data，则需要识别、propensity、动作支持及完整费用／失败观察；最终错误率表不自动提供 (G3)–(G4)。训练可使用合法训练标签，但 inference action 仍遵守原公开信息约束。

## 4. 与精确全轨迹递归枚举一致

### 4.1 定理

在全部有限 primitive trajectories 上给定 \(P_\theta\)，按实际公开历史分组；每个节点的条件概率来自这个同一 law，terminal 按同一公开 cell 条件化。依原时序逐 cell 逆向应用 \(J\)、条件均值与 \(F\)，称为精确全轨迹递归枚举。

在 §1 前件下，该枚举值等于节点递推 \(y_\emptyset\)，其方向导数等于 (G1)–(G4)。

**证明。** terminal 的条件 assessment 按定义相等。每个父 cell 的 primitive trajectories 被下一公开分支划成不交集合，其条件质量恰为 \(p_{hb}\)。对子节点归纳，应用相同 \(J\)、条件求和和 flow，父值即相等。树有限且所声明正支的条件分母不为零，所以各求和／商／复合均可普通微分；微分这个归纳等式得到 (G1)，belief 商的微分得到 (G3)。□

这里的“全轨迹枚举”保留嵌套条件算子。先枚举所有 terminal 再只作一次 \(E_\theta[G]\)，通常是另一个目标。

### 4.2 运输表达与共享参数

固定局部显式依赖，令 \(\lambda_h=\partial y_\emptyset/\partial y_h\)，则
\[
\lambda_\emptyset=1,\qquad
\lambda_{hb}=\lambda_hL_hp_{hb}J'_{hb}.
\]
因此
\[
\dot y_\emptyset
=\sum_{\ell\ {\rm terminal}}\lambda_\ell\dot\xi_\ell
+\sum_{h\ {\rm internal}}\lambda_h
 \left[L_h\sum_b(\dot p_{hb}J_{hb}+p_{hb}\dot J^{\rm exp}_{hb})
       +H_h\dot E_h\right]. \tag{G5}
\]
若有合法可合并 DAG，各入边的 \(\lambda\) 累加。

以下轨迹表达仍按未合并的完整历史展开；合并 DAG 时对各条到达路径的运输权重求和，不能假定它们有同一个乘积。在正支持上，写
\(\lambda_h=P_\theta(h)\Gamma_h\)，\(\Gamma_h\) 是当前同一参数点上、此前各段 \(L\) 与对应 \(J'\) 的乘积。(G5) 就等于完整公开路径上
\[
E_\theta\!\left[
\Gamma_\ell\dot\xi_\ell+
\sum_{h\ {\rm visited}}\Gamma_h
 \{L_hs_{hb}J_{hb}(y_{hb})+
   L_h\dot J^{\rm exp}_{hb}+H_h\dot E_h\}
\right]. \tag{G6}
\]
证明：逐节点将 \(P(h)p(b|h)\) 写成路径到达质量，有限交换求和。它也说明只给 terminal 一个普通 likelihood score、却漏掉中间 continuation 和非线性运输，一般不是 NDU 梯度。

共享 actor 参数的所有历史贡献累加到同一个 \(\theta\)，不允许 sibling 独立选择动作，不证明参数类具有任意 pasting 性。若初始公开 \(I_0\) 非平凡，这些等式逐 \(I_0\) 条件成立；更早的全局根目标仍接真实 encoder／揭示前缀，不能无条件平均偷换。若有多个固定根 \(\mu\)，对同一 \(\mu\) 和同一完整程序分别计算，不能逐节点更换 worst law。根上 worst-case scalar 在 active-law 切换处还可能不可微，需合法方向导数或 subgradient 前件。

## 5. 一例同时含 encoder、law、decoder、费用及 duration 的方向翻转

### 5.1 简单核心与完整固定 fixture

最简单核心已足以抓错：\(x_0=\theta\)，\(p_{\rm bad}=1/2+\theta\)，\(g_0=-1+\theta,g_1=-3+\theta\)，\(E=2\)。则 \(m=-2-\theta\)，在 0 真梯度为 \(-8/9\)，删 score 后为 \(+8/9\)。加已付费 prefix flow \(E_0=3/2\)，两者变为 \(-3/4,+3/4\)。

下面候选脚本只核一个明确的**增强 fixture**，使费用和持续时间导数也非零，不执行任何真实训练或原科学数据。

取 \(|\theta|\le1/8\)，外部任务 law 固定，encoder 返回 \(x=\theta\)；共享 actor 的 effort 向量为
\((1/2+x,1/2-x)\)。后续联合 observed branch \(B\in\{0,1\}\) 的已声明真实核为
\[
P_\theta(B=1)=1/2+\theta,\quad P_\theta(B=0)=1/2-\theta.
\]
decoder 返回连续分量 \(z=x\)，固定外部 assessment 和完整终端费用为
\[
R(B,z)=-7/8-2B+z,\quad
K(\theta)=1/8+\theta/4,\quad
G(B,\theta)=R(B,\theta)-K(\theta)=-1-2B+3\theta/4.
\]
它可解释为两个相关输出的二元错误均等于 \(B\)，再加固定连续 task 分量。逐输出风险 cap 取 \(5/8\)，故整个邻域仍可行；任务的系数、cap、费用单位均预先固定，不随结果调节。

程序先完成一个确定、付费 prefix，\(E_0=3/2,d_0=1,a_0=\log(3/2)/4\)；随后完成一个服务，其
\[
E(\theta)=2+\theta/2,\quad
a=\log2/4,\quad d(\theta)=\frac{\log(2+\theta/2)}{\log2}.
\]
在该段开始时 \(d\) 已知，服务末才揭示 \(B\)，没有额外中途信息或控制。成本 \(K\) 包括上述固定程序的全部声明费用，并在 terminal 只扣一次；这些是数学 fixture 的单位，绝非实测设备价格。

此时 \(p\in[3/8,5/8]\)、\(K\in[3/32,5/32]<1/4\)、\(E\in[31/16,33/16]\)，所有 \(G\in[-4,0]\)。可预留成本 \(1/4\)，设 deadline 3。由 \(\log2\ge1/2\)、\(\log(1+t)\le t\)，有
\(d\le1+1/(32\log2)\le17/16\)，所以总时长 \(\le33/16<3\)。该参数邻域内没有任务拓扑、可行域或终止边界切换。

### 5.2 解析导数分解

\[
m(\theta)=-2-\frac54\theta,\qquad
J(\theta)=F_{3/2}\big(F_{2+\theta/2}(m(\theta))\big)
=\frac{-384-336\theta-60\theta^2}{128+64\theta+15\theta^2}.
\]
在 \(\theta=0\)，
\[
m=-2,\quad y_{\rm inner}=-8/3,\quad J=-3,
\]
\[
L_{\rm inner}=8/9,\quad H_{\rm inner}=-4/9,\quad
L_{\rm prefix}=27/32,\quad \dot E=1/2.
\]
分支内 decoder 导数 1、费用导数 \(1/4\)，故固定 law 的 terminal 导数为 \(3/4\)。law 项为
\[
(-1)g_0+(+1)g_1=1-3=-2,
\]
所以 \(\dot m=3/4-2=-5/4\)。总梯度
\[
J'(0)=\frac{27}{32}
 \left[\frac89\!\left(-\frac54\right)
       -\frac49\!\left(\frac12\right)\right]=-\frac98. \tag{G7}
\]
漏掉 score/law 项则得到
\[
J'_{\rm wrong}(0)=\frac{27}{32}
 \left[\frac89\!\left(\frac34\right)
       -\frac49\!\left(\frac12\right)\right]=+\frac38. \tag{G8}
\]
因此错误梯度会沿相反方向做 ascent。这个反例不是改变效用网络标尺：外部 \(R\) 固定，\(\theta\) 通过真实 encoder/decoder、branch law、费用和 duration 改变程序。

把 (G6) 按完整两条轨迹分别枚举，也得到以下全局贡献：
decoder \(+3/4\)，费用 \(-3/16\)，duration \(-3/16\)，law \(-3/2\)，总和 \(-9/8\)。只删最后一项恰为 \(+3/8\)。

### 5.3 严格中心差分端点

取固定 \(h=2^{-16}\)。对解析 \(J\) 而非浮点近似，
\[
D_h=\frac{J(h)-J(-h)}{2h}
 =\frac{-18432-1200h^2}{16384-256h^2+225h^4}.
\]
于是
\[
D_h+\frac98
 =\frac{h^2(-11904+2025h^2)}
        {8(16384-256h^2+225h^4)}.
\]
当 \(0<h\le1/8\)，分母内至少 \(16380\)，故
\[
|D_h-J'(0)|<h^2/8=2^{-35}. \tag{G9}
\]
区间 \([D_h-h^2/8,D_h+h^2/8]\) 包含真实导数且完全为负；错误梯度 \(3/8\) 为正。有限差商只是由上述解析余项控制的导数检验，不被冒作原 NDU 梯度或旧策略 secant。

## 6. 候选脚本与执行范围

配套 JS 是纯 BigInt/Fraction、固定输入的数学核验候选；载入源码不调用 run。Root 审阅后可唯一调用 runLawShiftNduGradientFixtureV1。它将保存已完成检查、实际工作计数、失败前缀，比较：

- 原嵌套 flow、两轨迹递归枚举与独立闭式有理函数；
- encoder、law、decoder、费用和 duration 的完整解析梯度；
- 非负运输下的逐轨迹梯度和删 score 的错误方向；
- 固定 \(2^{-16}\) 中心差分及严格端点。

所有算术保留有理数，不调用 exp/log，不将金融／科学样本注入 fixture。duration 的 log 关系只在上述数学证明中使用；数值候选直接消费完全等价的精确 \(E(\theta)\)。

固定步长选择为 \(2^{-16}\)，使精确差分及上下端点的分子／分母和中间运算可在所声明 128-bit 帽内表达；更细步长不能凭输出接近而绕过中间整数位界。

预定硬帽：BigInt 有符号绝对值不超过 128 bits；整数 arithmetic 2048、Euclid remainder steps 16384、guards 32768、assertions 128。达到任一帽则保留失败，不自行调帽。该脚本尚未运行，实际计数、结果和是否通过均未知；也不因此获得任何模型训练、总体梯度估计、统计泛化或原 scientific implementation 的通过结论。
