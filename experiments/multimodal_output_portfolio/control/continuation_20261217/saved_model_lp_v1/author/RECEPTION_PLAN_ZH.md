# 单次数据 LP 的独立接收范围

此文件是接收设计，不是执行回执。必须等 ROOT 的实际正常或失败原件后另行绑定，不能提前填入成功标记。

## 完整数据链

先接收原 H job 的真实终态、stdout/stderr、八件正常产物或完整失败前缀。逐件核 bytes/SHA256/Git、manifest、INPUT/source 原字及依赖的两遍 postimage。依赖恢复记录与 LP 记录分别保留；SciPy 尚未安装不构成一次 LP。原四输入必须仍指向同一 producer manifest、proposal、独立 MODEL 与独立 RESULT。

接收器仅标准库，不能 import solve_saved_model、NumPy/SciPy、模型、旧接收源或运行 LP。源码与报告不是数学 oracle。

## 数学重建

从原 proposal 的 2304 个 little-endian F64 词独立还原精确有理 A。按原 law/context/modality→48 unique row 映射恢复全部96行；重新核 κ−Q0 的符号、最小上取整 dbar、24个 text 等号及筛为零行的冗余条件。原每条科学行始终保留。

分别从精确 tbar0 导出新 γ、τ0；逐行独立取最小 dyadic infinity divisor；重建完整195×97的 G、195 RHS、目标、bounds，并逐字对 LP_SYSTEM。小项阈值扫描覆盖τ列和所有非零位置；不能把 Python warning 的缺席当成 C++ 没有忽略小项。

对 NUMERICAL 原始向量只作数据检查。完整保存数值status/message/nit、所有 residual/marginal 词、实际wrapper版本/哈希和警告。原lib Optimal与exact模型可行是分开的；None/非有限/选项警告必须保持原出口。

若有合格 x，独立重做96部分的有理正规化和向下binary64取整，检查48个保存系数的精确L1≤1、384字节COEFFICIENTS完全相等。重新检查raw x的195行残差以及新c的96个原单位变化，两个原t上界flag逐字段相等。不得把actual media或θF写进这一证明。

从原marginal按 -y 的正部/s构造r，冗余零行归零，再精确除max(1,sum)。独立检查Σw≤1、全部48个Aᵀw、两个w·d、z、两个lower。上界分别核原点、旧c、新c；最佳upper的来源标签不能丢。必须同时核 exact d、dbar、它们的误差界和非零gap。即使数值库宣称optimal，也不能把非零gap改成零。

## 正常无候选与失败

正常无候选时，零字节系数文件必须与RESULT一致。继续保留旧primal upper和零weakdual的来源，不能把旧c或c=0命名成新LP候选。若外部正常完成但内部状态INCOMPLETE，完整保存异常与已完阶段；硬杀/外部UNKNOWN不被解释成无科学调用。

## 不包含的工作

不重算原VJP、mask后基底范数、原Gram、完整方向、模型forward、媒体decode或新NDU逆根。本接收只证明固定represented A上的证据。后续F32生成任务必须另有实际完整接收，不能在此提前闭合真实96κ。
