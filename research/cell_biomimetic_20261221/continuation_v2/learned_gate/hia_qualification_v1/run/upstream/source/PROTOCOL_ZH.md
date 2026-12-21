# 可学习 WRITE / RESET / HOLD：预执行冻结协议 v1

本实验只检验：在固定的四维含噪可观察信号上，小型监督门控的识别错误如何传到两个持久寄存器。它不检验通用语义理解、不提供 RSI 证据，也不证明任务外泛化。

本目录的早期两份最小草稿保留在 draft_history/。完整源码与协议经静态审阅后才生成 FROZEN_SOURCE.json；主代理审阅并批准该确切哈希后才可生成训练/确认数据。当前协议不是运行结果。

## 1. 唯一主比较与独立单位

主候选 learned_q24，对照 fixed_centroid。对每个 seed，在 N=512 时，先对 first/latest 两槽及 hold_suffix_iid/hold_suffix_shared 两条件等权平均 NMSE，再求 learned−fixed 差。所有64个 episode进入主结果。报告8个配对差、均值、样本标准差（ddof=1）、最小/最大值及负差 seed 数；不设事后通过线、不从条件中挑胜者。

训练 seeds 为2026122151–2026122158，确认 seeds 为2026122171–2026122178，按下标一一配对。统计单位是8个训练头/确认生成器配对，episode、条件、两个槽和重复前缀不是新的独立训练重复。所有 mixed、噪声迁移及短前缀结果完整列为预先指定的次要结果。

NMSE固定以 payload总体方差2049/6144归一，不能改为经验或目标方差。payload是独立均匀整数[-2048,2048]除2048；整数码方差为1398784。无效寄存器数值输出0，同时单独报告present误差。相同payload数值可能碰撞，因此 cue 身份保留率由写入事件ID判断。

## 2. 观察、监督及确认划分

真实事件 e∈{HOLD=0, WRITE=1, RESET=2} 是合成环境内部变量。标签只在离线监督拟合与评估端可见。部署决策接口为 predict(obs_q24[... ,4], frozen_head)，没有payload、时间、MEM内容、历史、事件真值或目标记忆。

四维未量化观测为 o=A μ_e+n v+ε，其中：

- μ_H=(-.75,-.75)，μ_W=(.75,-.75)，μ_R=(-.75,.75)。
- A四行是(1,0),(0,1),(.5,-.5),(.5,.5)。
- v=(1,1,-1,-1)。
- 常规n∼U[-.5,.5]，四个ε分量独立U[-.5,.5]。
- 测量先最近Q24、ties-to-even，不裁剪；所有可比策略收到相同测量。
- 每个观测通道都是类信号与噪声混合，不直接复制oracle事件标志。

每头1536个训练观测，三类各512。训练集均值/标准差标准化，只做一次one-hot平方损失ridge拟合（α=.001，偏置不罚），随后折回原观测坐标。3×4权重+3偏置，共15个训练参数；不调参、不在线更新、不使用确认数据选阈值。

每个确认条件64个512事件episode；32/128/512是同一序列的嵌套前缀。N包含index0的真实WRITE，策略必须识别它，绝不强制初始化写入。hold_suffix后N−1步均是真HOLD；mixed后续概率H=.70、W=.25、R=.05。noise_shift沿用mixed事件律，将n范围变为[-1,1]、ε变为[-.75,.75]。

iid每事件重新抽n；shared整段episode共用一个n，而ε仍逐事件独立。各条件配对payload、传感器基础抽样及适用的事件抽样。shared使用同一基础n矩阵的首列。训练与确认流采用独立、明确的SeedSequence分支。一次传入整个数组只是批处理：每一行评分独立，没有测试集重标准化或未来信息。

首次正确识别WRITE的子组仅为诊断，每策略分别给分母；空组为NA。shared中该选择会按识别概率重加权潜变量。不能跨不同子组声称保持优势，也不能把合并confusion rate代入iid保持公式。

## 3. 预先固定七个候选

| ID | 决策与信息 |
|---|---|
| learned_float | 冻结头，按四次明确binary64乘加求分 |
| learned_q24 | 同一头最近Q24；精确整数影子，主候选 |
| learned_margin_hold_q24 | 同上；top-two间隔≤1/8则HOLD，固定次要启发式 |
| fixed_centroid | 相同四维测量，但已知生成器名义centroid；必须披露此先验 |
| always_hold | 固定HOLD |
| history2_no_gate | 每事件无门移入两个payload槽，first读前一个、latest读当前；没有保护初始cue |
| oracle_gate | 评估端真实事件上界，明确具有特权 |

history2是容量相同的固定机制对照，不声称它是最强可能历史学习器。固定centroid不需要拟合，但利用已知生成器几何。三种learned策略共用一次拟合和浮点/整数评分，因此实际总账与各策略独立部署成本必须分开。

## 4. 两寄存器语义与实际HIA边界

first和latest是两份独立实例，不能把一个width2 checkpoint中的两个槽当作可独立RESET的实例。

- 选中WRITE：first仅在空时写；latest先RESET再WRITE当前payload。
- 选中RESET：清空两实例及present标志。
- 选中HOLD：保持。
- 评估目标按真实事件定义为最近真实RESET之后的第一/最近一次真实WRITE；没有则无效。
- update_pair仅收到已选action、payload、当前值与present；审计事件ID不反馈任何决策或转移。

本次只有Python/NumPy参考实现，actual native_calls=0。现有HIA first-write-once与latest RESET→WRITE的区别逐项计入投影，不声称本次完成了原生资格。

未来两个width1 checkpoint共136B（其中128B header），单调用workspace68B、output88B，串行checkpoint+workspace+output共292B；owner额外身份/guard/传输成本另计。默认可直接构造空checkpoint，不自动算两次native RESET；可选初始化RESET单独列出。投影的每个WRITE可能展开first WRITE及latest RESET+WRITE，查询是两个READ。每个输入事件与查询的owner settlement，以及work=settlement+2×native_microcommands，均标为所声明未来wrapper的逻辑投影。

## 5. 冻结头、量化与margin推导

令Q=2^24，测量x=xq/Q；理想分数s_i=b_i+Σw_ij x_j，其中b,w解释为保存binary64的精确有理值。系数最近偶数Q24；严格先累加 A_i=bq_i Q+Σwq_ij xq_j，最后仅一次 toward-zero(A_i/Q)。禁止逐乘积截断、half-up或饱和。

每行系数量化加最终除法的误差上界为：

E_Q=(1+||x||_1)/(2Q)+1/Q=(Σ|xq_j|+3Q)/(2Q²)。

实际float64不是理想实数。本实现明确依次执行四次乘法和四次加法；单独使用γ8=8u/(1−8u), u=2^-53，给出 E_F,i≤γ8(|b_i|+Σ|w_ij x_j|)。代码将非负求和、预算与比较向外舍入。

若float赢家为k，必须对全部j≠k验证向下舍入的score差，严格大于向上舍入的(E_Q,k+E_F,k+E_Q,j+E_F,j)。只看第二名自己的误差预算不够。通过该条件只保证理想/实际float/Q24赢家一致，不保证事件分类正确。

numeric guard检查finite、binary64 mantissa及非零系数≥2^-900；这些系数在2^-952格上，与Q24输入的精确积/消去后非零和在2^-976格，仍为normal。硬件round-to-nearest/no FTZ环境是声明的执行假设，没有用一个布尔字段冒充完整硬件认证。

冻结头入口检查维度、finite与Q24系数必须等于保存浮点系数的最近偶数舍入。整数运算先验证保守int64中间值界。输入在cast之前校验整数dtype和范围，禁止静默截断/绕回。

另保存精确有理L1、L2平方及类别差向量范数。理想类别对的扰动界为L1_pair×||δx||∞；本实验没有据此声称真实噪声可忽略或分布迁移受保证。

现有native_head接口3个action需要5行（多value、uncertainty两行）；本次只训练3个action行。未来若适配需显式零辅助行、阈值与owner动作规则，属于新资格步骤。记录实际feature/weight/bias/output范围与±8Q24限制；不因超界裁剪或事后重训。

## 6. 原始证据与独立验证

全部输入、标签、选中动作、cue事件ID、Q24间隔、证书标记均保留。每块8episode×512事件，384块。value和valid由已存payload及provenance严格无损编码：生产时先round-trip对齐，再记录原value的canonical little-endian i16字节SHA与valid的u8字节SHA。校验器独立恢复并核哈希。若编码不成立，先落完整原始失败块及收据再停止，不丢弃失败样本。

编码后每事件63B，科学字段未压缩总量99,090,432B，单块258,048B加少量容器头；每文件要求<480000B。恢复输出不是重新训练或重新生成数据。

verify_math使用Python bigint重新求Q24与精确IEEE理想分数，另以事件索引/RESET区间恢复记忆，不调用producer转移。verify_metrics重算全部指标和逻辑成本字段；verify_saved核source/evidence manifest、384条唯一raw路径、8×512元数据、字节还原、normal equations及唯一主比较。它不导入生产模块，不调用随机生成器，不重新拟合。

## 7. 成本与解释限制

每个候选的两数值槽、present、15个门控参数或已知常数、dot products、写入、清空、读取、未来ABI头分别报告。训练设计Gram25个长度1536的dot、cross15个dot及5×5三RHS solve分列，不能把相同fit次数称为相同计算。

实际共享总账计float/Q24/centroid评分各一次；Q24 bias scale及每family重建centroid的39乘21加分开记录。未完整展开的RNG、solver、数组地址/掩码、诊断和编码开销列明，并报告实际阶段wall/process CPU与全进程RSS高水位。

pair参考代码有实际10B/episode在线值+flag数组；history2参考实现直接向量化生成轨迹，它的10B在线shift状态属于投影。审计ID与完整trace/计数器数组另计。不能把两实现的NumPy墙钟直接解释为HIA部署速度或等计算比较。

任何负结果、误拒、错误写/清除、量化分歧和低margin都留在全量结果。这个有限研究最多闭合“外生oracle门控已替换成特定可观察信号上的学习门控并测得其失效成本”的机制缺口；不能闭合通用记忆、开放世界感知或RSI。
