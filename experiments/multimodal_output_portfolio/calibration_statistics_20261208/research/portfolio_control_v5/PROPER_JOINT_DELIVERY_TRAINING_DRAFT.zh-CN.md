# 完整交付联合分布的 proper training：独立研究协议草案

状态：**数学与接口设计草案，未封源、未资格运行、未训练、未读取新 TEST。** 本文不改变 `acb4` action-CV、`7935` recursive bridge 或 `7a3` temporal v2 的任何源、目标、随机流、人口或失败记录。下面的训练规模是可审阅的建议；统计精度、最终样本数及执行资格仍须在新协议中冻结。

## 1. 这一研究要回答的具体问题

需要检验的是：模型只得到允许观察的多模态输入 $X$，独立生成并实际交付完整的四媒体 $Z=(Z_I,Z_A,Z_V,Z_T)$，能否通过一个识别**联合条件分布**的目标改善 $p_\theta(\cdot\mid X)$ 对外部目标律 $q(\cdot\mid X)$ 的拟合。目标不是只提高单次样本的公开一致性，也不是只分别拟合四个边缘分布。

已有仓内 `joint_kernel_v4.py` 本来就把所有整数媒体坐标和两个文本标签放入一个单射嵌入，使用联合 Gaussian kernel。不能把旧实现误写成“四边缘损失”。这项新研究的增量是：显式构造可复核的随机条件目标及其 posterior，严格隔离输入与外部 target，比较联合目标与边缘目标，并让统计量针对实际完整交付律。

`recursive_public_observer_v1.reward` 只比较公开可见的媒体区域和已出现的文本标签。它适合公开一致性 NDU 资格，但不能单独识别未观察模态的目标条件分布。旧 `conditional_mechanism_v4.source` 用 namespace/source ID 固定一个潜在实例，这也不意味着旧 proper loss 在数学上无效：在随机实例的总体上，常规监督学习仍有合法的条件分布解释。本文提出更容易独立审计的有限已知条件机制，而不是把这个区别夸大为旧目标的否定。

首先保留固定生成控制 `shared, shared, shared, STOP`，每步 `dt=0.5`，actor/critics 冻结。这样第一项实验单独考察 generator 的联合分布训练；动态 actor、预算决策及 recursive NDU 的效果另有目标和实验，不能从这里自动推出。

## 2. 与实际源接口的对应

本文读取的版本是 `experiments/recursive_hepta_bridge_v1/source_v2/`，其完整源 manifest 为：

`79358519f97bb325ffe412017190bae3d976dd543fe1b4ec9424210be3e14388`。

包内路径均相对于 `experiments/multimodal_output_portfolio/joint_hepta_20261029/`。完整逐文件身份另存 `portfolio_math/PROPER_JOINT_DRAFT_SOURCE_AUDIT_V1.json`。

| 实际接口 | 可以继承的能力 | 新协议必须明确的边界 |
|---|---|---|
| `conditional_mechanism_v4.observation_from_factors` | 生成 16×16 RGB image、1024 PCM samples、4-frame video、两整数文本标签 | 是公开的合成机制，不是自然语言或自然视频语义 |
| `conditional_mechanism_v4.public_input` | 15 个非空模态子集、已声明的可见区域、不可见值清零 | 模型不接收 source ID、潜在因素、posterior 类编号或目标 (Y) |
| `model.encode` | 仅接受 image/audio/video、对应 mask 及 tokens 的七字段 public schema | encoder 初态不是自动充分的条件统计量 |
| 新数值 wiring 下的 `sampled_hepta_core_v3` | 显式接入已声明的 `sampled_hepta_torch_logmass_v4` | 保留其数值域拒绝；不声称连续时间 renewal/reset 已精确求解 |
| `registered_emission_particle` | 三组 raw Gaussian 与两 categorical emission，完整 log score | raw-media score 与 quantized-cell score 不能随意混用 |
| `observable_codec_v3` | PNG、单声道 PCM WAV、lossless APNG、canonical text 的严格写入/读回 | 每个完整粒子必须有四个真实文件；不以 latent 或独立拼出的评价摘要替代交付 |
| `joint_kernel_v4` | 完整联合整数观测上的固定 characteristic kernel | 理论实数 kernel 与有限精度计算误差分开；不把任意分类投影视为完整联合校准 |
| `temporal_fitting_worker_v2` 的梯度/检查点约定 | 完整固定参数 batch、None 保留、Adam/历史与恢复身份 | 不复用旧 worker 的 unused-gradient 填零行为；新源仍须独立资格 |

新模块只能在独立研究源中显式继承或 fork，不 monkeypatch 父包，也不借旧数值小核资格冒充新模型/目标/codec/optimizer 完整资格。

## 3. 输入、target 与四种不同的分布

需要区分：

- $\mu$：公开输入 $X$ 的总体分布。
- $q(\mathrm dy\mid X)$：独立的外部目标机制，由任务定义，不由待训练模型的 score、critic 或当前输出定义。
- $p_\theta^\pi(\mathrm dz\mid X)$：在控制 $\pi$ 下，模型实际完整交付的四媒体分布。
- $\pi$：生成过程中选择动作的控制律。第一项研究固定为三次 shared 后 STOP，因此没有待训练的随机 router。

此外，报告一个概率向量、实际抽样交付、以及对不同输入平均 NDU 是三个不同的问题。本研究评价实际交付 $p_\theta^\pi$；不只校准一个与交付不一致的报告头。

### 3.1 一个具体可实现的有限条件机制

建议在原 renderer 支持范围内，固定以下 64 个潜在配置：

$$
\mathcal H=\{0,1,2,3\}_{\rm shape}
\times\{0,1,2,3\}_{\rm tone}
\times\{(6,6),(9,9)\}_{\rm position}
\times\{-0.08,+0.08\}_{\rm phase}.
$$

先验分别为

$$
\nu_{\rm shape}=(11/20,1/4,3/20,1/20),\qquad
\nu_{\rm tone}=(2/5,3/10,1/5,1/10),
$$

两个位置及两个相位各自均匀，四个因素独立。每个配置由现有 observation_from_factors 生成整数观测，再经过完整 write_observation/read_observation，形成冻结的实际四媒体表 $T_h$。64 个配置及其权重是潜在表；若完整交付字节发生重复，应合并相同观测的概率，不能把潜在标签不同当成可观察输出不同。

对每个 mask $m\in\{1,\ldots,15\}$，调用原 public_input 得到 $X_m(T_h)$。根据**全部七个公开字段的 dtype、shape 和字节**分组，定义

$$
q_H(h\mid x,m)
=\frac{\nu(h)\,1\{X_m(T_h)=x\}}
       {\sum_{g:X_m(T_g)=x}\nu(g)}.
\tag{1}
$$

实际目标律是该潜在后验经 $h\mapsto T_h$ 的 pushforward；对重复的完整观测合并质量。这里的 posterior 是对部署允许观察的信息计算的；没有以 source ID 或已知目标 $Y$ 标识后验。资格阶段必须实际验证整个有限分组、归一化、公开输入相等性及实际媒体 readback，本文尚未生成该新表。

一个 input cluster 的生成次序为：

1. 独立抽取一个基准配置 $H\sim\nu$，构造全部 15 个 $X_m(T_H)$。
2. 对每个 mask，使用独立 target 流，从式 (1) 重新抽取 $r$ 个目标。即使已经知道构造输入时的 $H$，也不把它直接当成随后所有重复目标的答案。
3. 模型只收到 public 值。全部完整学生路径生成、交付完成后，loss 才读取目标文件。

这样定义的 $\mu$ 是 uniform-mask 与配置先验的 pushforward；同一 cluster 内 15 个输入有关联，统计重采样和置信界以整个 cluster 为单位。两个不同 split 中出现相同 public 值是有限输入任务的正常现象；不得通过去重改变 $\mu$，也不得把这种 split 称为未见自然语义类别泛化。

### 3.2 最小的联合依赖反例

取 shape=0、tone=0、固定 phase，以及 mask=10（audio+text）。公开音频识别相位，文本给出 shape/tone；位置仍为两个等概率可能。因此 $q$ 在两种完整输出上各有质量 $1/2$：

$$
q=\tfrac12\delta_{(I_0,A,V_0,T)}
 +\tfrac12\delta_{(I_1,A,V_1,T)}.
$$

这里 $I_j=V_j[2]$，两位置的实际 image/video 数组不同。对照律

$$
p_{\rm prod}=\tfrac14\sum_{i,j\in\{0,1\}}
\delta_{(I_i,A,V_j,T)}
$$

具有完全相同的四个边缘分布，联合分布却不同。关系 $I=V[2]$ 在 $q$ 下概率为 1，在 $p_{\rm prod}$ 下概率为 $1/2$。这是实际数组间的依赖见证，不是用某个任意分类投影替代全联合检验。

对某一个 Gaussian 带宽，令 $a$、$b$ 分别为两种 image、两种 video 的 kernel 相似度，均严格小于 1。实际完整联合 kernel 在这个四点子集上有乘积结构，由此

$$
\operatorname{MMD}_{k}^{2}(q,p_{\rm prod})
=\frac{(1-a)(1-b)}4>0.
\tag{2}
$$

三个固定带宽的结果取平均仍严格正。四边缘 kernel 的加权和在这个反例上恰为零。这是新资格必须区分的最小对照；不要求额外大批无关 toy 网格。

## 4. 先验可实现性检查：当前固定噪声禁止“误差应为零”的承诺

原 model.EMISSION_SIGMA 固定为 0.035。对每个合法模型状态，任一 image 的 raw latent 条件律仍是 $N(\mu,\sigma^2)$，随后 sigmoid 和最近偶数舍入到 uint8。上述 64 个目标的左上角第一通道全部为 code 10。

记

$$
\ell=\operatorname{logit}(9.5/255),\qquad
u=\operatorname{logit}(10.5/255).
$$

任意均值的 Gaussian 落入长度 $u-\ell$ 的区间，其概率最大值在区间中点取得。因此，在当前“一次实际 emission 后交付”的控制类中，

$$
\sup_\theta p_\theta^\pi\{Z_I[0,0,0]=10\mid x\}
\le p_{\max}
=2\Phi\!\left(\frac{u-\ell}{2\sigma}\right)-1<1.
\tag{3}
$$

随机 core state 或不同 decoder 均值的混合不突破这个上界，因为条件概率逐状态都满足它。于是每个 $x$ 都有

$$
\operatorname{TV}(p_\theta^\pi(\cdot\mid x),q(\cdot\mid x))
\ge 1-p_{\max}.
\tag{4}
$$

以 $\sigma=0.035$ 的十进制数学常数计算，$p_{\max}\approx0.8632683075$，右侧约为 0.1367316925。数学不等式来自区间质量最大化证明；所报小数只是高精度数值近似，不是形式实数 rounding certificate。实际参数的 binary64 表示可另按其精确有理数复算，不能把整个浮点/PRNG 程序等同于理想连续 Gaussian。

这个 TV 下界**不是相同数值的 MMD 下界**。Characteristic kernel 保证理想完整分布的零 MMD 具有识别性，但不自动给小样本统计功效、TV 距离上界或可达到的训练误差。

所以本草案第一项研究的目标是：在已知模型类失配下比较 proper risk 的改进及联合目标的辨别力，而不是证明能精确恢复这个无噪声有限目标。不得关闭 emission noise、改 quantizer、reject/resample 输出或者把失败 seed 换掉来人为制造可实现性。

若后续问题确实是“在模型类包含真值时能否恢复完整条件分布”，应另设**冻结同架构 stochastic teacher** 的 profile：先独立固定一个可训练参数类内的 teacher $\theta_T$，以其完整三步 core 与实际 emission/codec 的独立路径定义 $q_T(\cdot\mid X)$。输入由独立机制产生，teacher 输出只作为训练 target，teacher 参数与噪声不进入 student。不同架构的 teacher-target 不是相同任务，不能据此直接宣称架构优越性。这个 profile 不与本次有限模板任务混成一个目标。

## 5. 完整交付的 proper 目标与独立粒子

### 5.1 沿用已声明的完整联合 kernel

实际整数嵌入的平方距离为

$$
d(z,z')=
\frac{\|z_I-z'_I\|^2}{n_I\,255^2}
+\frac{\|z_A-z'_A\|^2}{n_A\,32767^2}
+\frac{\|z_V-z'_V\|^2}{n_V\,255^2}
+\sum_{j=1}^2 1\{z_{T,j}\ne z'_{T,j}\}.
$$

文本的完整双标签可用缩放 one-hot 表示；这使整体映射单射。原固定 kernel 为

$$
k(z,z')=\frac13\sum_{b\in\{0.1,0.3,1\}}
\exp[-d(z,z')/(2b^2)].
\tag{5}
$$

Gaussian kernel 的 characteristic 性以及 kernel embedding 的分布识别含义见原始论文 [Sriperumbudur et al. (2010)](https://www.jmlr.org/papers/volume11/sriperumbudur10a/sriperumbudur10a.pdf)。本文在实际有限整数观测上的结论还用到了上述单射嵌入。Proper scoring 的总体最优含义可参见 [Gneiting and Raftery (2007)](https://sites.stat.washington.edu/raftery/Research/PDF/Gneiting2007jasa.pdf)；以下 U-statistic 与路径导数是本接口的具体推导。

对照 arm 使用

$$
k_{\rm marg}(z,z')=\tfrac14(k_I+k_A+k_V+k_T),
$$

每个分量保留对应模态的全部实际坐标、相同固定 bandwidth family；$k_T$ 包含实际两个文本标签。它识别四个边缘而不识别跨模态依赖。两 arm 的数值范围均为 $[0,1]$，不通过 TEST 重新调整模态权重或 bandwidth。

### 5.2 每个粒子必须是一条独立完整路径

给定 $X=x$，生成

$$
Z_1,\ldots,Z_m\stackrel{\rm iid}{\sim}p_\theta^\pi(\cdot\mid x),
\qquad
Y_1,\ldots,Y_r\stackrel{\rm iid}{\sim}q(\cdot\mid x),
$$

两组条件独立；建议 $m=4,r=2$。每个 $Z_i$ 都从同一个 public 输入**重新 encode 和初始化**，拥有独立的完整 core/emission 随机流，三次 shared、STOP、完整四媒体交付和 readback。不能仅在一个共享随机 core state 上产生四次 emission 并称它们是 $p_\theta^\pi$ 的独立完整路径，也不能共享已经采样的 latent/history 后只换末端噪声。

固定参数、确定性的 encoder 数值可以复算，或在经过等价性资格后安全缓存其确定结果；缓存不得带入粒子共享随机状态，也不能省略逻辑 encode 计费。首个实现建议直接独立调用，避免引入新的缓存正确性问题。

独立按粒子索引定义，即使两个完整交付值恰好相同，也仍是两个样本。U-statistic 只剔除同一索引的 diagonal，不按值去重。

### 5.3 可直接实现的 loss

对每个 public 输入，完整 MMD 的无偏 U-statistic 为

$$
\widehat R=
\frac1{m(m-1)}\sum_{i\ne j}k(Z_i,Z_j)
-\frac2{mr}\sum_{i,\ell}k(Z_i,Y_\ell)
+\frac1{r(r-1)}\sum_{\ell\ne s}k(Y_\ell,Y_s).
\tag{6}
$$

在上述条件独立及理想 kernel 定义下，

$$
\mathbb E[\widehat R\mid X]
=\operatorname{MMD}_k^2(p_\theta^\pi(\cdot\mid X),q(\cdot\mid X)).
$$

单次估计可能为负；必须原样保留。最后一个 target-target 项不影响 generator 梯度，但它对于报告绝对 calibration risk 有意义。只有 target 一个样本时，可以训练前两项；不能因此假称已经观测了最优 proper risk 或完整绝对 MMD 常数。

主目标定义为

$$
J(\theta)=\mathbb E_{X\sim\mu}
\operatorname{MMD}_k^2(p_\theta^\pi(\cdot\mid X),q(\cdot\mid X)).
\tag{7}
$$

这是一项平均条件联合分布目标，不是仅匹配把所有 $X$ 混在一起后的 unconditional output law。

## 6. 全路径 score、transport 与训练步

对第 $i$ 条完整学生路径，记

$$
L_i=
\sum_t\log p_\theta(H_{i,t}\mid S_{i,t},X)
+\log p_\theta(E_i\mid S_{i,T}),
\tag{8}
$$

其中 $H$ 是 sampled Hepta kernel 的实际离散事件，$E_i$ 包含三组实际 raw Gaussian 和两个 categorical emission。Ordinary core 没有相应的随机 $H$ 项。当前固定 schedule 没有 stochastic actor 项；若未来改为可训练随机动作，必须增加每步实际 $\log\pi_\theta(A_{i,t}\mid S_{i,t},X)$，并保留 generator-state 到 actor 概率的路径。

把所有实际 raw emission sample 当作 score 的固定样本，但保持 decoder mean、text logits、encoder/core state 的计算图。连续 core 的合法条件 transport 导数继续通过后续 state 和 emission log probability 传播。这里不对 PNG/APNG/整数 quantizer 使用直通梯度，也不同时加一项未经证明的 raw-media pathwise 梯度。

式 (6) 对第 $i$ 个生成样本的相关系数为

$$
c_i=\frac{2}{m(m-1)}\sum_{j\ne i}k(Z_i,Z_j)
-\frac{2}{mr}\sum_\ell k(Z_i,Y_\ell).
\tag{9}
$$

在可微、交换微分/条件期望合法、score 与所需 transport 可积的理想混合核下，一阶 surrogate 可以取

$$
\mathcal L_{\rm grad}=\sum_i \operatorname{sg}(c_i)L_i.
\tag{10}
$$

证明在各连续 core 的合法基础噪声表示下，对离散事件和最终 raw emission 的条件 likelihood 求导，同时保留 state transport。式 (8) 是这个混合估计器的 log 项，不宣称它是完整连续 core 路径的 Lebesgue 密度。对 $\widehat R$ 求导时，不含 $Z_i$ 的项乘以第 $i$ 条条件 score 后期望为零，含 $Z_i$ 的有序 pair 项出现两次，得到式 (9)。目标机制独立于 $\theta$，没有 target 梯度。这个 argument 用的是给定 $X$ 后**整条** $Z_i$ 与其他路径条件独立；共享随机上游状态会破坏该约定。

数学上所需的 state transport 不能通过将 state 整体 detach 来“简化”。另一方面，实际 kernel/payoff 舍入与完整 PRNG 参数化程序的普通导数，也不能从该理想-law identity 自动获得。记录的数值 surrogate 是该 profile 的实现；新资格只能覆盖已声明的域与误差，不宣称全浮点程序梯度无偏。

初次实现建议用式 (10) 作共同完整梯度参考，两个 objective arm 使用相同估计器和相同噪声配对规则，避免把“joint vs marginal”与不同估计器混为一个因素。原 kernel_cv_k4 的确有已验证的 Rao–Blackwell/control-variate 结构，但改成两个 target 或换成 additive kernel 时必须另证等价并重新资格，不能直接沿用名称冒认通过。若 variance qualification 显示原始 full score 不适合训练，可在查看新 TEST 之前另行冻结两个 arm 同构的 CV 版本；不能依据训练结果临时改变其中一个 arm 的估计器。

一个 update 在同一个参数值下累积该 input cluster 的 15 个 mask 梯度，再平均并提交一次 generator-only Adam：沿用学习率 $10^{-3}$、betas $(0.9,0.999)$、eps $10^{-8}$、weight decay 0、generator norm clip 5 作为可审阅的起点。所有 unused 参数保持 None；全 15 项都未使用的参数不得伪造零梯度让 Adam 更新它。实际零梯度与 None 分别保留。

每次保存未裁剪逐组 norm、clip coefficient、真实 None 数、core temporal 参数梯度与参数位移、Adam 状态和完整科学历史。Clip 后 Adam 不是原始无偏梯度，且整体缩放可能部分被 Adam 的坐标归一抵消；不能用 $5/\|g\|$ 直接推断“学习停止”或性能原因。

## 7. 与 NDU 的合法连接，及不能混淆的层次

因为 $0\le k\le1$，式 (6) 有 $\widehat R\in[-2,2]$。若希望给本训练目标一个单层 harmonic 表达，可以明确定义

$$
G=\frac1{3+\widehat R}\in[1/5,1],\quad
U_{\rm global}
=\left(\mathbb E_{X,Z_{1:m},Y_{1:r}}G^{-1}\right)^{-1}
=\frac1{3+J(\theta)}.
\tag{11}
$$

此时最大化这个**全局单层** $U_{\rm global}$ 与最小化式 (7) 完全等价。生成过程仍可有多步 core transition，但不能在见到各个 target 或生成粒子后提前把局部 score 经 nonlinear recursive aggregator 逐层变换；此前的递归 properness 反例已经说明这通常改变最优分布。

同样，$\mathbb E_X[1/(3+R_X(\theta))]$ 在共享有限参数 $\theta$ 上一般不等于最小化 $\mathbb E_X R_X(\theta)$。不能把式 (11) 改成“每个输入先 inverse，再平均”而继续使用原 properness 结论。

如果最终要同时优化真正的多步 recursive NDU 和联合分布校准，清楚的接口是：固定一个已声明 NDU 目标，同时对**实际控制后交付律**施加 MMD 约束，并独立验证可行性。固定的 $0.05$ anchor penalty 不等于已经满足某个 calibration cap。有限 whole-policy mixture、PSD 二次 calibration 约束及残差 gap 可接已有凸证书；不能把一般 nested harmonic 目标默认视为那个凸问题。

## 8. 建议的最小神经研究人口与计数

下面只提供一个能估计资源的候选，不是已冻结/已运行人口：

| 因素 | 建议 |
|---|---|
| 原祖先 | 原 hepta/ordinary ×17/29 四个完整固定 checkpoint |
| 独立训练 replicate | 两个新的 namespace；不复用旧 TRAIN/DEV/TEST |
| objective arms | 完整 joint kernel、四边缘 additive kernel |
| 完整路径 | 三次 shared，dt=0.5，STOP，四媒体 emission/readback |
| 每个 task | $m=4$ 个独立学生完整路径，$r=2$ 个独立外部 target |
| 每个 update | 同一个 base input cluster 的全部 15 个 mask，同参数累积后一次提交 |
| 候选训练长度 | 每 run 24 个完整 updates；初态及终态保存，未做 checkpoint selection |
| 正式神经 endpoints | $4\times2\times2=16$ 个 final，加 4 个 original initial，共 20 个候选完整政策 |

这个候选共有 384 个 optimizer updates、5,760 个训练 tasks、23,040 条学生完整路径、69,120 次 core transition、92,160 个实际生成媒体文件。每个训练任务引用两个 target，故有 11,520 个 target 引用；在 replicate 内跨祖先/arm 配对同一数据时，独立 target 抽样请求为 $2\times24\times15\times2=1,440$ 个。64-template 表只有 256 个基础媒体文件；不得把这些文件的重复引用误报成 11,520 次独立媒体渲染。

这项建议的采样数不能保证足够统计功效或改善任一模型。资格应先给全路径成本与 full-score variance 的实际观测，随后仅基于预定精度和资源冻结训练/SEL/TEST 设计，不看新 TEST 再增加样本直至显著。

按当前 service tariff，每条学生路径完整逻辑成本为

$$
10+3(40)+5+50=185\ {\rm credits},
$$

在预算 190 内保留完整交付。它不等于物理时间上界。每条路径应保留全部逻辑 ledger、core 次数、emission 次数、实际 CPU/wall、读写 bytes 与 media pins。整个训练的反事实粒子、目标表准备/读取、所有失败、checkpoint、资格及 evaluation 成本分别汇总；不能只按一条部署路径的 185 credits 把训练计算算成免费。

目标表属于数据机制，绝不伪造为一次学生 service 请求；其真实数据准备/存储/读取成本仍记入完整实验资源账。

## 9. TRAIN、SELECTION、TEST 与完整置信接口

三个角色使用互不重用的已冻结 cluster/noise namespaces。每个 role 内，祖先/arm 之间可使用相同 input 和 target 作为配对设计；不同学生完整粒子、target、core 与 emission 的 owned stream 必须分别派生。跨模型 common random numbers 不破坏单模型样本内的独立条件设计，但不能把“stream 名字不同”当成有限 PRNG 独立性的数学证明。

训练完成后冻结全部 20 个 endpoints。SELECTION 只用于预先声明的有限选择或 whole-policy mixture，不改学习率、kernel、sigma、source 分布或终态；不因观察到某模型失败而从候选人口中删去它。TEST 独立评价所有预声明 endpoints、已冻结的选择结果及必要原始 baseline，不能只报告赢家。

样本量 $N_{\rm SEL},N_{\rm TEST}$ 此处不封。建议直接接独立推导的统一统计接口：

- 冻结有限候选政策和完整交付定义；
- IID input clusters，每个 policy 至少两条相互独立的完整 replicates，target pair 独立；
- 对条件 MMD 的二次系数作 entrywise 联合置信，推出整个 simplex 上的 uniform bounds；
- 经验无偏 Gram 可能非 PSD；任何 PSD 修复必须把额外误差并入证书；
- 再接现有 finite-policy calibration KKT/residual certificate。

这是对固定有限候选及其独立评价数据的证书，不是全神经参数空间的全局最优证书。对仅相对某 baseline 的 calibration 改进，必须说明是否另有 baseline 绝对 calibration 界；没有该界时不能宣称接近 $q$。

对直接的单模型 proper-risk 比较，cluster 的平均 MMD U-statistic 在 $[-2,2]$。置信方法应利用预声明的这一范围和实际完整 cluster 数，或预声明且前提匹配的方差界；bootstrap 区间需标明 nominal。很宽或无信息的区间是允许结果，不能把“不显著”当成已经校准。

理论 kernel 是式 (5) 的实数函数，实际 receipt 应保留全部整数坐标 distance 和 pair scalar。正式 calibration certificate 还需把实际 scalar evaluation 的误差计入：可以对观察到的全部 pair 独立重算准确区间，再扩大经验系数区间。仅与高精度小数相近是数值复核，不自动构成全域 rounding certificate。当前草案没有冒认这项新 gate 已实现。

一个 task 的科学执行失败时，保留原 seed、目标、尝试次序、已交付/未交付媒体、梯度/状态和所有费用。不能丢弃失败、补抽、把剩余成功者作为完整 TEST。主结论应标为该 endpoint 完整评价未完成；若另报告 worst-case missing-outcome 区间，必须预先明确失败输出语义与有界范围，而不是事后把 missing value 随意补成有利数字。

## 10. 新源的最小接口与资格顺序

以下是接口草图，不是已经实现或已通过的代码：

~~~python
build_target_table(renderer_pin, codec_pin, latent_support, rational_prior)
    -> immutable actual 64-template media table and posterior index

make_public_cluster(role, cluster_id, owned_input_seed, table)
    -> fifteen public-only inputs plus separate private audit receipt

draw_conditional_targets(public_bytes, mask, owned_target_seeds, table)
    -> complete target-media references and exact posterior probabilities

sample_complete_student_path(model, public, schedule, owned_core_emission_seeds)
    -> four real files, readback, complete score graph, state/ledger receipt

proper_joint_loss(actual_student_bundles, actual_target_bundles, kernel_profile)
    -> actual U-statistic, per-particle coefficients, complete pair matrix

commit_fixed_parameter_update(fifteen_tasks, generator_optimizer)
    -> one None-preserving update and exact model/Adam/history checkpoint

collect_complete_evaluation(frozen_registry, exact_case_population, all_receipts)
    -> full population rows and source-cluster statistical inputs
~~~

新资格应按顺序覆盖：

1. **数据/codec 资格**：完整 64 配置和 15 mask 的 posterior 分组、精确有理权重、public 无隐含目标字段、完整实际四媒体表读回；所有重复观测正确合并。
2. **联合辨别资格**：式 (2) 的单一实际四点 witness；joint kernel 能区分 $q$ 与边缘乘积，marginal kernel 的总体差恰零；oracle control 仅用于资格和评分验证，不进入神经候选政策的可行集合。
3. **粒子/梯度算术资格**：在完整有限输出的同一 kernel 上，枚举 $m=2,r=2$ 的完整条件律，核式 (6)、式 (9) 与完整 likelihood gradient；负控复制同一个粒子，应显示 pair 项偏差，不能通过。
4. **新同源/同 runtime 数值与模型资格**：保留新 log-mass 数值域与祖先固定文件/张量 pin；四祖先实际三步路径与全部 15 mask，full score 的各实际路径保留、None/冻结组、数值有限、actual codec、一次完整 update 与严格 model/Adam/history restore。新实际人口及阈值在实现前另行固定。
5. **完整数据与统计接线资格**：用纯 contract fixtures 核完整 case/registry/role/seed/binding 分母、失败拒绝、target 与学生路径独立索引、source-cluster 汇总；不得把 fixtures 当作正式训练或 TEST。

所有资格都没有通过声明之前，不启动新 16-run 人口。若 transport 必须分块，按完整 update checkpoint continuation，所有身份与 claimed attempt 保持，不能因任务时限裁掉样本。

## 11. 能关闭什么，仍不能推出什么

若新完整资格及研究成功，这项工作能给出：输入/目标信息隔离可审计、实际四媒体联合评分可区分同边缘异联合、完整独立路径 proper estimator 和梯度接线可复核，以及一个固定合成任务上的神经 proper-risk 学习结果。

它不能仅凭正结果证明自然语义全模态校准、可识别所有内部机制、任意 encoder state 充分、一般 NDU 已解决、全参数训练达到全局最优、动态 portfolio 优于所有静态政策，或未计成本的 planner 可免费部署。式 (3) 还明确指出本项模板目标在当前固定噪声解码器类中不可精确实现；这个事实必须与任何优化效果一起报告。

真正接近用户提出的全模态 foundation 路线，应把三个接口都保留：**proper distribution learning 定义真实交付律，已声明的 NDU 定义用户目标与时间偏好，可行的动态 portfolio control 在预算/风险/校准约束下选择生成过程。** 它们有共同的 encoder 和 Hepta state，但目标、信息和统计证据不能相互替代。



