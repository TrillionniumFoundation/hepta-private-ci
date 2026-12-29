# public_cohort_c7fa_v1：SOURCE_ONLY 候选

本包交付一项新的、明确粗化公开信息的有限世界实验：仅由模态提示构造公共模型状态，在同一公共前向图上分别优化正确 cohort NDU、risk-neutral 与 row-first NDU，以隔离隐藏 law 与非线性流的先后次序。原 natural768 V3 及其已经完成的结果不变。

**当前状态为 SOURCE_ONLY_UNRUN。** 本代理未导入任何候选模块，未调用模型、训练、科学参考、H 或 Colab。只执行了标准库 AST、源码/元数据身份与静态算术检查。最终 77 项检查全部通过，不能替代 Root 的独立源码审阅和实际运行准入。

## 1. 包内主件

- `PUBLIC_COHORT_NDU_ZH.md`：完整数学推导、信息条件、一般导数、递归 Jensen 界、单侧 regret 转移及可识别性边界。
- `SOURCE_FREEZE.json`：10 个候选模块、3 个原字依赖、固定 profile、数据与证明身份。
- `source/`：完整 13 文件。原 InitialStatePortfolio 及其上游实现没有修改。
- `INFORMATION_AND_ABI_ZH.md`：信息流、目标、同图比较、固定更新、输出和失败状态合同。
- `RESOURCE_PLAN_ZH.md` 与 `RESOURCE_COUNTS.json`：实际源码推导的计划计数、逐项内存/文件上限及计数范围。
- `EXECUTION_PLAN.json`：固定 argv、环境和限额的未派发提案；不是 H 授权或实际回执。
- `STATIC_SOURCE_CHECKS.actual.json`、两个 builder 版本及其原始执行回执：本次实际发生的标准库源码检查。
- `DATA_FREEZE.json`、`SAVED_FEATURE_AUDIT.actual.json` 和 `FEATURE_DEPLOYMENT.original.json`：继承的原保存数据身份与先前检查原件；没有原特征 words。
- `SOURCE_LINEAGE.json` 与 `PRIVATE_TRANSFER_PLAN_ZH.md`：来源、范围及后续私有输入准入要求。

## 2. 核心科学对象

每个公开根只有一个模态提示 o∈{text,audio,image,video}。完整原 observed feature 被丢弃，模型看到的是固定、数据无关的 dense 模板；同根的八个 train worlds 共用同一图、同一 actor 和同一条件路径概率。world 索引、split、目标向量与 target loss 均不进入前向。

每 world 的终值仍为 G=−s/(1+s)−depth/64，其中 s 为隐藏三模态 SSE 的平均。正确 cohort 目标先把 G 对八个 worlds 求均值，再递归应用 Φ。row-first 对每 world 递归后再取均值。两个目标的 actor 仍为同一个合法公共 actor，差别属于评价算子的顺序，不能将 row-first 较大数值解释为更优公共策略。

κ=1/16、fee=1/64；RN 训练时 κ=0。每次前向观察三类根目标及 RN 的两种等价求值，并保存 Jensen gap 的上下界、逐 child 方差与原始节点值。完整求和只识别所声明的八 world 经验 law，不证明人口条件 law、连续 NDU 极限或自然媒体质量。

## 3. 固定计划

| 项目 | 冻结值 |
|---|---:|
| 原 body | InitialStatePortfolio D768 / W12 |
| 实际参数 / 张量 | 126118 / 29 |
| 公开根 / 每 split worlds | 4 / 8 |
| seeds | 2801、2802 |
| arms | cohort_ndu、cohort_risk_neutral、row_first_ndu |
| 每 arm 更新 | 32 |
| 学习率 / 全梯度 norm cap | 1/64 / 1 |
| 初始化 / 更新 | 6 / 192 |
| 前向 / 反向 | 200 / 192 |
| 每 B4 前向 Linear 调用 | 114 |
| 全计划 Linear 调用 | 22800 |
| 完整保存权重 | 2 shared initial + 6 final |
| 训练均值 STOP 基线模型入口 | 0 |

每 seed 的三个 arm 原始参数内容必须完全相同。readout weight 和 bias 均只除以 sqrt(768) 一次。两个 shared initial 和六个 final 的观察各用一张公共前向图，同时对 train/eval 两个 law 评分；eval 不进入更新。未加末层 fold 或 decoder cache，以保留条件化顺序的隔离。

## 4. 理论可核结论与实验不作的推断

对固定 θ、同一公开 π、无新反馈的共同 world law，所有节点有 E R_row−C_cohort≥0。令 E=exp(κ)，局部 Jensen gap 在 [(E−1)/(4E²), E(E−1)/4]×Var 之间，前层再以 exp(−κ)、exp(κ) 传播 child gap。固定 θ 下界可从保存的 world 终值及公共 actor 重建。

若整个参数类上 0≤Jrow−Jcohort≤ε，则 row 目标的 η 近最优点具有 cohort regret≤ε+η；本实验不提供 η 证书。值误差不会自动推出梯度误差。一般公式保留 Db、DP、Dκ、Dπ；本固定 uniform law 的 Db、DP、Dκ 为零，因此不会把该实验称为验证其非零情形。

固定模板每个 encoder 只激发一个方向。即使所有参数张量都有梯度，仅 encoder weight 就至少有 36816 个不可识别方向。参数总数与梯度 presence 均不是全部坐标导数或参数可识别性证明。

## 5. 数据和开发时间顺序

使用已有 c7fa/173987 bank 的同一 16 个私有 f32 文件，保持原分组和 [0,2,1,3] 模态置换。旧资料中的 63 个 observed-feature 根与当前四个 mode-only 根是不同对象。历史 eval 已被开发过程查看，不能称新独立 holdout。

cohort、模板、三个 arms 和更新超参数在本代理收到原 natural768 新结果前已选定。随后 Root 报告原开发结果并要求加入训练均值 STOP 基线；本候选据此追加该无需模型的比较项，未改三 arm 更新计划。这个先后顺序已写入证明和 frozen profile。所有 arm 与该基线都要报告，无正 gain 完成门槛，也不将三 arm 小实验称为优势证明。

## 6. 实际静态检查与作者历史

第一次 builder 在本地环境转换后找不到证明的 canonical 路径。它已经完成 13 个源文件的 AST 解析，随后以 FileNotFoundError 退出，没有生成 freeze 或调用候选。恢复的是 functions store 内同一完整证明文本；第二次 builder 使用附加了这条历史的脚本完成 77 项静态检查。首次脚本、失败回执、最终脚本和通过回执全部保留。两次合计 26 次 AST parse；候选 import、bytecode execution、模型、训练、科学参考、私有特征 words 新读取和 H 均为 0。

SOURCE_FREEZE：6620 B / SHA256 6e7405ba960cc96b468e463ffe5047a8b8934923d353ab2150b01383cf6fbe56。
最终静态报告：11997 B / SHA256 35e2bde7fa1121bef20cfa17c3ae2606dc8d5dc7ae3bc232e744ec2099fcd204。
证明：18970 B / SHA256 aaa7deaa7607d2424710e3240ddfd447403a020289f2a31a0702c59385e1ff25。

Root 独立审阅后，仍须把源码、输入、环境和外层 owner 请求绑定成一次新资格。此包不触发执行，不延用旧 H 的授权，也不修改普通 Git ref。
