# Q48 → F64 checkpoint 的上限边界反例与条件证明

日期：2026-12-30。独立审查对象：`tools/hcsn/streaming_theta_20261230/native/inference_adapter.py`、`qualify_inference_adapter.py`、`INFERENCE_PROTOCOL.json`、`INFERENCE_EXECUTION.json`。

## 1. 结论及审查范围

现有 opt-in inference consumer 的宿主整数域检查、输出预检查和显式 `no_grad` 约束，与此前单独审查的 scalar ABI 一致。已有记录中的 21/21 检查、72 个 tensor 比较、父进程 21,867 次和子进程 3,330 次 native 调用（合计 25,197）可以从源码和结果逐项对应；当前文件、保存的三个源码快照、执行清单及 ELF 的 SHA-256 均与记录吻合。

但是，**把内部精确 Q48 words 导出为 F64，再从 F64 恢复，并非仅有一个小的读出误差：靠近状态上限时，它可以改变下一步是否被接受。** 下文给出同一量化系数、同一后续 drive 下，连续执行可接受而 F64 checkpoint 恢复后被正确拒绝的反例。

本审查没有重新运行旧资格套件，没有调用 ctypes/native image，也没有运行新的 Torch consumer。反例的宿主系数和整数结果仅用 Python 标准库 `math`、Python 整数及 `float` 转换进行了只读数值核对。以下整数等式另有直接算术证明，不依赖有限测试。PyTorch 实际导出/恢复及 native 路径的复现由实现代理独立承担。

这不是旧 HIA scalar 的算术错误，也不否定旧 21 项有限资格结果。旧 protocol 已声明 F64 continuation 为近似接口；需要进一步明确的是：该近似也可能影响边界接受性。已测 high-q 区间 `[2048, 2048.5]` 没有覆盖本反例的上限附近。

## 2. 已审查的整数契约

令

\[
S=2^{48}=281474976710656,\qquad U=2^{60}=4096S.
\]

单步映射为

\[
F_{A,Z,G}(Q)=\left\lfloor\frac{AQ+ZG}{S}\right\rfloor.
\]

接受域为 `0 <= Q <= U`、`0 <= A,Z,G <= S`，并且 `F(Q) <= U`。宿主在转换为 `ctypes.c_uint64` 之前检查这些整数范围，并检查

\[
AQ+ZG < (U+1)S.
\]

由于分子是非负整数，这恰好等价于 `floor((AQ+ZG)/S) <= U`。使用 `>= (U+1)S` 拒绝是正确的；改成 `> US` 会错误拒绝量化结果合法的一部分输入，不能用这种方式修补 checkpoint 问题。

## 3. 精确反例

在现有宿主系数公式中取

\[
\lambda=\frac{0.75}{4097},\qquad \Delta t=\frac{4097}{S}.
\]

在本次标准库核对环境中，当前公式

```python
A = round(math.exp(-rate * dt) * S)
G = round((-math.expm1(-rate * dt) / rate) * S)
```

产生 `A=S-1`、`G=4097`。这是对本次宿主浮点计算的记录；下面的整数证明只以这两个量化值为前提，不声称所有 libm 都有完全相同的系数量化。

初态和两次输入取

\[
Q_0=U,\quad
Z_1=\left\lceil\frac{4095S}{4097}\right\rceil
=281337571303426,\quad Z_2=S.
\]

两次 drive 分别为 `Z1/S` 与 `1.0`。`Z1 < 2^48`，所以 `Z1/S` 可由 F64 精确表示，重新量化仍等于 `Z1`。所有输入都在所声明的宿主域内。

由于 `2^12 ≡ -1 (mod 4097)`，故 `S=2^48 ≡ 1 (mod 4097)`，并有

\[
4097Z_1=4095S+2.
\]

第一步分子是

\[
U(S-1)+4097Z_1
=US-U+4095S+2
=(U-1)S+2,
\]

因此

\[
Q_1=U-1.
\]

不经过 F64 状态重新导入的第二步分子为

\[
(U-1)(S-1)+4097S
=US-U+4096S+1
=US+1,
\]

所以

\[
Q_2=U.
\]

连续两步均被正确接受。第二步分子虽严格大于 `US`，但它小于 `(U+1)S`，正好展示为什么输出 guard 必须按 floor 后的结果判定。

### F64 checkpoint 后的不同结果

`Q1=2^60-1` 不能由 F64 精确表示。它到 `2^60` 的距离为 1，到下一个较小可表示数 `2^60-128` 的距离为 127。在通常的最近舍入下，它导出为 `2^60`，物理状态成为恰好 `4096.0`。重新乘以 `S` 并取整数，得到

\[
\widehat Q_1=U.
\]

相同后续输入的分子因此变为

\[
U(S-1)+4097S=(U+1)S,
\]

恢复后的下一步为 `U+1`，必须被宿主输出 guard 拒绝。

| 路径 | 第二步输入状态 | 第二步结果 | 正确接受性 |
| --- | ---: | ---: | --- |
| 内部 Q48 words 连续执行 | `U-1` | `U` | 接受 |
| F64 状态导出后恢复 | `U` | `U+1` | 拒绝 |

差异只需要丢失 1 个 Q48 word。放松 guard、调整旧比较阈值或把恢复状态钳制回上限，都不能恢复原始的精确状态语义。

## 4. 标准库核对代码与观察值

以下代码不加载 Torch 或 ELF，也不调用 native：

```python
import math

S = 1 << 48
U = 1 << 60
rate = 0.75 / 4097
dt = 4097 / S
A = round(math.exp(-rate * dt) * S)
G = round((-math.expm1(-rate * dt) / rate) * S)
Z1 = (4095 * S + G - 1) // G
Q1 = (U * A + Z1 * G) // S
Q2 = (Q1 * A + S * G) // S
exported = round((float(Q1) / S) * S)
resumed = (exported * A + S * G) // S
```

观察值：

```text
rate = 0.000183060776177691
dt = 1.4555467942045652e-11
A = 281474976710655 = S - 1
G = 4097
Z1 = 281337571303426
Z1 / S = 0.9995118379301928
round((Z1 / S) * S) = Z1
U - Q1 = 1
U - Q2 = 0
exported - Q1 = 1
resumed - U = 1
```

## 5. 可以证明的近似边界

### 单次 F64 导出的 word 误差

在 `0 <= Q <= 2^60` 上，按 F64 最近舍入，整数 `Q` 的最大舍入误差为 64。`2^60` 以下最高 binade 的相邻 F64 整数间距为 128，而 `2^60` 本身精确可表示。缩放 `2^-48` 及重新乘以 `2^48` 不改变这一结论，因为这里是有限、正常数的二进制幂缩放。

故导出/重新量化的单次 word 误差满足

\[
|\widehat Q-Q|\le64,\qquad
\left|\frac{\widehat Q-Q}{S}\right|\le2^{-42}
=2.2737367544323206\times10^{-13}.
\]

已有记录测得最大 64 与该边界相符，但测量本身不是这个全域结论的证明。

### 相同量化输入下的非扩张性

若 `0 <= A <= S`，对非负整数 `d`，

\[
0\le F(Q+d)-F(Q)
\le\left\lceil\frac{Ad}{S}\right\rceil\le d.
\]

因此，相同 `A,Z,G` 下该整数更新对整数状态是 1-Lipschitz。这个条件允许两条轨迹逐步使用同一组随时间变化的量化系数和 drive；并不要求这些值恒定。

由此，一次 F64 checkpoint 引入的至多 64 word 偏差，在后续相同量化输入下不会自行扩大。但这**不能保证两条轨迹都仍被接受**。一个充分条件是精确轨迹的每个后续状态都至少保留 64 word 的上限余量，即 `Q_t <= U-64`。反例恰好没有这种余量。

多次 F64 checkpoint 会再次引入舍入项；粗略最坏界可按 checkpoint 次数累加。这里没有证明完整模型前端在不同分段方式下产生完全相同的量化 drive，也没有据此证明整个模型的统一误差界。

## 6. 新 typed exact-state 路径的审查要点

修复精确 continuation，应新增携带整数 words 的类型与明确版本的 codec；原 F64 接口继续保留其近似语义。至少应满足：

1. 持久化原始 u64 words，严格检查每个值属于 `[0,U]`；读出可以是 F64，但读出 tensor 不得重新成为精确状态来源。
2. 固定并验证版本、尺度、shape、batch/width/mode 顺序、payload 长度与 byte order；拒绝截断、尾随字节、不一致计数和未知版本。
3. 在开始任何恢复后的 native 调用前，检查保存的有序 rates/量化 coefficients/dt/image profile 与当前执行 profile 一致。模式重排即使不改变 shape，也会改变状态意义。
4. 首次从 F64 初态量化可作为一个明确的初始化操作；它不等于恢复曾丢失的原始 Q48 低位。
5. 保留原输出 guard 和旧证据。新的精确路径应独立记录边界反例、codec 往返及跨进程执行证据。
6. 这个 codec 仍是实验数值状态格式。它本身不提供 durable Cell owner、原子提交、writer fencing、崩溃恢复一致性或模型升级迁移协议。

## 7. 本次核对的证据标识

以下是审查时现有 inference consumer 的标识，新 typed 路径不应改写这些既有记录：

- `inference_adapter.py`: `c8c05c011675e790ba0826a9e9c7e8f19179f34f5d92794754b6933619ad12a6`
- `qualify_inference_adapter.py`: `217c0eaf2133f0ea34a30712f7fc72bf1a71fadb35ff2396391c1a90afd02eed`
- `INFERENCE_PROTOCOL.json`: `4fb44cabae1b9b1d210075c9eb0c49f9627a2fadcbcbc0f51d4be50e51e9987c`
- `inference_results/local_v1/RESULT.json`: `1f006035c592caa9f9c77e30ff877339cff8a24e45b37797d62f3c6e50c20108`
- Native ELF: `a2d1a32490b4286f2cad05c277a6df31de977c4e1de32a6194dda2472ee406a1`
- HIA scalar source: `e154cf0f0bb1db21729b2295e109e59bf1f17de2598182c4354715f67eda154e`

调用数核对：五个 full-model case 共 `13,764` 次；恢复检查父进程的完整 17 步为 `5,661` 次、7 步 prefix 为 `2,331` 次；later-step guard 之前另有 `111` 次合法调用，父进程合计 `21,867`。独立子进程的 10 步 suffix 为 `1 × 10 × 3 × 111 = 3,330` 次，总计 `25,197`。子进程记录 PID 23、父进程 PID 2、return code 0，并校验 checkpoint digest，代码确实重新构造 consumer、重新加载 ELF、strict load state_dict 后执行 suffix；这支持“新进程中的正常保存/载入 continuation”这一有限声明，不支持“崩溃后的 durable Cell 恢复”声明。

## 8. 有界整数输入盒的不变区间：独立核验

本节是对声明的整数递推的条件证明，没有运行旧套件。设所有数值均为整数，`S=2^48`、`U=2^60`，且未来每一步允许的输入满足

\[
0\le A_t\le\overline A\le S,\qquad
0\le G_t\le\overline G\le S,\qquad
0\le Z_t\le S.
\]

首先考虑完整 Cartesian 输入盒，即上述三个取值区间中的任意组合都允许；这不等于要求真实指数系数能独立变化。

### 8.1 严格不等式是充要边界

固定非负整数 `H<=U`。递推对 `Q,A,Z,G` 单调不减，因此 `[0,H]` 对整个输入盒是整数不变区间，当且仅当最坏边界输入满足

\[
\left\lfloor\frac{H\overline A+S\overline G}{S}\right\rfloor\le H.
\]

对整数分子，这等价于严格不等式

\[
H\overline A+S\overline G < (H+1)S.\tag{1}
\]

若左边等于 `(H+1)S`，输出就是 `H+1`，所以不能把 `<` 改成 `<=`。若左边仅略大于 `HS` 而仍小于 `(H+1)S`，输出仍是 `H`，所以也不能把条件收紧成 `<=HS` 后再称其必要。

条件 (1) 成立且 `0<=Q0<=H` 时，每一步都保持 `0<=Qt<=H<=U`；这由上述单调边界逐步归纳即可。它同时保证这些更新通过 native 输出域检查，但不额外证明编译后机器码对声明源码的完整 refinement。

### 8.2 当 Abar<S 时的最小整数 H

令 `D=S-Abar>0`。条件 (1) 等价于

\[
HD>S(\overline G-1).
\]

因此最小非负整数解恰好是

\[
H_{\min}=\max\left(0,
\left\lfloor\frac{S\overline G-S}{S-\overline A}\right\rfloor+1\right).
\]

这是数学 floor，分子为负时也必须向负无穷取整，不能替换成向零截断的整数除法。特别地，`Gbar=0` 给出 `Hmin=0`，`Gbar=1` 给出 `Hmin=1`。

要覆盖已给定的初态 `Q0`，最小可选整数上界为 `max(Q0,Hmin)`；它必须不大于 `U`。如果 `Hmin>U`，则整个声明输入盒在当前 native 状态域内没有形如 `[0,H]` 的统一不变区间。这个结论并不排除某个更小的实际关联输入集合存在不变区间。

本文件反例中的 `Abar=S-1`、`Gbar=4097` 给出

\[
H_{\min}=4096S+1=U+1.
\]

所以它确实没有覆盖整个 `0<=Z<=S` 输入盒、同时位于 `[0,U]` 内的统一不变区间。已证明合法的两步连续执行不与这一长期结论冲突。

### 8.3 当 Abar=S 时

- 若 `Gbar=0`，则 `Q'=floor(QA/S)<=Q`，每个 `[0,H]` 都保持不变。
- 若 `Gbar>=1`，完整输入盒允许恒定选择 `A=S,G=1,Z=S`，于是 `Q'=Q+1`。任意有限 `[0,H]` 在 `Q=H` 都不能保持；从较小初态出发反复使用该输入也会到达上限。实际 native executor 会在输出域检查处拒绝继续，而不是合法地返回域外状态。

### 8.4 与真实指数系数的关系

对由共同 `rate,dt` 产生并量化的 `(A,G)`，可达系数通常是相关集合。独立取 `Abar` 与 `Gbar` 后的 Cartesian 盒可能包含从未共同出现的系数组合。因此：

- (1) 对整个盒是充要条件；对真实关联子集，它仍是一个保守的充分条件。
- 从完整盒不满足 (1)，不能直接推出真实关联系统没有不变区间。
- 真实子集可直接检查所有允许的关联组合是否满足 `H*A+S*G<(H+1)*S`，或证明该分子的关联上确界满足同一边界。
- 当 `Abar=S,Gbar>=1` 时，若要把不存在有限不变区间的结论用于真实关联集合，必须证明其中确实允许某个 `A=S,G>=1` 的组合反复出现；仅有两个分开的上界不足以保证这一点。

以上是 scalar 整数状态域的结论，不证明整个 HCSN/Hepta 图的稳定性、学习有效性或 RSI。
