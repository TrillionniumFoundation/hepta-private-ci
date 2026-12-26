# at-control9 四变量混合 LP：独立源码与保存证书审阅

## 结论与范围

未发现本次固定输入正常路径、区间方向、对偶符号或唯一性证明的确定阻断。结论限定为两个已观测训练输入 1059 / 205、固定 mean600 前缀与输出、原已计线性 MAC 费用的保存目录。selector、root coin、加载、decoder、实际调度与其他尚未定价费用仍为 null；不能称真实 physical execution 已通过。

审阅对象为 DELIVERY_INDEX c140407ce22d80f9593f05d009ad24834ad41b37（4033 B，SHA256 846f9f3ea6e162802b1733d6973fe0c8a04c2815e50432bd8aaf5447ef9278cc），MF 267dc0ef432fcc91e944a44baeef19f9e1a92408。13 payload 加 index / MF 共 15 件、272337 B，首末完整回读逐字相同。新源码、报告、全部保存解与证书均全文读审。旧 at9 的核心和三份完整原始数据复用本代理已完成的独审 MF 9266e1d866778f12a6a9b74a757bf2a7c640c3a7；本轮未冒称又从远端全读这些旧大件。

本轮未调用待审 build / solve / corner / leaf-verifier 函数，没有新 LP 搜索、fixture、模型、exp/log、H、宿主写或 ref 操作。另用独立会话 BigInt 代入已保存证书与原叶整数；其可重放代码为 CERTIFICATE_SUBSTITUTION.js，实际结果在 READ_IDENTITIES.json。它没有替换作者的执行或原工作账。

## 1. 9 权重到 4 变量的关系

build_mean_reference_lp.js 第 23–38 行固定参考 column 4（O/O）和方向列 (1,7,3,5)，即 (E/O,I/O,O/E,O/I)。第 39–54 行固定两个 μ 顶点 (513,511)/1024、(511,513)/1024 与 uniform 目标。两桶的 E、I 权重给 x=(E_low,I_low,E_high,I_high)，各自 O 为 1−E−I。

此前 at9 审阅已经核对完整 terminal mass 恒等式 N_ab+N_OO=N_aO+N_Ob；本轮再独立核 640 个混合叶及 5760 个加权项。前缀在 at 前不依赖抽中整表，一条路径只访问低桶或高桶之一，故 root 九权重只通过两个边际进入 terminal law、固定每叶 payoff、固定每叶 cost 和 entropic M。反向乘积权重是合法实现，但一般不保留未访问桶配置或 root 标签的联合分布。

本最优点高桶为纯 E，低桶 O=0，因此任何具有这些边际的九权重只能是 column 0 和 column 6；这里不仅 x 唯一，九权重也唯一。一般内点边际并没有该九权重唯一性。本结论不适用于整表相关额外费用、被揭示的 root 标签、多个桶依次访问、不同过滤或一般非线性递归聚合。

## 2. 真目标盒确实覆盖相关 exp160 系数

build_mean_reference_lp.js 第 32–35 行消费前包 correlated_delta_vs_mean，非 moment 四列则直接相减原 exact expectation。独立核验从原 mean 的两个完整 320 叶表取四个方向，共检查 2560 个叶记录；按照完整 exponent numerator / denominator 分组，把同一指数的带符号质量系数先合并，再按系数正负选 exp160 端点。8 个 moment 系数区间和 32 个物理系数均与 LP_INPUT 一致。没有用两个独立绝对 moment 区间相减来制造额外宽度。

随后独立核了 80 个同 μ 行系数、8 个 uniform 目标系数、64 个行上下端顺序和所有正行缩放。14 个非 moment 行的上下界逐字相同；目标四坐标使用共同正 scale。虽然真实指数之间相关，逐坐标盒仍包含真实目标向量，忽略相关性只扩大此证书所覆盖的集合，不把真实向量排除。

变量 x≥0，所以 F_upper⊆F_true⊆F_lower，且 lower 最小值≤真实最小值≤upper 最小值。相同点本身不足以证明唯一，唯一性依赖下一节的额外证书。

## 3. primal / dual 与唯一性

solve_four_dimensional_lp.js 第 12–35 行的 4×4 Bareiss / Cramer 使用非零 pivot、行交换符号、逐步精确整除以及统一正分母。第 51–59 行每界遍历 C(16,4)=1820 个基，候选必须通过全部 16 行；simplex 保紧，零点可行，退化不因只枚举满秩活跃基而丢失顶点。第 61–74 行解 Bᵀλ=−d，补其余行 λ=0，严格核 λ≥0、stationarity、互补松弛和零 primal-dual gap。

独立保存值代入核得上下两解全部 32 行可行、32 个 dual 非负，stationarity、slacks、raw 分母和零 gap 全一致。两边活跃行恰为 [3,4,5,11]：
- I_high≥0 的负号行；
- low simplex；
- high simplex；
- ID205 的 pixel 行。

verify_objective_box.js 第 13–29 行的 16 角点独立证书仅使用这四个精确非 moment 行。每角四个 λ 都严格正，64 个 stationarity 方程和所有坐标端点均已独立代入检查。该基可逆：消去 I_high 与两组 simplex 后，剩余 pixel 对 t 的系数 a_1−a_0 非零。

令 c 是任意真实盒中目标；λ(c)=−(Bᵀ)⁻¹c 是角点 λ 的凸组合，仍逐项严格正。候选 x* 已通过独立完整叶 moment 上界门。对任意真实可行 y，
c·(y−x*)=Σ_{i∈B} λ_i(c)(b_i−A_i y)≥0。
等号迫使四个基行全活跃，满秩性给 y=x*。因此这确实证明固定目录的真实 uniform M 唯一最优，而不是仅“两个包络 LP 唯一”或“初始 baseline 下某列可行”。

证书 lambdas[].value 是原目标单位、整数缩放后行的 dual；换回未缩放行时必须乘该行 scale。源码和正文第 76 行的区分成立，不应把极小的缩放后 pixel dual 当成 0。

## 4. 完整 law 与全部 mean 门

verify_mixture_leaf.js 第 20–59 行从两边际构造九 root 权重，重新合成两份完整 320 叶质量，按原每叶 pixel、quality、observed_linear_mac 与 exp160 评分。原 mean law SHA、context ID 与 leaf_index 都相接。第 61–83 行用同一 μ 同时评价两端，求 support 与 ratio；不是 inf J_new−inf J_mean，也不是把各指标不同的 μ 拿来相减。

独立代入核对了全部 640 个保存质量、每组严格归一化及 270 正叶；物理期望、相关 moment 增量、10 个顶点门、ratio 和无需新增 log 的 CE 界均与保存原件一致。结果仍相对 mean600：
- uniform ΔM 约 −0.00003413009483243323；
- moment support 上端约 −0.00003412772104789256；
- negative_quality support 约 −0.000001736484848494605；
- pixel support 精确为 0，且仅 ID205 顶点活跃；
- raw linear MAC support 约 −0.1531879661034853；
- normalized linear MAC support 约 −0.000008510442561304739。

最优权重为 column 0 的 1−t 与 column 6 的 t，其中
t=14326040356797799279860339114913260686358859725122770403438743452635339270492884952531177263388786459 / 18575022279520583511255013037210297420346181662714446481462124431102487307932279228706651185530707902464。

这推翻了“只有纯 O/O mean-feasible 就没有可行混合”的错误推断。它也不把前包相对 initial-baseline 的通过，冒充本包相对 mean 的改善。

## 5. 计费、失败与 Q52 边界

作者保存的四组实际工作向量与 RUN_PLAN_AND_WORK 完全相同且未超帽。两界 3640 个 primal 基、每界 1511 个非奇异基和各一次 dual，给行列式计数 2×(1820+4×1511+5)=15738，与原记录一致。16 角为 80 行列式、1920 置换项。16384-bit 工作帽覆盖固定 ≤1024-bit 系数的四阶 minor、Cramer 与比较乘积；各帽是此固定算法 profile，不是任意规模目录的保证。

首稿完整叶 verifier 的负十六进制 BigInt SyntaxError、原源码与未知动态工作量 null 均保留。后继 patch 3 hunks、+4/−1 已正反逐字重构：仅 signedHex 与 catch 返回 partial 工作。不能把首稿费用填 0。builder 和 corner 函数的未预期异常仍会直接抛出；固定成功产物不提供其任意失败的完整工作账，这没有被本审扩称为通用生产准入。

本轮仅对 Q52 的一个必要方向做了精确分数检查：
floor(2^52 t)=3473414407890，ceil(2^52 t)=3473414407891。
ID205 pixel 沿 t 的斜率严格负，floor 对这一行严格违规，ceil 对这一行严格可行。没有在本审运行后继 Q52 包或代替其全部 gate 验证；必须继续单独检查其余行、目标损失、真实 sampler 和费用。

所有结论仍是原两个已见输入、固定 mean 输出和原线性费用的有限保存目录。新 law 的物理执行、未知选择费用、训练 P1078/C512、外域、NN 全局最优与一般递归 NDU 都未由此闭合。

## 6. 审阅可复算记录

CERTIFICATE_SUBSTITUTION.js 的第一部分完成 5766 个独立断言，第二部分完成 1391 个；它们是保存证书的代入与原叶整数算术，不是再次枚举最优基。两个部分各自工作向量与输入 pins 记录在 READ_IDENTITIES.json。一次审计辅助函数的参数绑定遗漏在进入证书检查前抛 ReferenceError，修正仅涉及本审 harness，原错误记录保留；未调用或修改候选。所有待审源码原字节不变。
