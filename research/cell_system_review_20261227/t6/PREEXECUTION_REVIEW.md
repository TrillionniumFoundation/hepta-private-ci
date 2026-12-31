# T6：训练区间接受准则的独立数学与代码审查

日期：2026-12-27。审查对象：`research/cell_system_review_20261227/t6`。

**结论：修正后的实现未发现阻塞这个有限、已知模型实验的数学或代码问题。** 当前判据足以保证每次被接受的 adaptive 更新使指定的精确训练目标严格增加，从而排除接受状态之间的重复与二周期。它不保证找到可接受候选、达到驻点、全局最优或改善 assessment。

本审查只读取源码、已有回归快照和实现者提供的固定检查结果，并进行 AST/JSON 静态解析与文件身份核对。没有生成新族数据、运行训练/native、改动 T5/T6 源码或发起科学实验。**实际实验仍须等待 root 完成 GitHub 冻结并提供真实冻结 commit。**

## 1. 已关闭的审查发现

1. 初稿 protocol 缺少 `parameter_bound_q32`，runner 会在第一次两个 native 调用完成后抛出 KeyError。实现者已补入 `3865470566`，并将 `validate_protocol` 放在新族生成和 native 初始化之前。当前 runner 直接读取的全部 protocol 顶层键均存在；固定种子、方法、尺寸、Q32 限制及总预算都先行核对。
2. 初稿 `down/up` 仅检查 nextafter 的输入有限；最大有限数向外移动会得到 infinity。实现者已增加输出有限检查，`multiply` 也显式拒绝四个端点乘积中的任何非有限值。这使 METHOD 中的失败关闭表述与实现一致。
3. 初稿“不做 learning-rate search”容易与回溯线搜索本身混淆。当前 protocol、README、METHOD 已区分：训练内 line search 是预声明算法的一部分；没有结果驱动的外部超参调整或 assessment 调参，每个拒绝候选计入预算。
4. root 要求的旧回归最终改善比较也已使用 `Fraction.from_float(lower) > Fraction(decimal_floor)`，避免用 `1e-12` 的浮点近似代替精确十进制阈值。

## 2. 精确目标和输入语义

令共同参数为 \(t=\theta_0=\theta_1\)，\(S=2^{32}\)。参数 \(t=q/S\)、投影后的实际差值 \(d=(q'-q)/S\)，以及策略概率 \((S\pm q)/(2S)\) 均在当前整数范围内被 binary64 精确表示。这里不把提议步长冒充实际投影位移。

保存的每个 world 浮点常数代表其准确 dyadic 有理数值。譬如机器中的 0.6 是该 binary64 数，而不是重新解释的 \(3/5\)。训练目标 \(U(t)\) 是固定 12 个保存世界的有限 Bellman 多项式目标均值。JSON round-trip 使用这些保存数；本方案没有重写旧数据的数值含义。

严格说，保存的 \(p\) 与浮点计算的 \(1-p\) 作为两个实数常数相加，有时与 1 相差一个极小舍入量。区间证明针对实际保存权重定义的多项式，不需要假定这些 dyadic 行的精确和必为 1，也不应为此暗中重新归一化旧输入。概率模型近似解释与这里的精确数值目标应区分。

## 3. tied derivative 正确，没有二倍系数遗漏

记

\[
T_{sn}(t)=\sum_a\pi_t(a)P_{san},\quad
c_s(t)=\sum_a\pi_t(a)r_{sa}.
\]

区间实现同时递推值和共同参数的导数：

\[
z_s=\sum_nT_{sn}V_n,\qquad
z'_s=\sum_n(T'_{sn}V_n+T_{sn}V'_n),
\]

\[
V_s=c_s+\beta z_s+\gamma z_s^2,\qquad
V'_s=c'_s+(\beta+2\gamma z_s)z'_s.
\]

这正是链式法则。对两个独立参数的原梯度 \(g\)，共同参数导数满足 \(U'(t)=g_0+g_1\)。shared_broadcast 的每个坐标是 \((g_0+g_1)/2\)；归一化后共同方向仍是该和的符号。接受判据使用 \(U'(t)d\)，等于两个实际坐标位移与原梯度的内积，没有把 broadcast 的半因子错误地带入 Armijo 阈值。

## 4. 向外区间包含关系

在声明的 nearest IEEE binary64、渐进下溢环境下，每个有限基本运算先正常舍入，再各向外移动一个相邻浮点数，得到包含准确实数结果的端点。加减按单调端点组合；乘法检查四个端点积并取最小/最大；除以小于 \(2^{53}\) 的正整数使用准确表示的分母。负 gamma、跨零区间及小量下溢都由这些区间运算覆盖。

`multiply(z,z)` 即使因为同一变量重复出现而过宽，仍然包含真实平方；没有把依赖性过估计当成精确性。均值中的求和与除以 12 也向外扩展，不能直接以普通浮点平均代替。

输入单点包含、每个运算保持包含、有限次递推保持包含，因此 `world_bounds` 与 `training_bounds` 包含指定的实数 utility 和 tied derivative。更新后的 `down/up/multiply` 对非有限输入、端点溢出或乘积立即抛错。

固定十进制 floor \(\tau=10^{-12}\) 先构成准确 Fraction，再与转换后的准确浮点有理数比较，必要时向正确方向扩展。因此 floor 的区间不会将一个略小的浮点近似当作精确阈值。

实现者提供的 `PREFLIGHT_CHECKS.json` 记录 27 个固定 Fraction 包含检查全部通过，覆盖正/负/零 gamma、三个共同参数和 H=1,2,4，且声明没有新族数据或 native 调用。本审查读取了该结果，没有另行执行它。有限样例是实现证据；包含关系本身依赖上述逐操作论证和浮点环境假设，而非样例覆盖所有输入。

## 5. 接受规则确实推出严格训练改善

设

\[
\Delta=U(t+d)-U(t)\in[L_\Delta,H_\Delta],\qquad
D=U'(t)d\in[L_D,H_D].
\]

令 \(c=1/4\)、\(\tau=10^{-12}\)，并令 \(H_A\) 是 \(c\max(0,H_D)+\tau\) 的向外上界。代码仅在

\[
L_D>0,\qquad L_\Delta\ge H_A
\]

时接受。于是

\[
\Delta\ge L_\Delta\ge H_A
\ge c\max(0,H_D)+\tau
\ge cD+\tau>\tau>0.
\]

这比只检查普通浮点 `after-before > 0` 更强。即使普通梯度方向有舍入误差，实际候选也只有在独立区间计算确认其方向和改善时才被接受。

对固定确定性训练目标，同一参数状态具有同一准确目标值。严格增加的接受路径不能再次回到任一已访问接受状态，所以不能形成二周期或更长的接受态周期。拒绝后的 hold 不属于新接受状态；代码正确地分别记录 proposed、accepted、rejected。

附加 floor、区间宽度、Q32 网格和 48 次预算都可能阻止进一步接受。缩小步长不是“一定成功”的证明；计算梯度为零、最小步长拒绝、实际位移为零或预算耗尽，都不意味着精确驻点或最优性。普通浮点评分是辅助诊断，严格保证针对上述准确训练目标。

## 6. native、预算和评价时序

两个 tied 坐标保持相等。非零归一化方向各坐标准确为 +1 或 -1；在现有单位 modulator/scale 合约下，任意候选整数 step 都准确给出各坐标 \(\pm\text{step}\) 的 native delta。候选 step 位于 `[1,S/32]`，参数投影使用实际整数 bound。这里没有依赖小梯度的 Q32 近似来证明单调性。

| 项目 | 代码审查结果 |
| --- | --- |
| 新族 | 276001–276024，24 族，两个臂，各 12 train/32 assessment，H=10 |
| 旧回归 | 275001、275005、275024；从零重用保存训练 world，只运行 adaptive |
| 旧比较终点 | 原 T5 第 48 步终点；没有挑选循环中的有利一相 |
| 候选预算 | 每 fit 最多 48 次；拒绝、零实际更新均计入已提出候选 |
| native 上限 | \((24\times2+3)\times48\times2=4896\) 次标量调用 |
| 拒绝后的 step | 原地保持，下一次整数减半；接受后保留，不 reset 或增大 |
| 提前停止 | 真实记录 unused；计算零梯度时不虚构 native 调用 |
| 额外计算 | 两臂都计算 gradient、reference、候选 score 和 interval；最后零梯度诊断也计数 |
| 已保存记录 | 每候选写曲线；native intent/validated return 保留原 fsync journal 与模糊调用不重试规则 |
| assessment | 全部新/旧 fits 和 native receipt 保存并关闭 native 后，才生成新族 assessment；旧回归不生成 assessment |

这是共同的最大候选预算，而非相同实际调用量、FLOPs、能耗或云费用。不同提前停止会造成不同实现成本。训练回溯本身是公开的 line search；它不是独立 assessment 上的参数选择。

## 7. 冻结与结论边界

`run_bounded.py` 在启动前核对 source lock 指定文件，在结束后再次比较；独立 attempt 必须不存在，子进程有 CPU/wall/地址空间/文件上限。`--freeze-commit` 记录 root 提供的 40 位 commit，但它本身不会向 GitHub 证明该 commit 真实包含当前文件。因此 **root 的真实远端冻结与内容核对仍是必要前置步骤**，不能把任意格式正确的字符串当作独立托管。

执行后还需核验完整 journal、实际调用数与候选数关系、全部接受判据、源码未改变，以及三个旧回归各至少有一次接受和准确 final-gain 下界超过 floor。无循环若仅由全程拒绝得到，不满足本协议的机制资格。

本审查支持冻结该有限训练机制实验；没有提前声称旧回归已修复或新族 assessment 已获胜。它也不关闭未知模型学习、独立数据 custody、生产 owner、完整 HIA 前向/梯度或通用 RSI 的 blocker。

## 8. 最终审查文件身份

| 文件 | SHA256 |
| --- | --- |
| `interval_model.py` | `37bc414fa13aff46a3dca256960263690948279f20e5f3111fd8cbfc6f3dcc20` |
| `run_monotone_ndu.py` | `5435b78a6c1ffbe433753de1caf74d1cbe8c9e68b96336754ef05080927da2bc` |
| `run_bounded.py` | `99b5ff3368fae7d99ebb26194b751154507a3af916ce089b34e45b4cc6ed9cd0` |
| `PROTOCOL.json` | `c944777ea95a4c274b1d493b9e3106d68eae03732c768288ef03a1f696b76d86` |
| `METHOD.md` | `c69904ee06ec660e1c44556ac505f80fd592660f3256bfb41c365b7a7c5c36c6` |
| `REGRESSION_INPUTS.json` | `37ef52db191f298738fae1050183af1eeb6b4f9e399e81ebded2427c7a66e47d` |
| `REGRESSION_SOURCE_MANIFEST.json` | `f178eb43d10c7bbe5f8f61666f99b667397c2ec42d15f8808e3fd5fec6fc7d0e` |
| `PREFLIGHT_CHECKS.json` | `c2fb803e4b4d0c9af78e6e1b821aaab35990a1742cbdbd4ba6e1972152395d2f` |

若 root 在冻结前更改上述任何文件，应记录新身份，并针对变更重新审查相关结论；本表不冒充后续版本的身份。

完成报告时，已只读核对新建 SOURCE_LOCK.json 的 24 个条目，全部与当前字节一致，涵盖实际导入的 T4 模型、wrapper、整数 oracle、qualifier 及 native image。锁文件 SHA256：`79094f62bc11e67bf3a850e6b1320bdd0a0e8508c6d87253caf3100fb2894010`。这仍是本地内容核对，不代替 root 的 GitHub 冻结。
