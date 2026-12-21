# 原始 κ、三种分配律与剩余 17 个质量门：静态结构复核

## 结论与范围

κ 来自历史完整 checkpoint 95899… 在 Hamilton16/chance 叶分布下的 32 个质量均值。当前总半径原点 θ₀=677d… 并非三律共同可行的起点：正常独立接收的通过数为 continuous 16/32、fine64 16/32、Hamilton16 32/32。不能以“阈值来自 baseline”推断 θ₀ 满足全部 96 门。

95899… 确实是相同 16 块、827123 个 F32 参数的完整 3308492 字节 checkpoint。旧正常全参数审计已证明它与 θ₀ 仅有 128 个 audio head bias 词不同，其他参数原字节相同。利用已保存精确平方距离，可以纸面证明它在原 θ₀ 的 1/8 L2 球内，四保护块也匹配。因此不需要重复相同参数几何实验。但正常保存的不变量还表明它继承至少 18 个 continuous/fine64 非音频失败位置；回滚旧 checkpoint 不能产生共同可行 θF。

当前选中 half=d082… 通过 79/96 个原质量门，θF 仍为 null。剩余失败有明确分布，但这不证明整个参数可行域为空。本报告只读原件、检查字段身份并做纸面推导，没有执行模型、codec、VJP、LP、接收器或 H，没有修改阈值、半径或 selection，也没有重放 UNKNOWN。

## 1. κ 的来源和三个参照点

原始 floor 为 Git 9f25a11a0e0d1a8afb095de0cc92a9ab815aa225，5042 B，SHA256 ccbb363e927a6c771618995072bc3577791f3097e1ef7e072ff5de5c4c5ad273。它绑定完整 checkpoint：

95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2。

原 bundle 的 mapping 为 Git 65a2eaf2c33de1966550cf7c0e3637001e1339d6，261403 B，SHA256 f01eab5190e4ce0cb02c93e6f3cdd02776dae1f02f566969fc92e2e2d05067e5。当前 coordinator c9fc25b68862716430dbc495baef5af68bf64608 的 original_bundle 入口核对这份 mapping SHA、16 个 ZIP 成员、8 树及 32 行 rhs。静态字面核对确认当前保存的三组 κ 均复制这同一组 rhs。

历史测度是 Hamilton16 动作计数与二点 chance 组成的 73 叶分布，合计 1024 计数。1024 不是当前 continuous/fine64 的强制分母，也不使三种 law 的概率自动相同。把同 32 阈值施加到三律，是一个更强的 96 位置问题。

正常 RATIONAL Git 03e118c64fdb68a0e392672ca1f313d9f0a10325、RESULT 15ffd5caac3e08cc78a5fca72d86539a72bae335、PARAMETERS d1a66f5eaaf2d6b4774db9638099d5e0064dff82 及 ROOT 42e44bf0795ce7676421c8d5e733faa2bffb031a 给出：

| 参数点 | continuous | fine64 | Hamilton16 | 角色 |
|---|---:|---:|---:|---|
| 677d… | 16/32 | 16/32 | 32/32 | 固定总半径原点 θ₀ |
| 0f54… | 24/32 | 24/32 | 31/32 | 本次生成、filter 锚 |
| d082… half | 24/32 | 24/32 | 31/32 | 原固定 filter 选中点 |

此处只读取保存字段，不重算科学结果。θ₀ 在 continuous/fine64 的各 16 个失败相同：image 的 context 0、1、2、4、6、7；audio 的 context 0、1、2、4、5、6、7；video 的 context 1、2、3。

half 的剩余 17 个失败为 continuous/fine64 各自 audio context 0、1、2、4、5、6、7 和 video context 2，另 Hamilton16 video context 3。半步的 text、domain、动作支持、四保护块、总 L2 门均通过，CELL_EXIT/PARTITION_CHANGED 均 false。nonregression 是诊断，不是当前原 κ 门的替代物。

保存数据另有通过 86/96 的 full step，但原残差 filter 选择 half。不能事后用通过个数重选、回写原结果；两者都没有通过全部 κ。


## 2. 95899… 完整参数身份与既有几何

### 2.1 同架构的完整 checkpoint

历史正常 memory 独立报告 ca74ed2917246de5b5d022f161bad6875547e66f 及 ROOT 59922683039ee238566e78b5aea0fd78ac228ef2 保存 incumbent/retained 的 3308492 字节、95899… SHA 和 16 块布局。layout 为 1234 B，SHA256 db67440480a445a7e527e8e20c9d05641f20e913bd10c8f6a76004b82d7a002c。checker d5d016abca83211a3539ea6706f053c6a69251c9 核 827123 个有限 F32、box [-4,4] 及完整布局。模型来源为当前同一 281650ab9c84f747bf87d44b771c5837e12ae51b；text-memory 路由、tree、codec 均有具体来源身份。

16 块为 adapter_w/b、flow 两层 w/b、policy_w/b、四个 head 的 w/b。四保护块 adapter_w、adapter_b、head0_w、head0_b 合计 291920 词，其余 535203 为当前受限恢复的自由词。完整 checkpoint 与 460 B 的 policy115 必须分开，不能凭文件名 “incumbent” 或 “seed” 判断。

### 2.2 已有正常全参数差分足以证明半径包含

关键原件：

- REPORT a09f5e21401822d80364142273e631e32e0390a8，59393 B，SHA256 71d687365440ff953c82179abd5b4bc3a4ec67cab812bdb622378c8eba9a12ce。
- ROOT 0f9ce18d45ef8d7ec164228f3ba1a2ba068b25c5，14494 B，SHA256 51c3af032c6a51a955214b9e4209577308e46332c63bef146412d25bf849337f。
- 完整数据审计源码 c31154e5954f2d537280e45f974da5d0c8175f3d，45860 B，SHA256 f1a5cb3aae729afba4c7b53e6431f607f49c7523aafcaf1eb5b9c6c2b65fc069。

complete_parameter_diff 绑定 old=95899…、candidate=677d…，完整核对两份 3308492 B，只有 head2_b 的 128 个 F32 词改变，其余全字节相同。head2_b 字节区间 [2408908,2472908) 不含四保护块，因而保护匹配包括 signed zero。

已保存精确平方距离：

\[
\|\theta_{9589}-\theta_0\|_2^2=N2^{-298},
\]
\[
N=70840597490613365101077408190244512116945365344304154717141949752881797572489610526720.
\]

N 有 86 位。纸面上 \(N<10^{86}<10^{87}=(10^3)^{29}<(2^{10})^{29}=2^{290}\)，所以平方距离 \(<2^{-8}\)，距离 \(<1/16<1/8\)。旧 ROOT 保存近似 0.01179428868934378，与此相容。

旧报告字段 R8_enforced=false 保持原值；这里是从已正常保存精确数推导的新半径包含结论，不称旧任务曾执行当前 R8 门。无需重新读远端 checkpoint 才能重复这一结论。

### 2.3 旧点虽满足参数子域，仍有至少 18 个跨 law 失败

同份正常报告保存：完整 policy state/count 相同、456 个非音频 payload 原字节相同、对应质量字段相同。源码 398–415 的逐字段比较除 public_history_sha256 外保留 policy_nodes 全字段，因此 raw policy F32、规范化概率也相同；leaf 路径、索引、深度也保持。

raw policy 和合法动作菜单相同，推出 continuous/fine64 的物理叶概率相同；公开 alias 的键变化不改变这里逐叶期望质量等式。因此 θ₀ 在这两律的 9 个非音频失败坐标，在 95899… 也失败，共至少 18 个。

本报告没有重建完整 95899… 三律表，不声称其精确 96 门总通过数或 audio 三律表现。该必要结论已足以排除“直接回滚 95899… 得到 θF”。它不能排除其他 head 修改、其他共享参数方向或半径内更一般组合。


## 3. STOP 不是零输出，floor 也不允许纯 STOP

tree ae8ae423f7811f6b896e9da2039fe07a426b9b0f 的 text-memory 路由先生成四种初始 payload，然后才决定 STOP 或最多两次 refinement。当前完整任务五个动作均合法。assessment 496220f29ebef58f818ae9a0331ce38c8f664295 由原 F32 raw policy 重新正规化，并建立 continuous、fine64、Hamilton16 三种 law。

三律每个动作的质量至少 ε=1/16。因此
\[
q_{\rm STOP}\le1-4\epsilon=3/4,\quad
P(D\ge1)\ge1/4,\quad P(D\ge2)\ge1/16.
\]
73 叶中 root STOP 的质量至少 1/16；8 个一轮 STOP 叶各至少 1/512；64 个二轮叶各至少 1/1024。有限 softmax 参数还对顶点有额外限制，这些较松界已经足够证明纯 STOP 不可表示。改变 flow 不会取消动作概率下界。

codec 1e6ede5207f0a41ab642e5d551460e025e1b5f97 的 fee 在深度 0、1、2 为 10/64、15/64、19/64。因此这里只对费用期望有
\[
E\,fee={10+5P(D\ge1)+4P(D\ge2)\over64}\ge23/128.
\]
这不是把递归 NDU 压平为终端期望；只是独立的成本下界。root STOP 已付四输出的初始费用 10/64，不能称为“完全不生成”。

所有 text κ 为 1，各叶 text quality≤1，而三律各叶正质量。故任一 context 的 text 期望达到 1，要求其全部 73 个叶 text quality=1。四保护块和 initial-memory 文本路由保护了本次已验证行为：文本用固定初始 c，innovation 只取 0、±1，不随后续 flow 状态走。此源码解释不能替代实际 19 字节/text 门，候选仍须逐叶检查。

## 4. 即使假设纯初始输出，已保存媒体也不全过 κ

下面从正常 RATIONAL 的 physical leaf 0 读取 q，和原 κ 比较；差分是纸面通分，不运行新评分程序。context 使用 0 起始编号，modality 顺序 text/image/audio/video。列出的三个严格正缺口已足够否定“固定这些媒体只 STOP 即可闭合”；不声称穷尽所有 STOP 失败。

| 点与位置 | 初始 q | 原 κ | κ−q |
|---|---|---|---|
| θ₀ c2 video | 8897929/9987840 | 364460199049/409101926400 | 1027209/409101926400 |
| θ₀ c3 image | 191430853/199756800 | 49006426757/51137740800 | 128389/51137740800 |
| θ₀ c5 image | 5620381/5875200 | 6114976757/6392217600 | 2229/6392217600 |
| half c2 video | 355917277/399513600 | 364460199049/409101926400 | 907401/409101926400 |
| half c3 image | 7976297/8323200 | 49006426757/51137740800 | 57989/51137740800 |
| half c5 image | 191093009/199756800 | 6114976757/6392217600 | 469/6392217600 |

例如 θ₀ c2 video 的分母比为 40960，q 的通分分子为 364459171840，严格小于 κ 的 364460199049。其余差分同理，都是保存有理数字面上的精确结论。

这些是固定已存媒体的反证。自由 image/audio/video head 仍可改变初始媒体；不能据此证明整个参数球无解，也不能为了绕过这些点删去 refine 分支或修改 floor。

## 5. “identity flow” 不等于“refinement 无变化”

模型实际 head 输入为 v₀=h、vσ=tanh(h+σδ)，δᵢ=(2i−15)/240。非文本 head 为 tanh(W_m v+b_m)。每个首次 refinement 先 emit，再调用 advance。即使能让 advance 恒等，也不能消除已发生的 ±innovation；把 flow 权重置零则产生常值映射，不是恒等。

对未量化实数理想化的“首次 refine 与初始 head 完全相同”，tanh 严格单调给出必要条件
\[
W_m(v_{c,\sigma}-h_c)=0
\]
对全部 8 context、两种 σ。令 D 的 16 列为这些差向量，Π 为其列空间的正交投影。原 head 为 W_{m0} 时，任何满足 W_mD=0 的矩阵至少要编辑
\[
\|W_m-W_{m0}\|_F^2\ge\|W_{m0}\Pi\|_F^2.
\]
理由是 W_mΠ=0，故编辑在该正交子空间上的投影固定为 −W_{m0}Π。若三个非文本 head 的此下界和大于 1/64，就排除该理想化 no-op 子类在总球内。若 D 满秩，则要求 W_m=0；本报告没有计算实际 D 的秩或任何投影值。

这不是实际 codec 相同的必要条件。F32 和量化可把不同实数 head 输出映射为相同 payload；实际 PCM/pixel 的等字节条件应写成含舍入边界的区间，不能套用理想实数等式。即便该理想化子类不可行，也不排除更一般改善质量的方向。

四保护块固定初始 h。对单个非文本 affine head 行，参数改变量满足
\[
|\Delta(W_jv+b_j)|\le\|(\Delta W_j,\Delta b_j)\|_2\sqrt{\|v\|_2^2+1}.
\]
可把总参数球分解为各行的平方预算，再用 tanh Lipschitz 与原 codec 舍入区间推局部质量上界。不过，后续 flow 改变 v 的链式项、F32 运算界和共享参数约束都必须保留；尚无这样的完整当前球上界。


## 6. 可先做的有限必要条件：固定媒体的 floor-policy 外松弛

对固定参数点、一个 context，取 73 叶四维质量 qᵢ，并选一个预先固定非负权重 λ，令 zᵢ=λ·qᵢ。把每个物理决策节点的可用策略放宽为
\[
\mathcal Q_\epsilon=\{q\in\mathbb R^5:q_a\ge1/16,\ \sum_aq_a=1\}.
\]
允许本来共享 actor/公开 alias 的节点分别选 q，也忽略有限 softmax、Hamilton/fine 的实现限制。因此这是外松弛，不能当作合法新控制器。

五个动作值 x 的放宽最大期望是
\[
B(x)=\frac1{16}\sum_{a=0}^4x_a+\frac{11}{16}\max_ax_a.
\]
证明：令 q_a=1/16+(11/16)p_a，p 在标准 simplex；线性函数的最大值取在顶点。

按实际两层树反向计算：每个一轮节点的 STOP 值为相应一轮叶 z，四个 refine 动作值为其两 chance 叶 z 的平均；用 B 得 U_branch。root 的 STOP 值为 z₀，四个 refine 值为对应两 branch 上界的平均，再用 B 得 U_root。

如果
\[
U_{\rm root}(\lambda)<\lambda\cdot\kappa_c,
\]
那么固定这些媒体时，任何满足 floor 的策略都不能同时通过该 context 的四质量门。这包含三种实际 law 和共享 policy115 的全部实现子集。某个 scalar gate 可直接取 λ=e_m；更多 λ 必须前瞻固定，不能因结果差而隐性无界搜索。

若此上界不低于阈值，只表示未排除，不能推出可实现、公开信息相容、三律共同可行或 neural policy 有解。允许分支独立优化只是放宽，不是解除当前 alias/共享 θ 限制的授权。改变 generator 后，媒体 qᵢ 改变，旧固定媒体结论不再约束新点。

若以后为整个原参数球独立建立逐叶质量上界 \(\bar q_i\)，同一单调 B 递推可以给整个球的必要条件。现在没有这样的统一界，不能把某个 checkpoint 的叶表上界外推到全球。更简单的形式是：若每叶概率至少 ℓᵢ，且 \(\bar q_i\le1\)，则
\[
E q\le1-\sum_i\ell_i(1-\bar q_i).
\]
例如仅 root 的质量上界就给 \(Eq\le1-(1-\bar q_0)/16\)。这里必须是真正对所讨论参数集合一致有效的质量上界，而非某次运行的质量值。

## 7. 下一项值得冻结的纯数据菜单

目前最小有信息增益的下一步不需要新神经前向。建议 ROOT 如需继续，另建数据合同，保留全部原件与负结果：

1. 完整身份连接：上述 mapping/floor、正常 RATIONAL/PARAMETERS/ROOT、旧完整差分报告；κ 的 32→96 逐字段复制及 context/modality 索引核对。只把旧几何结论作为有来源的既有数据，不伪称新遍历 827123 词。
2. 对 θ₀ 和 half 的 8 context ×4 modality，固定 64 项初始 STOP 质量与 κ 的精确有理比较，输出所有坐标和缺口，不只输出失败项。
3. 对同两个固定点，预先只取 λ=e_m，完成 64 个 scalar floor-policy 外松弛。每 case 有 36 个二点 chance 平均、9 次 B；总计 2304 个平均、576 次 B。所有 max 的 ties 和具体叶/动作索引保存，不运行优化器、model、codec 或新增候选。
4. 必要时另行恢复 95899… 的完整 8 树 raw policy/质量表并重建 96 项三律均值，作为新的纯数据接收任务。只凭 κ 文件不能伪造该完整表；现有至少 18 门失败的证明已能排除简单回滚，所以这项不是参数几何的前置阻碍。
5. 只有在数据诊断与 joint 固定功能核验形成明确方向后，再提交新的模型实验：仍以 677d 为总半径原点，保护块原字节相同，固定所有 96 原 κ、三律、实际 codec、文本、domain 和 filter。新方向的生成成本、端点数、接受规则必须前瞻冻结。

这是一份可实现菜单的数学规格，不是已可执行的 INPUT/PROCESS，也没有声称这 64 项新诊断已经运行。上界若未排除，下一研究问题是构造能改善当前 audio 七 context 与两个 video 差项的共享方向；不能仅把步数加倍当作证明进展。

## 8. 对剩余距离的准确结论

已经闭合的是 κ 来源、完整历史 checkpoint 的架构与参数身份、95899→θ₀ 的保护块/半径关系、θ₀ 原先并不共同可行、纯 STOP 在原 floor 下不可表示，以及固定初始媒体也不全过 κ。

尚未闭合的是原半径、四保护块、共享模型和三律共同约束下 θF 是否存在，以及可实际生成它的方向。现有证据排除了几个具体捷径，不是整体不可行证明。原 frozen 方案的负结果、正常 partial restoration、旧故障和 UNKNOWN 都保持各自含义。

全局 NDU 目标的双臂比较仍应等待真正共同可行 θF，或另行明确一个含约束违反量的全新研究问题；不能把当前 partial 点冒称已完成可行初始化。正在准备的 joint 图/VJP 固定功能验证可验证更完整链式法则，但它本身不会把 79/96 改写成 96/96。

## 9. 来源与本次工作记录

完整身份、读取范围和保存字段摘录见同包 READSET.json 与 SAVED_DATA_EXCERPT.json。SOURCE ranges 只记实际已读范围，不把 Git 获取整文件自动计作全文语义审阅。所有论文式不等式都是本稿静态推导；对旧结果的计数和字段连接仅是保存数据核对。

原 θ₀ SHA：677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8。
本次生成/filter 锚 SHA：0f54dab2f46a6f386d1c4677597f4b9d30647c7b054f55596fb65222cdac08f2。
选中 half SHA：d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b。

作者 T：只读与纸面研究。ROOT 是实际执行与 Git ref 发布的唯一调度者；本包仅保存不可变 Git 文本，没有运行任务或创建可执行科学请求。
