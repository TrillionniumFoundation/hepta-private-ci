# 从同路径共享文字训练到有用的生成计算

本稿是下一独立 profile 的实现设计与假设审计。missing-text v2 已由根唯一实际运行成功，原源码、两次 LP、46 个硬输出、费用、阈值及资源预算全部保持不变；本稿工作没有新增运行矩阵，也没有执行生成器、codec、目标读取、LP、C0 或梯度。新结果与严格费用说明见独立附注 `PERFECT_TERMINAL_AND_MONOTONE_GAIN_ZH.md`。

## 1. 先明确当前实验能回答什么

当前 `mth_study._comparisons` 已分别记录：新 shared dynamic 相对原 base dynamic 的逐点硬质量变化，以及新候选相对原 base static 的机器 CE/NDU 门。两种比较不能混称。新 shared static 和独立 strong static 都留在完整菜单。

共享构造在成功时要求每个 context 的全部 21 个动态路径和静态根输出同一段 proposed text。这可以验证共享参数能否跨过真实 ASCII argmax 边界、改善文字及强静态输出。它同时意味着：如果各非文字模态仍逐路径不优于同 owner 静态，那么动态联合质量仍逐路径不优于新静态。这个设计不会证明有用 continuation。

这个限制来自真实生成关系，不来自“actor 参数不够多”。旧硬表的两行文字质量恒为 3/5 和 9/14。已保存精确分析给出的其他模态完美化上限分别只有 0.004053304722879669 和 0.005801993286931031，小于原一层相对静态增量费用 19/2000。该分析是已有保存分数的结果，本稿不重算旧表。更换新生成器后，这些旧数值不是新表的证明。

### 命题 1：同路径文字构造保留静态支配

固定一个 context、共同目标条件律、非负且规范化的事件与动作 law。令同 owner 静态的 gross 为 gS，所有动态终端 gross 不超过 gS，且 M=gS−cE≥0。各 C0 使用

    F(y)=(1+rho)y+kappa*y^3 = nu−A*tanh(Z)^2,

其中 rho、kappa、A 非负，F 严格递增，refine 费用 cR 在反解之后扣减。若两子净值不超过 M，则 nu≤M，故 F(y)≤M≤F(M)，从而 y−cR≤M。Emit 净值也不超过 M；规范化 action CE 不超过其最大动作值。逆深度归纳给出动态根值≤M。再扣各自尚未支付的入口费用，如果动态比静态多同一 1/2000，便得到净 NDU 不超过同 owner 静态−1/2000。外部 CE 的同结论直接由逐路径净收益支配得到。

联合质量 G=sum(q)/8+min(q)/2 对每个 q 单调。因此当前“每 context 同一文字、其余三模态逐路径≤静态”的构造满足 gross 前提。原 actor floor 对其外部 CE 还有更强的既有费用界，但移除 floor 也不能创造新的 gross。

该命题针对声明的规范化实数 law。保存 logπ 后取实数 exp、F64 π、实际 CDF 的有限字 law 并非自动同一个对象；普通 F64 机器结果不因此获得整图外包。费用也必须区分声明的有理 tariff 和实际保存的 F64 乘法字。本文不修订这些原 profile。

## 2. 下一算子必须改变什么

下一步优先实现一个真正消费“已付计算后状态”的文字生成块 T。它不能再次把每条路径的输出强制为同一个预拟合字符串，也不能把 path ID、训练行号、目标字节或评分塞进推理输入。它的条件输入应是当前合法状态、当前可见 observation、公开 encoder 特征、已生成的私有工作缓存和剩余预算。

本文不要求故意令动态字符不同。正确目标仍是高质量输出；有些路径得到相同字符完全合理。关键是训练与构造不预先施加“所有路径等于静态”的等式，使实际计算后的状态有机会影响可达的硬输出。是否真的跨边界、是否方向正确、是否赚回成本，必须由新硬生成决定。

同一个新模块也必须交给 Direct 对照。不能只允许动态 arm 调用修复模块，而把静态 arm 限制为旧头，以人为制造收益；不能把动态先算好的状态或路由决定免费送给 Direct。

## 3. 资源分配 alpha 与旧路由 pi 分开

旧 actor 的三个动作是 Emit、物理 A、物理 B；其 event kernel 又为 A/B 分别给出二点创新概率。这不是四种模态的资源配置。新增 alpha=(alphaT,alphaI,alphaA,alphaV) 表示预算交给哪一种实际输出块。实现先登记有限整数工作计划 n=(nT,nI,nA,nV)，sum(n)=0 表示不做新块，并独立保存预算份额及实际资源账。

这里 n 只表示块数；不同模态的块工作量不同，n/sum(n) 不能冒充真实资源份额。真正的 alpha_m 应表示分给模态 m 的预先声明标量预算份额 b_m/B；若采用多维预算，则分别保存每个资源维度的分配，除非另固定参考价格向量，否则没有唯一标量 alpha。实际块消耗由逐路径工作账核对。

原 pi 仍表示停止或选择物理演化方向；事件 p 仍表示该物理动作的条件创新 law。三者不能相互替换。新 profile 若保留原 A/B，就保留原 kernel ABI；若改成四动作 kernel，必须单独实现和绑定，不能把两个旧 action 编号重命名成四种模态而宣称已完成。

第一实现切片只完成 T 的实际数据通路。I/A/V 共用下面的预算与输出接口，但在各自源、计数和验收未冻结前保持 disabled。随后扩展至少两个真正竞争同一预算的块，而不是一次性展开新的大树。本文不授权这个未来矩阵。

## 4. 四种输出块的具体接口

| 块 | 实际写入对象 | 合法条件输入 | 最小实现与复用 | 当前实现状态 |
|---|---|---|---|---|
| T 文字 | 一个小块中 K≤4 个预先确定的 missing byte，各有94个 ASCII logits；最后由原 argmax/UTF8 序列化产生 bytes | 当前 readout16，公开 mask/cursor 和已消费预算；本最小 affine 片不额外声称消费原始窗口/新 encoder | K个共享的16→94残差行；只改 input-only 规则选定的前min(4,missing数)个位置，observed bytes 与其他 logits 保留 | 下一项新增算子；不等于本轮“所有路径同字符”的 LP 构造；实际预算/资格仍未冻结 |
| I 图像 | 一个预先固定的 missing RGB 块的 bounded F64 head 值，随后原 PNG codec | 当前 state/readout、邻域可见像素及有效边界 mask | 先实现可见邻域插值 proposal 与一个有界残差版本；只写 declared missing 索引，实际 round 后逐字检查。Direct 使用同一个块函数 | 尚未实现；不能借视频修复的费用称为已校准 |
| A 音频 | 一个预先固定的 missing PCM 区间，随后原 WAV codec | 当前 state/readout、可见左右样本及窗口 mask | 有界局部插值/残差；输入不足时明确拒绝该动作或保留旧值。原输出能产生−32767..32767，target 可能含−32768，不伪造端点可达性 | 尚未实现；不生成或引用任何受保护音乐 |
| V 视频 | 原 `video_residual.repair_block` 的一个192坐标块，在两缺失帧各写192个值 | 可见第一/最后帧；若加 learned residual，另消费真实当前状态 | 整数 thirds、16个 disjoint block、原 hard-video 检查可复用。它自身不消费 Hepta state；只有另行实现的 state residual 才能支持物理状态贡献声明 | 原可见插值块已有源；partial-prefix 验收和状态残差为新工作 |

T 最小计算可写为：在实际当前 feature f∈R16 上计算 delta=W f+b，再写 l_new=l_anchor+beta*delta，beta 为事前冻结强度。所有坐标 F64、来源与参数盒都必须绑定；不能仅保存最终字符而省略实际 affine 返回。每个94类行在直接标量运算约定下需要1504次乘法、1504次加法；再计算固定 beta 缩放及 anchor 相加，各加94次，对应1598乘法和1598加法，argmax另93次比较。K个行按K倍计，最多4个行有6392个共享权重+bias参数。该数字不是 BLAS 指令数或运行时间；实际实现的规约/FMA、完整 head-row 拷贝、readout、codec 和记录仍单列。

V 旧块每次返回完整12288词 video 数组，16块意味着16次完整复制/返回。不能只数6144个最终 missing samples 而漏掉复制与保全工作。原 `validate_completed` 要求全16块；若要支持部分预算，新增验证器只能验证实际 prefix 和对应 untouched coordinates，不能调用旧完整门伪装已完成16块。

T/I/A 的 residual 若只使用 root 常量而不消费新状态，其物理部分也可能成为死计算。一个必要结构检查是：实际 block return 的来源必须含本次状态/feature identity，并在数学上存在可达状态方向影响相应 logits/code；这仍不是质量收益证明。

## 5. 从实际状态到硬输出的最小代码改动

复用已存在的 `prefix_output_control.generate`：它已经是 N1、target-free、无 Tree/cache/path-label 输入；其 state_prefix 真正执行 q.step 16次，末状态进入 composed/head，再进入原 media.compose。它当前尚无新部署 tariff 或目标释放权限。

下一修改只增加以下明确位置，不改旧入口：

1. 新 `generation_block_owner` 绑定 T 权重、bias、beta、块位置规则和源码；旧 owner 保持原字，可作为字段引用，不能改写旧 identity。
2. 在一次实际 physical segment 返回后，用该次末 state 的 readout 调用 T；Direct 则用其实际 root state 调用完全同字的 T。输入只含公开 packet/embedding、状态、cursor 与 budget。
3. 新 `BlockReturn` 保存旧/新完整 head-row、改动索引、原始参数与 feature 词、实际工作账、input/state/source/owner identities。不要把 Path、loader、Popen 或目标 callback 塞入 generic recorder。
4. 终端统一调用原 `media.compose`，保留四模态完整 payload/decoder 返回与 visible check。T/I/A/V 不得直接返回一个评分值代替生成。
5. 使用独立新 endpoint/profile 适配实际评分。旧 Bank 的 exact Tree 门、旧 `work()` 拒绝和旧 `evaluate_actual` 范围保持；不得重封一个伪旧 Tree 来绕过它们。
6. 所有候选与对照在整个 cohort 的输出、返回前缀和硬 bytes 封口读回后，才进入新 profile 的 target release 和真实 score。没有实际 hard M，就不能接 actor-only cache。

只改 actor 的固定硬缓存例外仍成立：当所有生成/状态/readout/kernel/目标/费用完全固定时可复用实际 M。新增 T/I/A/V 或任何非 actor 参数变化会使这个合同失效；必须重新生成硬输出并评分，不能把旧 M 或连续 anchor 当新硬数据。

## 6. 有用 continuation 的可检查门

设一个实际节点的停止值 E 已扣终端 emit fee；一次继续的净值为

    R=F^{-1}(nu−A*tanh(Z)^2)−cR,
    F(y)=(1+rho)y+kappa*y^3.

rho、kappa、A 为该节点在冻结 psi 映射下实际得到的系数。对两个正质量原子、实际不同 increments xm,xp，实数 population regression 给出 Z=(Vplus−Vminus)/(xp−xm)，不能强行把实际协方差设1。比较的所有 child/cubic 根必须在共同合法域，原费用仍在正确位置计一次。

### 命题 2：一个可执行的严格动作优势判据

在 F 严格递增的域内，固定额外入口差 d 和严格余量 tau≥0，有

    R > E+d+tau
    当且仅当
    nu−A*tanh(Z)^2 > F(E+d+tau+cR).

证明是给两边先加 cR，再用同一个严格递增 F。这不是“平均 gross 增加就有 NDU 增加”。右端同时包含 damping/cubic、继续费和比较入口差；风险项不能遗漏。若系数或 child 只给区间，应使用已合格的有理区间工具，使左侧下界严格大于右侧上界；普通 F64 正差只构成机器门。即便这个局部门通过，带 floor 的 action CE 仍可能被其他坏动作拖低，完整 root objective 仍须独立重算。

一个更保守但容易审查的充分门是 `nu_lower−A_upper > F_upper(E_upper+d+tau+cR)`，因为0≤tanh²≤1。它可能拒绝实际有效的动作；拒绝只表示该证书未证明改进，不表示原动作不可能改善。

### 先做两个收益空间排除，避免再建已注定失败的微实验

保持原名义 cE=9/2000、cR=18/2000、入口差 d=1/2000，并假设实际比较的 rho≥1/20、kappa/A≥0。若只改 K 个 ASCII 字节、输出长度固定，令 N=max(1,输出长度,目标长度)。Levenshtein 距离对每次替换至多改变1，所以文字质量提升≤K/N，而单模态联合质量提升≤5K/(8N)。要让一个新的一层文字动作胜同 owner 静态，必要条件为

    5K/(8N) > rho_min*(gS−cE) + (1+rho_min)*(cR+d).

这里只用最有利的零风险、零 cubic 和不低于 rho_min 的衰减，故不满足时可排除该有限文字块。满足仍不充分。原训练行9的文字分数9/14意味着 N是14的正倍数；原 gS>3/4。K=1时左边≤5/112，而右边>189/4000，且20000<21168证明5/112<189/4000。因此在这些固定原费用/系数前提下，单字节文字-only的一层动作连这一行也不能严格胜静态。K≤4只是下一算子容量设计，不是保证；未来冻结前仍须检查其收益空间，不能失败后偷偷加K。

另一个与具体生成器无关的上界是：所有真实 terminal gross≤1，所以任意新 child 的已扣 emit 净值≤1−cE。于是一个正值 continuation 至多

    (1−cE)/(1+rho_min)−cR = 19721/21000.

与同 owner 静态再比较入口差，若 gS≥3961/4200≈0.943095238，则原 tariff/C0 合同下任何首层 continuation 都不能严格胜静态；gS严格大于该界时，动态损失至少 min(1/2000,gS−3961/4200)。这个结论也覆盖更深子树，因为子树 Emit≤1−cE、非负费用和同样的 C0/CE 不会把该全局上界抬高。必须使用规范化实数 law；保存费用字/IEEE版本需另作严格外包或使用实际字重新算阈值。

这说明：若本轮 shared-head 使强静态非常好，下一步不应继续在同两行上找“更强动态”。应选事前固定、仍有质量/预算空间的开发或持出问题，或建立明确不同的增量生成/时钟合同；不得事后降低价格或缩短模型时钟制造优势。新低成本 microblock 若采用新的 h，必须沿已证明的时间缩放合同、由预先固定的计算时间/操作单位确定，全部 Direct 与动态用同一规则；不能自动继承旧 h=1 或自行设 h很小。

物理 state 改变可能通过固定 psi 改变 rho/kappa/A。原 J_psi 是同一个状态效用函数下的合法比较；若声称质量改善而非偏好尺度变化，还须保留实际硬 q/G/外部 CE 及共同参考系数下的诊断。不能把自降惩罚带来的 NDU 增加改称文字质量进步。

## 7. 预算、费用与强 Direct 对照

工作账至少分列：F64乘/加、整数操作、比较、非线性调用、q.step 数、模型块数、复制词/字节、serialize/decode bytes 和保全 bytes。预算必须在每个实际路径上满足，而不是只要求期望工作量。模块无改码、质量下降或执行失败前已经发生的工作也记账。

预算和效用费用是两回事。一个允许实施的版本是固定非负有理价格向量 lambda，对明确的操作账 w 收费 lambda·w；这是规范性操作代价，不称硬件时间标定。另一版本使用提前独立测得、版本锁定的硬件成本模型。两者都不能在看到候选质量后降低价格。原 actor clock 的 remaining/52 不是新真实预算，新状态应显式带剩余资源，旧 `work()` 继续拒绝免费继承旧 tariff。

新块 startup、route、physical、decoder、copy/emit、初始化各放入一个且仅一个费用位置。root-only setup 在各 row 根扣一次；edge 模块费随真实边进入该层 C0 的 current fee；external CE 的路径总费独立由完整工作账求和。训练 DP/LP/反传费用单列；若采用摊销价格，摊销分母必须事前固定。

强对照至少包含下列概念，但其实际调用数只能在未来完整源码冻结后确定，本文不启动或扩展现有矩阵：

- 当前 owner 的 root 静态输出与已接受的静态训练改进。
- 同 owner、同 T/I/A/V 参数、同输入的直接模块，实际支付自己的计算与路由工作。
- 固定完整预算的非自适应模块/物理序列，与自适应方案共享相同预算上限。
- 只有当确能从相同可见信息实现时，才加入 policy-matched Direct；若它需要 QVI 状态，就实际执行并支付 QVI，不能免费抄取。

如果 Direct 实现相同硬 payload law 且便宜，它就支配更贵的实现，应记录该负结果。相同信息、任意程序类、同预算的理想 Direct 可以模拟自适应程序；因而不存在无结构限制的“Hepta 必然超过所有 Direct”定理。可证或可测的优势仅相对于明确有限程序类、实现和费用合同。

## 8. 训练监督与梯度的准确范围

第一切片使用有界、明确的 proposal：训练 targets 只在离线监督阶段用于 byte-Levenshtein DP 或 token-loss；共享 residual 权重一次构造/拟合，随后完整生成新 endpoint。保持 root/head/模块之间的参数共享，不把每条路径的最好标签当作已经有一个可实现共享网络。

不再施加全部21路径等于静态文本的构造约束。可以针对 paid-state 特征学习 residual，但 Direct 同样得到该模块和输入。不能通过关闭静态的合法新模块或泄露目标/路径标签让动态人为占优。一个位置替换也不保证 Levenshtein 距离改善；必须调用真实完整 byte scorer。

三种导数必须分开命名：

1. affine、readout、状态演化、原 C0 对连续 terminal surrogate 的 VJP 是对应连续函数的真导数。
2. 对明确随机化硬解码器的条件期望，可使用合法 score-function/Rao–Blackwell 估计；它优化声明的平滑/随机目标。有限样本 moment 经过比率、CE 和 implicit 非线性后的 plug-in 不是自动无偏的完整 NDU 梯度。
3. 实际 deterministic argmax/round 的硬输出在固定量化区域内通常常值，边界处不连续；soft-loss下降或连续 VJP 非零都不证明硬收益提升。

当前已曝光 N2 和 GenV3 development 输入只能给训练内/开发内结论。新持出数据必须先冻结 source/owner/菜单/阈值/预算，生成完全部预定输出后才释放其 targets；失败和所有退步输入保留，不能删掉“无用计算”样本。不能把重复开发数据叫新 IID holdout。

## 9. 最小下一实现与停止条件

源码优先次序是：实现 T 消费真实 paid-state 并实际生成硬文字的接口；保持其 root Direct 和固定预算版本使用同一个模块；只有在新预注册问题上存在有效生成空间且没有源码支配证书，才启动相应实验或训练新的资源分配、路由。I/A/V 在各自有实际收益空间、费用和实现后逐个接入，不能靠增加 actor 步数解决旧固定负表。当前两个已成功文字训练的 context 均已达到文字质量1，且逐行静态 gross 超过 perfect-terminal ceiling 的停止阈值；本稿不建议在这两行上再寻找原 h=1 费用合同下的 continuation 优势。

下一 source freeze 应给出：具体 BlockOwner 参数盒；input-only missing-position规则；T exact affine/argmax与完整payload接口；full-state→block来源链；实际工作计数与显式剩余预算；统一 psi 与独立 CE；所有 Direct 的同信息来源；生成封口→target release；固定有限 proposal 数与新正常请求。任何一项未明确，仍是设计而非可运行实验。

本稿封口时，missing-text v2 已实际成功：正常作业 `1a2b5c3c86d-d253-39824`，源码发布 `cac0feac43b44a59ddf8816d1a58485305353564`，完整 RESULT 为290444字节、SHA256 `001e5a0c7106a1a6c1b0863c3274b4ebf940a826ee1c3cc8a095462d1de76fd1`。实际新文本为 `carry bowl`、`pick up teapot`，shared/strong static 的机器 CE/NDU 均为0.970968194560948，shared dynamic 的机器 NDU 为0.8357027389417868、CE为0.9603207497748842。该真实质量提升与动态未胜强静态同时保留，不能把本设计早期的 source-only 状态当作当前状态。

下一独立 T BlockOwner 仍仅获源码/静态工作授权；尚无新候选导入、生成、目标或科学矩阵运行。对这两个已达到停止区的 context，立即输出是合法且有理论依据的控制选择；未来模块的可表达性、梯度或运算数都不是新增自然质量收益证据。
