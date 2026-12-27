# 从连续输出到原硬质量下界：固定 extent 的 MM4 终端

本稿的状态是 **source-only**。作者没有调用本包任何候选函数，没有读取新的目标、媒体或 embedding，没有训练、生成、量化、运行资格或启动 native。已发生的旧 joint/Direct 一步训练、N7 与 Poisson N4 都保持原件。本片不把旧 ledger 的早期“尚未执行”条目当作这些后生实际的当前状态。

## 1. 选择的缺口及与已有工作的关系

已读 `supervised_sse_terminal_20261227_9325` 和实际 joint/Direct 冻结源码。现有 full MM4 reverse 已连接 terminal → 两原子 C0 → action CE → context CE，并能把 value 路与 policy 路共同反传到新11块。缺口不再是“给这个链写一次抽象链式法则”。现有 SmoothTerminal 明确使用四个固定标签的 softmax 概率，以及 normalized soft-min；它是新连续目标，不是原硬文本编辑距离/四模态 joint 的下界。非零梯度与这个目标的改善可以不改变一个硬 argmax。

旧 `codec_risk_transfer_20261225` 的 PNG32 论证没有覆盖本 profile 的固定 UTF8 extent、RGB3072、PCM16000、video12288 与原 mean/min joint。旧 Bayes/conditional-law 文稿已给出条件律与充分统计量的正确合同；现在没有新的自然 posterior 数据，重新定义 belief 不会关闭当前生成目标缺口。因此本片只修这个可接入的终端，并保留原控制/反传/提案代码。

本片只允许原 development ordinal2/3，即 P18_08、P31_06。`lower_binding.py` 固定原公开 binding 的完整 SHA 和8个 observed 原件的长度/SHA，检查所有 packet memory 原字。P17/P37、N7及未来测试输入不能通过这个入口。完整 annotation CSV 的历史暴露及未知预训练边界没有被消除。

这里“任务一致”只指下面可证明的逐点下界关系。没有证明这个下界在受限共享NN参数类中与原硬目标拥有相同的最优点，亦没有给出Fisher校准或泛化结论。特别是有限参数盒可能使期望margin不可达；实际硬验收仍不可省略。

## 2. 原源语义与假设

原 `memory_codec.compose` 接收已实际生成的四输出。文本长度来自 observed memory，不来自 target；仅把原 input-only missing offsets 改成 ASCII33..126 的首个最大 logit，其余字节原样复制。这个入口没有 EOS。它不同于另一个 `neural_media_codecs.emit(mode0)` 的 EOS256/自由终止路径。本片只接前者。

数值输出 x 是原已返回 `<f8` 字的精确实数，范围 [-1,1]。RGB/video 的理想整数坐标为 z=(255/2)(x+1)，PCM为 z=32767x；原 `compose` 用 Python binary64 算术，然后 `round` 到最近整数、半整数 ties-to-even，再用原整数 serializer。没有新增连续→整数→连续中间转换。

目标整数范围分别为 RGB/video [0,255] 与 PCM [-32768,32767]。原评分分母分别是完整 N·255² 或 N·65535²，其中 N=3072、16000、12288，不能改成 missing_count。目标释放后原 corruption/visible check 保证所有可见位置等于这个目标。

纯数学编码误差证明另外要求原 Python 浮点操作遵守 binary64 round-to-nearest-even、正常的渐进下溢，且表达式按已钉住的两步加/乘执行。这里不把这种局部操作合同扩展成整个生成网络的 IEEE 包围。若执行平台改变此算术语义，不能只带走本证明与源码 hash。

原 joint 是

\[
G(q)=\frac18\sum_{m=0}^3q_m+\frac12\min_m q_m,
\qquad q_m\in[0,1].
\]

它逐坐标单调，取值 [0,1]。同一个输入的 original fee policy、实际 root/state、conditional law、rho/kappa/A、actor support/temperature 和目标律，在 lower-vs-hard 两个终端的比较中须相同。跨新旧参数比较的条件在第7节另列。

## 3. 固定文本 extent 的可微上界

新绑定要求：输出与目标字节长度同为 n，1≤n≤63；每个 visible byte 与目标相同；每个 missing target byte 都属于 ASCII33..126。目标监督覆盖 **全部原 missing positions**，并非只覆盖 T owner 可直接修改的前4槽。它不增加 T 参数或改变 mask。未被4槽直接控制的位置仍可能经 paid state→旧 head 改变，因此这些 output bars 需要存在。

对 missing position i，目标类为 y_i，94个 logits为 l_i。令

\[
d_i=\max_{c\ne y_i}l_{ic}-l_{iy_i},\quad
M=256,\quad \ell_i=\max(0,1+d_i/M).
\]

如果原首最大 argmax 输出错误，则必有 d_i≥0，包括目标在最大值集合中但输掉首下标破平局的情况。因此

\[
\mathbf1\{\widehat y_i\ne y_i\}\le\ell_i.
\]

记 B 为全部字节的 Hamming 错误数。visible 相同，所以 B≤Σ_iℓ_i。把每个错误字节作一次替换就得到目标，构成一条合法编辑脚本，故原 Levenshtein 距离 d_edit≤B。允许插入/删除只会使最短距离更小，不会破坏这个上界。于是

\[
q_T^{hard}=1-d_{edit}/n\ \ge\
\underline q_T:=\max\left(0,1-\frac1n\sum_i\ell_i\right).
\tag{T}
\]

M 是本新协议预声明的尺度，不由 after 质量、目标 margin 或成功与否调整。M=256 不保证下界紧，不保证固定参数盒中 hinge 能降为0，也不保证一次 step 改变 argmax。尺度只影响保守性/梯度，并不改变式(T)的有效性。若下界被截到0，它可能没有有效训练信号；这须保留为真实结果，不换 M 重跑。

### 长度与终止的范围

一般两个字节串长度 n_o、n_t，令 k=min(n_o,n_t)。逐个替换前 k 个不等字节，再删/补尾部，给出

\[
d_{edit}\le\sum_{i<k}\mathbf1\{o_i\ne t_i\}+|n_o-n_t|.
\]

原质量分母是 max(1,n_o,n_t)，不是任取 observed length。因此若使用 EOS 或会改变长度的 greedy decoder，必须同时控制尾部长度项、位置对应和这个分母。仅把本(T)的 n 改成一个最大长度不合法。本版本在长度、visible、alphabet门处拒绝这样的输入；不对停止符梯度作伪平滑，也不因 Unicode 字符数相等就宣称字节数相等。

### 文本 VJP

在 competitor 最大值唯一、hinge不在0、外层 quality floor不在0的邻域，式(T)是普通可微函数。若 raw quality>0且hinge活动，目标 logit bar为 +1/(nM)，所选 competitor bar为 -1/(nM)；其余为0。若 raw quality<0，截断在一个邻域内恒为0，VJP为0。硬 argmax 的 tie 本身不必使这个 surrogate 不可微；相反，competitor max tie、hinge0或quality floor0可能使它不可微。

实现返回完整 active set、固定首下标分支、raw值、选择的 bars 和 ordinary flag。边界返回 `declared_boundary_terminal_rejected`，让原 joint/Direct 入口在 **完整 return 已保存后** 拒绝。我们不把任意组合的选分支向量称为普通梯度，也没有借 Clarke chain rule 自动许可它。资格Q03/Q06明确区分这些情况。

## 4. RGB/PCM/video 的整数质量下界

令目标 code为 t，理想连续 code z=ax+b，r=z−t，实际 serializer整数为 c。对原RGB表达式：x+1的绝对舍入误差≤2^-53；再乘127.5的绝对误差≤2^-46。因此合计<2^-45，可安全用 ε_RGB=2^-44。PCM单乘32767的绝对误差≤2^-39，可安全用 ε_PCM=2^-38。它们是**相对于输入原F64字的精确实数**的界，不含上游网络误差。

最近整数包括半格 tie均有 |round(z_hat)−z_hat|≤1/2。定义 δ=1/2+ε_code，便得

\[
|c-t|\le |r|+\delta.
\]

固定 γ=1/1024。Young不等式 2δ|r|≤γr²+δ²/γ给出

\[
(c-t)^2\le (1+\gamma)r^2+(1+1/\gamma)\delta^2.
\tag{Y}
\]

对全部 missing位置求和，可见位置误差恰为0，因而

\[
\underline q_m=
\max\left\{0,1-
\frac{(1+\gamma)\sum_{j\in M_m}r_j^2+
|M_m|(1+1/\gamma)\delta_m^2}{N_mD_m^2}\right\}
\le q_m^{hard}.
\tag{N}
\]

原合法 code范围保证 q_m^hard≥0，所以 max(0,raw)是合法的下界截断。没有依据硬质量为负去偷换一个偏好，也没有为了过门把不明误差直接裁成0。公式中的保守常数在完美连续拟合时仍可能留下小偏差，这是已声明的代价。PCM目标 -32768不能删掉；实际生成值最小 -32767时会有1 code误差，分母仍为65535。

raw quality>0时，missing output x_j 的普通导数为

\[
-\frac{2(1+\gamma)a_m r_j}{N_mD_m^2}.
\]

raw<0时为0；raw=0拒绝普通VJP。本导数针对已返回的 **post-tanh 数值输出**；不在 terminal 内再乘 tanh derivative。原 actuator/head reverse 会在原位置各应用一次。整数 round/floor/serializer均没有被求导。数值 kernel 要求输入 Fraction真的是范围内可表示binary64 dyadic，拒绝先把任意有理数悄悄重舍入。

## 5. 原 joint 与 normalized soft-min 的修正

对四个下界定义

\[
\underline G=\frac18\sum_m\underline q_m+
\frac12\min_m\underline q_m.
\tag{J}
\]

由原 joint 单调性，0≤G_lower≤G_hard≤1。唯一最小模态时其 quality bar为5/8，其他为1/8，合计1；最小值tie返回分支与拒绝标志。这样不引入新的 exp/log近似器。

特别区分旧 normalized soft-min：

\[
s_{norm}=-\tau\log\left(\tfrac14\sum_m e^{-q_m/\tau}\right),
\quad \min q\le s_{norm}\le\min q+\tau\log4.
\]

它相对原 min 有向上偏差，因此直接替换后不能得到硬质量下界。无归一的 s_un=-τlogΣexp(−q/τ)≤min q，可以用作保守替代，但它可能为负。如果 min q≥0，则 max(0,s_un)仍≤min q；或对整个已证明的G_lower作max0也合法。这两个分支都需要单独的边界/VJP及严格exp/log误差合同。本版本选择精确有理 min，没有把旧 normalized输出改名成保守界。

## 6. 接现有新11块，不重写反传或优化器

`lower_terminal.py`返回原四完整数组形状 `(64,257),(3072,),(16000,),(12288,)` 的 output_gradient；所有visible与不使用类别位置为0，exact value为Fraction。ordinary分支使用原 `declared_smooth_terminal` ABI，含义是当前点邻域C1，绝非全域光滑。完整 modal中间返回、所有原字输入、active set都保留。

`lower_live_port.py`只调用现成 `mm4_live_reverse.forward/pullback`、`direct_live.forward/pullback`、`once_support.directions_from_bars` 和 `modal_proposals.propose`。没有第二套C0、CE、动态网络或近似训练器。每块原规则是 g/max|g|，g=0则零方向，一次 step1/16；modal_drive盒±16，其余新块盒±4。projection只是更新算法，不是损失梯度，也不保证目标提升。

共同起点钉住原B2 shared BEFORE的 base/owner/control/kernel身份与原58数组来源，不用已经完成SSE训练的 AFTER权重。Joint活动11块。Direct独立做自己的固定mask15 context CE梯度，只活动8个实际消费的生成块；drive/critic3块保持原字。Direct每行先扣该行static_total[15]，再做context CE，这些不带参数导数的费用仍改变context posterior。

`lower_binding.build_bindings`只消费完整 baseline table及已释放development目标返回，先保留原门/原corruption/原emission检查。它一次冻结全部missing标签，没有新增DP或新目标源读取。`admit_direct_export`将同一新terminal定义接到独立Direct，逐项和它已获准复用的旧目标返回核对，不在Direct重拟合标签。

源码没有把原反传的系数diagnostic再加进full_state；ψ链由原adapter保留一次。也没有把固定policy posterior当完整梯度：已有actor/value共享路径必须一起使用。对负指数CE，value bar为posterior；normalized logits bar为(prior−posterior)/η。只有固定π时的单调/非扩张常数，不能拿来界定π(V)耦合Jacobian。

## 7. 从逐终端下界到同一有限树的NDU下界

**命题。** 固定一个候选参数θ的实际有限生成/控制图，所有hard与lower终端均在共同盒内，terminal fees相同；每个C0对整个比较盒中的child逐坐标非减，action/context使用相同正权、相同η和相同费用位置；policy与物理law在此hard/lower比较之间不变。则从叶到根递推有

\[
J_{lower}(\theta)\le J_{hard}(\theta).
\]

证明：式(T)/(N)/(J)先给每个gross叶的顺序；减同一terminal费保持顺序；C0的共同盒单调性传递child顺序；后置current/dynamic/critic费逐处同减；负指数CE是逐坐标单调函数，最后context CE同理。无需把递归NDU错误扁平化为路径CE。对于未归一raw正log weights，这个**同一组原log字**内的单调结论也成立；它不抹掉raw mass偏移，也不把它与规范化reference混用。

该命题逐θ成立，即便θ同时改变generator与actor。它没有说θ0/θ1有同一生成路径，也没有说 lower(θ1)>lower(θ0)意味着hard(θ1)>hard(θ0)。资格Q02给出明确反例：错误winner不变，target margin变好，hinge下界严格提高，硬质量完全不变。

固定旧23偏好头权重本身不足以保证固定偏好：若输入root state改变，rho/kappa/A仍可能变。本新首轮只更新新11块，旧input/readout/kernel与原公开embedding全部固定；须保留两候选实际root/encoded words，并由 `require_same_preferences` 比较新鲜native返回的系数、条件weight/increment和current-fee字。只有核同后才作“同效用”before/after主张。若将来训练encoder/root参数，就必须另立外生固定偏好或明确可学偏好目标，不能沿用这项结论。

原数值盒是[-.35,1]。本gross lower值保持[0,1]，但还须核terminal费≤.35、原全盒单调门及所有后继值适用；不能因terminal合法就免除这些已有门。source-uniform多层费用条件的既有失败也不被本片修好。

## 8. 新权重接受门和未闭合范围

可接受的强证据是同原硬目标、同费用、同样本、完整新forward/serializer/decode/score之前之后比较，并分别报告recursive NDU、physical-path external CE和固定static15 Direct。新hard表必须覆盖全部原可达输出，不能只抽被改的四字或宣称分块正交。若采用严格真实NDU接受，应给新的点态严格C0/CE reference区间以及F64图差异，而非只对浮点小数做greater-than。

仅用下界也有一个合法但通常很强的充分门：J_lower(new)的可信下端严格大于J_hard(old)的可信上端，才可推出原硬目标严格改善。两端均须是同一目标语义，不可拿raw与normalized错配。一般的 lower-ascent、正方向导数、LP margin或一次FD通过都不是这个门。失败保留，不追加步数、改M、改γ或改fee找正结果。

本片没有学出自然目标posterior、未证明400-state对现实任务充分、未训练foundation encoder，未证明共享NN全局最优，也未说明两条开发输入的任何人群泛化。这里的贡献是一个有数学关系且可反传的有限任务终端。下一个确定动作是源审后唯一固定8组纯资格，再在另行完整封口的两个development臂内接现有反传与新hard验收；N7原冻结候选与未来holdout都不参与。
