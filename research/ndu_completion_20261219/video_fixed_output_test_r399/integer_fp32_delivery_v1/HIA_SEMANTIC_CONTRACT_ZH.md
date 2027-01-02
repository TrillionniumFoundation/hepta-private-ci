# HIA 整数迁移的语义合同（尚无 HIA 实现）

SOURCE_ONLY。尚未读取本次可用 HIA 文法/完整原生 profile，未生成 Core、机器码、证明或 native workload。
此前五 u64 NDU 接受门是不同函数，不是本像素混合核；其执行成绩不能覆盖这里。
Python 的 41 个高层宽整数操作也不是 41 条 u64 指令。

## 必须保持的函数

输入：Cword、Fword、p、k；合法域及零规范化与 PROOF_ZH 完全同一。
输出：唯一 RNE32((1-p/2^k)C+(p/2^k)F) 位型。
错误：域外输入明确拒绝/abort；不得把错误输出解释成一个接受的像素，也不得饱和、clip 或静默换权重。

## 一个可表达整个域的候选 ABI

以下仅是待文法审查的语义 ABI，不是现有 HIA 指令声明：
- Cword/Fword 用 u64 容器时要求高 32 位全零。
- p 用 (p_hi,p_lo) 两个 u64 limb 表达 p_hi·2^64+p_lo。
- p_hi 只能 0 或 1；若 p_hi=1，必须 k=64 且 p_lo=0。
- k 为 u64 中的 0..64。
由此可表达 p=2^64；只传一个 u64 p 会遗漏合法 w=1 端点，除非另有显式端点标签及证明。
输出位型可用 u32 或高 32 位为零的 u64；状态/异常契约须由实际 profile 固定。

## 宽整数证明义务

Nc/Nf 至多 150 bits；两项非负乘积及和最多 214 bits，可放四个 u64 limb。
实现必须对完整非负数学整数乘积/和正确处理 limb carry；不能把低字溢出任意当结果或忽略高 limb。
所有合法完整整数小于 2^214，四 limb 高 42 bits 必须零。这是宽整数界，不代表任意中间单 limb checked-add 不会溢出。
2^k、2^d 和变量移位可能跨 limb；d≤190。移位余数为零时不能执行具有未定义/拒绝语义的 shift-by-64。
bit_length(T) 必须对 T=0 先分支，对非零返回精确最高 bit 位置。
除数为 2^d，因此商/余数可通过经证明的跨 limb 移位/掩码实现；是否采用这一路径取决于实际文法。
平局判断要同时核 2r 与 2^d 及截断 significand 的低位，不可只做 round-half-up。
normal carry、subnormal→normal、规范 +0、输出 1 都须与原分支精确对应。

## 后续准入证据

需先读取实际 producer/validator/runtime 的源码与 profile，确认可用宽整数构造、错误和生命周期语义。
再冻结源/ABI/机器对象及独立目标规格，经过该环境的标准准入与验证路径。
有限 26 个边界可移作冻结 workload 的一部分，但不能代替全输入语义证明。
全域证明应明确可信 Core/位运算/链接/机器执行假设；不得把本纸面证明写成 HIA 已认证。
此包没有 HIA artifact、receipt、费用测量或启用标志。
