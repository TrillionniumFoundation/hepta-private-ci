# R4 内部比值修复：真实模型的有限构造回归

本包只处理 R4 的两处序列化/解析接线错误。原作业 `1a299bcff98-d253-4e08` 已正常结束为 exit 1，保留其完整失败、半径、模型、manifest 和原 child INPUT；本回归成功也不会把该作业改成成功。

## 两处最小修复

1. child 在已经属于程序内部的整数半径上，先验证 `type(n) is int` 且 `1 <= n <= 127`，再构造 `Fraction(n, 1024)`。外部 `fraction(value)` 的原字节保持不变。
2. core 的 `nominal_L2_radius` 输出由直接拼接 `[str(n), "1024"]` 改为 `pair(Fraction(n, 1024))`。保存的数值没有变化，序列化变成既有外部协议要求的约分形式。

原实际 n=120，数值为 15/128。只修第 1 点会继续在第一个 basis 的 nominal radius 处失败，因此不能只运行孤立 Fraction 示例。core 的其他半径报告编码、未被本轮调用的旧 anchored_radius、冷验数值代码均不扩大修改。

## 固定真实数据回归

读取原 ANCHORED_MODEL 143097 B、原 child INPUT 1749 B 及原 radius/failure/result/manifest。完整检查 96 行五个有理字段与 48 个 basis 两字段，共 576 个保存字段；恰好只允许 48 个 nominal radius 需要规范化。每个字段、每一项旧值/新值以及反向恢复检查都输出。

四个互不污染 WORK 的 child 定义实例从完整固定字节加载。前三个实例分别只调用：旧 child + 原模型的真实 original_model；修复 child + 原模型的真实 original_model；修复 child + 48 字段规范化视图的真实 original_model。前两段必须以原 strict-parser 原因在指定位置拒绝；第三段必须完整进入一次 prepare_lp，使用该函数原 writer 写入独占 prepared/LP_SYSTEM.json。第四实例仅供整数类型/约分边界表调用原外部 parser。

规范化文件明确是 **derived normalization view**。它保留原 provenance 作为历史来源，不能声称其新 JSON 原字节等于原完整 basis 报告。恢复 48 字段后必须与原模型 JSON 完全一致；原 A、科学行和其他字段不得变化。

矩阵构造后独立逐项反缩放全部 195×97 个 G 元素、195 个 RHS、195 条零方向/弹性锚点不等式，核原 writer 的完整输出和小项位置。不给 solver、模型或新候选任何调用。这个零方向带弹性可行证据不等于原神经质量可行。

## 固定边界与退出

整数菜单为 n=0..127，另 7 个类型/越界输入（-1、128、False、True、120.0、"120"、None），共 135 项。只有真正的 int 1..127 可以内部构造。所有正整数的 canonical 输出交给原外部 parser；未约分形式仍按原规则接受或拒绝。另检验规范零与四个非规范外部 pair，不放宽外部接口。

正常时 10 件 payload 加 MANIFEST，共 11 件；异常时保存 FAILURE 及所有已经形成的文件，原非零退出不被覆盖。prepared/LP_SYSTEM.json 即使后续复核失败仍纳入失败前缀。硬资源终止来不及出版时，以外部原终态为准。

## 执行权限和后继

作者只制作及全文 Git 回读，没有运行、import、compile、AST、solver 或科学调用。ROOT 依据冻结 PROCESS 唯一执行。回归不需要 SciPy/NumPy/Torch，沿已有隔离 Python 3.12.3 载体只用标准库；不会调用 child.main/admit/runtime_admission/solve_once。新 v2 科学实验仍须全新 48 VJP、2304 收缩、单 LP、三 λ 全部端点和冷验，不能把这个原 A 的数据回归用作新方向。

本次未证明 VJP、完整 basis 生成、Gram 来源或实际 96 κ 可行；θF 仍未成立。
