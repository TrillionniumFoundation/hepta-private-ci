# 边界 RB 最小实现接口

状态：source-only，0 新科学。固定目标、费用、mask、codec 与 core/objective
均沿原合同；本文件只定义后续 proposal 估计器的接线。

## 1. 先准入已有背景，再调用评分算术

每份 antithetic 背景需要一条独立、完整绑定记录：

- core tree/row/path、head tape、observation 与可见原字、missing mask；
- 四个模态已经合法 compose/decode 的完整整数/字节值；
- 同一完整 joint target law 的每个 atom 与精确归一概率；
- 原 source/codec 身份、固定 fee、eta=4、sigma、原 Gaussian 样本及其生成合同；
- 原 actual payload/quality 的保存位置与完整 digest。

这些数据不能由 target 改写 controller、可见 bytes 或 missing mask。目标只在评分
时消费。byte/source/row 身份准入由外层完成，本候选不是替代准入的安全封装。

在采样其他坐标后，numeric 评分需要完整该模态 values/target tuple；text 需要
完整 canonical UTF-8 bytes tuple。转换为 builtin int 必须保留原整数值，不得
把浮点近似当 exact integer。其他三模态 quality 必须从同一背景、同一 target
atom 的原评分获得。零概率 atom 可保留并计实际工作；不悄悄删换 law。

## 2. 已提供的三个 callable

### numeric_table

输入四个 Fraction quality、mode∈{1,2,3}、完整 values/target、
明确 missing tuple、一个缺失 index、显式候选 codes tuple。

函数先重算完整该模态 SSE 并核对原 quality，再只替换一个误差平方，
返回每个 candidate 的 exact q、exact G 与 delta。
RGB/video 合法生成 code 是0..255；audio missing 是−32767..32767，
但完整 target 与可见复制值允许−32768..32767。
完整评分长度始终是3072/16000/12288。

候选 codes 不默认枚举全域；后续 wrapper 须在调用前根据全阈值或固定截断计划明确
它们的有序列表。每个保留阈值两边的 code 都必须存在；不得用缺失表值猜 jump。
该接口不对 codes 筛选收益，也不改变输出集合。

### text_table

输入完整 text bytes 的整数 tuple、完整 target、missing 与 index、
ASCII33..126的显式候选。UTF-8 decode 仅作输入合法性检查。
每个候选精确调用原等价的 Levenshtein 递推，保持完整固定 denominator；
不是逐位置命中率。一次该位置94字符表可服务94个 consumed logits，
但 plus/minus 两个完整背景以及不同 missing 位置不能无条件共用。

### finite_target_inputs

接收按同一 joint target law 排列的表、Fraction probabilities 与固定 fee。
它核对被改模态的 mode/index/missing/完整背景字和候选 code 顺序相同，
返回每个 code 的 E[G] 以及各 target 的 G−c。

此函数故意不调用 exp。之后要构造 F_M，必须计算
Σ_y p_y exp(−4(G_y−c))，而不是 exp(−4(E[G]−c))。
其他模态背景、完整目标 identity 与 caller 的 law 顺序仍须由外层准入。
公开 Python dict/Fraction 对象不是不可伪造 owner；不信任自行修改的表。

## 3. 尚待实现和冻结的 density/估计层

建议的最小接口形状如下；这里只是 ABI，不是已执行模块：

- boundary_plan(mean, sigma, coordinate, mode, full_or_truncated, fixed_L)
  返回阈值和必要 codes、真实阈值语义、预注册工作上限；
- conditional_boundary_bar(plan, exact_tables, density_backend)
  返回 quality/moment 两个 bar、逐项 jump/密度与保留和；
- antithetic_boundary_bar(plus_record, minus_record)
  返回两条件 bar 的平均，scatter 到该 missing consumed 坐标；
- assemble_output_bars(...) 保留所有逐坐标返回后，交原 heads.pullback。

全阈值是理想 Gaussian 目标的条件期望；截断必须另外返回 per-coordinate
bias bound。density_backend 应明确是普通 F64 近似还是有向区间。
普通 math.exp/erfc 没有自动成为严格上包络。literal F64 codec 若未核
实际有效阈值，只能采用明确的理想实数量化器近似语义。

本稿没有选择 sigma、样本 K、L、精度、训练轮数或新的实际运行预算。
这些属于下一完整 frozen protocol，不应从本接口自动生成执行任务。

## 4. 原 C0/CE 接线与实际接受

quality bar 只对明确 proposal 叶均值使用；moment bar 对 proposal 外部矩使用。
原 actor logits、kernel probability、preference-state、20条 full400 carry、
唯一 initial 与输入反向链不变。numeric bar 是对 tanh 输出，文本 bar 是对
ASCII consumed logits；不重复添加 tanh、softmax 或 argmax 导数。

非线性 C0/CE 中的有限 MC plug-in 不能仅凭本叶级无偏性宣称整体无偏。
不能把同一批样本计算的随机 cotangent 当独立常数。

真实候选与 baseline 的接受仍执行原 hard compose/decode/visible check 和评分，
按原 actual external CE、actual recursive NDU、15/16/34/52及setup/copy费用
决策。平滑值、RB bar 或局部方差证据不是实际改善证据。

## 5. 计算和保全

当前源仅输出列明的成功评分工作统计：完整 SSE 样本、edit-distance calls/cells、
candidate scores、target weighted terms。它没有通用 Work/bit cap、返回先落盘
执行器、失败前缀收据或防篡改缓存；因此不能直接充当首训练入口。

后续有界 wrapper 必须在每个工作开始前记 attempted，实际返回后先保存全部
Fraction 原值/输入/调用次序，再作身份与数学断言；失败和截断也保留。
数据缓存必须按完整实际内容绑定，不能只用 Python id。

需要单独计入：初始背景实际生成、反事实评分、所有 density/tail 求值、
目标律加权、full-output VJP、全部真实候选、拒绝及归档。
本函数的 media_decodes=0仅指没有调用原媒体payload decoder；
text 的两次 UTF-8 admission decode 已独立计数，不能把它们写成零工作。
