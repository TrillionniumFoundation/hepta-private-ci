# Hepta Continuous Spiking Network：全仓定位、数学建模与本轮研究综合
日期：2026-12-19。主线固定版本：45f4d808197b04a6a68ba4b2ac3d6f0c80944573；原 HCSN 研究基线：d6bb277d16ff65ca9af6e193a53b8b6387b49552。本轮分支：research/hcsn-renewal-audit-20261219-b963。

## 1. 核心判断

**这条建模路线可以成立，仓内已经存在真实可运行的 HCSN 算子、reset/renewal 状态、BP、T4 与有限 HIA 运算实现。本轮继续推进了连续重置源的二阶重建、概率修正、耦合边界残差稳定性，以及由普通标签驱动的直接 encoder 权重更新。**

现有证据也给出两个必须解决的问题：解析神经算子尚未在任务质量或同质量训练成本上普遍胜过匹配单元/Transformer；直接权重编辑 V3 虽完成全部训练可行门，但所有九个正例的留出 CE 都恶化。可行性、表示能力、优化成功、泛化和系统采用是不同结论，需要逐项建立连接。

本轮没有用定时续研代替工作，也没有宣布全部研究阻碍关闭。工作环境临时盘耗尽并离线后，仍通过云端 GitHub 保存结论和新推导，并从恢复的 HeptaRuntime 远程通道回收原实验。原始结果的持久化状态见 [执行观察保全](EXECUTION_OBSERVATIONS_OFFLINE_ZH.md)，后续回收结果独立保存。

## 2. 从 He–Xiong 模型到神经元，应保留什么结构

He 与 Xiong 的 *Rollover Risk and Credit Risk*（Journal of Finance, 2012, 67(2), 391–430）研究债务流动性、滚动融资损失和内生违约阈值的反馈。股权价值承担滚动融资损益，违约边界由股权价值匹配及光滑贴合条件决定。[作者公开正式论文](https://www.princeton.edu/~wxiong/papers/rollover.pdf)

适合迁移的是扩散状态、吸收边界、首达风险、价值函数和反馈决定的阈值。神经元还需要明确的重置、不应期及再生过程。金融论文中的违约终止机制没有自动提供这些再生动力学。equity 与 default probability 也不是两个可以原样当作力的普通 Black–Scholes call/put。

| 金融结构 | 神经元中的对象 | 必须补充的定义 |
|---|---|---|
| 基本面 V 与违约阈值 V_b | 激活潜力、动态阈值、对数 margin X=log V-b | 输入怎样改变漂移、扩散或边界速度 |
| equity value 与 smooth pasting | 阈值处值/一阶导数连续的恢复读出 | 读出进入漂移还是控制器、符号与稳定范围 |
| first-passage default risk | 指定时间区间的触发概率与通量 | 群体概率流还是单条随机事件轨迹 |
| rollover feedback | 消耗、补给、压力和跨 cell 耦合 | 有界速度、因果延迟与适定性 |
| default 后终止 | spike 后 reset 与 refractory queue | reset gap、质量守恒、再生核、完整 warm state |

“恢复力/恐慌力”可以作为解释，但正值通道输出本身不证明稳定性。边界若可学习，必须明确其控制律或停止问题；任意 sigmoid 输出不能直接称为金融原模型重新求出的最优自由边界。

### 2.1 可精确实现的基本算子

在相对边界坐标中定义

\[
X_t=\log V_t-b(t),\qquad
dX_t=(\mu-\dot b(t))dt+\sigma dW_t,\quad X_0=x>0.
\]

先在一个区间内取相对漂移 \(a=\mu-\dot b\) 为常数。令 \(\tau\) 为首次到达零点的时刻，则

\[
F(t;x,a,\sigma)=\mathbb P(\tau\le t)
=\Phi\!\left(\frac{-x-at}{\sigma\sqrt t}\right)
+e^{-2ax/\sigma^2}\Phi\!\left(\frac{-x+at}{\sigma\sqrt t}\right),
\]

\[
f(t;x,a,\sigma)=\frac{x}{\sigma\sqrt{2\pi t^3}}
\exp\!\left[-\frac{(x+at)^2}{2\sigma^2t}\right].
\]

它们有直接概率意义，在正扩散、正距离、正时间的内部可以解析求导。变速边界需要保留历史或解输运/Volterra 问题；一个区间的公式不能覆盖任意时变反馈。

仓内四通道原型使用恢复读出、平滑风险矩、累计放电数和即时通量。例如

\[
C(x)=\kappa(x_+)^2,
\]

以及 \(z=x/(\sigma\sqrt T)\ge0\) 时

\[
P(z)=2(1-z^2)\Phi(-z)+2z\phi(z),\qquad P'(z)=-4z\Phi(-z).
\]

对 \(z<0\) 将 \(P\) 延拓为 1 后，值和一阶导数在阈值连续。这里的 \(P\) 是选定的平滑风险读出，不等于原金融论文的完整 put 定价解。原始首达概率 \(2\Phi(-z)\) 的零点右导数不为零，直接接常数 1 不会获得相同光滑性。

加入 reset distance \(x_r>0\)、固定不应期 \(r>0\)，在冷启动、常相对系数下有有限和

\[
M(t)=\sum_{k\ge0:kr<t}F(t-kr;x+kx_r,a,\sigma),\qquad
J(t)=\sum_{k\ge0:kr<t}f(t-kr;x+kx_r,a,\sigma).
\]

正不应期令有限区间内的项数有限。求和依赖相同首达机制和再生结构；有历史反馈的完整网络须保留 active density、refractory age queue 及因果消息，只保留 \(b\) 或单一 margin 不足以代表一般 Markov 状态。

### 2.2 BP 为什么可以用，哪里仍有尖点

用 \(b\)、margin、\(C,P,M,J\) 或质量守恒状态的连续读出传层间信息，可以避免把离散 0/1 采样阶跃放在每层计算图中心。群体期望流适合解析导数、自动微分与隐式微分。仓内已有实际参数梯度、暖态和分块对照。

连续值不等于对所有参数处处光滑。reset 源密度在注入位置可以有空间导数跳跃；移动注入点时，该点参数导数也可能不唯一。弱观测和 \(L^1\) 读出可有更好的可微性。正扩散接近零、margin 接近阈值、长时间反馈及有限网格误差都可能造成刚性。单条事件轨迹的事件拓扑变化需要单独处理。

现代 SNN 已有精确事件梯度：2025 年 EventProp 延迟学习支持递归和多脉冲，对权重及延迟求精确梯度。[Nature Communications 正式论文](https://www.nature.com/articles/s41467-025-65394-8) 有效比较应包含这些方法，不能仅以弱 surrogate-step baseline 代表整个 SNN 范式。

## 3. 本轮新增的数学与实验

### 3.1 连续 reset 源：从半阶端点误差到二阶重建

考虑 Gaussian 源积分

\[
S[J,c](y)=\int_0^L J(s)q_\sigma(L-s,y-c(s)-\mu(L-s))\,ds.
\]

当 \(c\) 为有界速度 Lipschitz 路径，已经证明源强度和中心位置的稳定性：

\[
\|S[J,c]-S[\widetilde J,\widetilde c]\|_\infty
\le B_0\|J-\widetilde J\|_\infty+
B_1\|\widetilde J\|_\infty\|c-\widetilde c\|_\infty.
\]

另有全空间 \(L^1\) 对应界。若 \(J,c\in C^2\)，分段线性重建使两项误差为 \(O(h^2)\)，密度值的结论包括 reset cusp 本身，不要求该点空间导数存在。源积分使用 \(\tau=u^2\) 去除显式平方根奇性；当前实现仍有数值求积。

[理论与常数](THEORY_ZH.md)、[实现](reset_source.py) 和原始结果已经推送。唯一完成的有效资格版本通过 5 组检查：两个非仿射源的末级误差阶约 1.915、2.015；旧 reset rectangle 在对应点约为半阶，新重建误差约 \(2.36\times10^{-6}\)、\(9.75\times10^{-7}\)。弱观测解析导数与中心差分最大差约 \(6.55\times10^{-11}\)。负密度和质量残差均保留，没有先 clipping 再宣称高精度。

这推进的是给定源或带受控源误差的重建。它没有单独证明反馈求解产生的 \(J,c\) 已有二阶精度；下一节分别处理误差传递。

### 3.2 概率约束修正：知道修正了多少

对带少量负值的近似密度 \(q\)，令 \(a=\int q_+\)、\(n=\int q_-\)，目标质量为 \(m\)，采用

\[
\Pi_m(q)=m q_+/a.
\]

若真实 \(p\ge0\)、\(\int p=m\)，记 \(E=\|q-p\|_1\)，有

\[
\|\Pi_m(q)-p\|_1\le E-n+|m-a|
\le E+\left|\int q-m\right|\le2E.
\]

修正本身的 \(L^1\) 大小恰为 \(n+|m-a|\)。原总质量已经正确时不增加该误差；质量不正确时可能变差。保存数组的一组实测由 \(1.288\times10^{-6}\) 变成 \(1.381\times10^{-6}\)，另一组略改善。质量依赖参数时，JVP 必须包含质量导数；positive part 的一般 \(L^1\) Frechet 可微性不能无条件假定。

[完整推导](PROBABILITY_RECONSTRUCTION_ZH.md) 和 [实现](probability_projection.py) 已发布。八个网格及零点控制通过，离散质量残差不超过约 \(1.11\times10^{-16}\)，JVP 与中心差分最大差约 \(1.81\times10^{-9}\)。连续全空间归一化还需要尾部与求积控制，有限数组检查不自动提供它。

### 3.3 自洽边界反馈：残差稳定性和二阶条件

联合未知量为通量 \(J\) 与边界速度 \(w\)，边界由积分得到。在指数加权 sup 范数下，新证明给出

\[
E_J\le\eta_J+A_\lambda E_J+B_\lambda E_w,\qquad
E_w\le\eta_w+(L_b/\lambda)E_w+L_JE_J.
\]

若 \(A_\lambda<1\) 且
\(1-L_b/\lambda-L_JB_\lambda/(1-A_\lambda)>0\)，可显式把方程残差变为解误差，再接 reset-source 稳定界。对 \(J,w\in C^2\) 的子类，分段线性联合配置、精确积分边界及足够小网格得到二阶误差。一般 Lipschitz 反馈只给适定性，不自动给所需的 \(C^2\) 正则性。[完整证明](COUPLED_RENEWAL_STABILITY_ZH.md)

本轮 2 cases × 4 grids 的真实结果为一例通过、一例未通过。负反馈末两级的通量/密度经验阶为 1.620/1.449，低于冻结门 1.7；边界为 1.956。原数组把通量峰误差分解为精确节点插值误差与数值节点误差，主项在首次 reset 之前。这支持启动高曲率未解析充分的解释；不撤销原 false，也不代替更细网格的新结果。[执行观察](EXECUTION_OBSERVATIONS_OFFLINE_ZH.md)

## 4. 直接编辑权重：已经走到哪里

### 4.1 V1→V2→V3 的实际变化

V1 的执行阻断是 NumPy bool 不能 JSON 序列化：正例在一次已接受更新后落盘失败。最小修复后，原 V1 失败目录按原字节归档；V2 保持原科学协议，15 个案例中 14 个通过，一个 overcomplete 正例在 6 次更新后停滞。

V2 并非不存在其他下降方向。它坚持固定 raw 输出射线，一个 \(\kappa\) 离物理上界仅约 \(7.05\times10^{-8}\)，latent Jacobian 条件数约 \(1.71\times10^8\)。只读训练态诊断找到了其他可改善全部真实类别 margin 的物理方向。

V3 改为按解析 Jacobian 选择盒内方向，构造真实物理目标，再求 encoder 权重更新。它使用每样本 LP 与固定回溯，没有教师隐藏状态或反向传播计算图，但仍计算解析导数、优化和多次前向验收。

设输入为 \(X\)，保护输入基为 \(Q\)，\(P=I-QQ^T\)、\(S=PX\)、目标 latent 增量为 \(\Delta Z\)。可实现条件为

\[
\Delta Z=\Delta ZS^\dagger S.
\]

满足时的最小 Frobenius 范数编辑是

\[
\Delta A=\Delta ZS^\dagger,\qquad
\Delta AX=\Delta Z,\quad\Delta AQ=0.
\]

实际修改 encoder \(A\)，固定读出不变；保护范围为 \(\operatorname{span}(Q)\)。重复输入且冲突标签、位于保护空间又要求改变输出等负控应被拒绝。条件证明和全部冻结实现见 [V3 理论](../hcsn_continuation_20261218/inverse_target_learning/physical_target_v3/THEORY_ZH.md)。

### 4.2 训练门已过，泛化问题更清楚了

V3 的 9 个正例均完成 8 次接受更新，6 个负控均拒绝，总计 15/15；独立原数组审阅 36,325 项通过。但 **9 个正例留出 CE 全部恶化**。原停滞案例的训练 CE 从 3.40456 降至 0.112055，留出 CE 却从初始 3.48834 升至 9.72714。该面板仅 12 个训练输入、输入维度 32，任意批次插值没有提供学习分布规律所需的约束。

完整墙钟约为 V2 的 1/9.33，主要来自避免重复压缩历史数组；扣除记录 I/O 后的内部时间由约 3.155 秒升至 3.988 秒。不能据此写成“对 BP 的训练加速”。

训练态诊断显示 V3 总 \(\|\Delta A\|_F\) 是 V2 的 2.23–4.38 倍。最坏单坐标 slack 变好，但更多坐标同时接近边界。条件于训练数据，对独立新输入的原始二阶矩 \(M=\mathbb E[xx^T]\)，有

\[
\mathbb E\|\Delta Ax\|_2^2
=\operatorname{tr}(\Delta A M\Delta A^T).
\]

从此恒等式可建立 raw/logit/CE 扰动预算，再把样本间目标耦合。后续经独立复核的精确 latent SOCP 直接约束真实有限步权重的累计范数，并同时保持保护和半 slack；真实 margin/CE 仍须回溯。这是稳定预算与算法方向，尚无新的泛化成功实验。

### 4.3 与最新 editing / weight-space programming 的关系

近期研究支持局部修复、保护子空间和小模块权重生成，但没有普遍消除表示学习成本。

- [ICLR 2026, Fine-tuning Done Right in Model Editing](https://proceedings.iclr.cc/paper_files/paper/2026/hash/74b8ccb5ad21871fd436867df19c35ac-Abstract-Conference.html) 重新审视强微调基线；编辑比较仍应保留合理调优的 FT。
- [IJCAI 2026, BetaEdit](https://ijcai.org/proceedings/2026/508) 分析近似零空间的知识泄漏与历史感知约束，关联有限子空间保护不能外推全分布保持的问题。
- [Program-as-Weights 作者研究页](https://programasweights.com/research/) 描述训练编译器生成 LoRA/prefix 等程序；生成时不反传不等于编译器和解释器不用训练。
- [Sparks of Weight-Space Programming](https://rikiyat.github.io/blog/weight-space-programming/) 是 2026-11-02 的作者博客早期结果，可作研究线索，不能当成全模态预训练优于 BP 的同行评议证据。

优先落地方向是已训练模块的低秩修复、固定表示的读出精确解、可观测物理参数辨识及累计扰动受控的局部 encoder 编辑。多层 credit assignment、分布泛化和包含所有成本的 BP 比较仍需新独立实验。

## 5. 与 SNN、Transformer 和全模态 encoder 的比较

HCSN 最有希望的场景是含不规则时间、触发风险、长期活动状态和反馈控制的流式数据。解析首达概率可把风险直接纳入损失，连续群体流可减少二值事件采样的信息损失。代价包括 \(\Phi/\exp\) 运算、密度/队列状态、反馈求解及连续浮点通信对事件稀疏性的影响。

| 维度 | HCSN 的具体机会 | 必须比较的代价 |
|---|---|---|
| 时间语义 | 连续监控、显式时间跨度、首达/不应期 | 非仿射耦合仍需求积/输运 |
| 梯度 | 正扩散内部解析导数，弱观测可微 | reset cusp、近零扩散、网格/反馈梯度 |
| 流式状态 | 固定离散化可不保存全部历史 token | 压缩是否保留任务需要的信息 |
| 事件硬件 | 可从概率流产生事件 | 密集概率计算不自动保持稀疏能耗优势 |
| 内容寻址 | 可与外部记忆/attention 混合 | 边界通信不自动提供内容相关检索 |
| 多模态 | 共享连续状态、风险和动态门控 | 原始模态编码、对齐、解码仍须建立 |

现代 SNN 基线持续推进。[SpikingLM](https://proceedings.mlr.press/v306/liang26ae.html)、[SmoothSpike](https://proceedings.mlr.press/v306/zhou26ax.html) 与 [Plug-and-Play Spiking Operators](https://proceedings.mlr.press/v306/yuan26e.html) 均为 ICML 2026 正式论文，分别研究深层脉冲语言模型、饱和信息损失与非线性算子实现。它们覆盖不同目标；预训练 ANN 转换不能当成从零训练。比较一个弱 LIF 网络也不能外推整个 SNN 范式。

固定旧研究基线已含不利任务记录，见 [既有综合报告](../hcsn_moving_boundary_20261218/SYNTHESIS_ZH.md)。本轮是复核保存记录，没有重新训练：

| 任务 / 口径 | HCSN / HX | 对照 | 当前结论 |
|---|---:|---:|---|
| Digits，5 seeds、30 epochs | 82.56% | 宽 Transformer 87.00% | 未领先 |
| AudioMNIST，同协议 | 82.49% | 宽 Transformer 85.61% | 未领先 |
| 264.5k 参数字符模型，BPC 越低越好 | 2.56156 | leak 2.52415 | 未领先 |
| Flickr8k，mR | 2.928% | attention 3.382%、no-risk 3.480% | 风险通道增益未建立 |
| 固定 30 epochs | 1.394 秒 | attention 1.946 秒 | 该口径较快 |
| 首次到 validation CE=.45 | .813 秒 | attention .329 秒 | 同质量排序反转 |

原 HAR 协议先 flatten 128×9 整窗，是解析特征分类对比，尚不是因果 moving-boundary density 网络的任务验证。新的 CPU 适配不能改变这一范围。全模态 encoder 优势应分别评估冻结编码器、联合微调和原始模态学习，计入前处理、验证选择、失败及恢复成本。

## 6. 主线工程与 HIA 的实际用途

[全仓审计](REPOSITORY_AUDIT_ZH.md) 读取并核对主线全部 12,595 个 tracked blobs、176,183,843 bytes，0 读取/对象身份错误；对 HCSN 数值、clock、artifact、worker、Agentd 调用链做定向语义审阅。它不等于逐行审完 348 万行或全部 5,832 条分支，也不等于全仓安全审计通过。

主线确有固定 PenDigits 的 HCSNPD01 loader 及真实调用链；HCSNQ001 为 research-only。完整 moving-boundary 研究状态尚未成为同一默认产品 family。明确缺口为：

1. V1 clock 用区间内零阶保持 boundary；连续 polygon 需新 profile，不能静默改旧语义。
2. candidate 仅接受真实 BP 记录；直接解需要独立学习规则和约束/残差身份，不能虚构梯度步数。
3. 当前主线没有找到非测试 HcsnSupervisor 实现及 publication 函数 caller；需接训练—产物—加载闭环。
4. Q24 multimodal stem 消费既有特征，不是原始全模态训练与生成系统。

HIA 的价值是把明确的算子下沉为可验证、可复用、可调精度的执行后端。已保存并本轮复核的 330 个 HIA 标量案例含 324 returns、6 traps；前向 L1 误差约 \(5.76\times10^{-8}\)，状态 VJP Linf 约 \(5.80\times10^{-10}\)。循环、kernel 准备及正负 lane 组合仍由 host 执行，完整物理参数梯度和 batch ABI 尚未覆盖。checked multiplication 的独立 machine refinement 仍为 unsupported。

共享核 T4/CPU 检查支持真实前/反向和显存节省的工程结果；batch=1 时 GPU 较慢，batch=32 时更快。HIA 与融合核能减少执行成本，但不会自动提供更好的标签目标、可识别性或泛化。后续应固化模型 family、状态/内存 ABI、概率/误差语义，实现完整批处理 \(\Phi\)、输运、renewal 与 VJP，并测量整个训练步。

## 7. 状态与可判定的完成条件

| 工作项 | 当前真实状态 | 后续完成条件 |
|---|---|---|
| 全仓定位与 HCSN 调用链 | 已固定版本、清单与报告 | 新主线更新时审查具体增量 |
| 连续 reset 源重建 | 新理论与有效资格已发布 | 接入自洽状态及全误差预算 |
| 概率投影与 JVP | 推导、离散原数组验证已发布 | 连续尾部/质量求积与全状态使用 |
| 耦合二阶配置 | 条件证明已发布；原面板一例失败 | 独立冻结精化及原数组审阅 |
| 标签驱动 encoder 编辑 | V3 训练门通过；9/9 留出 CE 恶化 | 精确累计预算方案与独立新评估 |
| V3/耦合原始结果上传 | 离线前完成，本地环境现不可读 | 恢复并核对原身份后上传 |
| HAR 真实任务 | 原 GPU 作业开始回收；新 CPU 未执行 | 回收完整原产物并审阅，避免重放未知作业 |
| 完整 HIA / 产品采用 | 有窄实现与真实运算记录 | 完整算子、family、worker、加载闭环 |
| 全模态与训练优势 | 尚未建立 | 强基线、独立任务、同质量总成本 |

完整条件是可观察的数学、数值、任务与产品行为。新理论与局部通过不覆盖失败试验；源码存在也不能代替真实运行。后续文件按完成状态追加，保留本报告的固定版本与实际范围。
