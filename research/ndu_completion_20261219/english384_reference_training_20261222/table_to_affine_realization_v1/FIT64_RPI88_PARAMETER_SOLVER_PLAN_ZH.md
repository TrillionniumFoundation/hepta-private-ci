# Rπ88：原共享 affine/Q24 头的最小参数求解方案

状态：纯数学与实现设计；0 Git/H/solver/fit/模型或 head 执行。前件来自 Root 对实际 risk-v2 的完整验收：normal commit 2a463c208782b4349ec41cdea6af1364379427b2，48 类 3602 检查；目标 π 的 485 节点 witness 包含 88 个 choice，32 个初始 choice 选 9 RefineLeft＋23 RefineRight，后续 56 个 choice 选 50 EmitPair＋6 Abstain；64 个世界各到一次终端，风险质量 (10,11)。本文没有独立重新读取或重跑这些实际原件。

目标是在原 800-Q24、4 个 native slots、原 C、3RNE＋clip＋任何最高分 tie→3 下找到可验证的参数。已经返回的 π 不再优化或重新查询。默认只要求匹配它自己的可达域 Rπ，240 个完整桶中未访问的默认补全不作拟合标签。

## 1. 所需数据与一次结构核对

必需数据是每个可达 choice 的原 x_q24[800]、legal[4]、π 的目标 native slot、与原 graph gid / selected_policy 的审计连接，以及原 artifact pins。按准确 800＋mask key 去重，得到 K≤88。保留 occurrence→key 映射以证明所有 88 个 choice 均覆盖；world IDs、support、labels 和 teacher values 不进入模型输入。

还需要原 C/导出/选择器 source 身份和目标 π 已接受的风险、EP11 区间，用于成功后的路径等价转移。旧模型权重只可作为可选 warm start；不需要新 encoder、task head、teacher、label、rollout 或 flow。

原 controls 的第 13 个零起始坐标是 len(history)/2，即全输入 x[781]。先核：32 个初始 choice 的此项为 0，56 个后续 choice 的此项为 Q/2；原目标 slots 分别在 {1,2} 与 {0,3}。这是对现有数据的结构检查，不添加特征。若实际值不满足，就使用第 5 节的一般四列方案，不能改写数据以迁就构造。

注意：可达的 slot0 在此 π 中全部是后续 EmitPair；初始 slot0 才是 charged_compiled_LR。本方案只拟合 slot，动作名由所在原 graph node 决定，不能把这些 50 个 EmitPair 当成 charged LR。

## 2. 利用实际相位结构：只求两个独立二分类仿射函数

令 Q=2^24，G=1/64，h=2x[781]/Q，q(x)=G(1−2h)=G−4Gx[781]/Q。取两个普通 800 维仿射函数 g_R、g_E，装配原四列：

f_1=q+g_R，f_2=q−g_R；
f_0=−q+g_E，f_3=−q−g_E。

这仍是原一套 800×4 系数加四个 bias；reader、输入、legal mask、费用和服务时间均没有增加。两个问题的训练标签分别是：初始 Left 为 g_R 正、Right 为负；后续 Emit 为 g_E 正、Abstain 先取负作为连续充分路线。相位另一组分数用原 history 坐标平移压低。

为了严格承接定点结构，先把两个 g 的系数量化成整数，再用整数装配四列，最后令实际 F64 权重等于这些整数除以 Q。这样实际导出保留相同整数，不依赖浮点加 gate 后再舍入的巧合。

q 的唯一非零 control code 是 x[781] 对应项 −1048576，bias code 为 262144。在初始/后续两类输入上，gate code 恰为 +262144 / −262144，均为偶整数。RNE 对偶整数平移恰可交换，且 RNE 是奇函数。因此原两个 head RNE 与 control RNE 逐项给出：

m_1=q_code+S_R，m_2=q_code−S_R；
m_0=−q_code+S_E，m_3=−q_code−S_E，

其中 S_R、S_E 分别是原三次 RNE 算出的两个 g 的整数分数。这里没有把三次 RNE 合并为一次。

若所有 Rπ key 上 |S_R|,|S_E|≤262144，则全部四列 m 在 ±524288 内，原 clip 范围 ±1048576 不会激活；正确相位的最大值至少 262144，另一相位最大值至多 0。故真实 selector 的必要充分符号条件（在这些幅度前件下）为：

- 初始 Left：S_R≥1；初始 Right：S_R≤−1。
- 后续 Emit：S_E≥1；后续 Abstain：S_E≤0。

S_E=0 时 action0/3 处于最高分并列，原规则返回 3，合法实现 Abstain；不必强制它为唯一最高。初始 S_R=0 会令 1/2 最高分并列而返回 3，所以不能接受。

## 3. 原 C 的精确剩余预算与连续充分条件

原 C 乘 Q 后，各列 head L2 半径为 2097120，control L1 半径 8388480，bias 半径 2097120。gate 的 control 只有一个坐标，绝对值 1048576；bias 绝对值 262144。对一个 control 向量 u 和这个单坐标 v，

max(||u+v||_1,||u−v||_1)=||u||_1+1048576。

故每个 g 的以下整数条件恰能保证装配的成对列处于原 C：

两侧 head 各 Σp_j²≤2097120²；
control Σ|p_j|≤7339904；
|biascode|≤1834976。

这些是所选对称＋固定 gate 子族的约束；没有用较松的 typed head L1≤3Q 替换原训练 C。该子族失败也不排除原更一般的四列实现。

可直接用已有 L2/L1/bias 投影函数生成连续 proposal。为保证逐系数 RNE 后仍在上述整数域，采用以下充分的向内余量：

- 每侧 384 维 head 半径 (2097120−10)/Q；
- control L1 半径 (7339904−16)/Q；
- bias box ±(1834976−1/2)/Q。

证明：384 个半 tick 量化误差的 L2 范数小于 10 code，32 个半 tick 的 L1 总和不超过 16 code，bias 不超过半 tick。最后仍对装配四列作原 C 的完整精确检查。

原每个仿射函数到其三个 RNE 分数的通用归一化误差 ε≤402/Q。取 δ=403/Q、B=G−402/Q。每个 g 在全部 K 个可达桶施加 |g(x)|≤B；在其负责的相位标签上施加 y_k g(x_k)≥δ，y∈{−1,+1}。则 |S|≤GQ，且正标签 S≥1、负标签 S≤−1，足够满足第 2 节的原 native 条件。Abstain 的负 margin 是充分分支，实际 S=0 的更宽可行解留给最终整数核。

两个问题各 801 个参数，共 1602 个；每个 g 有 2K 个幅度不等式，再加其负责的标签行。总线性不等式不超过 4K+32+56≤440。它们独立求解，可以共享同一输入矩阵和既有数值/投影实现。

## 4. 最小的有界连续求解与停止条件

优先目标是获得一个实现 π 的参数 witness，不是证明参数空间的最优 loss。一次现成线性最小二乘/右逆计算可作初始 proposal；浮点 rank 判定或拟合残差不能代替最后的准确动作证书。若不用该起点，可以从零开始，复用已有投影原语求上述两套凸可行条件。

一条明确的 proposal 目标是给条件再留 δ 的余量。对每个 g 定义：

H_g =
  (1/2)Σ_{本相位标签 k}[2δ−y_k g(x_k)]_+²
 + (1/2)Σ_{全部 K}[g(x_k)−(B−δ)]_+²
 + (1/2)Σ_{全部 K}[−g(x_k)−(B−δ)]_+²。

原 inward 投影用于上述稍紧的 head/control/bias proposal 域。每步前向、后向和投影均计量；调用前固定有限 proposal 帽，不根据失败无限追加次数。可以按验证后较小 H 或较大最小约束余量保留可行 incumbent。

直接停止条件是：一个实际 F64 proposal 经精确 dyadic 检查，满足第 3 节全部 norm、幅度和标签不等式。更简单的充分数值门槛为 H_R+H_E≤δ²/2；因为任一约束 deficit≤δ，便得到原所需标签 margin δ 和幅度 B。它不是必要条件；即使 H 门槛没过，直接不等式检查或最终 native 核仍可能成功。

梯度 Lipschitz 常数可用每个问题的有理 trace 上界：
L_g=Σ_{全部 K}||z_k||²＋Σ_{本相位标签 k}||z_k||²，z=(x/Q,1)。
两侧幅度 hinge 在 B−δ>0 时不可能同时激活，故此界有效。两问题合并为块对角时取 max(L_R,L_E)。通用矩阵行平方和 2Σ全部||z||²＋Σ标签||z||² 也合法但更松。

这些界能定义步长，不能把实际 F64 inward projection 冒成精确实投影并直接宣称固定 200 步收敛。每步 proposal 的作用是找 witness；最终精确不等式和原 native 结果负责判定。原 fit_matrix 全函数有固定 320×800×4 的前件，不能谎称不改该函数即可接 88×800×2；可复用的是已验证的 projection / quantization / native reader 原语。

两函数共用前向和反向矩阵时，每步主要 affine 乘项至多 4K×801≤281952，另记投影、精确检查等算术；这不是本稿的执行计数，也不是完整 CPU/内存上界。

完成或达到 proposal 帽时，将两个 g 的实际系数按原 RNE 量化，整数装配四列，令实际 F64 θ=p/Q。检查原 C 和导出 bounds，再调用原导出及 quantization certificate。对全部 K 个目标 key 调原 critic_projections/critic_scores，保留真实 scores_q32、top、selected。匹配成功才继承 π 的风险、费用和 EP11。

K≤88 时，一次复核至多 704 个原 critic head、1081344 projection_multiplies、11264 control_multiplies。即使训练只拟合两个 g，原四列 reader 仍按原八个 head 执行，不能把离线参数化缩减误当在线服务费用下降。

若连续充分证书全部通过而原 native 不匹配，第 2/3 节与原 source 已给出矛盾：应停止查输入、量化、装配或源码接合，不能称普通优化失败。若连续门槛未过而 native 恰好全匹配，仍可直接接受动作等价 witness；最终 selector 比充分 margin 更宽。

## 5. 一般四列 fallback，保留原 target3 的宽可行域

第 2 节结构或受限连续 proposal 不成功时，可直接用原四列连续模型，不改数据或网络。取 η=805/Q、γ=2η。每个目标 a 与其他合法 b 用三条线性条件：

f_a−f_b≥γ，f_a≥−1/16+γ，f_b≤1/16−γ。

原 C 内的 H_γ=(1/2)Σ[d_γ−Bθ]_+² 可复用已封理论的原投影方案。直接达到 η 的三条条件即是充分 witness；H_γ≤η²/2 是另一充分停止条件。K≤88 时最多 264 对比较、792 条不等式，3204 个参数。输出精确 required_margin，不能把 γ 系统无解写成 η 系统无解。

target3 以 unique3 参与连续 margin 仍只是充分路线。最后必须按真正的 any-top-tie→3 复核，包括两个非3动作在正上饱和后并列最高而返回3。连续失败也可能来自附加的 unique3 要求，不是整个原 native 家族的失败。

无界 affine 有理 Farkas 证书只排除理想唯一分离；C 支持函数 dual 只排除指定 C＋margin 系统。已封三点 1-tick 反例说明，不能把前者升级成含三次 RNE 的 native 不可实现。数值 solver 失败或停帽同样不构成任何一种排除证书。

## 6. 连续未成功时的有界离散修正

连续 margin 失败后仍有两类可实现性未被排除：target3 依靠真正的最高分并列，以及三次 RNE 在很小间隔上改变理想 affine 的排序。修正必须作用于原整数 coefficient codes，并按原 reader 重算结果。

最小局部方案从一个已验证的整数 seed 开始，事先限定可动坐标、每坐标整数半径、访问状态数和保留候选数。可以先在两个 g 的结构子域修复，再在需要时放开原四列；阶段范围必须写入结果。单 coordinate ±1 code 可作为最小动作，但穷尽这一邻域不证明全部原参数域无解。

缓存每个 (key, action, left/right/control) 的整数 dot numerator。单 coefficient 改变 Δp 时，相关 numerator 精确增加 Δp×x_j；bias 改变 Δq 时 control numerator 增加 Δq×Q。随后重新调用原 RNE、相加、clip、legal max 和 tie3，对全部 K 个目标桶检查。

特别不能把 biascode 加1简化成 mixed 加1。ties-to-even 在 halfway 处不对奇整数平移等变，例如 RNE(1/2)=0，但 RNE(3/2)=2。第 2 节 gate 因为始终是偶整数平移才允许精确拆分。

每个候选的 norm/导出 bounds 都用整数验证。原完整网格子域 θ=p/Q 的界为：每侧 Σp²≤2097120²、control Σ|p|≤8388480、|bias|≤2097120。该条件保证实际 F64 参数可精确表示、导出整数保持不变，并在原 C 内。它只是完整 F64 导出族的一个充分子域：合法 F64 θ∈C 的舍入像 p/Q 可能略超出 C。因此不能以这项保守网格搜索失败排除完整原 native 家族。

局部修正可按“未匹配 key 数＋确定性次级指标”保留实际最好的可行参数。所有原来已匹配的可达 key 也必须重查；不能只修一个难点而漏掉新的失败。对 target3 直接用 actual selector 检查，不能要求其列最大，也不能只检查 clip 前两个 m 相等，因为上饱和造成的不同 m 同样会产生最高分 tie。

局部增量算术仅帮助搜索，最终成功参数仍须调用原 reader 在完整 Rπ 上独立复核一次，以发现缓存更新或装配错误。它不产生新 teacher/encoder/rollout/flow；每个候选检查、整数乘项、缓存更新和最终 head 调用分别计量。

如果一个具体导出已经通过原 C＋native 匹配，即使它不落在上述保守 p/Q∈C 的局部搜索起始域，也不应被丢弃：原 F64 θ 和其导出本来就是有效 witness。局部搜索域的便利限制不覆盖成功见证的定义。

## 7. 结果状态、停止与明确未决

- native_match：实际 F64／导出／原 C／全部 Rπ 输入和 selector 已核。逐 world 首次分歧归纳转移原 π 的风险、费用和 EP11；读取该 target 的已有区间，不重新求 oracle。
- continuous_sufficient_point：有直接原 margin 或所选结构条件的精确证书，但原 native 验证还没完成；不可提前称模型已实现。
- bounded_unknown：proposal 帽、局部状态帽或数值停滞，尚无匹配参数。保留最佳实际可行点、所有未匹配 keys、证书/数值状态和精确搜索范围；不输出“不可实现”。
- restricted_continuous_infeasible：有有效 dual，仅排除标出的连续域、gate 子族、required margin 或 unique3 分支；不能升格成原完整 native 无解。
- native_subset_impossibility_certificate：如已封左右 packet 矩形证书在真实 Rπ 四点上被逐字验证，才直接排除该目标在原 native 的实现。必须含真实坐标、同 controls/mask 和目标的检查。
- implementation_contradiction：充分证书已过但 original native 失配，或原 source/input/导出不一致。停止并定位具体矛盾，不把它伪装成优化难度。

只有覆盖原完整导出前像、量化、clip/tie 与 C 的真正排除证明，才可一般地称原 native 无解；一个有界局部/受限整数问题的 UNSAT 证明也只能覆盖其显式范围。

建议每次调用明确记录 max_proposals、max_native_verifications、max_local_states、candidate storage cap 及原算术 meter；本稿不编造一个能保证成功的固定步数。碰到 cap 后返回事实状态，由现有研究主线决定下一个有限可检验动作，不把未知改写成已闭合。

本步骤只把已验风险可行、正 NDU 的表编译为原参数策略。四个输出在这里用于原 argmax/tie 选择，不额外声称它们是校准的 Q 值；所有 episode utility 仍来自原 graph/flow/terminal assessment。若模型同时在别处使用这些分数进行额外状态更新，必须依原 source 查明这种接合，不能凭动作标签忽略它；当前已接受的该 profile 由原 selector 选 slot。

最小需要的新计算是 proposal、参数整数装配和原 native 复核；不需要重新运行已完成的 constrained oracle。当前本文本实际调用计数：Git/H/solver/fit/native head/encoder/rollout/flow/exp 均为 0。
