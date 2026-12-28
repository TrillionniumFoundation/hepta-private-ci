# 单 SwiGLU 单元的七项精确干预与 D8 三阶计数之间的桥

**固定输入下，三个切片的全部 Boolean 干预有精确的七项向量分解；D8 的正确数三阶差分是另一个观测量。** 前者描述同一局部计算，后者包含后续网络、生成轨迹和评分。二者不能用相同的 G/U/D 下标直接等同。

本文延续已保留的 `SwiGLU_Three_Slice_Exact_Interactions_ZH.md`（7,059 B，SHA-256 `1d57f919cca55c112baf131c210264856e9a02471264d2427b0752b55af13840`），补全 Boolean 系数、低维结构、零项的含义及跨位置反例，不把原有恒等式说成新发现。Qwen2 的结构依据仍是固定的 [Transformers v4.57.3 Qwen2 实现](https://github.com/huggingface/transformers/blob/v4.57.3/src/transformers/models/qwen2/modeling_qwen2.py)，原源码 SHA-256 为 `08742a7c82a8713bc22f632f01c97b7eca3ef0e947180e7d6c9beec4897c4ff8`。本次只作静态证明，新增 target、editor、DAG、forward、backward 均为 0，没有抓取新激活。

## 1. 固定输入、固定父参数与固定三个增量

令输入为 $x\in\mathbb R^p$，gate/up 行分别为 $w_g^\top,w_u^\top$，down 列为 $v\in\mathbb R^q$。记

$$
g=w_g^\top x,\quad u=w_u^\top x,\quad
\alpha=\Delta w_g^\top x,\quad\beta=\Delta w_u^\top x,
$$

$$
s=\phi(g),\qquad a=\phi(g+\alpha)-\phi(g),\qquad\phi(t)=t\sigma(t).
$$

三个开关 $m=(m_g,m_u,m_d)\in\{0,1\}^3$ 选择原切片或已冻结候选切片。单元贡献为

$$
f_m(x)=(v+m_d\Delta v)(u+m_u\beta)(s+m_g a).
$$

最后一项在 Boolean 开关处**精确成立**：$\phi(g+m_g\alpha)=s+m_g a$。这里保留了 SiLU 非线性，未用 $\phi'(g)\alpha$ 代替 $a$，也不把该等式延伸为连续 $m_g\in[0,1]$ 上的线性插值真值。

## 2. 七个 Möbius 系数与精确重建

对非空 $T\subseteq\{g,u,d\}$，定义空干预锚点上的系数

$$
\kappa_T(x)=\sum_{U\subseteq T}(-1)^{|T|-|U|}f_{1_U}(x).
$$

直接展开三个二项因子得到：

| 支持集合 / 位掩码 | 精确局部向量系数 |
| --- | --- |
| $g$ / 100 | $vua$ |
| $u$ / 010 | $v\beta s$ |
| $d$ / 001 | $\Delta v\,us$ |
| $gu$ / 110 | $v\beta a$ |
| $gd$ / 101 | $\Delta v\,ua$ |
| $ud$ / 011 | $\Delta v\,\beta s$ |
| $gud$ / 111 | $\Delta v\,\beta a$ |

基线是 $f_{000}=vus$。同一固定输入下，若其他单元全部保持不变，它们在非空有限差分中消去，所以完整 MLP 的非空系数也等于这里的单元系数。任意八点满足

$$
f_m=f_{000}+\sum_{\varnothing\ne T\subseteq\operatorname{supp}(m)}\kappa_T.
$$

证明不依赖小扰动：乘法展开给出每个单项式；Boolean 子集求和中，不属于所求集合的单项式两两消去。该基底也唯一，因为空集、单元素、二元素、三元素可依次反解。系数是基线锚定的有限差分，不是对其他背景平均的效应，也不是 Shapley 值。

对固定输入，所有修改后的单元输出差位于 $\operatorname{span}\{v,\Delta v\}$，维度至多 2。$g,u,gu$ 三项平行于 $v$，其余四项平行于 $\Delta v$。若把所有固定位置 $x_t$ 堆叠，三阶系数矩阵为

$$
K_{gud}=b\,\Delta v^\top,\qquad b_t=\beta_ta_t,
$$

秩至多 1。这是将来核对保存激活时可以检验的局部结构约束；本文没有实测该秩或声称浮点残差为零。

## 3. 零项、非零项和范数预算能够证明什么

单个固定 $x$ 上，实数等式给出

$$
\|\kappa_{gud}(x)\|_2=\|\Delta v\|_2|\beta a|.
$$

因此三阶局部项为零，当且仅当 $\Delta v=0$、$\beta=0$ 或 $a=0$ 至少一项成立；对应开关对**这个输入下的该单元**完全不起作用。切片本身仍可有非零参数差，例如 $\Delta w_u\ne0$ 而 $\Delta w_u^\top x=0$。由于 SiLU 不是全局单射，$a=0$ 也不能反推出 $\alpha=0$。

若只改变这个单元在这个位置的贡献，其他位置和全部后续输入均固定，那么任何确定性后续映射都不能重新产生对一个完全无效开关的依赖。这一窄范围的零项结论成立。跨位置拼接和自由生成改变了条件，不能照搬，见第 5 节。

由

$$
|\phi'(t)|\le1+|t|e^{-|t|}\le1+1/e=:L
$$

和 Cauchy–Schwarz 不等式，

$$
\|\kappa_{gud}(x)\|_2
\le L\|x\|_2^2\,\|\Delta w_g\|_2\|\Delta w_u\|_2\|\Delta v\|_2.
$$

若三个互不重叠切片的总参数预算为
$\|\Delta w_g\|_2^2+\|\Delta w_u\|_2^2+\|\Delta v\|_2^2\le R^2$，对三项平方用 AM–GM 得到

$$
\|\kappa_{gud}(x)\|_2\le\frac{LR^3\|x\|_2^2}{3\sqrt3}.
$$

对于固定位置集合，进一步有
$\|K_{gud}\|_F\le L\|\Delta w_g\|_2\|\Delta w_u\|_2\|\Delta v\|_2\sqrt{\sum_t\|x_t\|_2^4}$。这些是局部扰动上界。它们既不控制正确率方向，也不说明应把预算均分；AM–GM 的等号条件不是任务最优策略。

## 4. 从局部张量到连续读出：有条件的桥

冻结完整 token 序列时，第 14 层 MLP 之前未被改动；同一 teacher-forced 位置进入该 MLP 的输入可以保持相同。必须把**所有受该参数编辑影响的位置**的局部贡献堆叠成 $z_m$，再把后续固定序列计算记作 $\Psi(z_m)$。若只拿单个位置的 $f_m(x)$ 而让其他位置随参数变化，就没有定义一个仅依赖该向量的固定后续函数。

若 $\Psi(z)=Az+b$ 为仿射映射，则其非空 Boolean 系数恰为 $A\kappa_T^z$。一般的 Transformer 后续计算不是仿射。假设某个连续读出在包含八点的凸区域上二阶可微、Hessian 双线性算子范数不超过 $M$，令 $\delta z_U=z_{1_U}-z_0$、$J=D\Psi(z_0)$，Taylor 余项满足

$$
\kappa_T^\Psi=J\kappa_T^z+
\sum_{U\subseteq T}(-1)^{|T|-|U|}r_U,
\qquad
\|\kappa_T^\Psi-J\kappa_T^z\|
\le\frac{M}{2}\sum_{U\subseteq T}\|\delta z_U\|_2^2.
$$

这里 $r_\varnothing=0$。本次没有取得实际 $M$，所以这是一条条件定理，不是 Qwen 数值证书。贪心 argmax、字符串匹配和正确性指示器不满足该光滑假设；不能把余项界直接套到正确数。

## 5. 精确反例：跨位置的三阶正确性不要求局部三阶张量非零

用一个单元、两个固定输入位置即可说明区别。取 $x_1=e_1,x_2=e_2$，令 $c>0$ 满足 $\phi(c)=1$，并设置

$$
w_g=(0,c),\quad\Delta w_g=(c,0),\quad
w_u=(1,0),\quad\Delta w_u=(0,1),\quad v=\Delta v=1.
$$

由于 SiLU 在正半轴连续且从 0 增至无穷，所需 $c$ 存在。两个位置的输出恰为

$$
z_m=\big((1+m_d)m_g,\;(1+m_d)m_u\big).
$$

两个位置各自的 $\kappa_{gud}(x_t)$ 都为零：第一处没有 up 开关效应，第二处没有 gate 开关效应。堆叠张量的三阶系数也为零。但若后续读出为 $y(m)=\mathbf1[z_{m,1}+z_{m,2}>3]$，只有 111 为 1，故 $\kappa_{gud}^y=1$。后续非线性组合了不同位置上的作用，产生三阶离散结果。反过来，局部 $\kappa_{gud}\ne0$ 也可落在同一个解码决策区域内，使所有正确性相同、结果三阶系数为零。

这是明确的低维代数反例，不是本次 Qwen 的实测机制，也不是满足本轮坐标预算的新增候选。实际自由生成还有额外因素：只要某一步 token 分歧，后续输入 $x_t(m)$ 随干预变化，不再是前面固定输入的八点函数。

## 6. D8 保存计数应该如何表述

对固定的 114 个已曝光样本和某个格式，D8 记录的是原评分器正确性总数 $C_m$。保存的八点给出

$$
\Gamma_{gud}=C_{111}-C_{110}-C_{101}-C_{011}+C_{100}+C_{010}+C_{001}-C_{000}.
$$

`train` 的原八点计数按 000…111 为 $(3,3,3,3,3,3,2,102)$，因此二阶 $\Gamma_{gu}=-1$、三阶 $\Gamma_{gud}=100$，总收益 $102-3=99=-1+100$。`qa / arrow / word_answer` 的三阶计数分别为 $67,0,90$；Arrow 的两个二阶项各为 −1，不能因其他格式大幅改善而隐藏其退化。来源是已通过 478 项独立审计的 D8 原输出，紧凑摘要 SHA-256 `68edb63c08dc3c1db0c7bf09300cbfcb0b2e04a720ad3a9beec529d5a38d21d3`；本次未重跑该审计或模型。对应 Git 交付为 `hepta-private-ci@9d7ca3f8ad8ba3cb2064d35fa703a7a394c52c22` 下 `qualification/wsp_research_continuation_20261220_v92_6016/fresh_gpt_D8/RESULT_REPORT_ZH.md`，发布与回读由根节点确认。

这些整数确定了该端点、该样本集、该生成与评分协议下的有限干预关系。它们不能直接给出 $a,\beta,\Delta v$ 的数值，也不能单独证明 agent 已定位全网电路、该支持最优或该补丁可泛化。layer14/unit4234 本来就是输入先验，八子集也没有相同实际范数。

后续最便宜的机制检验可以先利用已保留的父权重、候选和固定 teacher-forced 激活，离线计算七项、检查维度与误差；若要把它关联到连续读出，还需固定序列上的八点输出和浮点残差门。是否进行这些新计算需另行给出具体输入与成本合同。任何此类解释都不能替代未暴露数据评价、Hepta 状态/Reset/双通道/Belief 的硬约束，或风险一致 Continuation Q 与 NDU 的全局收益验收。

## 7. 数值边界

所有等式是把已存 F32 参数字视为实数之后的数学陈述。真实 matmul 累加顺序、SiLU kernel、TF32 设置、舍入和后续生成须由机器验证；本文没有宣称逐字重建浮点激活。普通 `finally` 回滚的机器证据与 kill/device-loss 下的原子恢复也不是同一件事。静态推导不更改 D8、E3、Adam 的任何字节、评分门或失败记录。
