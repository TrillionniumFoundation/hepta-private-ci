# HX 原始产物补充审计：字节、覆盖与保存误差的精确代数

## 本次关闭的缺口

本次实际读取了固定提交 **22d8988d0e3186328a0d6f5919c100c4e7e69e35** 中的原 ZIP，并打开其中的 FIELD、BUILD、ATTEMPTS.ndjson 和原始 manifest。此前摘要复核“没有打开 FIELD/ZIP”的范围限制已由本独立补充关闭；此前报告保留为历史，不改写其当时范围。

实际执行的是 Python 标准库审计脚本，**没有 import 金融模型、生成 field/jet、运行 qualify、求值金融函数或启动新 provider 作业**。结果见 [HX_RAW_ARTIFACT_RECHECK.json](HX_RAW_ARTIFACT_RECHECK.json)，逐叶记录见 [HX_RAW_LEAF_RECHECK.json](HX_RAW_LEAF_RECHECK.json)。

## 原始字节与归档身份

| 对象 | 实际核对结果 |
|---|---|
| 固定 Git 归档 | IDEAL_HX_FIELD_R4_V1.zip，3,400,510 字节 |
| ZIP Git blob | de49a0184ad0816c5268153d63c0be93e855be9e |
| ZIP SHA256 | 6885d5672f34f99cad0fa997674742313ffe9abb7bf6b59670fcd0c2ff556f42 |
| 归档成员 | 18 个唯一成员，路径无越界、成员 CRC 可读；除 manifest 自身外，17/17 个成员的字节数与 SHA256 全部匹配 |
| 固定树关联 | 15 个成员同时逐一匹配固定提交的独立 Git blob 与文件大小 |
| FIELD / BUILD | 两者逐字节相同，均为 6,858,811 字节；SHA256 46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6 |
| FIELD 的 Git 对象值 | 按实际字节计算为 d27b322973a52a2c8921d4a99379bf724d74c8d9，与已发布回执相符 |
| ATTEMPTS | 4,314,621 字节；SHA256 fca2a876046842ff875039e86aeb8f480b969b5a6a09c9b88f931c2d8b27ca51 |

固定树没有单列 FIELD、BUILD、ATTEMPTS；它们的真实字节保存在上述 Git 归档内。本报告没有把回执中的 FIELD Git 对象值误称为当前树中独立文件的路径。原 RUN_METADATA 对五份科学产物的摘要、归档内 RESULTS 与此前下载 RESULTS 的逐字节一致性也全部核对通过。

## 全部叶片与尝试记录

全部 **157 个接受叶片**的有理端点严格按序覆盖 [0,16]，没有缺口、内部重叠或重复片。每个宽度、坐标及深度符合固定二分网格，最大深度为 11，未超过 12。相邻片共用的节点值按 binary64 hex 完全相同；节点坐标、保存包含区间及节点误差均逐条检查。

每片的声明次数上限为 20，包含 21 个 Taylor 系数、19 个端点修正系数和 21 个左端 jet 包含。这里确认的是保存表示的次数与形状合同，没有把列数称为新的科学能力。

**313 次尝试**全部与 **626 行 NDJSON**逐对对应：每次一行 started、一行完整 completed 记录，后者与 FIELD 中同次 attempt 的全部 JSON 字段一致。完整记录恰为 157 个 accepted 和 156 个 subdivide；从 [0,16] 的根片开始，独立重建了左片优先的完整中点二分树，所有接受记录恰好组成保存的 patches。各次计数与耗时单调，并受原 RESULTS 总计数、预算和科学耗时约束。

## 2,504 个保存误差项的条件代数核验

审计直接从实际保存的 binary64 系数、节点和有理包含端点计算 Fraction，不调用项目的 patch_bound、CompiledField 或金融原语。对 **313×8=2,504** 个误差项逐一核对相等，包括系数误差、Taylor 余项、β、节点误差、修正系数舍入、系数范数、声明的浮点误差项和总界。

其中总界使用原冻结关系：

`β = coefficient_error + taylor_remainder`

`total = 2β + node_error + q_rounding/4 + floating_error`

浮点项也按保存证明声明的 γ64 与 2⁻⁹⁰⁰ 公式作精确有理式核对。所有 157 个接受叶均满足原门槛；156 个粗片的 subdivide 判定也都与其保存数据相符。失败原因可重叠：156 次超过 β 门、5 次超过系数范数门、143 次超过总界门。没有删去失败片或调整阈值。

从实际 157 个叶的精确总界重新取最大值，最大叶为 **索引 49**，与 FIELD、RESULTS 和 PUBLIC_RECEIPT 的 exact 最大误差完全一致，并严格小于 **2e−13**。此前发现的回执 approximate 字段低一个 ULP，仍按原摘要复核说明处理：正式比较使用 exact Fraction，不使用该近似展示作向外上界。

## 明确没有证明什么

这次审计证明了原始字节身份、完整有限覆盖的保存结构，以及**以保存的解析包含为前提**的精确代数一致性。它没有重新推导 HX 的解析公式、证明实际导数落在每个保存区间内、重做区间 exp/CDF 包含，也没有独立重证 Taylor 余项或 Horner 舍入引理及其运行环境假设。因此不能把本报告称为完整独立全域重证明。

原科学资格仍限于冻结精确 binary64 BASE、声明算术环境与固定饱和延拓。本次没有增加参数梯度、Green/Laplace、HIA 原生全域执行、Agentd 接线或训练泛化的资格。原始资格的科学执行次数仍为一次；本次新增科学执行次数为零。
