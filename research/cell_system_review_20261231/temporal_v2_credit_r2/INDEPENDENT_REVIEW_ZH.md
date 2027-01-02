# Temporal V2 R2 身份修复的独立只读复核

日期：2027-01-01。审阅代理：phasepair_integration。

## 结论

此前 R1 的 bool/int/float 数值相等与规范动作摘要不一致问题，已在 R2 参考 API 范围内闭合。R2 在摘要生成和比较之前严格校验信用对象及字段类型，信用摘要、反馈 subject 和返回 subject 均绑定重新计算的 original。未发现该单点修订的新阻断问题。

数值递推保持：独立 AST 比较确认核心文件仅 ActionCredit 和 compare_tau_edit 两个顶层节点变化；CHANGES.diff 与实际三份源码差异逐字一致。保存的 R1/R2 16 条输入历史、78 个候选及全部比较结果、量化平台和显式成本反例逐值相同。

本复核只读取文件、计算文件摘要、解析 AST 和比较已保存 JSON。没有 import 或执行被审阅模块，没有重跑数值面板、身份测试、Rust 或 HIA；没有修改任何 R1/R2 冻结文件。以下执行数量均来自作者已有执行原件，不是本审阅的新执行。

## 审阅身份

固定生产源码基线：747f4508bd3147420d70e255229300176401e75d。

审阅目录：/workspace/scratch/d053ce4c7cc7/typed_credit/research/cell_system_review_20261231/temporal_v2_credit_r2。

| 文件 | 实际 SHA-256 |
|---|---|
| RESULT_R2.json | f67020e949a4ba690a884dc265672e90614b19439eeafc53e2ad049c4298eacc |
| temporal_v2_credit.py | b3f3ccd8b957d0edee7a45b87ee2b7c8243f76efc828efb053e332dcd9a2e4b1 |
| verify.py | a6a309324c549d5b66e2efb3aa833f4b996affa4fa718359dac425eb019a8861 |
| credit_identity_tests.py | c004b449e13675f75c9e1c2f563f023c88eff355797a67a3b34e78c669c6ca16 |
| CHANGES.diff | 14ff14f7cf4d6b999e687c872c9aee12228d61897c4e8eacfba5b9211cb1a6ac |

R2 结果实际为 290610 字节，结果摘要与 EXECUTION_R2.json 一致；三份代码的实际摘要同时匹配执行记录和 RESULT_R2.json 内的 code_sha256。DELIVERY_R2_MANIFEST.json 所列 11 文件共 345330 字节，逐份实际长度、SHA-256 和 Git blob 均一致。该交付清单自身 SHA-256 为 395303788cb21a82abf21e0acdb7f3610094a71db800efe67852462e9b4e1a15。

邻目录 R1 结果实际摘要仍是 4c33f27d243e9161af959f96e488633d00d0bb2d6b609366f0b68cd4b12ecf26；其两份 Python 源码仍与原冻结值匹配。R2 的 SOURCE_BINDING.json 与 R1 逐字相同。R0 原件缺失的历史状态没有被改写。

## 修复为何覆盖原问题

R1 的 dataclass 比较允许 True == 1、1.0 == 1 之类数值相等，但 JSON 编码会产生不同动作 subject。仅对照调用者所提供信用的 subject 无法固定原动作身份。

R2 的 ActionCredit.validate 先拒绝 ActionCredit 子类，再要求三个摘要是精确 str 类型且符合摘要格式；sequence 和 monotonic_micros 必须是精确 int 类型且位于正 u64 范围，故 bool、float、Decimal、Fraction 和 int 子类均不能冒充整数。两个向量必须是精确 tuple，宽度满足 1..256 且相同；output_q24 各字必须为原合法范围内的精确 int；tangent 每项必须为精确 Fraction。

subject_digest 直接调用 ActionCredit.validate(self)，在序列化之前执行校验。compare_tau_edit 同样直接调用 ActionCredit.validate(credit)，先严格验证反馈 subject 的 str 类型和格式，再重算 original：

- 传入 credit 必须与 original 相等；
- credit.subject_digest() 必须等于 original.subject_digest()；
- feedback.action_subject_digest 必须等于同一 original subject；
- 返回结果使用 original_subject。

因此原时刻 1 被替换成 True 或 1.0 时，会在首次类型校验被拒绝，尚未进入数据类相等或 JSON 摘要步骤。输出字的 bool/float 混同也在同一边界被拒绝。后续摘要比较和返回值固定进一步防止“比较通过，但返回调用者另一个身份”的不一致。

严格信用宽度随后还由重算 original 的完整对象比较绑定到实际配置。Fraction 的严格类型要求保持了既有 action_credit 构造函数生成的规范输出；原数值路径没有因此改用不同的近似或舍入。

## 回归证据与其范围

credit_identity_tests.py 使用规范单事件、双坐标输入 (0,1)，能够同时覆盖零和一的输出类型混同。对于旧 JSON 可表达的无效信用，它构造与变更对象相符的反馈 subject；对于旧 JSON 不支持的变体，使用原 subject 并要求类型拒绝。每个变体都分别检查 subject 生成与 compare 准入，不能只靠失败序列化被动报错。

已有 RESULT_R2.json 记录：

| 身份检查 | 数量 |
|---|---:|
| 无效信用的 subject 生成拒绝 | 33 |
| 同一批无效信用的 compare 准入拒绝 | 33 |
| 反馈 subject 精确类型拒绝 | 2 |
| 规范 subject 和返回原始身份的正向检查 | 2 |

本轮逐值读取确认 33 条记录都包含 subject、compare 两项拒绝；规范 subject 与有效返回 subject 相同。变体包括 bool、float、Fraction、Decimal、整数/字符串/元组/Fraction/信用子类、错误容器、空向量、NaN 和无穷大。

这些是 33 个无效变体及其两条路径，并非 66 项独立现实任务，也不表示每一种变体都曾在 R1 成功通过。R1_IDENTITY_REPRODUCTION.json 另保存作者对原 R1 的三个实际有限重现：时间 bool、时间 float、输出 bool。该文件的冻结字节已匹配清单；本审阅没有重跑这些重现。

R2 原件记录 passed、0.9274326440063305 秒、2806 项分类检查；其中原 2736 项计数保持，新增 70 项身份检查。R1 和 R2 使用同一个数值面板，不能相加为独立样本或新未来任务。

## 数值及源码不变性的独立读回

本审阅未仅依赖作者提供的 R1_R2_EQUIVALENCE.json，而是重新解析实际文件：

- 以 AST 比较 temporal_v2_credit.py 全部顶层节点，变化集合精确为 ActionCredit、compare_tau_edit。
- 对 verify 函数逐语句比对，原主体全部保持，仅在尾部追加 identity_regression 调用。
- 使用实际两版本源码及新测试文件重新生成统一差异，结果与 CHANGES.diff 完全一致。
- 对两个结果文件的 source_base、source_files、synthetic_panel、edit_comparisons、quantization_plateau、explicit_examples 六项逐值比对，全部相同。
- 对 R1 每个分类计数逐项核对 R2，全部保持；额外类别数量和总数与执行清单相同。

因而 R1 已独立审阅的 Q61/Q24 尺度、向零舍入、shadow 递推、全区间曲率和有限编辑界仍适用于 R2；本次修订没有放宽或替换它们。

机器可读静态读回另见 Temporal_V2_R2_STATIC_READBACK.json。该文件记的是文件比较结果，不是另一份数值实验原件。

## 仍然适用的工程边界

本修复闭合的是参考 API 的规范动作身份一致性。source_header、scope、clock epoch、writer epoch 等上下文仍由调用者提供；严格类型和摘要比较不认证它们来自生产 owner。真实已见证历史读取、lineage/fence 重读、反馈来源、独立候选定义及 Evaluation/Selection/NextUse 仍需生产接线。

固定输入的平方读出目标、Fraction oracle、真实未来效用和有界 HIA 的边界也未改变。R2 没有新增真实 owner adoption、Rust/native/HIA 运行或云执行。没有在本审阅中把未收到的云结果提前计入。

原数学审查报告已原字节复制到持久 workspace 的 Temporal_V2_INDEPENDENT_REVIEW_ZH.md，仍为 9427 字节，SHA-256 6a8c00f96d0e1da4d173e649d959014647efbac06dcc37f96cb964fd34072760。该历史报告保留 R1 发现时的状态；本文件补充 R2 的修复结论。

