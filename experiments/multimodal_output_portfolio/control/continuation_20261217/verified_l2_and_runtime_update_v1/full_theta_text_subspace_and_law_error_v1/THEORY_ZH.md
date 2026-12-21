# 全 θ 可行恢复：文本不变子空间、分配律与量化误差

## 1. 结论与证据边界

当前源码允许构造一个有 **535,203 个自由参数坐标**的子空间，逐字保留全部文本输出；也允许一个 115 参数的 policy-only 子空间，逐字保留所有媒体而只改变生成路径的概率。它们是可用的恢复结构，均不保证原全部 96 行质量约束存在非零可行改进。

原八个训练 context 的文本阈值均为 1。三种分配律在固定 73 叶树上全支持，所以这些文本约束只能以等号成立；全约束严格 Slater 条件不成立。这不证明模型不可行，也不妨碍通过结构消去文本等式后继续优化。

L2 实验的三个失败端点不能证明全 θ 不可行。保存结果报告代理方向的不回退线性残差均非负，而实际不回退门失败；应分别检查媒体项、概率项及代理与实际过程的差异。单独增加有限求解器迭代，不能证明这些差异已经消除。

本文为静态数学研究。原 producer、48 组 VJP、原候选、预算及历史结果保持不变。仅读取源码、原阈值和保存 JSON 的标量；未运行模型、codec、receiver、求解器或新候选。L2 实际质量数字仍标为“producer 保存声明”，不预填独立接收器通过。

引用记号及完整身份见 READ_SCOPE.json：

- M：neural_media_model.py，Git 281650ab9c84f747bf87d44b771c5837e12ae51b。
- T：neural_media_tree.py，Git ae8ae423f7811f6b896e9da2039fe07a426b9b0f。
- C：neural_media_codecs.py，Git 1e6ede5207f0a41ab642e5d551460e025e1b5f97。
- P：restoration_proxy.py，Git e2fe98c1f1bd987f744150571c7db139699da156。
- R：rational_data.py，Git 6f019091f3d165d553e78aeb0a97bd4f17f0f60d。
- L：l2_restoration.py，Git 542e83a7e44e3110876f9c5a929a052cbdde7fcc。

## 2. 固定的实际对象

对每个训练 context，固定 canonical physical leaf 编号 \(\ell=0,\ldots,72\)。参数为 \(\theta\)，模态为 \(m\)，分配律为 \(L\)。记

\[
q_{\theta,\ell,m}\in[0,1],\quad p^L_{\theta,\ell}>0,\quad
Q^L_{\theta,m}=\sum_\ell p^L_{\theta,\ell}q_{\theta,\ell,m}.
\]

\(q\) 是实际序列化、解码后相对于原 target 的质量，不是连续 raw-head 代理。各 law 在同一 \(\theta\) 的同一物理树上赋权。原树含一个 root STOP，八个 first-action/innovation 分支，每支九叶；innovation 两值各 \(1/2\)。[T；R.policy_laws 与 leaf_weights]

八 context、四模态的原 \(\kappa_{c,m}\) 在三 law 下产生 96 个验收位置。Phase I 另用原 \(\theta_0\) 的实际质量作不回退锚点，最终恢复点需同时满足

\[
Q^L_{\theta,m}\ge\kappa_{c,m},\qquad
Q^L_{\theta,m}\ge Q^L_{\theta_0,m}.
\]

降低缺口或代理弹性变量，不等于取得完整恢复点。

## 3. 文本等式、全支持与局部约束

### 3.1 均值等式成为逐叶等式

若 \(p_\ell>0\)、\(\sum p_\ell=1\)、\(0\le q_\ell\le1\)，则

\[
\sum_\ell p_\ell q_\ell\ge1
\iff \sum_\ell p_\ell(1-q_\ell)=0
\iff q_\ell=1\quad\forall\ell.
\]

原 ORIGINAL_TRAIN_FLOORS.json 的八个文本阈值均为精确的 \(["1","1"]\)，Git cfe5bc8b06076e960d60f1ab8c2e23683149e19d。五动作合法时，三 law 的节点动作质量至少 \(1/16\)，最深叶质量至少 \(1/1024\)。因此错误文本叶无法由其他叶的高质量补偿。[原 thresholds；R；T]

合法文本与 target 都不超过 63 字节时，非零编辑距离至少 1；一个错误叶造成的期望缺口至少 \(1/(1024\cdot63)\)。这个界说明离散性质，不修改任何容差。

严格 Slater 要求所有不等式严格成立，但 \(Q_{\rm text}>1\) 不可能。因此“全部行应有统一正内裕”不是原问题的有效前提。可以保持文本字节，或验证实际 decoder 的选词条件。

### 3.2 UTF-8 贪心选择的充分条件

C.utf8_tokens 平分时选最小 token ID。对原已访问 prefix 的允许集合及原选词 \(w\)，保持

\[
z_w>z_j\ (j<w),\qquad z_w\ge z_j\ (j>w).
\]

逐 prefix 归纳，旧词、UTF-8 状态及后续允许集合保持。包含实际 EOS 即保留输出；位置 63 的强制 EOS 不需虚构可微约束。条件针对实际比较的 logits；实数 margin 还需覆盖 F32 运算和参数舍入误差。[C 83–169]

连续交叉熵或 \(1/(1+\mathrm{loss})\) 不是字节等式验收。浮点 loss 舍入为零也不能替代实际 decoder。

## 4. 严格保留文本的坐标子空间

M 的 16 块共 827,123 个 F32 word。T.build_tree_text_memory 先算 \(h_0=\mathrm{initial}(\cdot)\)，保存 \(c=h_0\)；每次文本 emission 向 head0 传 \(c\)，不传推进后的 \(h_1\)。19 个文本 emission 只复用 innovation \(0,-1,+1\) 三种视图。[M 15–118；T 359–474]

逐字冻结：

| 块 | word 数 |
|---|---:|
| adapter_w | 12,288 |
| adapter_b | 16 |
| head0_w | 263,168 |
| head0_b | 16,448 |
| 合计 | 291,920 |

在相同输入、mask、实际数值后端和 decoder 下，初始记忆及三个文本 head 完全相同，所以所有文本 payload 和逐叶文本质量相同。其余 12 块仍有 **535,203 word**：flow 1,968、policy 115、非文本 head 533,120。

这不依赖“text head 梯度恰为零”。只冻结 head0 不足，因为 adapter 仍可能改变 \(h_0\)。候选的四块应直接复制原字节；仅写零方向后统一执行加法/clamp，不能冒充 signed-zero 等表示也逐字不变。

若以坐标投影 \(P_{\rm text}\) 改基为 \(P_{\rm text}B\)，欧氏范数不增，逐坐标 headroom 界保留；但必须另行绑定 \(G^\top P_{\rm text}B\)，不能先按旧矩阵求解再清零四块并继续宣称旧代理可行。此处未修改原实验。

## 5. 输出完全固定的控制子空间

逐字冻结 827,008 个 generator word，只改变 policy_w/b 的 115 个 word，则 \(h_0\)、所有 head、媒体字节、解码与反馈不变，每个 canonical 分支的 \(h_1\)、合法动作集合和公共历史分区不变；只有节点概率及叶权重可能变化。T 构造完整物理树，不依据 actor 只抽样一个分支，所以该结论不需要概率变化很小。[M；T]

固定 leaf quality 时，约束在独立叶分布空间中是线性的。但 shared 115 参数需同时实现所有节点概率；不能把任意线性可行叶分布当作已实现策略。固定 Hamilton counts 的区域内，legacy 质量和递归值完全不变；continuous/fine 仍可改变。这个子空间可隔离困难，不能证明当前全部阈值可达。

### 5.1 固定媒体的必要可行性外松弛

对每个 context 和每个 law，固定 \(Q=(q_0,\ldots,q_{72})\in\mathbb Q^{4\times73}\)，令

\[
b^L_m=\max(\kappa_m,Q^L_{\theta_0,m}).
\]

实际 shared policy 能产生的叶分布只是 simplex \(\Delta_{73}\) 的子集。因此先允许任意 \(p^L\in\Delta_{73}\)、要求 \(Qp^L\ge b^L\)，是原固定媒体问题的外松弛。

若能给出精确有理 \(\lambda\ge0\) 使

\[
\lambda^\top b^L>\max_{0\le\ell\le72}\lambda^\top q_\ell,
\tag{5a}
\]

则任何叶分布都不可能满足此 law 的门：若满足，则
\(\lambda^\top b^L\le\lambda^\top Qp^L\le\max_\ell\lambda^\top q_\ell\)，矛盾。
有限有理矩阵下，外松弛不可行也有这种严格分离证书：集合
\(\operatorname{conv}\{q_\ell\}-\mathbb R^4_+\) 是闭多面体；对其上界有限的分离向量必非负。证书只需检查 73 个叶内积及严格间隙，不需相信浮点 LP 状态。

一个 context/law 的这种证书即可排除保持该媒体的 policy-only 恢复，但不能排除改变 generator 后的全 θ 问题，因为那时 \(Q\) 也改变。

各 law **分别使用独立 simplex 分布**是共同 policy 约束的外松弛。反之，强制三 law 用同一分布并以 \(\max_L b^L\) 作 bound，是额外方法限制；该限制下不可行不能证明原三-law 耦合问题无解。即使逐 law 叶 LP 均可行，也不保证 shared neural policy 的 115 参数、公开信息分组、Hamilton/fine64 分配、box 或 L2 帽能共同实现。

这里未从实际叶数据求 LP 或构造 \(\lambda\)；等待独立接收的 leaf vectors 后，ROOT 可决定是否冻结一个有穷、纯数据的证书检查。

## 6. 质量变化的精确分解

同一 context、模态、law 的两端点以同一物理叶编号表示，有

\[
\Delta Q
=\underbrace{\sum_\ell p_{1,\ell}(q_{1,\ell}-q_{0,\ell})}_{\text{候选概率下的媒体变化}}
+\underbrace{\sum_\ell(p_{1,\ell}-p_{0,\ell})q_{0,\ell}}_{\text{原媒体质量下的分配变化}}.
\tag{1}
\]

同样正确的是

\[
\Delta Q=\sum_\ell p_{0,\ell}(q_{1,\ell}-q_{0,\ell})
+\sum_\ell(p_{1,\ell}-p_{0,\ell})q_{1,\ell}.
\tag{2}
\]

必须完整选用一个版本；混搭两式的单项会遗漏或重复交叉项。两式可从 receiver 的 exact rational \(p,q\) 独立计算，无模型、优化或新 codec；这种诊断不改冻结选择。

令 \(D(q)=\max q-\min q\)。总质量差为零给出

\[
\left|\sum_\ell(p_1-p_0)q_\ell\right|
\le D(q)\operatorname{TV}(p_1,p_0),\quad
\operatorname{TV}(p,r)=\tfrac12\sum_\ell|p_\ell-r_\ell|.
\tag{3}
\]

固定 Hamilton cell 的代理忽略概率变化，就忽略了对应分配项。public partition 不变不等于 counts 或概率不变。

无条件模态质量 \(Q\) 在固定物理叶上只依赖 \(p,q\)，不另依赖分组 \(\Pi\)。分区影响条件风险语义、递归 NDU 和有效域，但不能在同一 \(p,q\) 的无条件 \(\Delta Q\) 中凭空添加一个数值项。

## 7. fine64 与 continuous 的统一误差界

对五项概率作总量 \(N\) 的 largest remainder 分配。配额小数部分 \(r_i\) 的和为整数 \(R\in\{0,1,2,3,4\}\)。最大的 \(R\) 项之和至少 \(R^2/5\)，因此正误差总量至多

\[
R-R^2/5\le6/5.
\]

潜在概率的 TV 至多 \(6/(5N)\)。实际 \(q_i=(1+11p_i)/16\)，故 fine64 与 continuous 每节点的 TV 界为

\[
\epsilon=\frac{33}{40N},\qquad N=2^{60}.
\]

完整树作最大耦合：root 不同的概率至多 \(\epsilon\)；root 相同且非 STOP 的质量至多 \(15/16\)，其后 child 不同至多 \(\epsilon\)。innovation 分布相同，故

\[
\operatorname{TV}(P^{\rm fine},P^{\rm cont})
\le\epsilon+\frac{15}{16}\epsilon
=\delta=\frac{1023}{640N}.
\tag{4}
\]

这个界比较同一 \(\theta\) 的实际物理树，不假设跨参数 state 相同。[R 133–215；T]

同一端点 \(|Q^{\rm fine}-Q^{\rm cont}|\le D(q)\delta\)。跨端点的不回退 margin 满足

\[
\left|(Q^{\rm fine}_1-Q^{\rm fine}_0)
-(Q^{\rm cont}_1-Q^{\rm cont}_0)\right|
\le[D(q_1)+D(q_0)]\delta\le2\delta.
\tag{5}
\]

有足够严格裕量时可证明 law 间质量门相容；零 margin 附近仍不能省略 fine64 exact 门。此质量 TV 界不被冒充为递归 NDU 的全局误差证书。

## 8. Hamilton cell 不受参数半步自动保护

legacy 对 \(11p\) 作 largest remainder，再给五动作各加一个 floor slot。相同推导在实际 \(1/16\) 尺度下给出

\[
\operatorname{TV}(q^{\rm legacy},q^{\rm cont})\le3/40,\qquad
\operatorname{TV}(P^{\rm legacy},P^{\rm cont})\le93/640.
\tag{6}
\]

在 remainder 排序交叉处，任意小的实数参数变化可能转移一个 \(1/16\) 节点 slot；多重平分还可能同时移动多个。因此不存在全局的“小参数步长必有小 Hamilton 变化”结论。

原点若在边界，任意正向缩小都可能仍在另一 cell。F32 空间又是离散的，不能把实数射线二分当成 96 行可行集合的单调性定理。原三端点完整保留；新菜单、预算与选择规则均需预先固定。

## 9. 连续媒体代理下降不保证量化质量上升

取两个 image sample、target 为 0：

\[
u_0=(1/2-\varepsilon,\,2/5),\quad
u_1=(1/2+\varepsilon,\,2/5-4\varepsilon),\quad
0<\varepsilon<3/40.
\]

连续平方误差变化

\[
\|u_1\|^2-\|u_0\|^2=-6\varepsilon/5+16\varepsilon^2<0.
\]

但最近偶数舍入输出从 \((0,0)\) 变成 \((1,0)\)，实际两 sample 质量下降 \(1/(2\cdot255^2)\)。在实际 \(n\) 个 sample 中固定其余坐标，下降为 \(1/(n\cdot255^2)\)。

这是量化映射的反例，不声称当前 checkpoint 实现这些数，也不声称共享 head 能任意指定这两个 sample。“任意小”针对连续扩展；有限 F32 格点无任意小非零编辑。

令 \(u\) 为实际 codec 最近整数舍入前的 sample，\(y\) 为 target，\(e=\operatorname{RNE}(u)-u\)。若 \(|e|\le1/2\)、\(|u-y|\le S\)，展开 \(2(u-y)e+e^2\) 得

\[
|Q_{\rm quantized}-Q_{\rm sample}|
\le 1/S+1/(4S^2).
\tag{7}
\]

这里 \(Q_{\rm sample}\) 是在同一 \(u\) 上按实数公式算的质量；image/video 的 \(S=255\)，audio 的 \(S=65535\)。P.aligned_quality 单位与整数 sample 对齐，但 F64 运算、mean 和舍入仍是单独的数值误差。式 (7) 不覆盖 raw/state 不同、冻结反馈变化；跨两端点还需两端误差之和。

## 10. 代理到实际的四项恒等式

令 \(J\) 为实际某一模态/law 的质量，\(S\) 为明确定义的固定旧反馈、旧 Hamilton counts 的实数代理；若它在 \(\theta_0\) 可微，记 \(g=DS(\theta_0)\)。令 \(B,c\) 为保存基/系数的实数解释，\(d_\lambda=\theta_\lambda-\theta_0\) 为最终 F32 checkpoint 实际编辑，\(\widehat a\) 为保存的 F64 线性预测。则

\[
\begin{aligned}
J(\theta_\lambda)-J(\theta_0)-\lambda\widehat a
={}&[(J-S)(\theta_\lambda)-(J-S)(\theta_0)]\\
&+[S(\theta_\lambda)-S(\theta_0)-g\,d_\lambda]\\
&+g[d_\lambda-\lambda Bc]\\
&+\lambda[gBc-\widehat a].
\end{aligned}
\tag{8}
\]

四项容纳实际过程与代理差别、代理非线性、参数构造/舍入、VJP/收缩/预测误差。第一项可再按式 (1) 分离 codec、反馈造成的叶变化与 law 变化。未经数据分解，不能预设负结果由哪项导致。

只有明确光滑的实数扩展和邻域 Hessian 界，才给第二项 \(O(\|d_\lambda\|^2)\)。Torch F32 AD 梯度不自动成为离散 F32 程序的经典导数；跨 codec/count cell，第一项也不自动是二阶小量。P 明示 frozen_actual_feedback=true、feedback_derivative_included=false、serialized_objective_exact_gradient=false。

所以正代理预测不保证实际不回退；代理 t 未到零也不证明真实可行点不存在。

## 11. 有条件保留 audio 反馈的方向

只修改 audio head 仍可能经 first-audio 反馈改变 \(h_1\)，继而改变 image/video 和 child policy。分开的模态 head 不代表完整树的质量独立。[M.advance；T；C.feedback]

若冻结 adapter、flow、policy、其他 head，且八 context 的两种 first-audio innovation 共 16 个实际反馈字节不变，则所有 \(h_1\)、非 audio 媒体和节点概率不变；初始及后续 audio 仍可能改变。

一个实际 audio 输出的充分条件是各 15-bin 的 PCM 整数和不变。C.feedback 把 PCM 除 \(2^{15}\) 求和，再除固定 bin 长度。每 bin 至多 1067 项，部分整数和绝对值小于 \(2^{26}\)，这些二进制有理加法在 F64 精确；最后相同和、相同长度的同一除法得到同一 F64，valid 位相同，再转同一 F32 observation 也不变。

此条件只保反馈。raw 音频字节可能变化，公共 child key 仍可能产生/消除 alias；递归 NDU 的同分区前提必须另验。image/video 的 \(127.5\) 除数非二的整数幂，不能不经数值论证就把整数 bin 和相同当作 F64 反馈逐字相同。

理想实数 head 还有一个分析空间：16 个 first-audio 私有视图，每个是 16 feature 加 bias 的 17 维向量。每个输出 sample 的 head 行与这 16 个向量正交的增量空间至少一维。但不保证该增量作用于别的视图，不保证原质量可行，也不保证 F32 运算逐字不变。它不是已经找到的可行参数。

## 12. 条件性的表示障碍

实际 audio emit 为 \(\operatorname{round}(32767v)\)，\(|v|\le1\)，不能输出 PCM −32768。若 target 有 \(m\) 个 −32768 sample，则

\[
Q_{\rm audio}\le1-\frac{m}{16000\cdot65535^2}.
\]

只有原 \(\kappa\) 高于此界，才得到该行的真实不可行证明。本文没有统计实际 target 的 \(m\)，不作项目数据不可行声明。[C.emit；C.quality]

另一个局部障碍：在媒体整数输出与 Hamilton counts 都不变的区域，若某 legacy 阈值原本失败，则该区域全部失败。这说明需离开联合离散 cell，不说明全参数空间不可行。

## 13. 逐叶改进推出递归 NDU 改进的充分条件

假设两端点同一 canonical 树，全部逐叶模态质量不降，实际节点/叶概率不变，root/child public partition 成员不变，所有原/候选及必要比较 continuation 均在共同 \([0,1]\) 域，context 先验、profile 和费用固定。

joint_quality=\(\sum_m q_m/8+\min_m q_m/2\) 单调；固定 depth fee 保序；Q32 最近偶数舍入保序，故终端收益不降。[C 255–292]

对 \(C_\alpha(x)=E_px-\alpha\operatorname{Var}_p(x)\)，

\[
\partial_i C_\alpha=p_i[1-2\alpha(x_i-E_px)].
\]

长度 1 的域及 \(\alpha=1/4\) 下，此值至少 \(p_i/2\)。mean、相应 mean-variance 算子单调；隐式 cubic 的 \(F(u)=9u/8+u^3/64\) 严格递增，逆映射也单调。由 child 到 root 归纳，各固定 profile 的递归值不下降。[R.local]

严格增益还需要正质量、实际 Q32 变化未被舍入抹去及可达性。非零参数编辑不是严格增益证明。第 11 节反馈不变不自动保证本节的 public partition 条件。

## 14. 可审查的方法顺序

先完成三端点独立数据接收和式 (1) 的精确分解，保留正负项。新版本可以用结构上保文本的基，或先用 generator 固定的控制子空间；修改基后重新绑定收缩矩阵。

有限线性代理应返回原单位约束证书并保留 t>0 的事实，构造见 PROPOSAL_PEER_AND_CERTIFICATION_ZH.md。实际候选仍按原 96 行、文本/域/动作/F32 范数及完整三 law/profile 验收。没有完整共同 \(\theta_F\)，不进入把两目标训练成绩当作已可部署比较的阶段。

全部建议限于原 train 问题；已曝光 heldout 的历史保留，不用于后验候选选择。没有新科学执行或阈值放宽。
