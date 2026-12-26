# Pocket4 同输入保护的最小固定输出基扩展

状态：SOURCE_ONLY。已读取原始来源、完成数学推导和源码编写；只允许字节复制、SHA/CRC、metadata与AST。实际N/G秩、Gram、投影、候选、兼容性、模型forward和原生调用均尚未计算。待root审阅后，只能按独立key派发一次下述有限整数诊断。本目录不改Pocket4，不改当前云实验，不向runtime分支发布未审方案。

## 1. 固定对象与矩阵方向

使用已完整绑定的原current适配器94a8…与parent52adec…；两者scorer.1的A为2×768、B为4×2，四个输出行固定为完整768输出的0–3。令Dc=BcAc、Dp=BpAp，均是这四行的有效实数增量，形状4×768；完整层另用固定行嵌入矩阵把这四行放回768维。

原capture72前32条为PRICE训练，后40条为ACT保护，七个marker都有效。将保存的样本行转成输入列：N∈R^(768×224)，G∈R^(768×280)。N按原ordinal0..31、marker0..6；G按ordinal32..71、marker0..6。不能将它们写成32×19、32×768单marker矩阵，也不能用训练32替代ACT40。

已完成的factor-rank结果给出rank Bc=rank Bp=2、rank[Bc Bp]=4。对选定四行，Bbar=[Bc Bp]是4×4可逆矩阵；嵌回完整768行后，它是768×4满列秩、有左逆的矩阵，不能把后者叫普通方阵可逆。既有固定ACT首条marker0的两个精确父A点积均非零，已经排除固定Bc的该单输入硬父增量保护。此旧结果不用于猜N/G的秩、交集或Gram。

## 2. 同上游输入条件与552失败边界

本次只用原成功capture72的scorer1_input，均为LayerNorm后F32小端[1,7,768]。原937载荷的完整SHA/CRC与72回执、开始清单、六因子身份已在前一报告闭合；训练32的96个X/H/logits原片也已逐字连接。后续binder重新核本次消费的72个scorer1块和72原receipt，不重新运行模型。

源码中encoder、type embedding、上游可选head和scorer.0 LayerNorm位于PRICE适配器之前；绑定的base_id相同且这些参数被冻结。因而诊断明确使用同一个保存k作为两组实数层内算子的输入。父历史Torch2.11/ROCm7.13与当前Torch2.13/ROCm7.14不同，不能据此声称历史GPU一定逐字产生同一k。

原552尾部事件仍FAILED：完成1104尾部后CPU_ONLY_BOUNDARY失败，并有264/552 act2_input不通过原NOOP门。本次不使用它的新计算张量充当producer，不重新执行552，不恢复额外480。该报告只用于确认父/当前checkpoint、同scorer1/pooled入口和失败作用域。

保护scorer.1四通道并不保护完整父模型：scorer.3仍是当前版本，ACT还依赖PRICE统计量；下游历史当前tap不能自动当作编辑后的tap。所有结论仍是同输入的层内实数增量，不是ACT标签/最终答案/NDU的保证。

## 3. 只保护G：闭式可行构造与唯一最小扰动

设S_G=col(G)，P_G为其精确正交投影；G不必满列秩。定义

\[
D_*=D_c(I-P_G)+D_pP_G
    =D_c+(D_p-D_c)P_G.
\]

对所有g∈S_G，D_*g=Dp g；对所有h∈S_G^⊥，D_*h=Dc h。这同时给出一个固定Bbar的因子表示：

\[
\bar A_* = \begin{bmatrix}A_c(I-P_G)\\A_pP_G\end{bmatrix},
\qquad D_*=\bar B\bar A_*.
\]

在不加入其它范数、盒或量化约束时，它还是min_D ||D−Dc||F subject to DG=DpG的唯一有效矩阵解。令E=D−Dc，约束固定EP_G=(Dp−Dc)P_G；E=EP_G+E(I−P_G)两项Frobenius正交，故后项唯一取零。其列空间位于col[Bc Bp]，所以加上该表达类限制并不改变解。

这不是候选已经算出。P_G、G^TG、有效D_*、A_*、距离和存储F32均未计算。D_*自身可能rank<4；rank4是固定输出基的容量，不是已知数据最小秩。

## 4. 同时保当前训练响应与父保护响应：充要条件

额外要求DN=DcN及DG=DpG。必要且充分条件是

\[
\ker[N\ G]\subseteq\ker[D_cN\ D_pG].
\]

等价地，(Dc−Dp)x=0对所有x∈col(N)∩col(G)成立。必要性来自同一交集向量必须有相同像；充分性来自在两子空间上粘合一致的线性映射，再向其和空间之外任意延拓。

由于col(Bc)∩col(Bp)={0}且两个B均满列秩，这里还等价于Ac x=Ap x=0对整个交集成立。可行性不是由“224+280<768”推出，绝不假设504列独立。

特别地，D_*通常不满足训练保持条件；它恰好满足的条件是(Dp−Dc)P_G N=0。即使存在另一共同可行D，也不能把D_*当成该解。

若共同条件成立，设P_N为col(N)投影，Z=(I−P_N)G、T=(Dp−Dc)G，则ker Z⊆ker T，最小Frobenius改动可写为Dhat=Dc+T Z^+。由于Z列位于N的正交补，Z^+N=0，且T Z^+G=T。该表达式仅给出后续候选的具体求解目标；本次不计算伪逆、P_N或Dhat。

保留DcN本身不是训练质量改善，当前原raw PRICE只有既有表现。这个诊断判断精确保持要求能否共存，为下一次明确选择编辑目标提供可行域信息，不冒称已修复任务。

## 5. 固定Bbar的存储和接口代价

| 项目 | 当前scorer.1 | 扩展研究结构 |
| --- | ---: | ---: |
| A形状 / F32字数 | 2×768 /1536 | 4×768 /3072 |
| 固定B形状 /字数 | 4×2 /8 | 4×4 /16，逐行拼接Bc和Bp原字 |
| 两因子总字数 | 1544 | 3088 |
| 相比当前新增payload | — | 1544个F32字，即6176 B |

原六因子总2379字；其它四因子不变时总3923字。这里只计tensor payload，不猜新的safetensors JSON头长度。每个marker的两阶段低秩乘法项由1536+8变为3072+16；不把这个两倍称为整模型成本两倍。

选定有效输出行仍只有4×768坐标，未扩大到全部768输出。原resident三模块有效坐标上限3968不因rank4而增加，但原parent中心的层相对.005/全局.0025门是否满足仍未知；不能用因子范数代替有效权重门。

原RowLoRALinear构造器接受1≤rank≤8，但TradingDecisionCell在model.py65行要求profile与原rank2 PROFILE完全相等，restore_trainable又严格检查shape。当前运行接口会正常拒绝rank4载荷。后续必须是新的隔离研究profile/manifest/实现身份与完整模型ID，不能修改正在使用的provider、绕旧校验或冒用原owner身份。

Bbar的16字可由原Bc/Bp直接复制。A_*或Ahat一般是有理实数；3072个A字独立RN32不保持精确DG=DpG。未来即使实数解存在，也必须独立记录一次存储、完整非编辑字不变、原norm门和实际浮点前向门。本次没有写任何候选。

## 6. 一次最小精确诊断：不算Gram或候选

固定数据为所有72×7输入，不挑行或marker。执行顺序是先G的280列，再N的224列；这样一旦G处理完成就有精确rank_G和它的独立列原身份，直接服务后续P_G构造。一次遍历给出共同可行性所需的joint rank；不另做N-only遍历，不单独计算rank_N，也不声称已得到交集维数。

每个有限F32原字精确lift到2^-149格，±0数学上同零、来源原字分别保留，NaN/Inf先拒绝。设X是这些I149输入列。无需构造BA，用Bbar注入性把目标变为四系数：

\[
Z_G=\begin{bmatrix}0\\I(A_p)I(G)\end{bmatrix},
\quad Z_N=\begin{bmatrix}I(A_c)I(N)\\0\end{bmatrix}.
\]

X使用I149、Z使用I298；物理方程Abar·(X2^-149)=Z2^-298等价于F X=Z，其中F=2^149 Abar。F允许有理/实数，绝不错误地要求它为整数。判据仍是kerX⊆kerZ。

源码用固定顺序fraction-free列消元。每个新列同步更新X残差、四维Z残差和完整原列关系系数；独立列的pivot取最早非零坐标。跳过依赖列绝不增加basis或把零残差更新为下一pivot。每个Bareiss商都检查余数为零，previous divisor取已有非零pivot。

每个准备提交的basis/依赖记录均调用一个独立的原字重解码检查：用关系c重建U_N=Σ_N c_j I(k_j)、U_G=Σ_G c_j I(k_j)，验证Xc=U_N+U_G，并直接从原A字计算Zc=(I(Ac)U_N,I(Ap)U_G)。它不使用消元残差或已计算target充当oracle。完整关系原列索引、带符号整数、X/Z像和pivot都先保存后提交。

数值相同的输入列使用确定性缓存加速，先把−0规范为+0以生成key，再比较完整规范字和I149向量；不能只信hash。缓存关系仍以原字独立验证。它不是筛选样本或跳过保护门。

可能的正常结果只有：

- `COMPATIBLE_CERTIFIED`：全部504列及每个依赖关系已验证并保全，rank_G与rank_joint精确。尚无candidate或F32/质量资格。
- `INCOMPATIBLE_CERTIFIED`：第一个固定顺序的完整关系Xc=0、Zc≠0已由原字重解码验证并保全。立即停止；未读完的joint rank保持null，只报告已认证下界，rank_N也为null。
- `UNRESOLVED_RESOURCE_CAP`：预算、位长、证据大小或内存门耗尽。保留完整已提交前缀，不作可行/不可行结论，不自动换key或扩预算。

第一类和第二类是完成的数学判定；第三类即使正常exit0也不是可行性成功。source/input拒绝或保全错误则为FAILED，不能伪装UNRESOLVED。

## 7. 操作与容量上界

输入F32全域有|I|<2^277；每个两行点积目标绝对值<2^564。新标量上限为390144次输入/两A原字解码、1008个目标点积、各774144次目标乘/加。这里包含新完整诊断中与旧单输入重合的两点积，明确计入新诊断，旧child不会重跑。

独立重解码验证另有4000000次F32解码、4000000次乘法、5000000次加法硬计数；不能混进上面的目标计数。fraction-free最多2000000个标量更新，每个2乘、1减、1精确divmod，共4000000乘/2000000减/2000000除；重复列四维target差最多2016次减法。哈希、索引、比较、编码和计时不冒充这些标量操作，但由完整父子CPU计入费用。

对r≤504，Hadamard给输入minor的保守bit界≤282r；关系c的位长同阶。原字重建Xc≤282r+286位，Zc≤282r+573位；r=504时≤142701位，两乘差<285403位。统一524288位硬cap留有明确余量，不把观察到的少量位长当通用界。该宽度说明原26-limb或2176bit核不能直接承接一般关系。

存储basis对象实际累计≤256 MiB；初始390144个最多277位整数及原字独立计入1 GiB地址空间。单record≤2 MiB、RELATIONS总≤16 MiB、TARGETS固定最多165312 B、唯一witness≤2 MiB、RESULT≤128 KiB；证据索引仅记录完整写入对象，任何部分写或fsync异常poison后停止。

子CPU45/46秒、协作CPU40秒、wall60秒、AS1 GiB、FSIZE20 MiB、NOFILE32、nice15。父spawn前CPU5/50，后5/8；archive用ZIP_STORED，原文件总≤24 MiB、归档≤32 MiB，无压缩率假设。正常超时仅清理本次独占child，不是故障注入或恢复实验。不能从这些上限保证任意有效数据均算完；超预算必须UNRESOLVED或真实未完成前缀。

普通本地平台使用现成primary Python，`-I -B`隔离导入并禁止新增pyc。平台metadata独立读取解释器、已导入标准库/缓存和可执行映射库的完整bytes及uid/gid/mode/nlink；不要求平台文件归任务euid，不改平台权限。父在前后重核这些原针。该清单是本次运行来源绑定，不是Python全机器形式化证明。source包保存全部自有源码和14件实际私有输入；平台二进制只留全SHA和路径，不把它们复制成新的运行时。

持久claim与独立execution路径都必须原本不存在。任何初始门失败不启动child；claim建立之后发生的普通监督/资源失败保留已有claim和原文件，不能把目录缺项解释成可重试。正常超时或硬限额可能只留下前缀而没有数学终态，这仍是未完成。父对子完整wait4与collection分别记账，归档阶段wall只观测而不冒称另一个硬界。

metadata准备已实际完成72个原scorer1块和72个原receipt的复制、SHA与ZIP CRC读取，共14件输入2,410,316B；没有解码任何F32数值。新组合只加u32长度框架，原JSON字面与tensor原字逐块保持。实际输入identity的来源和结果不是候选、P_G或rank结果。

## 8. 后续决策和HIA接合

若共同保持不相容，禁止再按同一目标搜索A；可由root明确选择只保G的D_*或改变训练响应要求，但那是新的编辑合同。若共同可行，则本次独立列原身份和关系提供下一次精确候选求解的具体规模；仍要另预算伪逆/线性系统、原norm、3072次RN32及真实前向。任何情形都不把这一代数检查当作当前PRICE/ACT改善。

HIA下一最小实现应先验证实际诊断给出的整数关系，不直接移植全Gram/伪逆。分块F32精确lift、整数系数乘加、Xc零与Zc非零检查及来源绑定见 `NATIVE_INTERFACE_SOURCE_ONLY.md`。该文给出保守宽度和≤1 MiB分块接口草案；没有生成、编译或调用新HIA。现有F32投影/反向加法/聚合资格不是这个高维关系核的资格。

## 9. 已保存来源与明确不变的历史

| 来源 | 完整固定身份 | 本方案用途 |
| --- | --- | --- |
| parent adapter | `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73` | 原Ap/Bp，不重新训练 |
| current adapter | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` | 原Ac/Bc及capture身份 |
| 原成功PhaseA完整ZIP | `76a94d15eafd1e9b565e2e6b1bd149253f58934046f76279257aee4937407539` | 72个完整原tap和receipt |
| 原capture manifest | `275be5f17c125871fbc7cc319722336d00d0a53db55f8f86a9a0f92796284180` | 937载荷、72开始/返回的来源 |
| 原factor rank结果 | `b4a352b3aae7bdfdded356536688cbbc437a0ba558b338b50feec2af0b82c147` | 两rank2与拼接rank4前提；不重新求这三个rank |
| model源码 | `64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d` | 行嵌入、原profile及shape拒绝 |
| resident源码 | `5d4c0dc65fd5b765f4f01e949220854a352ef5cb2e984e5551d2470ec4f34cdb` | 列嵌入路径与实际PRICE行路径区分 |
| common源码 | `09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f` | 原输入capture和同层入口 |

完整96tap/552尾部的先前来源补充与两个正点积已在runtime `980a012139070deee66102e5466f7ff755a1ccb6`及原Library保全。本次不改该历史版本，也不把552的FAILED改成通过。新增SOURCE_ONLY包等待root阅读；此时未更新runtime研究分支。
