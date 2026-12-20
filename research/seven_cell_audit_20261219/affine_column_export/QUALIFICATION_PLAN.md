# Column-scaled affine → HMCELL3：独立资格候选

## 状态、来源与边界

本目录依据已发布的 [105 行推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0508892430fa53217a05c316348646a866c1ce19/research/seven_cell_audit_20261219/AFFINE_COLUMN_EXPORT_DERIVATION.md) 编写新实现，推导文件 SHA 为 `73b2ed971e6326ce70660d81abf18f137720c4ba00972ec02a4a798bcbc82b4a`。当前交付代码和预声明方案，尚未运行；冻结后才执行。

identity 四文件完整保持原样并在协议中固定 SHA。这里只加载其纯函数：有限 binary64 检查、vector 检查、Fraction 舍入、int16 检查、canonical JSON、hex 解析和摘要计算；不调用 identity export/load/check，不创建 identity 的 n² 隐藏层工件。新方案没有训练、标签读取、原结果修改、Native 重编译或生产接线。

只接受固定 LocalHead 的 direct 分支，second 非空拒绝。n≤512、b≤32、h=b；系数、bias、radii、输入都是有限 binary64，按精确有理数解释。R_i>0、输入满足 |x_i|≤R_i；域外先拒绝。普通 issuer/owner、currentness 和生产 manifest 仍不属于本任务。

## 构造及完整端到端界

设 \(a_{ik}=R_iA_{ik}\)，\(L_k=\sum_i|a_{ik}|\)。从 \(\{2^j:-12\le j\le2\}\) 中选覆盖 L_k 的最小 S_k；零列用 1/Q。L_k>4 明确不支持，不缩小 R、不改参数，也不退回另一导出器。

令 \(Q=4096\)，所有量化为精确 \(\operatorname{rnd}_+(t)=\lfloor t+1/2\rfloor\)：
\[
W_{ik}=\operatorname{rnd}_+(Qa_{ik}/S_k),\quad B_k=0,\quad
V_{jk}=QS_k\,1_{j=k},\quad C_k=\operatorname{rnd}_+(Q\beta_k).
\]

W 在 [-Q,Q]；对角 V 是 [1,16384] 内的 2 的整数幂，非对角为零。bias 量化超出 int16 就拒绝，不饱和。适配器继续计算 \(F_i=\operatorname{rnd}_+(Qx_i/R_i)\)、q24_i=QF_i；既有 Q24→Q12 转换精确还原 F_i。

参照 \(t_k=\sum_i(x_i/R_i)a_{ik}/S_k\) 满足 |t_k|≤1；量化后的前激活允许越界。利用 clip 的 1-Lipschitz 性，完整 raw-logit 界为
\[
E_k^{\rm column}=|\beta_k-C_k/Q|+
S_k\left(
\sum_i|a_{ik}/S_k-W_{ik}/Q|
+\frac{\sum_i|W_{ik}|}{2Q^2}+\frac1{2Q}
\right).
\]

三项括号内依次是 W 量化、输入舍入、隐藏层舍入；clip 不另加误差。V 精确且 raw 整数输出按 Q² 解码，不再有第二层舍入项。这是当前结构完整的端到端界，不再叠加一般 MEM norm 的同一步误差。

它只认证精确有理数目标；实际 NumPy/BLAS 差值另行观测，不声明普遍 machine bound。两端共同 [-8,8] clip 可用 min(E_k,16)；若 \(|\beta_k|+L_k+E_k\le8\)，两端 raw 都不会被 owner clip 改变。该充分条件失败不证明实际发生 clip。逐坐标 E_k、endpoint 损失界、paired gate 的 E_pair 必须分开；此检查没有 NLL、准确率或 RSI 结论。

## 工件与一致性

HMCELL3 仍是完整 24-byte little-endian 头与 [W;B;V;C]。parser 要求 h=b、完整 count/length、W 范围、全零 B、正 dyadic 对角 V 和零非对角。最大 512×32 工件为 34968B；W 为 32768B、V 为 2048B、hidden 状态为 264B、logit 输出为 256B，全部单 buffer 小于旧 1MiB 上限。

整数第一层任意前缀≤nQ²≤2³³；第二层含 bias≤3·2²⁶，远在旧 signed64 与正 2⁴⁰ offset 范围内。没有更改 Native 的 shape/range/phase 门。

规范化 manifest 绑定原 head、全部 binary64 hex、R、最小 S、L1、矩阵、误差分项、raw 兼容充分条件、导出器与 helper SHA、旧 Native 库 SHA 和工件 SHA。适配时必须提供调用者持有的预期 bundle digest。`load_bundle` 从源参数重推导全部字段和完整工件；结构性 dataclass 构造不能代替这一步。检查器读盘后通过 load，再调用 Native。

这提供一致性与可重建性，不认证预期 digest 的来源，不补生产 custody/currentness。裸工件不含 R，不能把未适配的原 features 直接交给它。整个新目录和依赖都在执行前后核 SHA；identity 四文件不变。

## 预声明案例与验收

固定 10 个案例、2140 个输入，计划每个旧 phase 调用 2140 次，共 6420 次；这些是计划数，不是通过记录。案例选择来自代数边界与既有固定网格，没有按 identity 的观测误差挑选输入。

| 案例 | 固定目的 |
|---|---|
| zero_columns | 零列 S=1/Q、负零源字节、非单位 radii |
| scale_thresholds | 最小 scale、dyadic 边界和 nextafter 边界两侧、L=4 |
| mixed_radii | 非二进制比例归一化与多列不同 scale |
| clip_ties_mirror | a=[1365.5,1365.5,1365]/Q 及负列；正负输入使量化后隐藏值越过两侧边界；负 half ties |
| bias_ties_extremes | bias 正负 ties、int16 边界、raw-owner 兼容条件可能失败 |
| subnormal_radius | 最小正 subnormal radius 的精确适配 |
| small_radius_large_coefficient | 最小 normal radius 乘最大 finite 系数，L<4 |
| many_outputs_narrow | n=1,b=32、bit 31、列方案算术成本可大于 identity |
| maximum_supported | n=512,b=32，逐列 L=4 的合法全尺寸参数 |
| original_postwarmup | 原已冻结的 11×2 学习后头，R 全 1，原 2048 角点和 45 轴向点不变 |

真实头的原 checkpoint、选择依据、semantic 源和回读记录均与 identity 相同并固定 SHA。原 Gaussian/Laplace 支持无界，本次箱域资格不覆盖完整原任务分布。不读确认标签、不再训练、不据测试结果修改 R 或 S 的选择规则。

整数参照从实际工件独立算 dot、round、clip、logit 和 >=0 bitset，直接对比真实三个 .so 的输出。逐行保存实际 dot sums、量化前激活、未 clip/已 clip hidden、raw logit、精确仿射目标、观察到的 BLAS 值和误差。clip_ties_mirror 必须实际观察正、负两侧裁剪，不能只通过不触边界的输入。

固定负控覆盖 L>4、一个浮点求和会舍去但 exact L1>4 的输入、低秩/形状/radii/输入拒绝、bias 越界、坏头/矩阵/scale/数学字段/绑定。负控不能产生 Native 调用。source 数组和依赖不变；失败留档。这里只使用旧 pinned Native caller，不修改旧库、不把 oracle 输出当作 native 输出。

## 成本与运行前提

dense 项为 nb+b²，不含 bias；另列 b 个 bias 乘法和 two-ops 口径 \(2[nb+(b+1)b]\)。与 identity 的 n²+nb 比较只做解析计数，不构造该工件。11×2 时是 26 对 143，对原 head 则是 26 对 22；n=1,b=32 反而更贵。不能把项数降低等同墙钟、能耗或学习效用改进。

记录导出、读盘重推导、Fraction 适配、含包装的实际 Native pipeline、参照比较及整体墙钟/CPU，保留字节和所有失败；不是系统总物理成本。归一化和 clip 边界可能带来更大的误差，不能只报告成本收益。

根代理审阅后生成 `hepta.affine-column.freeze.v1`：files 精确覆盖本目录五文件，inputs 覆盖协议四输入，identity_dependencies 覆盖协议四旧源。入口参数是 `--repository --inputs --identity-source --native-sources --libraries --freeze --output`，输出必须新建且在不可变输入/源目录之外。

在进程启动前将 OPENBLAS_NUM_THREADS、OMP_NUM_THREADS、MKL_NUM_THREADS 全设 1；限制为 120 CPU 秒、768MiB 地址空间、无 core dump。脚本只核验设置，不在 NumPy 导入后修改。冻结前只允许静态审阅/格式化；本候选还未执行。
