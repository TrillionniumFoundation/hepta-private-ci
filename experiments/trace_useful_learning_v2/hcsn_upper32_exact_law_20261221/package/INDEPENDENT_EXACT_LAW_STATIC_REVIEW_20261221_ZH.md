# 固定 sample 0 的精确人口 law 检查：独立静态复核

复核对象为 `upper32-exact-law-round0-sample0-v1` 的完整 `exact_law_v1.py`、`PROTOCOL.md` 与 `FREEZE.json`，并对照本轮实际使用的原 `hcsn_qvi.rs::law_step/deposit`、`reflected_ops.rs::reflected_law_step`。本复核没有执行脚本、模型、算子计算或新观测。提交审阅时 root 的精确计算尚未启动；后续结果需另以其真实收据为准。

固定身份：

- `FREEZE.json`：`0a0e4d121cd7cd3e36847e1736db9ac15b918609958db500de72e12788e1d4b4`。
- `exact_law_v1.py`，17,026 B：`a80e05ba27d21252de854ee49e38fc392a740ef1e727ee0e1fc4ee4c523b2ab2`。
- `PROTOCOL.md`，3,219 B：`0945c17d3b33bf2b7204d35840ebdfcab4b7c775c6397e3bf837f9ffd732e8de`。

**结论：未发现阻断已声明范围的数学或字段映射问题。** 下述“native-to-ideal”输出名称需要在发布说明中保持精确定义，但协议已给出定义，并不阻断当前计算。

## 1. 转移、反射与 age0

`apply_transition` 的 active source-column 循环与原 law 对应。对于 j=39，`r=kill` 的流出被直接加回 active[39]，等价于原 wrapper 的 top escape 回收；j=0 的 `l=kill` 进入向量位置 47，即 age[7]。旧 `p[40]` 即 age0，其 B3 deposition 加入 active；随后 age0..6 由旧 age1..7 覆盖，age7 保留新的底部流入。

重置与其他 active 流入在有理算术中可以交换求和顺序；这里没有偷偷把不同的浮点加法顺序当作逐位实现一致。每个 active 列明确核验非负率、非负 stay 和列和 1；B3 精确核验非负、和为 1、支撑在网格内。由此得到的 48 维 T 是非负列随机矩阵，作用在带符号向量时也有诱导 ℓ1 范数 1。

原状态的 escape 单独查为零。`state[1:49]` 正好取 40 active 与 8 age；没有将边界或 escape 混进人口向量。`step[...,1]` 正确读取 velocity，deposition 使用 `state[t+1][0]` 的新边界。

## 2. 常量、forcing 与独立恒等式

`Fraction(float)` 取的是源 binary64 常量的精确二进制有理值。`DT=F(0.1)/8` 与源码除以 8 一致，除法是 2 的幂缩放；`D=F(0.25)^2/2` 也精确。后续率、B3 多项式和求和不作中间浮点舍入。这是协议定义的理想分析算子，不是声称原生每个中间值都按有理数执行。

`DT/H=1/4` 的精确检查正确。`3/(2H)` 使用源 binary64 h，因此略小于十进制 30；协议没有混用近似常量。

独立 `h_action` 的首项 a0+a1、内部 a(j+1)−a(j−1)、末项 −a38−a39 与原 v 对 left/right 的符号一致。完整算子差 `(T−T*)p*` 和单独的 `DT/(2H) Δv H a* + old_age0·(d−d*)` 分别计算再逐分量比较，形成了实际独立的代数交叉检查。age1..7、与 v 无关的 kill 项正确消去；`sum f=0` 不依赖实际参考质量恰好为 1。

## 3. 真实质量因子与严格累计界

脚本从保存人口逐项求精确质量 M，没有用记录中的近似 sum 或强制归一化。非负人口给 A+R≤M，故质量加权 bound≤M·max-column 的检查正确。deposition 的 L1 差有直径 2 和 B3 全域 Lipschitz 两个有效上界，取其小者合法。

原生保存下一人口与理想分析转移的差分别定义为 ξ、ξ*，ν=ξ−ξ*。独立比较 `ν=e_next−T e−f` 和 `sum ν=sum e_next−sum e` 正确，保留了实际 native mass 漂移和边界更新舍入。

共同初态已精确核对。定义 s0=0、s(t+1)=T(t)s(t)+f(t)，那么 e−s 满足 q(t+1)=T(t)q(t)+ν(t)。由于每个 T 的 ℓ1 范数为 1，归纳得到

$$\|e_t-s_t\|_1\le\sum_{j<t}\|\nu_j\|_1,$$

以及

$$\|e_t\|_1\le\sum_{j<t}\bigl(\|f_j\|_1+\|\nu_j\|_1\bigr).$$

脚本不展开 s 的完整高精度轨迹，仍可以严格计算上述右侧并逐步验证第二个不等式。没有把未计算的有序乘积写成已算结果。

**发布文字应限制 `rigorous_native_to_ideal_error_bound` 的含义。** 它是这里定义的 e−s 的界，其中 forcing 使用保存的 reference 人口和实际控制量。它不是某一条单独的 native 人口 p 与从初态重新执行理想 law 得到的 q 的距离；ν中可以存在 ξ与ξ*的抵消，不能把它替代各自 ξ 的累积。它也不是两个新理想 feedback 模型之间的误差，更不能推出 Call/Risk、完整反馈或 CE 的保证。协议已有正确 s 定义，建议在结果旁重复该解释即可。

## 4. 范围和审计记录

二进制 reader 只取原文件第一个 sample block，同时校验整文件应有 32 个 block 的完整尺寸。固定 sample index 0 的 data index/label 从原 u32 文件读取；候选0..7、upper0..3、80步固定。

reference 4×80=320 个 cell step；candidate 8×4×80=2560；deposition 总数2880；reference一次作用320，candidate每步 Tp、Tp*、T(p−p*) 三次共7680，合计8000次。源程序的结束计数检查与此相符。CSV 的每步精确范数、质量、累计量与 f/ν 规范向量 SHA 对应；不是将向量本身全部保存，但可以从固定输入按固定程序重建。

源与输入在执行前后核验，输出 create-only。异常、预算超限或不完整 scope 必须按原退出/部分日志报告。此审阅没有预判执行能否在预算内完成，也没有把未来的计算称作已经通过。该结论限于固定、保存实际控制量条件下的有限路径代数，不推广到未执行候选、其余31样本、模型训练收益或普遍 BP 替代优势。
