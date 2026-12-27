# 新 holdout 设计：原 E6 与固定三偏置候选

状态：只作设计，没有产生 seed、world、候选或 PMF，没有读取旧 TEST，没有运行模型、拟合、bootstrap 或置信区间。本文件不是科学执行批准，最终统计入口、资源、源和 seed 承诺必须另行冻结。

## 1. 主比较和 comparator

第一主比较是完整原 E6 对完整新候选。二者只有所选三个 Q 偏置保存字不同，第四 belief 字及其余参数不变。候选须在新 holdout 种子产生前固定，并通过本包完整 Actor 字节门及真实终态核验。R=1.0、所选 t 和前沿区间不得随 holdout 更改。

原 matched Direct/Adam 159 不是这个三偏置目标的等价基线。reference/old_lsq159_exact.py 和 old_lsq159_lazy_eval.py 保留的原源显示：continuation residual 使用 phi53，终止分数由 learned posterior/risk shift 的另一解码器构成；零 residual 也不必等于原 Actor。不能悄改 teacher、增加 law 信息或把旧选择当三偏置 backprop。

若有可直接适配完整 E6 的已冻结 147 或完整网络 Adam checkpoint，可作另一个预注册附加比较，按真实训练目标和预算报告。它不改变第一对 E6/candidate 的主定义。若另训练真正同三偏置、同 NDU 目标的 BP，须先固定 TRAIN-only 目标、步骤、学习率及预算，不用 holdout 选步骤。本设计不批准该训练。

## 2. 随机性、信息合同与两 law

保留原 current-at-due、fixed-deadline=6、公有特征和到期观测合同。模型不可看未来状态、teacher posterior、law-ID 或评测标签；law 只在 evaluator 内决定转移与终端条件分布。同一模型函数和 artifact/source/profile key 跨两 law 使用，不能把 law 变为新输入。

两 law 必须绑定原研究的 learned/independent 实现。实际打包前还须核原 generator、公有参数分布、IID/OOD 分层、时延/费用/失败模型和两 law 构造的完整源，当前这些待装配项未绑定。

新独立熵只在候选、源、协议及统计规则冻结之后产生，先存承诺/私有原件，再生成 world。禁止先看数据再选 seed、复用旧 TEST 缓存，或查询旧 TEST 决定样本数、半径、子群或 comparator。

样本数提案为1,024个独立 IID/OOD 对，即2,048个新 world；这是待根审设计值。若原 generator 的两个成员有耦合，独立单位是1,024个 pair，不能把2,048行或 PMF atoms 当独立样本。若最终采用独立分层采样，须在取熵前明确权重与重采样单位。冻结后不按结果追加样本、换 seed、删 OOD。

新随机数不保证与所有历史 world 字节唯一。随机重复不能依质量重抽；重复检测只允许预声明可读 TRAIN 身份或旧 seed 命名空间承诺，不能重新打开旧 TEST 观测。

## 3. 实际策略评价和成本

新 world 不复用这次1,386行 TRAIN 的 hidden、U4、threshold 或 action。每个 arm 由完整 Actor 在实际可达 causal states 执行。缓存 key 至少包含完整 artifact 字身份、源码/profile、公有 world 与原 state 规范字节。精确 fee 只服务收益/PMF，不改 Actor charges。跨 arm/law 复用须证明完整输入和模型相同，physical index 相同不够。

每个 world/law/arm 生成完整 terminal joint PMF (X,N)。两 arm×两 law×2,048 world 为8,192个新条件 PMF，这是计划数，不是执行记录。另加第三 arm 则12,288。实际完整 Actor 调用按 cache miss 单列，不能把 PMF 次数当 forward 次数。

holdout runner 与资源待准备。不能用原 TRAIN 平均正支持数保证新 world 的成本。应依据原 MAX_PHYSICAL/augmented 上限，冻结总 forward/DP/输出与内外 CPU/wall 限额；超限为 NOT_COMPLETED，保存部分成本，不按结果追加预算。优先 HeptaRuntime Colab/Kaggle；切换数值环境须先资格完整 Actor，不能把 ROG word gate 自动转成另一 BLAS 的等价证明。

## 4. Pooled CVaR 和配对报告

对每个 arm/law，先以相同 world 权重混合完整 terminal-loss PMF，再取损失 L=−X 的最差5% CVaR：

    F_pool = Σ_w weight_w F_w
    CVaR_.95(F_pool) = min_η [η + 20 E_F_pool (L−η)+]
    J_pool = E_F_pool X − (1/4) CVaR_.95(F_pool) − (1/100) E_F_pool N。

mean 与 calls 可按权重线性平均；CVaR 不可以平均 per-world CVaR，也不能平均 IID/OOD 各自 CVaR 充当 pooled。尾部跨世界排序及分位点质量必须从实际 pooled PMF 求得。

同一新 world、同一 law 下 E6/candidate 共用环境分布，报告成对差。两 law pooled 为主；IID/OOD 是预声明分层诊断，不能见结果再挑一层。保存每个 world 两 arm 的完整 PMF、精确指标与 artifact 身份，不把环境 atoms 当作新增独立样本。

研究 gate 提案：对两 law 分别要求 pooled mean 不降、CVaR 不增、calls 不增且 J 严格增加；并同时报告原绝对预算门与相对 E6 门，不能混同。若只过 J 而 risk 变差，就如实报告权衡，不称 Pareto。结果始终不自动产生生产采纳。

## 5. 不确定性和不再调参

配对 bootstrap 必须在 world（若有 IID/OOD 耦合则 pair block）上共用重采样索引，所有 arm 和两 law 同步取样。每个 replicate 重新按新出现次数 pool 完整 PMF 并重算 CVaR/J；禁止直接重采样或平均 per-world CVaR。建议预声明9,999个 replicate，bootstrap seed 也在首次查看结果前固定。两 law×4项主比较共8项，报告预声明 Bonferroni 单侧分位边界及零方差/恒同策略分支。

这种 bootstrap 是有限样本近似不确定性，不能称分布无关的精确通过证明。正式统计源冻结时，须同时选择并证明一个有限样本保守界或明确仅作 research nominal gate。一个可审查保守备选是固定η网格上的有界均值同时界：对各 arm/law 的 hinge 期望和成对 mean/calls 建界，再用 CVaR 变分式转为风险界。网格上方相邻点的 F(η) 增量最多为网格间距，因此 lower bound 须扣该间距；不能无扣量把有限网格最小值当连续下界。若采用经验 Bernstein，必须逐项核其范围、独立单位和 union 数，不挪用旧实验的比较数/对数常数。

这些统计实现、固定网格/置信预算及最终资源目前尚未冻结；因此本设计本身不允许采样。保守界若无力判别就报告 INCONCLUSIVE，不用 bootstrap 替它冒称严格证书。看到结果后不能换CI、改均值/尾部权重、删 arm 或追加样本。若两 artifact 完全相同，直接记录策略恒同、真实配对差为零；不再为追求严格正改进重复采样。

## 6. 采样前仍须闭合的事项

须依次完成：固定候选字与完整 Actor gate；原两 law/generator/信息合同源身份；真实完整策略评价和 pooled PMF 入口；统计算法和单位/权重/多重性证明；固定资源与异常终态合同；根审批；最后才产生新的私有 seed 和 world。旧 TRAIN 上选择、当前机器核对、未来 holdout 推断三类成本与证据分别记录。旧 Direct/Adam 只能按其真实已冻结合同单列，不重开已曝光 TEST 作为本轮选择输入。

