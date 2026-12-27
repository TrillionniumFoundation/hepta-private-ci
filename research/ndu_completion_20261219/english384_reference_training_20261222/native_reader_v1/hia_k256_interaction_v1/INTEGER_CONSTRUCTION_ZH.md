# HIA K256 交互项：精确整数构造与验证范围

日期：2026-12-22（用户时区 America/New_York）。

本候选把已经由实际 Python 88 条输入核验的 K256 交互项单独写成 HIA Core。
候选含一个函数、三个块、34 个操作。此文件发布时尚未调用 HIA 编译或原生执行。

## 数学接口

令 Q=2^24，原投影 p_L,p_R 均在 [-8Q,8Q]。
公开输入采用无符号偏移 x=p_L+8Q、y=p_R+8Q。
函数首先检查 x,y≤16Q；不满足则执行 bounds trap。
合法输入的目标值为

J = -RNE_even(7(p_L+8192)(p_R+8192)/131072)。

返回值是 J 的 64 位二补码无符号表示。调用者解码为有符号整数后使用。
这没有更改原模型四槽的投影、控制项、clip、Q32 缩放或合法动作规则。

## 整数等式与边界

1. cut=8Q-8192=134209536，因此 x-cut=p_L+8192，右侧相同。
2. 两个 wrap subtraction 和 select 计算精确绝对值。未被选取的模减法也合法；
   不会引入带溢出 trap 的推测执行。
3. 每个绝对值最多 134225920。缩放分子最多 126116183198924800，
   严格小于 2^57，故两个 u64 checked multiplication 均不溢出。
4. 对非负分子 n，右移17位等于除以131072取商，
   与131071按位与等于余数。大于半数进位；恰为半数时仅奇商进位。
   因而 magnitude 是精确 nearest/ties-even 舍入值。
5. 相同符号的原乘积非负，J 为负；不同符号时 J 为正。
   最后一次模减法仅负责二补码编码，零值保持零。
6. 全合法域的 |J|≤962190118400，与 Rust 源中原交互边界一致。

## 冻结工作负载

原88条记录的两个 projection[1] 和 interaction_q24 来自
993d4125ac9d6a07903980597e603ff946c31649 中的实际 K256 fixture。
额外10条覆盖四个域角、零值、正负半整数的奇偶舍入；4条覆盖越界输入。
总102条。独立大整数有理表达式与已保存原88值逐条一致。
本构造没有重算原任务头、encoder、拟合器或 NDU oracle。

## 工具验证的分工

先请求 whole-program Core admission，再使用直接机器码后端生成 shared ELF。
对保留的实际 Core/object/ELF 请求 encoding_check 和独立 native lowering_refinement。
独立 native 结论仅在已发现的 unsigned scalar acyclic profile、
实际 checker/solver 和 caller/loader 假设之内有效，完整结果应原样保留。

功能执行使用同一冻结 Core 作为 baseline 与 candidate；
allow_unchanged=true 表示这轮目的是原交互项的原生正确性接合。
这个同一函数配对不提供优化加速比；expected_invocations=0，
未知 model/discovery 成本保留为 null，external_costs_complete=false。
任何实际失败、unsupported、unknown 或执行未完成结果均保留。

本组件没有完成整个任务头、整个 NDU 控制器或全模态模型的 HIA 迁移，
也不授予生产 slot adoption、网络访问或模型费用/时钟资格。
