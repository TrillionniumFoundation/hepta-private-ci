# 四分支条件 NDU 与风险尺度：独立纸面审阅

结论：**ADMIT_CONDITIONAL_PAPER_DESIGN_AND_LOCAL_CONSISTENCY**，`must_fix=[]`。这是一份设计和定理审阅，不是可执行载体准入、模型结果或连续时间控制验证。没有执行模型、候选数学、构根、Torch、H 或 Git。完整原读集随目录保存。

唯一绑定：四分支正文 16,474 B / `20b4ffe2d0592ecb60b2305308c2c695d647ba9c469c6f6aa59bf0e774e28a28`；机器合同 2,948 B / `232e610fb4a3d89905892db1d3d2f0fbdd975a76f0c9b8bdf1c9800afa4d9dad`；设计 MF 1,732 B / `a8bb9732cf7a8012c9b1767dd48225d98b6087abd7b921649c1d5793b7fea984`。风险尺度初稿 7,548 B / `02b2f802c39c4b4213b8b210ef87d939cdddb2ab1624ec9a0693af55b88fb70f` 与作者澄清后终稿 7,840 B / `feda83839422f3e586297de01a36703a556c64a741f107b033247d5f27b694f0` 都完整保存；三处差异用 difflib 独立读回，数学公式未变。

## 1. 真实模型接口与研究范围

已全文读取所附 pc_model、pc_training、pc_contract、父协议、INTERFACE 与 INPUT_CONTRACT；原父 MF 只作身份与对应关系核对，不声称重审其全部模块。

接口确为完整 28 行 HCSN 编码得到 Z0 的 128 维拼接，再经冻结 D1 得到 64 维 h0。真正细化状态 h 也是 64 维；(h,h0) 的 128 维拼接只是 refiner 输入。A32×128、B64×32 及偏置共有 6,240 参数；原 D2 和 encoder 不更新，但反向梯度必须穿过冻结 D2。一次四原子图共享 refiner、付费执行四次 decoder，与原两次确定性 CONTINUE 不是同一实验。

固定 e0/e1、幅度 1/8 和四均匀原子是算法内部随机化，不是新图像观测，也不是跨图片经验方差。固定噪声的均值为零不能推出非线性 decoder 输出均值不变。D4、S0、Sbeta 三臂分别检验确定性、随机化、风险敏感训练；该分离在设计中成立。

共享 h0/y0 缓存只能降低研究运行中的重复计算，不能免去新部署请求的 base 成本。selector 的有限可见接口不接受目标、未来分支或 draw；目标 x 在重构任务中已知，但该接口主动不使用它，因此不应称 latent 是充分统计量。

## 2. 概率约束与四分支闭式

对 p_i=1/4，令 delta_i=v_i-m、V=sum p_i delta_i^2。由零均值约束和 Cauchy 不等式，delta_i^2<=3V。h=1 时 S=sqrt(1+V)，因此 |delta_i|/S<sqrt(3)。beta<=1/2 给

\[
q_i=p_i(1-\beta\delta_i/S),\quad
1/8<q_i/p_i<15/8,\quad \sum_iq_i=1.
\]

论文使用弱的有理闭界 1/32<=q_i<=15/32 是安全的。去掉 q>=0 后的椭球线性最小化，由 Cauchy 给出 G=m-beta(S-1)、tau=beta/S；上述点已满足概率约束，所以也是完整 G+ 的最小点。beta=0 可行集只有 q=p、tau=0，无除零。

这证明适用于任意有限实数 v，不需要借质量裁剪来修复概率性。临界全域条件 beta^2*h=min p/(1-p) 只失去统一严格正下界；h>0 时有限 v 仍不能达到负 q。单原子 p=1 的退化情况应另写为 G=v、q=1，本四分支合同没有该退化。

对固定 p、h、beta，q 是 value 导数，故 G 单调、现金平移且 sup 范数非扩张。q 是对抗/梯度权重，实际部署抽样仍用原名义 p，二者没有交换。

## 3. 风险梯度、选择和信息放松

固定名义 p 与噪声后，链式法则确为

\[
\nabla_\phi G=\tfrac14\sum_i g_i
-\tfrac{\beta}{S}\tfrac14\sum_i(v_i-m)g_i.
\]

四个上游 cotangent 在共享 refiner 处相加，任务均值另且仅除样本数。没有 law-gradient 或 REINFORCE 项。非零方差不保证风险梯度向量非零，也不保证 F32 更新不同；论文已经保留这些边界。固定非零噪声后不能再沿用父代码“零 refiner 必有 y1=y0”的断言；新原点应核 h'=h0+noise，D4 才继续保留原状态。

同一四值、费用和模型下，P_beta=m-G>=0。tie 选 Stop 时，0 到 beta 的精确 teacher 翻转条件确为 0<m-q0-fee<=P_beta，只能 CONTINUE→STOP。不同参数或拟合 head 之间没有这个排序定理。强制继续的预登记训练是另一个合法代理目标，不是未选动作 hard max 的梯度。

gate/test 的实际动作必须先于 draw 和未来模型调用；随后付费四支审计可以计算该候选自己的条件值，却不能把 teacher 值替代 own 值。G(max(q0,v_i-fee)) 同时不小于常数 q0 和 G(v)-fee，故免 selector 的信息放松上界在该冻结一步图上成立。它不代表实际枚举免费，也不是参数全局上界。

## 4. F32 消失的两层机制

稳定风险表达式是

\[
P=\kappa_{risk}V/(\sqrt{h+V}+\sqrt h)
=\beta V/(\sqrt{1+V/h}+1).
\]

它避免 sqrt(1+V/h)-1 的近数相减；但不能保证后续 m-P 与 m 在 F32 中分离。q 转成 F32、四分支梯度相加和最后更新也可能各自消除差异。因此应保存“正风险区间”“最终排序是否改变”“风险梯度修正是否分离”“更新原字是否改变”四种独立事实。

已全文静读作者构造算例源码 2,481 B / `9248d7f4604c77c40e656a317712f1dbf83b969fdd882605d28c3e85f9e4133f` 和保存 JSON 1,884 B / `3ef1737066e49c43aedd029294e8fe8f9b5209a5e626ad3fba72208e92b1ddb5`。其登记语义是 Python F64 聚合后一次 F32 舍入，并非复刻 Torch 的全部归约实现；源码中 sqrt 输入在该例恰舍入为 1。保存结果为 direct=0、stable≈1.2499958e-10、m-stable 的 F32 仍等于 m。此处仅审源码与保存结果，没有重执行算例，也未独立核作者外部进程链；不计任何模型实际。

后继必须明确两套数值含义：训练所用浮点 loss/AD 及更新，与独立 saved 从完整 F32 像素词得到的注册质量/风险区间。若改用舍入后的 F32 MSE 作为 v，须显式登记该新映射；不能把它与父精确有理 MSE 默认为同一目标。浮点 AD 是对应实数算子的数值实现，不是离散 IEEE 映射的经典导数证明。

## 5. 效用尺度不等于物理时间

终稿使用

\[
G_{\kappa,h}(v)=m-\kappa(\sqrt{h+V}-\sqrt h),
\quad\beta=\kappa/\sqrt h.
\]

这里 kappa 是无量纲风险权重；MAC 价格 2^-26 是另一参数。h 的量纲是效用平方。a>0 的效用单位变换应同时令 v'=av+b、c'=ac、h'=a^2h、kappa'=kappa，等价 beta'=beta/a，才能得到 G'=aG+b。gamma1 有限递推按 rank 归纳后所有策略和最优动作集合均保留；不同终止深度本身不破坏该结论。折扣或另加逐步常数奖励才需要重新核算累计平移。

若固定 kappa>0、h=dt、V/dt→s^2>0，风险是 kappa*sqrt(dt)*(sqrt(1+s^2)-1)+o(sqrt(dt))，除 dt 后发散。单独 V=O(dt) 只给上阶；零扩散方向不能被概括为必发散。作者终稿已经按这一限定澄清。

若改用 h= sigma0^2*dt、kappa=alpha*sigma0*sqrt(dt)，则 beta=alpha 固定，风险是

\[
\alpha\sigma_0^2 dt\,[\sqrt{1+V/(\sigma_0^2dt)}-1].
\]

在 V/dt 收敛时它是 O(dt)。这与固定根号外系数不是同一族。更不能只替换本四分支的 h：其固定 1/8 状态噪声没有随 dt 缩小，V 未获 O(dt) 资格；即使 beta 固定，这种 V=O(1) 的族一般仍有 O(sqrt(dt)) 风险。

当前 h_risk=1 的一步设计没有承诺连续时间极限，因此不存在这项内部矛盾。若以后构建连续时间模型，状态增量、风险参数、费用率和名义 law 必须共同注册；不能只把 wall 秒数写进 h。

## 6. 局部生成元的独立核对

对于固定有限支持 xi、E xi=0、E xi xi^T=I，状态增量 b*dt+Sigma*sqrt(dt)*xi，以及终稿所述测试函数正则性，有限支持上的 Taylor 余项一致，给出

\[
m=\varphi+dt(\varphi_t+b\cdot\nabla\varphi+\tfrac12\operatorname{tr}(\Sigma\Sigma^T D^2\varphi))+o(dt),
\quad V=dt\|\Sigma^T\nabla\varphi\|^2+o(dt).
\]

将其代入上一节共同缩放，并利用 sigma0>0，得到终稿的风险生成元

\[
-\alpha\sigma_0^2\big[\sqrt{1+\|\Sigma^T\nabla\varphi\|^2/\sigma_0^2}-1\big].
\]

费用率以 -ell 加入，有限动作逐项一致性可以取 max；紧致无限动作需要一致余项和连续性。alpha=0 或扩散梯度为 0 时风险项为 0，式子仍成立。该证明不覆盖稀有大跳、无限支持未控尾、PDE 存在唯一、方案收敛、最优策略实现或神经训练全局收敛。

按效用变换 sigma0'=a*sigma0、alpha'=alpha/a、ell'=a*ell，同时保持物理 dt 和动力学不变，生成元确按效用单位乘 a。论文的有限概率约束对偶也一致：目标 q·v+kappa*sqrt(h)-sqrt(h)*tau，球为 chi2+tau2<=kappa2；其最优 tau=kappa*sqrt(h)/sqrt(h+V)。

## 7. 数量、成本与尚未完成的执行资格

正文的 MAC 算术可由固定调用结构推得：48 个 warmup batch×64×206848，加四角色 base、三臂 selector teacher、48 个 head batch、72 次最坏单支+四支审计、一次五 VJP 诊断，forward 合 697273632；再加 MLP 527752 为 697801384。refiner 上界 196、D2 上界 572、head 120 与该枚举一致；这些是源前规划，不是实际测量。

单策略仅一次决策，STOP=312832+260，CONTINUE=312832+260+56320；不会继承父两次决策路径的第二次 head 费。共享四支枚举为 6144+4×50176，不能按一次 decode 或四次 refiner 收支。非线性、抽样、质量/风险及 I/O 要另列。

96 次训练 backward 加 5 次诊断、拟议 256MiB raw 和新时钟尚无可执行 writer/owner 证明；本 peer 不授予 CPU600/ROG 资源资格。原 dfc2、原 HOLD_STOP 和不完整原件运输状态保持。真实实现前仍需固定 sampler、三臂所有输入/初始参数、数值格式及 interval gate、完整负例、失败高水位与 source/lifecycle。它们是设计明确列出的后续工作，不是本稿已完成的能力。

最后，HIA next64 的资格是相邻浮点数 primitive；已有混合 C 算术/独立读回的更大范围应按其自己的源和实际报告引用。不能从 next64 一项推断整个风险训练已由 HIA 原生实现。
