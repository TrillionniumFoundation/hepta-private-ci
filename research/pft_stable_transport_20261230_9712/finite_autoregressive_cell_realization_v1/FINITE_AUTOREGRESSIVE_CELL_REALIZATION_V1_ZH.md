# 固定主体上的有限自回归轨迹：局部 Cell 参数场实现定理

## 0. 本稿增量、来源和状态

本稿在固定 commit 7976ff9cb95879163d0eb0cb7150477beb18eac9 全文读取 disjoint_local_rank_one_v1/THEORY_V1_ZH.md（blob e8913a7971749ded6fc71b31825270236d1434cb，9839 B，SHA256 2098b61e2f57024dcc2ed9ba1e925fd83c497ebda43e4ddd4b0720ef89b12b0d）后形成。原稿已证明单锚点 rank-one 最小范数解、单 target 一维凸投影、分离支持及有条件生成提示。本稿不把这些已知部分再称新发现；新增完整有限轨迹合同、同 key 冲突判定、EOS 归纳和实数—存储—原生三层条件。

本稿只给证明和可执行算法合同。没有读取原实际数组，没有运行模型、量化门、rank-one、RNE、solver、科学资格或实验。以下例子是手算反例。所有已发布源、候选、阈值及负结果不变。

## 1. 已知前缀、固定主体与解码语义

词表 V 有 v≥2 个 token，特征维数 d≥1。固定父模型主体、输入 embedding、位置规则、attention mask、归一化参数及 tokenizer。完整 token 前缀 s 对应特征 h(s)∈R^d。部署时 h(s) 可以是固定原生实现输出的有限 F32 字节，随后按精确实数值分析；这不假设原生主体等于无限精度 Transformer。

父 head 为 W0∈R^{v×d}，bias β∈R^v 固定。可编辑行 J⊆V，k=|J|≥1；E_J 将 k 行嵌回完整词表。Cell i 选择 U_i∈R^{k×d}，完整实数分数为
\[
 z_i(s)=(W_0+E_JU_i)h(s)+\beta.
\]
未命中时用父 head。不能把输出缩为 k 维而忽略其余竞争词。

head 与输入 embedding 必须 untied，或先明确 copy-on-write：原 embedding 及其主体别名逐字不变，只给输出端独立存储。直接修改仍共享的 embedding 会改变 h，本定理不再适用。别名、保存/加载时重新 tying、实际 getter 和 forward 都属于部署核验。

固定有限请求 r=1,…,R：prompt token 串 p_r，以及已知 continuation
\[
 y_{r,1},\ldots,y_{r,L_r}.
\]
L_r≥1，最后一词是规定 EOS，之前没有触发停止的 EOS。空文本回答对应第一步输出 EOS。定义
\[
 s_{r,t}=p_r\Vert y_{r,1:t-1},\qquad h_{r,t}=h(s_{r,t}).
\]
h_{r,t} 只含预测 y_{r,t} 前的正确前缀。若一次 teacher-forcing 抽取多个位置，必须核因果 mask 和 offset；不能用已经读到待预测 token 的状态泄漏答案。

固定解码是完整分数上的确定性 greedy。严格正温度若只是统一缩放，不改 argmax，但 margin 单位必须注明。repetition penalty、grammar mask、禁止 token、采样和其他 processor 不在原始线性 head 合同内；使用它们时须对实际 processor 后分数重新建立条件。

最大生成步数至少 L_r，其他 stop string/外部停止条件不得在正确路径上提前触发。cache 初态合法；整个生成固定同一参数场代际，不能中途无说明换候选或路由。

## 2. 局部数值任务：复用已证结果

### 2.1 已知完整增量

非零锚点 h_i 的父编辑行分数 a_i=(W0)_J h_i+β_J，目标行分数 b_i，δ_i=b_i−a_i。原稿给出
\[
 U_i^*=\delta_i h_i^\top/\|h_i\|^2,\qquad
 E_i^*=\|\delta_i\|^2/(2\|h_i\|^2).
\]
所有可行解 U_i=U_i^*+N_i 满足 N_i h_i=0，且两部分 Frobenius 正交，故该解唯一最小范数。它不需要不同请求的 h_i 独立，也不识别历史权重。

h_i=0 时，无 bias 编辑不能改变该点分数；只有父 bias 已满足目标才可接受。把 bias 改成可编辑项是另一合同。

### 2.2 只给下一 token

若 y_i∈J，指定 Γ_i>0，全部父分数有限且已知，则先给一个明确可行的增量：
\[
 (\delta_i)_{y_i}
 =\max\{0,\Gamma_i+\max_{v\ne y_i}
 (z_{0,v}(h_i)-z_{0,y_i}(h_i))\},\quad
 (\delta_i)_j=0\ (j\ne y_i).
\]
配合 rank-one 式，目标对全部 v−1 个竞争者的实数 margin≥Γ_i。它证明存在，不声称允许 k 行同时变化时仍最小。

要取得该 k 行类的最小解，直接复用原稿的单 target 投影。O=V\J 非空时，取完整 outside 最大值 M_i=max_{v∈O}z_{0,v}(h_i)，求
\[
 \min_{z\ge M_i+\Gamma_i}
 \tfrac12(z-a_{i,y_i})^2+
 \tfrac12\sum_{j\in J\setminus\{y_i\}}(a_{i,j}+\Gamma_i-z)_+^2.
\]
严格递增导数的唯一根可用有限排序/active-set 均值取得，再与下限取 max；其余编辑行分数是 min(a_{i,j},z−Γ_i)，继而取得 δ_i、U_i^*。O 为空则删去该下限。这里引用已证结果，没有重新运行投影。

M_i 必须来自完整竞争词表。只有近似 native 父分数时，需要相应包围或后文误差门；不能把近似值当精确最优问题的输入。

若 y_i∉J，则存在性要求
\[
 z_{0,y_i}(h_i)-z_{0,v}(h_i)\ge\Gamma_i
 \quad(v\in O\setminus\{y_i\}).
\]
必要性来自 outside 分数不变；若成立且 h_i≠0，逐个压低编辑行可使其也低于目标 Γ_i，因此充分。当前固定 J={0,2502,4797} 不能无条件强制任意词表 token；扩大行集合须新版本绑定。

## 3. 有界分离支持

沿用 d=128、合法有限 F32 且 |h_l|≤256、S=65536，
\[
 Q(h)_l=\operatorname{RNE}(Sh_l)\in[-2^{24},2^{24}].
\]
非法 query 回父并记录，不能算目标成功。RNE 指精确 ties-to-even 整数量化。

直接可分离构造要求：去重后 N≤64 个非零合法锚点，c_i=Q(h_i) 两两不同。完全相同 hidden、score 语义和 target 的 occurrence 可合并并取更强 margin；仅 key 相同而 raw hidden 不同不得静默合并，见第 5 节。

可另给有限保护 key 集 P，要求 c_i∉P。d_i 是到其他 c_j 及 P 的最小平方距离。集合为空就取 R_i=0；否则
\[
 R_i=\min\{R_{\rm cap},\lfloor d_i/16\rfloor\},\qquad
 A_i=\{h\text{合法}:\|Q(h)-c_i\|^2\le R_i\}.
\]
R_cap 须符合真正选用的容器/执行器，codec 2^57 与 HIA 2^55 不混用。R=0 对本定理及正式 V2 合法；原固定 V1 的正半径门未因此改变。

对 i≠j，D=||c_i−c_j||²>0，R_i,R_j≤D/16，故 sqrt(R_i)+sqrt(R_j)≤sqrt(D)/2<sqrt(D)。实闭球及量化原像都不交。保护点距中心平方 D>0，而 R_i≤D/16<D，故在支持外。可用整数条件 D>R_i+R_j 且 (D−R_i−R_j)²>4R_iR_j 验分离，无需 sqrt；闭球命中用≤，早停拒绝用严格>。

定义 W(h)=W0+Σ_i 1_{A_i}(h)E_JU_i。每次最多选择一个 patch，支持外参数场恰为父值。R=0 仍覆盖一整个量化 key 的合法原像，不是只有一个 raw hidden；分离只保证路由唯一，不保证全支持 target、语义相似或总体保持。

## 4. 有限轨迹定理与 EOS 归纳

**定理 A。** 满足第 1 节的主体、解码与停止合同。每个 occurrence 的冻结路由在 h_{r,t} 选择某个 patch，或明确父路由。其完整分数满足
\[
 z_{y_{r,t}}(h_{r,t})-z_v(h_{r,t})
 \ge\Gamma_{r,t}>0\quad\forall v\ne y_{r,t}.
\]
则所有请求在确定性 greedy 下精确生成所给有限 continuation，并在最后 EOS 停止。

**证明。** 初始前缀是 p_r，故首步 hidden 正是定义中的 h_{r,1}。正 margin 使目标是唯一 argmax。假设前 t−1 个 token 已正确，则当前前缀恰为 s_{r,t}；固定 embedding、主体、位置/cache 语义和参数场使 hidden、路由、分数回到已给条件，下一 token 必为 y_{r,t}。对有限 t 归纳。前 L_r−1 步不提前停止，最后唯一 argmax 为 EOS，于是按同一规则终止。证毕。

**构造性推论。** 所需 h 均非零合法、目标在 J、去重后 key 两两不同且 N≤64，并已知完整父分数时，第 2–3 节给出精确实数的可行参数场。这是已知父模型加有限输入/答案的正面实现，不是由答案识别唯一历史全模型。

若支持固定且每 Cell 一个去重锚点，以 Σ_i α_i||U_i||²/2、α_i>0 为目标，逐点采用最小投影给该固定支持/常值 patch 类的唯一最优组。更换支持、metric、主体或允许任意函数场是另一优化问题；没有跨类全局唯一性结论。

Teacher-forcing 与递归的 hidden 一致是条件，不是因为文件名带 teacher 就成立。cache、batch shape、padding、随机层、精度或融合方式变化可能改变 F32 hidden/key；必须有逐字一致证据，或下文所需的误差与路由门。若真实生成到错误前缀，不能再用该时间编号的正确 teacher hidden 代替它继续声称成功。

有限正温度 softmax 采样也不由严格 argmax 得到概率 1 的轨迹：有限分数下其他合法词仍有正概率。本定理针对确定性 greedy；硬 mask、固定随机序列等另设合同。

## 5. 同 key 冲突：哪些是真不可行，哪些只是接口拒绝

### 5.1 不可行的精确条件

两个 occurrence 具有相同 raw hidden、同 bias、同一参数场代际及同一 score/解码规则，但要求不同严格 target a≠b，则同一输出向量必须同时满足 z_a−z_b>0 和 z_b−z_a>0，矛盾。相同完整 token 前缀/执行状态而要求分叉是这个条件的特例。引入 request ID 让路由区分它们会改变输入函数类，不能假装原 hidden-only 场已经解决。

### 5.2 相同量化 key 并不足以推出冲突

手算反例：取 h_+=2^-18 e1、h_−=−2^-18 e1，其 Q16 key 均为 0。父分数/bias 全零，同一 patch 的两个编辑行是 +2^18 e1^T 和 −2^18 e1^T，其他词行全零。在 h_+ 上 token 1 分数 1，token 2 分数 −1；在 h_− 上相反。两个目标都对 outside 零分数取得 margin 1。所有数有限，未运行任何 gate 或矩阵运算。

因此同 key 只让它们共享一个 patch；raw h 不同仍可分开。反过来，同 key 且 target 相同也不自动可行：只允许一个目标行修改、父分数全零、outside 保持零，在 ±2^-18 e1 都要求同一目标 margin>0，便需某个标量同时正且负。部署不得仅检查 target 一致就合并所有 raw hidden。

### 5.3 一般同 key 组的完整共同 margin 多面体

设组 G 的 occurrence a 共享 U∈R^{k×d}。对每个词 v，e_v^J 是其在 J 中的坐标向量，v∉J 时为零。令父分数 z0_a，目标 y_a，所需 margin Γ_a。逐个竞争者的约束是
\[
 ((e_{y_a}^J-e_v^J)^\top U h_a)
 \ge \Gamma_a+z_{0,a,v}-z_{0,a,y_a},\quad v\ne y_a.
\]
按行展开 U 后，这是 C vec_row(U)≥b，其中相应行是 (e_y^J−e_v^J)⊗h_a。可行性是这整个系统的可行性，不是 key 或 target 标签的简单判断。

精确 Farkas 条件：系统不可行，当且仅当存在 λ≥0，使 C^Tλ=0 且 b^Tλ>0。若 U 可行，乘 λ 立即矛盾；反向由闭多面锥 range(C)−R_+^m 对 b 的分离得到，分离向量必满足上述三条件。保留可核 witness 比把数值 solver 的失败等同数学无解更强。

若给的是完整编辑行增量矩阵 D_G 而非 margin，则记 H_G=[h_a]，共同等式 UH_G=D_G 可行当且仅当 ker(H_G)⊆ker(D_G)；最小范数解是 D_G H_G†。单锚点公式是其一列特例。伪逆/多 RHS 的实际成本和有限位宽失败必须另计，本稿没有执行它。

直接单锚点接口可按明确类型合同拒绝不同 raw h 的同 key 组，返回 KEY_GROUP_REQUIRES_COMMON_SOLUTION。它表示当前直接构造未覆盖，不是“所有参数场均不可行”。若改走共同组解，必须验证该组每个 occurrence 对全部词的门，之后才用定理 A。

## 6. 实数、F32 存储、原生算术的三层门

令某 occurrence 选择的精确完整 head 为 W_i^*=W0+E_JU_i。对可编辑的绝对权重只做一次 RNE32：
\[
 \bar W_i=\operatorname{Store}_{32}(W_i^*)=W_i^*+E_i.
\]
outside 行保持原父字节，故其 E_i 行为零。必须舍入绝对 P+U；分别舍入增量后再加父值，或先经 F64 近似组装，是不同管线，误差不能省略。overflow 直接拒绝。精确零的符号约定、subnormal 和 ties 均须固定。

在参考 hidden h_a 上，定义可精确计算的存储残差
\[
 e^{\rm store}_{a,j}=(E_i)_j h_a,\qquad
 \sigma_{a,j}\ge |e^{\rm store}_{a,j}|.
\]
triangle 包围 Σ_l |(E_i)_{jl}h_{a,l}| 可用，但不能把它误写成对原权重乘积总和取绝对值。F32 输入提升为精确 dyadic 后，这些值可以有理/整数验证，不需要模型反传。

如果真实递归 body 返回 \tilde h_a 且 ||\tilde h_a−h_a||≤ε_a，先独立保证它仍合法并选同一 Cell。精确量化至少给出
\[
 \|Q(\tilde h_a)-Q(h_a)\|
 \le S\|\tilde h_a-h_a\|+\sqrt d.
\]
对以 Q(h_a) 为中心的 Cell，Sε_a+sqrt(d)≤sqrt(R_i) 是一个保守充分路由条件；它不是必要条件，尤其 R=0 时应使用 exact key/分量量化区间判据，不能由该粗界错误拒绝已经逐字相同的 h。对组内一般位置还要加参考 key 到中心的距离。

令 ν_{a,j} 是已验证的 native head 算术误差界，包含实际 kernel、乘加顺序、bias 加法、精度转换和该批 shape，比较的是 stored head 的精确实数点积。则
\[
 |\hat z_{a,j}-z^*_{a,j}(h_a)|
 \le \sigma_{a,j}+\|\bar W_{i,j}\|\,\varepsilon_a+\nu_{a,j}
 =:\epsilon_{a,j}.
\]
如果参考与递归 hidden 逐字相同，ε_a=0。这里不能凭“用了 FP32”就给未经核验 Torch kernel 套一个 γ_d；TF32、FTZ/DAZ、溢出、不同全 head 图或其他处理都需明确合同。outside 的存储误差虽为零，其算术误差不自动为零。

因此保留原单位门 g_req=1 的充分条件是
\[
 z^*_{a,y_a}-z^*_{a,v}
 \ge 1+\epsilon_{a,y_a}+\epsilon_{a,v}\quad
 \forall v\ne y_a.
\]
若只要求严格 greedy，则要求理想 gap 严格大于对应误差和。若精确有符号存储残差已知、且 ε_a=0，可以用更紧门
\[
 z^*_{a,y_a}-z^*_{a,v}
 +e^{\rm store}_{a,y_a}-e^{\rm store}_{a,v}
 -\nu_{a,y_a}-\nu_{a,v}\ge1.
\]
等号 1 对 argmax 仍是严格正 gap，不需要把原验收门改小。若 margin 以正温度 τ 后分数定义，以上所有分数和误差必须统一除 τ；不能只缩目标或只缩误差。

**定理 B（机器转移）。** 若每个 occurrence 的路由、hidden 和全词表误差门满足上述条件，则把定理 A 的分数换成实际 native 分数后，同样的前缀归纳证明完整 greedy/EOS 轨迹。门未证明只返回 NOT_ESTABLISHED；它不自动说明机器必失败。直接真实递归也可作为有限实例验证，但此稿未运行它。

实数可行不意味着 F32 可行。例如单目标编辑行、h=2^-149、父及所有竞争分数为零、bias 固定时，实数可用权重 2^149 得单位 margin；任何有限 F32 权重绝对值小于 2^128，其精确点积绝对值小于 2^-21，不能达到单位 margin。这是表示范围阻断，不是最小范数公式错误。

## 7. 已知答案给了什么，没给什么

已知完整目标 token 串提供正确前缀列表，因此允许在已知父主体上取得对应 h，再做有限 head 编辑。这比“只给两个端点、不知道模型/系数/特征即可恢复全部权重”多出了具体的父模型、tokenizer、全竞争分数、路由和误差合同。

这里至少有三个不同索引：token 时间 t、一次前向内部的网络层深度 ℓ，以及原稿最小控制路径的编辑时间 s∈[0,T]。本稿对 t 做离散归纳；没有把每个 token 当作 FBSDE 的连续时间，也没有从控制能量最优推出未知漂移/扩散或历史 LLM 参数可识别。

不唯一性非常直接：每个非零单锚点等式有 k(d−1) 维零空间；margin 只给不等式，通常允许更多解；支持以外又没有轨迹约束。最小范数仅在既定参考、metric、支持和函数类中选一个代表。不同 prompt 在 teacher 路径上精确实现，不等于未见前缀、改写问题、总体分布或语义任务保持。

若 R=0，Cell 仍覆盖量化 bin；若 R>0，域内 margin 还需原稿给出的行差 Lipschitz/执行误差界。端点通过本身不证明整个球都输出该 token。异常/非法输入回父，也不能把“总有 fallback”称作目标实现。

## 8. 有限成本、N≤64 与实际编码范围

令 M=Σ_r L_r 是全部 teacher occurrence 数，N 是所需不同 Cell 数。M 有限不自动意味 N≤64；直接单锚点类需去重后 N≤64，超过上限即当前 roster 未覆盖。多个 occurrence 可以复用同一 Cell，但必须满足第 5 节的共同解条件。不得通过隐藏地覆盖旧 Cell 或改旧半径来冒称任意无限容量。

朴素可执行取得方式对每个正确前缀做一次冻结主体/完整 head 前向，共 M 次；总 token positions 是 Σ_{r,t}|s_{r,t}|，通常远大于 M。批量 teacher-forcing 或 cache 可减少某些工作，但其形状/数值等价性和实际费用必须另记。模型深度和全部父权重仍参与这些前向。构造后的真实递归验证另需最多 M 次完整前向，不算进“闭式解没有 BP”而消失。

设 V 大小为 v，算法的明确工作包含：

| 工作 | 规模与前提 |
|---|---|
| 获取 h 和完整父竞争分数 | 真正主体/head 前向，或来源已绑定的完整既有记录；不能只给 target 分数 |
| 完整竞争者最大值/接受门 | 每 occurrence 至少处理实际可影响的全部 v−1 个竞争者，或使用已验证的等价最大值压缩 |
| 单锚点最小解 | N 个 d 项范数、N·k·d 个 rank-one 坐标；投影另有每点 k−1 阈值排序 |
| 路由几何 | N(N−1)/2 对中心距离，及 N·|P| 保护距离，每距离 d 坐标；不能把该共享信息成本省略 |
| 存储与验收 | N·k·d 次绝对权重 RNE，有限溢出/位长门；所有 occurrence 的完整 margin 和储存/执行误差 |
| 推理 | 每 query 先验证 d 个域，再量化，最坏 N·d 个距离坐标；一次实际完整 v×d head，而非仅 k 行替代 |

固定 d=128、k=3、N≤64 时，展开 patch 最多 24576 个 F32 词，即 98304 B；V2 类型的紧凑中心/半径 body 为 32+520N，最多 33312 B。两者合计最多 131616 B，仍不含父模型、原始 full logits、身份/JSON、日志或网络封装。不能把字符数/inline 限额与二进制字节数混算。

原 192B 头加每 Cell 544B 的 factor 容器，N=64 时为 35008 B，但其 δ 字段是三个有限 F64。精确凸投影可能产生分母含 3 等非二进有理数，或者超出 F64 有效位；不能把任意精确 δ 自动塞进此旧 factor 合同并声称无损。只有 δ 本来恰为可表示 F64 且所有其他字段合格时才直接复用；否则须使用明确的展开绝对 F32 patch 路径并保留精确构造见证，或另立有理 factor 版本。把 δ 先四舍五入成 F64 是额外误差，必须重新进入 margin 门。

同样，codec 支持 N≤64/R0 不等于某个已运行 HIA 模块或 native 固定 12-Cell adapter 已接受可变 roster。数量、长度、状态码、索引、头部形状和所有源/代际须匹配真实 consumer 后才能派发。

有限算术也不等于无条件成功：即使有理输入的理论解存在，固定 bit/work/输出上限仍可能使实现拒绝。该状态应为 RESOURCE_NOT_ESTABLISHED，不是数学不可行；不自动加精度、扩 cap 或扫描新门槛。

## 9. 原 input/output 问题中已闭合和未闭合的部分

已闭合的条件性正面陈述是：已知固定父主体、合法完整目标 token 轨迹、非零分离特征和目标行覆盖时，可用有限个独立局部线性最小编辑构成实数参数场；完整机器误差/路由合同满足后，确定性 greedy 逐步实现精确 token 轨迹与 EOS。构造不需要对父模型做 backward，但需要真实特征、完整竞争分数、数值编码和执行验证。

未闭合或被明确限制的部分是：不可区分状态上的矛盾答案、目标不在可编辑行且 outside 竞争失败、零特征、roster 超限、共享 key 组没有共同解、数值/资源门未取得、teacher 与递归实现不一致，以及任意未约束输入的保持或泛化。这些不能靠“端点已知”一语消除，也不能反向解释为所有其他模型函数类都不可能。

算法输入、顺序、失败类型、原生接受门和可复核产物在 ALGORITHM_CONTRACT_SOURCE_ONLY_V1_ZH.md 中给出。它是新有限任务的可实现合同，不是已经运行的新模型实验或生产 Cell adoption。

