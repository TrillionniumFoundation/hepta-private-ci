# Reciprocal 全生成图 D：独立数学与接口复核

## 身份、阶段与结论

本审查针对独立候选 `harmonic_generator_candidate/harmonic_q_gradient_v1.py` 的首版
SHA256 `6d6c4aac3925491843bd3bf21dba13772e743b880bb0f63e56709bb6d1b92082`，
共 331 行，以及其实际引用的 immutable temporal v2 源码。
base source manifest 为
`88a34c7a19a33822247e8279d18f667c84107774d0892f962fde89951ef5c433`。
本文件是代码/数学审查，没有在本地执行 Torch、生成神经粒子、更新参数或使用 TEST。
后续候选修改必须用其新源码身份单独记录；此首版审查不替代新身份的实际资格。

**结论：目标和一阶混合 law 梯度的主体代数正确。** 四个文本组完整覆盖两个
categorical head 的 63×17 种结果；先倒数、后积分的顺序正确。raw Gaussian CV
保持 canonical payoff，整个轨迹的 global-H score 使用完整 reciprocal 回报。
未发现丢掉前面 core 事件 score、对量化 round 使用 straight-through，或重复加入
文本/quantized-cell score 的问题。

发现一个需要在执行前修复的真实信息隔离问题：首版以包含 target hash 的
完整 `condition_sha256` 派生生成 RNG，因而改变只用于评分的 target 会改变
实际生成轨迹。已交实现者修为独立的、排除 score-only target 的 generation
stream binding；完整条件 law 仍须绑定 target。新版本应实际验证只变 target 时
core/raw media/文本样本/RNG 不变，而 score 可以改变。

## 1. 实际目标与四组文本积分

固定 public input x、参数 θ、content schedule、数值/codec profile 和 target y*。
生成器输出 Y 的 canonical law 包括真实 PNG、PCM WAV、timed lossless APNG 与
两个文本类别。这里的新离线评分是

\[
V(Y)=1+k(Y,y_*),\qquad X(Y)=\frac1{1+k(Y,y_*)},\qquad q_\theta=\mathbb E_\theta X.
\]

它不是旧 proper kernel U-score 的 target/pair 组合，也不是已学得的 continuation
critic；代码明确没有 actor、optimizer、STOP 或动态选择。

条件于 terminal state 和 raw Gaussian media，两个文本 head 独立，概率分别为
完整向量 p₁、p₂。canonical kernel 的文本距离只依赖两个 target 是否匹配。
因此组 g 的完整概率为两项 match/off-target mass 之积，off-target 通过所有其余
类别求和。代码精确实现

\[
C=\mathbb E[X\mid\text{core trajectory, raw media}]
=\sum_g w_g\left[1+\frac13\sum_h
\exp\left(-\frac{d+m_g}{2h^2}\right)\right]^{-1}.
\]

这里 `d` 包含 image/audio/video 的全部坐标，音频按 32767、视觉按 255 归一化；
文本每个不匹配贡献 1，吻合原 `joint_kernel_v4.kernel` 的定义。
四组权重不是只选四个文本结果；是全 1071 个结果的充分统计分组。
`full_text_enumeration_oracle` 逐个调用原 NumPy kernel，形成 63×17 reward 矩阵，
属于独立实现路径。它尚待实际比较 value 和全部 logit 梯度。

实际采样并写出的文本仍使用原 emission law；其值不参与已经积分的 C。
因此 normalizer 使用的样本实际上是 Rao–Blackwell 后的 C，而非单个文本样本的 X。
这不改变均值 q，且仍在 [1/2,1] 内，可用于独立 Neumann 产品。
不能因此声称模型语言支持只有四种，或该折叠适用于任意自然语言 utility。

## 2. raw Gaussian CV 的可检验恒等式

令 T 为完整 native core 轨迹，L 为随后独立采样的原始 Gaussian media latent。
`registered_emission_particle` 给出同一次 L 的：

- 固定 latent 的连续 proxy `P_fixed`：media 值 detached，文本概率仍在 graph；
- 以 `mean+(latent-mean).detach()` 回连 decoder 的 `P_path`；
- 正确的完整 Gaussian density log score `L_G`，不包含文本 categorical score。

两个 proxy 的函数相同、augmentation 相同；数值重建误差单独记录。对固定 core
轨迹、合法可积的导数，有

\[
\mathbb E[\nabla P_{\mathrm{path}}\mid T]
=\mathbb E[\nabla P_{\mathrm{fixed}}
+P_{\mathrm{fixed}}\nabla L_G\mid T].
\]

direct 文本导数在两条 proxy 中相同，因而抵消；`C` 自身的文本概率导数保留。
于是

\[
S=C-P_{\mathrm{fixed}}+P_{\mathrm{path}}
+\operatorname{sg}(C)L_H
+\operatorname{sg}(C-P_{\mathrm{fixed}})L_G
\]

的梯度均值具有所需的 canonical emission 梯度，而不把 utility 改成 proxy。
代码没有对 canonical distance 建立 media path derivative，没有再加 quantized-cell
score，也没有对已经 RB 的 sampled text 加 score；这三点避免重复/错误导数。

上述条件恒等式沿 core 连续 transport 进一步链式传播。`L_H` 是每步、每层、
每坐标的全部 hit/survivor log masses 之和，乘数始终为完整 C。
仅因为 Gaussian CV 成立，不能把 H 项的乘数也随意换成 `C-P_fixed`。

## 3. Native transport、score 与 filtration

实际 base kernel 对 hit 分支输出 reset atom，对 survivor 分支提供条件 killed-density
transport。它的 backward 表达式是 `grad_voltage*transport + grad_log_mass*score`。
native sampled core 后续递推只读取 realized event 与 reset/surviving voltage；
辅助 unreset hit endpoint、bridge probability 都只用于 trace。
新 D 模块没有把这些 auxiliary diagnostic 输入 proxy、payoff 或 baseline。

整个 fixed schedule 的终值 C 可乘每一项过去事件 score，这是完整 reward-to-go 的
合法未减 baseline 版本；C 无须在该事件之前可测。若以后添加 baseline，则 baseline
必须对对应 draw 的先验 filtration 可测，或使用严格独立的外部样本。
“先采样 endpoint 再决定 bridge hit”的实现顺序不使 baseline(endpoint) 自动合法。
当前新模块根本没有 core baseline，因而没有隐藏的 baseline filtration 扣减。

上面是一阶理想 law 的表示。实际 narrow log-complement kernel 仍有 strict numerical
domain、underflow/tail guard 和声明的 transport 近似误差。有限粒子的梯度都 finite
不能证明所有合法随机 outcome 上估计器都可运行，也不能证明完整 D 的二阶矩有限。
不同 seed 不是有限 PRNG 的数学独立证书。源码和 companion 文档已限制这些声明。
NORMALIZER 使用 no-grad forward，而 D 使用 training transport；资格需核原生 forward
parity，不可用更宽 no-grad 接受域掩盖 D 的失败。失败必须保留，不能重抽后报告无偏。

## 4. 同条件独立 normalizer 的接口

`estimate_q` 每个粒子重新 encode 同一 public input，再执行整个固定 suffix；
不是沿同一条路径连续取值，也不是缓存粒子的无放回重排。role、draw_id、index、
core/emission 类型分别拥有 seed identity。D 与 NORMALIZER 的完整条件绑定须相同，
生成 seed sets 必须不交叠；实际独立性仍属于所声明的理想创新 law 假设。

完整条件身份需要包含 target，因为它定义 X/q；生成 RNG 的绑定应另设并排除该
score-only target，以验证生成层 target noninterference。模型和 schedule 固定后，
normalizer 才能独立生成。若先用某个 A 选择 action，再复用这个被选择事件条件化的 A
乘 D，不能继续使用简单独立乘积的无偏公式。

当前 `check_independent_packets` 不计算 A，只验证原 result receipt、完整 scientific
tree、同条件/不同 role、seed 不重叠，以及内存中返回 D 与原 packet digest 一致。
因此它不证明外部 A 的公式、截断 law、stopgrad 或尾证书。
未来组装必须使用 detached A，并记录实际所有 X、P_n、权重及项数。

固定 K=12 的 A_K 只无偏于 T_K。`-A_K D` 对原 H=1/q 有解析有界偏差；也可解释为
另一个 primitive 的无偏梯度，但该 primitive 不保持常数：常数 V=2 时得到
`2-1/8192`。不能将其未经声明替代每层 exact harmonic CE。
scalar 单层尾并不自动给多层递归训练的总误差界。

## 5. 参数、状态与审计边界

代码通过 `validate_model` 要求 actor/critic 冻结、generator 可训练、所有 module
保持 eval execution；使用 `autograd.grad` 而非 `.backward()` 累积参数 `.grad`。
保留每个 generator 参数的真实 None，不将未使用梯度补零。完整 model execution
snapshot、public、target、source 和 runtime 前后比较，可验证此次调用未改变参数等。

每个 transition 前保留完整 state/core RNG，之后保留完整 trace；每个粒子保留
raw latent、全部 text law、组权重、代理、C、score、terminal state 和 RNG 摘要。
每粒子的四个实际文件均 read back 并核 canonical array identity。
这些 receipt 是可独立复核的基础，实际执行和 artifact 完整性仍需检查。
不能仅凭文件存在、provider status=success 或梯度非零宣称梯度总体无偏、训练收益、
多步 NDU 闭环、真实语义质量或连续时钟已闭合。

## 6. Parent 训练/推理设计快审

已读 `research/ndu_output_control_20261208/TRAINING_AND_INFERENCE.zh-CN.md`。
其整体区分了实现设计、已执行证据、有限模型最优性与非凸神经训练，未发现把现有
finite/sample 资格外推为 foundation model 全局最优的陈述。建议 parent 做三处收紧：

1. §6 添加上面的 finite-K primitive 非常数保持限制。
2. §7 若 while 条件直接禁止继续，应仍显式执行合法交付/失败路径，不能无返回地退出。
3. §2 对未完成的真实 law/付费反馈接口限定为多步校准 continuation 与净收益，
   以保留已有 online Q41/Q5 实际反馈资格的准确地位。

以上是独立静态复核，不代表此次新 D 的运行资格已经通过。

## 7. 执行前修订复核：target-free binding 与固定 K 乘法

随后独立读取了修订后的 D 模块，355 行，SHA256
`e568340ccc660497b7fe3898c5d7b087a39bdb264615a8ac15b208140ec69676`。
新增 `generation_stream_binding` 只选取 base source、model execution、public、
schedule、codec 和 runtime，并使用独立 generation-stream profile。`owned_streams`
现在仅从该摘要与 role/draw/index/kind 派生随机流；target 与 score-only 字段不进入
生成绑定。原完整 condition 仍含 target；A/D 准入同时比较完整条件和生成绑定，
并重算 binding digest。此项静态修复正确，没有放宽同目标独立乘积条件，也没有修改
上述 payoff/CV/global-H 公式。实际 target-only noninterference 对照仍待执行。

同时逐行读取了 parent 的 `harmonic_gradient_multiplier_v1.py`，102 行，SHA256
`ddc46be47534fc3c101a0cffaad88ad469f71b2c05117ce78884fa174f31dbfb`。
它调用完整 packet admission，要求同一已声明 [1/2,1] payoff 下恰好 12 个 normalizer
粒子，按顺序保留所有产品、权重与项，计算

\[
A_{12}=1+\sum_{n=1}^{12}(n+1)\prod_{j=1}^{n}(1-X_j).
\]

这里没有 randomized estimator 的 r 权重，n=0 项和 ascent 梯度 `-A_12 D` 的符号
均正确。系数是 Python float，乘法在 `torch.no_grad()` 下进行；返回 FP64/CPU 的
新梯度值，原 None 保持 None。代码禁止输出写入其源码或两个已准入输入树，并在
乘法之后重新校验完整输入 packet，未发现修改已准入源/数据的路径。

其 receipt 正确区分：理想系数相对偏差上界 `15/16384`、primitive 相对 value gap
`1/16384`、非 constant-preserving CE、非原 H 的精确无偏梯度、未资格 D 的偏差或
方差、未证明 binary64 roundoff/确定 wall deadline。乘法不调用生成器、optimizer
或随机数。没有发现阻止该模块接入既定 D/N 资格的数学或实现问题。
此结论是静态审查；不将两份新源码的 AST/阅读记录算作科学执行。

## 8. 专项 qualifier 与最终 D 修订的执行前审查

本节审阅的 D 模块为 366 行，SHA256
`7c46bb68101f73ac37395d5f83044461cb8ed3648a94237250622804682dd82a`；
其相对上一修订只把相同 surrogate 抽为函数，供独立数值参考调用，并增加进程全局
Torch RNG 的前后 byte equality。真实 core/emission owned RNG 仍按实际 draw 前进，
两种不同的不变量已明确分开。

`qualify_harmonic_q_v1.py` 共 253 行，SHA256
`4147b86ef7d9324160c5a41a5bd6e5bd1638b6ea9644f659b0418a967d778a9e`。
其资格人口与数学参考静态正确：

- 普通文本 oracle 有两个 target 边界 × 两种媒体关系 × 两种文本集中度，共 8 项；
  每项比较完整 1071 law 值及 63+17=80 个原始 logit 导数。
- rare fixture 用 `log_softmax(-50).exp()` 产生 dominant probability 舍入为 1、
  其余 entries 严格正的 law，直接检查非零 off-target 组质量。全部非目标 logit
  导数使用 atol=0、rtol=1e-9 与完整枚举比较，避免宽绝对阈值掩盖支持被删掉。
  dominant-logit cancellation 被保留为数值边界，没有冒称机器严格导数证书。
- reduced CV 参考仅改变一个 image 坐标，保留原 image 距离分母 768 与 σ=.035。
  256 canonical bins 的 latent 边界为
  `log((j+.5)/(254.5-j))`，外加两端无穷；其概率导数使用
  `(phi(lower)-phi(upper))/sigma`，符号和尺度正确。
  32/64 点 Gauss–Hermite 只积分 smooth CV 的零均值差，canonical score 的 GH
  结果只作诊断，未把不连续量化 payoff 的粗 quadrature 当解析 oracle。
- 每祖先两条件分别是 H1、H3，各有 4 个主 D 粒子；另各重放第 0 个粒子，只改变
  target，固定 role/draw/index。对照逐项检查 raw latent、文本 law、完整 core
  state/trace、actual media 和 RNG；C 与 D 允许改变。重放不并入主 D/normalizer。

因此每祖先为 8 个主 D + 2 个重放 = 10 次真实生成、20 次 core transition、
40 个媒体文件；四祖先合计 40/80/160。若 parent outer protocol 为八个条件分别
加入 12 个 NORMALIZER 粒子，则另有 96/192/384，实际总计 136/272/544。
其中独立主 population 为 32 个 D + 96 个 normalizer = 128；8 个 target-only
重放是额外真实执行，不得再算独立样本或用来提高统计样本量。

helper 不自行准入环境/ancestor，仍需 outer protocol 冻结源码、参数、条件、随机流
和 runtime。未发现阻止该专项资格执行的静态数学或计数问题。本节记录仍是执行前
审查，不声明组件、完整模型或实际媒体资格已经成功。

## 9. 独立 outer、同 profile 收集与执行前 byte 核对

已逐行复核 outer `run_harmonic_qualification_v1.py`，349 行，SHA256
`568e54235a48cc4bfba47101a6cafa1e5bad5e5d92ca94e97a431dc21df23747`。
对应此时 draft protocol 文件 SHA256 为
`c9945ae4f32091856d79127a8f18cd7cd85301311f5f786fb7036f9e664ea5bc`，
source manifest 为
`1f2a71911799caac2197bcef7603f6b195fd8103bed823c0952352b68de36579`。
draft 状态确实被 runner 拒绝，不能用它执行科学调用。后续状态封印和任何新 probe
字段需要新 protocol pin，不可把这次 draft 阅读记录当作最终运行身份。

outer 用原 file SHA 和 model tensor digest 加载四个祖先，只将同名同形参数显式
转入 sampled profile；没有继承旧 mean-law 科学资格，也没有调用 temporal 的
Kaggle-only runtime gate。每个 profile 有一个 components part 和四个 ancestor
parts；每祖先执行 D 资格、两个独立 NORMALIZER12、两次固定乘法，以及五种不调用
生成器的负向 packet 准入。完整计数为每祖先 34/68/136、每 profile 136/272/544。

源、base archive、ancestor sidecar、18 字段实际 runtime 在运行前核对，运行后
再次核 source/runtime/model/None/global RNG。每 part 保留完整原文件 inventory，
partial/FAILED 不能准入。`collect_profile` 只读取并核对文件，不 import Torch 或
调用模型；它要求五个不同逻辑任务、不同 execution keys、同一 profile/protocol/
environment，并逐个核每个科学文件的 hash/size 和完整成员集合。provider 全部
attempted submission/unknown/failure ledger 仍由执行 owner 独立对账，collector
没有冒称凭本地文件就证明 provider 从未多跑。

独立本地核对结果为 `harmonic_outer_independent_draft_review.json`，SHA256
`0b6679bac42669c35afdf848d7077fdb73588a2665324ed4a122f4a170ad640b`。
实际验证了四源码 bytes、两个原 ENV probe 文件及其 18 字段语义 hash、完整 ancestor
sidecar/entries，以及 base archive 的 279759 bytes 与
`794903b909a9e09e8f0893d42759dae2e10b1e2e09acf56111299cc0b1267f3d`。
没有科学调用或模型加载。此版本未发现静态阻断；最终运行仍需新 Colab 的实际
环境/transport 状态和 parent 的 executable protocol 封印。

## 10. 最终执行前封印复核通过

独立读取新 owned Colab 的实际 probe
`cloud_evidence/probes/HARMONIC_NEW_COLAB_ENVIRONMENT.json`，文件 SHA256 为
`6bf8e43e3db472b9c9daf4fa7f44bff49593e9860a6ef73c75a4667fc2f00bd4`。
其 18 字段逐项与已登记 Colab profile 一致，语义 hash 仍为
`625b8239e4a04ba1cb0ce64ba25149482a08e6679e24e728e32087dc29b6e9e9`，
probe 的神经、随机、optimizer 计数均为 0。ai395 仅保留独立 ENV/cache fallback
准备，没有因此启动新的科学粒子。

最终封印 protocol SHA256 为
`1d9c0779c0eb4e9abe98acb53355e4e47df97fc3e5146402460736055f7ae386`；
source manifest 仍为 `1f2a71911799caac2197bcef7603f6b195fd8103bed823c0952352b68de36579`。
与保留的 c994 draft 比较，只改变 status、新 Colab probe 文件 hash，以及两个
prior-probe 保留字段；科学代码、population、objective、normalizer、gradient、
qualification、randomness 和 operational 条款完全不变。

`harmonic_root_qualification_v1.tar.gz` 为 37479 bytes，SHA256
`81f0e60741e9b93978e2831a24e9394c2d9477d0b198044ea055d7a66cc01d8b`。
逐个核对其 15 个 regular file 成员与本地封印包字节相等，无 symlink、路径越界或
pycache。使用封印 runner 实际运行纯标准库 `read_protocol` 和 `verify_source`
成功，整个检查没有 import Torch、实例化模型或运行科学粒子。

该最终 pin 检查的原 receipt 为 `harmonic_final_pin_independent_review.json`，SHA256
`cf2a9a28a07c27a574d9f9aa65ea1a21e521a08f449a0cf00fd6e251ee45ebd3`。
执行前静态/字节准入通过；它仍不是五个科学 parts 已成功的结果。正式发布、provider
任务与完整结果收集继续由 parent/执行 owner 按同一冻结协议完成。
