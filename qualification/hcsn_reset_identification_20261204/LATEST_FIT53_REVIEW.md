# 当前 fit53 证据复核：物理识别、策略改进与全网信用分配

日期：2026-12-04（美东）。这是对三个固定 PR 头的只读源码与留存结果审查。没有训练、运行新的模型或 owner、读取新 blind256 结果、改变生产指针，也没有修改本轮已封存的数值研究。

## 1. 本次应当怎样修正“还差什么”

**不能再把“实际训练模型上尚无有限目标的直接编辑正例”列为 blocker。** #8030 已在实际 fit53 权重上，用一次 LP 产生可回读的 Q 参数修改，并通过原 TRAIN64 全状态的固定线性目标资格。相反，**“物理动力学变得更接近参考就会自动改善旧策略”已有明确反例**：#8028 的 reference/reference 替换降低了平均根价值。#8025 进一步把一个失败方向变成了可证明的表示限制：固定 encoder 和 Belief 时，当前原生域内的 147 个 Q 参数不能同时实现整个状态最优动作表。[1][2][4]

这些结论相容。完整最优表、有限域安全改进、未知总体上的有效学习是三种不同要求。直接编辑的局部正例已经存在；全网免 BP、外部任务信用分配及泛化仍未由它关闭。

### 固定版本

| PR | 本次固定 head SHA | 主要证据 |
|---|---|---|
| #8025 | `4d8323a625981a2a98e6caaaede72804f2c52e37` | Q-only 全状态最优表不可实现；单独 forced-root 尝试无结论 |
| #8028 | `57655b024867fc861f0d7d82a2d930265c5e69ee` | 四个 ACTIVE×RESET 原始参数干预，网络完全冻结 |
| #8030 | `ee3bbfb8030c655e97945fc161b6e4c90ec79b07` | safe-action Q 编译、原生资格、有限梯度对照与目标范围反例 |

这三个 PR 在读取时均为开放的 draft；本报告依赖上述 commit，而非可移动分支名。

### 实际输入已独立确认，不能继续误报为“模型源码拿不到”

本次从 #8028 固定 head 下载并解压原始模型和 reference，分别得到：

- 实际训练最终模型：384,440 字节，SHA256 `608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937`。
- 固定环境 reference：435,016 字节，SHA256 `776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7`。
- 完整紧凑原生 factorial 结果：1,756,658 字节，SHA256 `0f868a73df7a6e84f8217b5cbd8d352ce2fb5ac1bba3f2a9b8c8ebf91b42734d`。

实际 JSON 的神经网络为 85→48→4，共 4,324 个数值参数字；其声明总参数数为 4,332，另含 8 个物理 raw 参数。状态坐标数为 33，即 31 个 active 状态加 2 个 refractory 状态。本次另读的 22 份文本、源码、定理与结果文件均与 GitHub 返回的 Git blob SHA1 逐字匹配。原始模型与 reference 已有完整 source/input 归档；大型历史请求/响应流另在其既定 SHA 清单绑定的位置留存。本次没有重跑这些完整图或把读报告等同于重新完成原生资格。[1][2][3][8]

**“参考”也不等于生物或市场真值。** 实际 reference 自述为有限历史合成 CTMC 表加原 TRAIN 校准 decoder；其 C 来自 64 个校准 packet 的平滑计数，明确不声称未知总体 decoder 或市场 law 已认证。前序 fit53 的 31+2 检查点参照差异不能称为生物真记录。模型字节真实可回读，与环境具有外部真实性，是两个问题。[3]

## 2. #8028：动力学更接近参考，不保证冻结策略更好

### 本次核对到的实验对象

四个干预先替换 8 个 raw 参数中的 active 前四项、reset 后四项，再用同一个编译器生成物理量、G 和 T。所有 4,324 个神经参数字保持不变，评价环境始终是独立的固定 reference。不是把更有利的候选自己的模型拿来给自己评分。[1][2]

fit53 的两个 refractory CTMC 行以恢复率 γ 离开，按离散截断 Gaussian 分布回到 31 个 active 格点。这是指数等待的有限 CTMC 模型。它与我们本轮“原价非线性漂移、单吸收壁、确定性 h、三点未知混合权重”的实验不同。固定核混合辨识原理可以进一步适配，但本轮不能被描述为已经对原 fit53 的 Gaussian reset 均值、宽度和 γ 做了直接拟合；这些 raw 参数联合变化也不自动保留关于 w 的线性凸结构。[2]

### 完整 TRAIN64 的结果

每个 arm 覆盖同样的 64 个公开 TRAIN schedule 和 29,215 个完整因果 State。下表由归档的原生结果字段直接核对，区间是固定有限 law 下的数值外包络，不是总体统计置信区间。[1]

| ACTIVE / RESET | 均匀根价值变化，约数 | 改变动作数 | 已证负状态 | 未判定状态 |
|---|---:|---:|---:|---:|
| learned / learned，统一重生成 | 0，精确无动作变化 | 0 | 0 | 0 |
| learned / reference | +.001484997254 | 630 | 321 | 16 |
| reference / learned | −.011658116961 | 374 | 291 | 14 |
| reference / reference | −.007207015632 | 736 | 362 | 31 |

四项交互 `RR−RL−LR+LL` 的均值区间严格为正，约 +.002966104075；RR 本身仍然为负。reset-only 的平均改善也没有通过全状态保持：321 个负状态不能被均值掩盖。其余根值包络包含零时，不应自动写成精确相等。

统一重生成 LL 是必要数值对照。它虽然相对旧导出表改变了许多末位字，但在全部已列 State 上没有改变实际动作。这样才支持把其他 arms 的变化解释为预定物理干预的后果。原论文/参考 law 的精度与该网络对输入表示的适应程度不同：旧网络可能已适应失配的 mass/forecast 特征，替换物理 law 会改变其输入分布。结果证明“更准即更好”不是这里的保证，并不证明参考物理普遍有害，或联合重整 readout 一定无效。[1][2]

**对本轮 reset 研究的影响：** 减小事件似然误差、瞬态 TV 或 Fano 误差，关闭的是动力学识别/预测问题。是否改善任务策略必须另在固定任务目标与真实候选行为上验证。不能把我们三组 synthetic reset MLE 的成功直接接成 fit53 的策略收益保证。

## 3. #8030：应认可的直接编辑正例及其准确边界

### 已完成的能力

一次 LP 从实际训练的 608e 模型出发，在三个 continuation Q 头的 147 个允许坐标内改变 79 个 F64 字，固定另外 4,177 个神经参数字。完整候选 JSON 为 `325a1392ac45edc45319a6640c38d3257ecba695388550850fb529d6a618d747`。已有原生结果与留存完整 owner 结果分别确认：29,215 个 State 无负例、无未判定例；20 个根严格提升、44 个根精确不变，1,131 个动作改变。完整 64 场景结果的平均增益为

\[
[.010424404781147182,\ .010424404782317773].
\]

本次只读了这些既有执行结果，没有再次调用 owner。其记录中的 inverse artifact 是独立恢复制品，`active_model_modified=false`、`production_adoption=false`；不能改写为生产指针已部署并回滚。[4][6]

### 为什么它没有被 #8025 的证书排除

它没有要求实现整个 optimal action table，而是从原策略的固定参考值函数构造安全动作集合。对每个 State，基线动作安全；其他动作只有在相应一步优势下界非负时进入安全集合。约束只排除不安全 argmax，并在一个预定根强制正优势选择。有限 DAG 上的后向归纳给出全部枚举状态的策略不退化。安全动作间可以重新排序，所以可行类比完整最优表要求宽得多。[5]

读源码确认：安全集合与目标先绑定，随后一次 `linprog(...,method='highs-ds')` 求 proposal；候选实际序列化后，再按原生 F64 字做精确 margin 和预算验收。数值 LP 的 `success` 不是最终证明。编译器中间结果标记 `EXACT_PROPOSAL_REQUIRES_NATIVE`，其后另有实际 native/owner 结果；不能把中间的 `native_qualified=false` 误读成整个 PR 没有完成后续资格。[4][5][6]

### 不能把它升格为全网免 BP 或无数据学习

这里冻结了非线性 encoder、Belief 和参考 law。目标与约束用到了完整 TRAIN64 图、基线值函数、外部给定的 reference reward/transition、已提取 hidden 特征；这些就是有效的任务信用信息。LP 取代的是这个可线性化 Q 参数块的梯度求解，不是把整个数据与目标构造消掉，也没有训练任意新 encoder。

79 字不被证明为最小 L0 支撑，L1 也没有额外精确全局最优证书。单头拆分甚至会失效：WAIT、READ 单独应用的均值都为负，而 WAIT+READ 组合为正；全部 proper nonempty head 子集均未取得完整全状态保持。因此不能把每个局部编辑看成独立可叠加的任务信用。[4][9]

有限梯度对照与 LP 共享半空间、初始化和预算，确有信息匹配价值：50,000 步 FISTA 的均值约 +.000884514124，但有 101 负状态、15 未判定；Adam 均值约 −.003211849482，有 125 负状态、11 未判定。两者使用平方约束违约损失，LP 则在硬约束下最小化 L1；它们的次目标不同，且是已知 LP 结果后设计的有限实验。不能由此断言所有梯度法普遍无效。[7]

成本也须完整表达：单次 LP 求解约 1.719 秒；安全集合/约束构造约 17.975 秒；完整编译约 26.254 秒，另有原生资格及制品闭环成本。这是单次固定任务观测，没有硬件无关或大模型端到端训练速度结论。[4][7]

### 目标转换已经有失败证据

同一个 safe79 候选在另一种 clipped cost-only NDU 目标上，199,931 个扩展 State 中有 27 个严格负状态，未判定数为零，因而未获得该目标下的全状态资格。即使其根均值仍为正，也不改变这个判断。这是对“线性目标保持可以直接推广到其他效用”的实际限制，不只是潜在风险。[10]

## 4. #8025：已经证明的表示限制，以及尚未证明的事

对 fixed encoder/Belief 的 147 个 Q 坐标，在当前原生允许的绝对参数盒 ±1,000,000 内，排除全部 566 个歧义状态后，20,924 条唯一最优动作约束仍给出严格矛盾。50 行 witness 经精确 stationarity 残差修正及 binary64 运算误差计费后，矛盾量为 **.12380010423171263**。这不是“优化器暂时没找到”的报告，而是指定原生编辑类不能实现该全状态目标的证据。[11]

它不证明：所有 4,324 个神经参数都容量不足；改 encoder/Belief 无用；不存在均值改进；不存在根最优策略。后两点尤其不能混淆。很多状态可能不在一个最优根策略的实际访问路径上；“每个状态均最优”比“各根值最优”更强。

该固定 head 还包含一个独立、已完成的 forced-root successor：394 个必要 forced states、631 个约束，一个 LP，目标及严格矛盾均为零。它对根最优性不可能性是 **inconclusive**；并未给出根最优策略、根可行性证明或正的根 regret 下界。原 README 中早期 staging unknown 的记录属于保留历史；当前 head 的 successor 已有上述有限结论，不能继续把科学执行说成未完成。[12]

因此正确的改进路线不是重复同一 147 维类去拟合已经证伪的完整 optimal table。可选择较弱而有用的安全目标，或改变表示/允许编辑类，再提出新的资格问题。#8030 已实例化前一种路线，不与证书矛盾。

## 5. 剩余 blocker 应更新为哪些具体问题

| 问题 | 更新后的判断 |
|---|---|
| 实际 fit53 模型与参考输入能否取得并固定身份 | 已有完整归档，本次解压核对成功；不再作为缺失输入 blocker |
| 能否在实际模型上直接写入有用 Q 修改 | 在固定 TRAIN64 线性目标上已有原生正例；须保留其精确范围 |
| 固定 Q 类能否实现完整 statewise oracle | 当前允许域内已给负证书，应改变目标或表示，而非无限重训同类 |
| 更准确的物理 law 是否自动改善旧策略 | 已有反例；动力学预测与任务策略必须分开验收 |
| 从普通任务数据给隐藏动力学/encoder 构造可识别信用 | 仍缺一般方法；局部似然、固定教师、完整 DP 约束各依赖不同信息契约 |
| 直接编辑是否保证新场景/未知总体/NDU | 没有；NDU 全状态已有同候选反例，公开旧 fresh64 失败也未被这些 TRAIN 结果修复 |
| 全网代替 BP 是否有同质量、全成本优势 | 未闭合；当前原生正例是小型网络的固定 Q 块，并非全模态模型训练 |

对本轮 He–Xiong 架构理论也应采用同样边界：允许独立 margin、任意宽度和 signed readout 的表示定理，不说明固定 fit53 编码器具有这些自由度；一个概率识别器、一个状态表示和一个任务策略的成功条件不可相互替代。

## 6. 为什么仅拟合模型自己生成的 spike 不会自动提供任务信用

下面是本报告的直接推导，不是重新运行已有实验。令 c 表示固定或已条件化的驱动、观察设计和删失条件。已知固定核为 F_k(y|c)，包含事件密度/时间类别与正确的删失原子，满足完整概率规范化。复位权重给出

\[
p_w(y\mid c)=\sum_kw_kF_k(y\mid c),\qquad w\in\Delta_K.
\]

先固定一个模型副本 w_0，仅从它自己采样，没有引入其他观测目标。对候选 w 的总体负对数似然为

\[
\mathcal L(w;w_0)
=\mathbb E_{c\sim\mu,Y\sim p_{w_0}(\cdot\mid c)}[-\log p_w(Y\mid c)]
=\mathcal H(p_{w_0})+
\mathbb E_{c\sim\mu}\mathrm{KL}(p_{w_0}(\cdot\mid c)\Vert p_w(\cdot\mid c)).
\]

因此最优解恢复的是同一个观测 law。如果对 μ 几乎处处的条件 law 可辨识，才唯一恢复 w_0；否则只能恢复观测等价类。这不会自动纠正当前模型相对环境的失配，更没有出现下游 reward、分类标签或外部任务损失。

若每一步恰在当前 w 处生成并评价样本，并停止对采样分布求导，那么在共同支撑、可交换微分积分、单纯形内点等通常正则条件下，对任意合法切向方向 v，

\[
\mathbb E_{Y\sim p_w}[D_v(-\log p_w(Y\mid c))]
=-\int D_vp_w(y\mid c)\,d\nu(y)=0.
\]

“零期望梯度”指生成与评价参数相同的这个位置；固定 w_0 生成、但候选 w≠w_0 时梯度一般不为零。有限样本仍可能随机漂移或过拟合，不能把这些偶然变化解释成任务信用。权重在边界、支撑改变或似然缺失删失概率时，不能无条件引用该 score 恒等式。

若连采样 law 也一起求导，优化对象则变成自身分布的熵 \(\mathcal H(p_w)\)。它可以产生非零梯度，却仍不是未指定的下游 reward。连续事件加删失原子的混合熵还依赖所用支配测度、时间单位和观察设计；熵下降或发放变稀疏不能自动代表任务更好。

本轮 reset MLE 使用的是**固定 synthetic teacher 的观测契约**：拟合器看到已标识的复位后观察区间及事件/删失类别，候选支撑和条件核已知，隐藏 reset 类别 k 没有作为标签给它。teacher 的真实权重在生成观察时固定，不随 learner w 的更新而变化。这使“从其他固定数据源恢复 law”成为有意义的可辨识问题；它仍不等于外部生物记录，也不直接给完整任务策略信用。关于“reset 身份”的术语澄清另见 `RESET_OBSERVATION_ERRATA.md`。

这里不需要人工标签才能出现非平凡学习：固定教师、由外部输入定义的重构/未来预测目标、跨模态配对或环境 reward 都可能提供有效信息。关键是目标约束独立于“复制我刚刚自己生成的 law”。#8030 的参考价值图正是明确的外部任务信息来源，而不是单靠参数自洽产生了收益标签。

## 7. 一个本会话可继续完成、尚缺的科学子问题

**在实际固定 fit53 参考 CTMC 上，当前选定的观察统计是否足以辨识一个未来任务价值？缺少哪一类观测会造成信用歧义？**

这比再次做 Q-LP 或加细扩散网格更直接触及隐藏状态信用。拟用的唯一输入就是已核对的 33 状态 reference 表、原 TRAIN 允许的 drive/duration、现有 emission C 和固定 endpoint reward，不使用新场景或 blind 数据，也无需模型 forward、训练或 owner。

可先定义明确有限的观察设计 A：其列是不同 latent 初态下，一组预定观察事件/词的概率。设未知信念为 p∈Δ_33，观测 law 为 Ap，目标未来价值为 r^Tp。这个任务价值在该观察契约下可辨识，当且仅当

\[
r\in\operatorname{rowspan}\begin{bmatrix}\mathbf1^T\\A\end{bmatrix}.
\]

若不满足，就构造 v 使 \(\mathbf1^Tv=0,Av=0,r^Tv\ne0\)，再由一个严格正的基准信念构成 p±εv：两者给出完全相同的规定观察分布，却有不同未来任务价值。它直接展示这类观察无法唯一提供该信用。若加入一项实际可用的 READ 观察即可把 r 纳入张成空间，则给出一个可识别的最小修复；是否如此必须由固定数据计算决定，不能预先承诺。

小实验可在 33 维矩阵上完成：预先冻结观察设计，按原表与 emission 组成概率算子；检查目标是否落在预测张成空间，报告奇异值/条件数，并对选定的小子式或分离见证做精确有理数核验。表示在原 F64/规范化有限 law 上，不能称连续动力学证书。极小非零奇异值也不能被包装成实用可辨识，应同时量化条件数与观测误差放大。

另一个必要范围限制是：任意 simplex 信念上的不可辨识反例，不自动证明两信念都能由原 TRAIN64 的实际历史达到。报告应区分全状态接口要求和实际可达集合；若只完成前者，就明确保留后者。该问题可以让“缺隐藏目标/信用分配”从笼统 blocker 变成一个可证明、可失败、可限定修复的具体子问题。本报告只提出该后续问题，没有执行或替旧计划新增训练。

## 固定 head 来源

[1] [#8028 README：四臂结果与范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/57655b024867fc861f0d7d82a2d930265c5e69ee/qualification/wsp_physics_factorial_train64_20261205/README.md)。本次另解压核对同头 `results/native.RESULT.json.gz`。

[2] [#8028 THEOREM：原始参数、有限 CTMC 和冻结网络](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/57655b024867fc861f0d7d82a2d930265c5e69ee/qualification/wsp_physics_factorial_train64_20261205/THEOREM.md)；同头 `construction/compile_physics.py` 的 `physical`、`generator` 与 arm 构造已读。

[3] [#8028 source/input 存储映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/57655b024867fc861f0d7d82a2d930265c5e69ee/qualification/wsp_physics_factorial_train64_20261205/SOURCE_STORAGE_MAP.json)。对应的 `source_members/inputs/TRAINED_MODEL.json.gz` 与 `ENVIRONMENT_REFERENCE.json.gz` 已独立下载、解压及核对整个 JSON SHA。

[4] [#8030 中文原报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ee3bbfb8030c655e97945fc161b6e4c90ec79b07/qualification/wsp_safe_q_polytope_20261205/REPORT.zh.md)。

[5] [#8030 safe-action 定理](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ee3bbfb8030c655e97945fc161b6e4c90ec79b07/qualification/wsp_safe_q_polytope_20261205/compiler/THEOREM.md)；同头 `compiler/compile_once.py`、`compiler/RESULT.json` 已读。

[6] [#8030 留存完整 native 结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ee3bbfb8030c655e97945fc161b6e4c90ec79b07/qualification/wsp_safe_q_polytope_20261205/native/RESULT.json)；[留存 owner 结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ee3bbfb8030c655e97945fc161b6e4c90ec79b07/qualification/wsp_safe_q_polytope_20261205/owner/RESULT.json)。两者只读，不是本次执行。

[7] [#8030 梯度对照报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ee3bbfb8030c655e97945fc161b6e4c90ec79b07/qualification/wsp_safe_q_polytope_20261205/gradient/RESULT.md)。

[8] [#8030 精确候选回读](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ee3bbfb8030c655e97945fc161b6e4c90ec79b07/qualification/wsp_safe_q_polytope_20261205/readback/RESULT.json)。

[9] [#8030 固定头部干预交互](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ee3bbfb8030c655e97945fc161b6e4c90ec79b07/qualification/wsp_safe_q_polytope_20261205/head_interactions/README.md)。

[10] [#8030 clipped cost-only NDU 范围结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ee3bbfb8030c655e97945fc161b6e4c90ec79b07/qualification/wsp_safe_q_polytope_20261205/ndu_scope/SUMMARY.json)。

[11] [#8025 主报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d8323a625981a2a98e6caaaede72804f2c52e37/qualification/wsp_train64_native_q_certificate_20261204/README.md)；同头 `native_domain/UNIQUE_NATIVE_CERTIFICATE.json`、原生误差定理及 `independent/v2/REVIEW.md` 已读。

[12] [#8025 forced-root successor 报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d8323a625981a2a98e6caaaede72804f2c52e37/qualification/wsp_train64_forced_root_20261204/README.md)；同头 `RESULT.json` 的零矛盾及 `candidate_created=false` 已核对。
