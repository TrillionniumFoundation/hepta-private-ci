# HIA Core drift_accumulate V1

本目录将受控漂移账本的单行更新写成完整 HIA Core v8 源：
\[
u_{\mathrm{new}}=\min\{N_{\mathrm{new}}Q,\ u_{\mathrm{old}}+N_{\mathrm{new}}a\}.
\]

状态为 **SOURCE_ONLY_NOT_VERIFIED_OR_EXECUTED**。源码有一个函数、一个block、21个操作和五个u64参数；包含全部计数、dyadic分母、漂移范围和旧账本不变量检查。动态分母覆盖全部 \(Q=2^s,\ s=0,\ldots,20\)。所用7类操作属于所读 Hepta Safe Core profile1 的闭合集合。

- drift_accumulate.core.json：完整待验证 Core 源。
- METHOD_AND_BOUNDS_V1_ZH.md：全输入合法域、无溢出、return/abort及统计账本衔接证明。
- FIXED_CASES_V1.json：预先固定的10正常、12abort案例，所有u64字以十进制字符串保存。
- BASIS_IDENTITIES_V1.json 与 basis/：准确来源和原始数学/实现上下文。
- SOURCE_SCOPE_V1.json、SOURCE_FREEZE_V1.json：本次工作范围与完整文件身份。

该内核只更新一行的整数账本。完整行集合、版本、观测、固定失败预算和临时候选/代理误差由外部整表接口承担。每个变化行都要更新，含没有本步观测的行。

后续需要独立源码复核、实际工具链与最终ELF的全输入模型验证，以及一次受监督的22例native执行。当前没有新native结果，没有整表HIA集成或完整HCSN/NDU网络原生化结论。实际host成本、自然校准和global neural optimum仍没有由本切片建立。
