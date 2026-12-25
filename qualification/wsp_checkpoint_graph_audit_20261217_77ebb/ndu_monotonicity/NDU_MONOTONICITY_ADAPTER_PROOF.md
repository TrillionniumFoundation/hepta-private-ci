# 当前 scalar NDU 的单调性，以及有限 DAG 的安全动作适配证明

日期：2026-12-17。范围：已固定源码的数学核验、Q32 离散语义证明和独立整数/有理数检查。不运行交易，不改变现场模型，不重新执行 Pocket4 native 二进制，不把本证明说成一般 NDU/FBSDE 的性质。

## 1. 结论

**当前 `evaluate_recursive_utility` 的实际递归聚合器在其允许域内，对 continuation value 非减；这一结论包含 signed Q32 ties-to-even 舍入和裁剪。** 因此可以把此前有限 DAG 的安全动作归纳证明扩展到一个明确条件：每个状态、每个合法动作的同一目标聚合器，对全部后继 continuation 坐标非减。

这个结果有两层边界：

1. 当前原生函数只接收一条有限、标量、零噪声的路径。它没有实现分支概率、Markov 控制图或一般随机 FBSDE。将它接到控制 DAG，需要额外给出固定且单调的分支聚合、共同完整状态与合法动作合同。
2. 当前 PRICE 调用满足数值域条件，但优化的是固定行上的带时间折扣的负 Brier。它不自动变成 ACT、信息获取、Continuation Q 或真实交易的统一目标。

## 2. 真实函数与来源绑定

Pocket4 已读取的 `native.py` SHA-256 是 `3d9457539ae4023e4c6d3bb76094277d981be220bdc6207a6a4da3aef53a58a4`；它声明 `SOURCE_SHA=78fdb0cf8537e3a84fc6e0a849707559c80881e8`。对应 CI commit 的真实 `recursive.rs` 与本次另核的 `07c9e395975298ac25d63885cd376c6a5548d489` 完全同 blob，避免把其他实验 checkout 中的新实现误认成当前接口。

| 源 | Git blob | SHA-256 |
|---|---|---|
| `codex-rs/hepta-ndu/src/recursive.rs` | `e471d92e69c160f9f5c82727e1ce6b7a1be0ed2d` | `8f5b71cbbc217d4b07a0d4797944eedf5d3c3bd3884cd6fbcb304a48318102fb` |
| `codex-rs/hepta-ndu/src/fixed.rs` | `eb6b1fe339c7ebdfc2d647cebebd899e7a0a507a` | `f400db811f757422339f5800de2451a7250bc582726c70c617138461ea52ead2` |
| HeptaTrader `laya_cell/native.py` | `cda71ffc685bdbb08d7fe0e6be59a54d16d955fd` | `3d9457539ae4023e4c6d3bb76094277d981be220bdc6207a6a4da3aef53a58a4` |
| HeptaTrader `native/main.rs` bridge | `11b0e6611ad20e775f74f5ea7c2a32d50584ec63` | `6f483a62ec5e0e2e859a57ec6ab19196accde67a45b483e4b793e858e818c5c1` |

原始来源：

- [与现场 source SHA 对应的 recursive.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/78fdb0cf8537e3a84fc6e0a849707559c80881e8/codex-rs/hepta-ndu/src/recursive.rs)
- [相同版本的 signed Q32 乘法](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/78fdb0cf8537e3a84fc6e0a849707559c80881e8/codex-rs/hepta-ndu/src/fixed.rs)
- [PRICE Python 调用映射](https://github.com/TrillionniumFoundation/heptatrader/blob/ffec655e69c610e0c4af41c00e3565e84edeb940/research/neuron_learning/laya_cell/native.py)
- [utility bridge 的转换、终端及边界](https://github.com/TrillionniumFoundation/heptatrader/blob/ffec655e69c610e0c4af41c00e3565e84edeb940/research/neuron_learning/native/main.rs)
- [NDU 实现范围说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07c9e395975298ac25d63885cd376c6a5548d489/codex-rs/hepta-ndu/RECURSIVE_UTILITY.md)
- [NDU FBSDE 规格及其非宣称](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07c9e395975298ac25d63885cd376c6a5548d489/docs/learning/NDU_FBSDE_SPEC.md)

这里证明上述源码与明确的 Q32 运算语义。没有声称本轮重新验证了已部署二进制的全部编译、ABI 或运行行为；原候选已有 receipt 和 binary 配置 pin 的证据范围保持不变。

## 3. 输入域与确切聚合器

令 \(Q=2^{32}\)，用大写字母表示 Q32 的 signed `i64` 原始整数。函数要求：

- 事件数量 \(1\le n\le512\)。
- 边界 \(L<H\)，终端 \(T\in[L,H]\)，每个即时效用 \(I_k\in[L,H]\)。
- 每个折扣的原始整数 \(D_k\in[0,Q]\)，即实数折扣在 \([0,1]\)。
- objective、episode、coefficient、units、terminal-outcome digest 非零；每个 event/preference digest 非零，event digest 不重复，sequence 严格为 \(1,\ldots,n\)。

它按以下顺序求值：

\[
V_n=T,\qquad
V_k=F_k(V_{k+1})=
\operatorname{clip}_{[L,H]}
\left(I_k+\operatorname{RNE}\!\left(\frac{D_k V_{k+1}}{Q}\right)\right),
\]

其中 `RNE` 是 nearest/ties-to-even。代码先在 `i128` 中相乘，按乘积绝对值的商、余数与奇偶性舍入，再恢复符号；加法和 clamp 也在 `i128` 中完成。

即时效用和 continuation 都允许为负。数学单调性要求固定 \(I_k,D_k,L,H\)，比较的是 continuation，而不是同时修改折扣、单位、目标或时间。receipt 的哈希、projection count 和 `DENY_ALL` authority 不是可作大小比较的效用坐标。

## 4. 包含量化的单调性证明

### 4.1 单步非减

任取允许域中的整数 \(x\le y\)。因为 \(D_k\ge0\)，有

\[
\frac{D_kx}{Q}\le\frac{D_ky}{Q}.
\]

nearest/ties-to-even 在实数线上是非减映射：映射到整数 \(m\) 的舍入区间位于 \([m-1/2,m+1/2]\)，相邻区间依次排列；偶数 tie 只决定共有边界属于哪一侧，不会颠倒顺序。signed 实现对负数也实现同一个 RNE，所以

\[
\operatorname{RNE}(D_kx/Q)\le\operatorname{RNE}(D_ky/Q).
\]

加上同一个 \(I_k\) 保序，固定区间的 clamp 也保序。因此

\[
\boxed{x\le y\Longrightarrow F_k(x)\le F_k(y).}
\]

同理，在其他输入不变时，\(F_k\) 对即时效用 \(I_k\) 非减；按反向归纳，整个路径对终端与每个即时效用坐标都非减。

### 4.2 输入域内不会因中间溢出破坏比较

对 integer continuation \(x\) 与 \(0\le D\le Q\)，未舍入乘积位于整数端点 \(0,x\) 之间。最近整数舍入不会越过这些整数端点，所以

\[
\operatorname{RNE}(Dx/Q)\in[\min(0,x),\max(0,x)].
\]

乘积最多需要 96 个 signed 位，处于 `i128` 范围内；舍入结果仍在 `i64` 内。两个 `i64` 原始值相加最多需要 65 个 signed 位，随后 clamp 到本来属于 `i64` 的 \([L,H]\)，转换安全。因此，对符合上述数值域的路径，数学保序不会被这个源码中的整数 wrap 或舍入溢出打断。

这不免除输入 provenance、摘要或序列验证；被拒绝的路径没有一个可以任意补成零的效用值。

### 4.3 只能保证弱单调

- \(D=0\) 时 continuation 全部被丢弃。
- \(D=Q/2\) 时，raw continuation 从 0 增至 1，RNE 从 0 仍为 0。
- clamp 饱和后，continuation 继续改善也可以不改变输出。

因此“所有状态不退步”不自动推出 root 严格提升。除了可达性，严格提升还要求相应路径确实传播差异，不能被零折扣、舍入平台或饱和完全消除。此前旧世界中 root 改变量为零，与这个性质相容。

## 5. 有限 DAG 的条件策略改进定理

设一个共同的有限有向无环状态图。对每个非终端状态 \(s\)、合法动作 \(a\)，已固定目标聚合器

\[
G_s(a,\mathbf v),\qquad
\mathbf v=(v_t:t\in\operatorname{Succ}(s,a)),
\]

并假设它对每个 continuation 坐标非减。父策略 \(\pi_0\) 的真实 continuation 值满足

\[
V^0(s)=G_s(\pi_0(s),V^0_{\operatorname{Succ}}).
\]

新策略的实际动作 \(a_s=\pi_1(s)\) 在全部状态满足

\[
\boxed{G_s(a_s,V^0_{\operatorname{Succ}})\ge V^0(s).}
\]

终端值使用同一个固定目标；若允许终端变化，也必须逐终端满足 \(V^1\ge V^0\)。从 DAG 末端反向归纳：若所有后继已有 \(V^1_t\ge V^0_t\)，则

\[
V^1(s)=G_s(a_s,V^1_{\operatorname{Succ}})
\ge G_s(a_s,V^0_{\operatorname{Succ}})
\ge V^0(s).
\]

故全部状态 \(V^1\ge V^0\)。这个证明不要求 \(G\) 线性、可微，也不要求严格折扣；有限 DAG 可以允许折扣 1。

对多套冻结 law \(\ell\)，分别使用同一 law 的 \(G_{s,\ell}\) 和父策略 continuation，定义

\[
\mathcal A(s)=\bigcap_\ell
\left\{a\in\mathcal L(s):
G_{s,\ell}(a,V^0_{\ell,\operatorname{Succ}})\ge V^0_\ell(s)\right\}.
\]

只要实际新动作属于这个交集，逐 law 的归纳分别成立。不能用最优 oracle 的 Q 替代父策略的 continuation，也不能在一套 law 上计算局部条件、到另一套 law 上宣称保留。

### 可用于 WSP 规划的接口

先以原目标、父策略和完整状态计算上面的安全动作集，再把新 Actor 的合法 argmax 限制在这些集合中。相同新表示和 legal mask 的多个真实状态必须有共同可选安全动作；交集为空时应拒绝该表示合并或扩大编辑族。神经头的约束编译仍可使用线性不等式，但最终必须检查真实量化/浮点 Actor 实际选出的动作，而非仅看优化器残差。

### 对接前必须固定的条件

1. **共同完整状态与终止结构。** 状态须包含目标需要的历史、剩余资源、时钟、偏好和未完成效果。换表示不能悄悄合并非等价状态。Reset 若形成环，不能继续称为本定理的有限 DAG；可以在已声明有限时域内显式展开，但须纳入全部状态。
2. **共同合法动作与固定目标。** 模型参数编辑改变动作选择，不得同时重定义奖励、终端观察、单位、法则或成功条件。若确实改变物理转移，需重新建立共同状态模型并用候选的实际聚合器核验，原证书不可直接沿用。
3. **同一求值语义。** 局部证书与最终策略求值必须使用同一舍入、裁剪位置和边界。实数裕量接近零时，需要离散精确比较或严格区间；不能把浮点负 slack 忽略为已严格证明。
4. **完整覆盖。** 条件须覆盖新策略可能到达的状态与全部支持后继；旧 rollout 中的少数样本不等于完整 DAG 证书。

对带分支的特例，若先用固定 \(p_t\ge0\)、\(\sum_t p_t=1\) 聚合 continuation，再使用上述单步 \(F\)，则实数期望聚合与 \(F\) 的复合单调。整数实现还需非负量化权、确定性保序加和和安全中间范围。`clip(E[V])` 与 `E[clip(V)]` 虽可分别单调，却通常不是同一个目标；不得在证明过程中互换。

## 6. 当前 PRICE 调用能套用到哪一层

实际 caller 对固定的 \(n\) 行构造

\[
I_i=Q32(-\operatorname{Brier}_i/n),\qquad
D_i=Q32\!\left(e^{-\max(0,t_{i+1}-t_i)/3600000}\right),
\]

最后一行 \(\Delta t=0\)。caller 要求 \(1\le n\le512\)、有限 loss 且 \(0\le\mathrm{Brier}\le2.00001\)。审阅的 Rust bridge 再检查数值有限、折扣属于 \([0,1]\)，用 ties-to-even 转 Q32；terminal=0，bounds=[-8,8]。

这些条件满足单调性域。因此在**相同行、相同顺序/时间、相同 n、相同 objective/units、相同终端及事件身份**下，若每一行候选 Brier 不大于父模型，转换后的每个 \(I_i\) 不小于原值，从而路径首值不会下降。小到一个量化平台内的改进仍可能不改变输出。

对本调用的非正即时值，\(\operatorname{RNE}(D x/Q)\ge x\)（当 \(x\le0\)），所以递推值下界不低于即时 Q32 值的总和；这比无条件把所有乘法舍入误差同号累计更紧。给定 loss 上界、n<=512 和 binary64 到 Q32 的有限舍入，量级约 [-2.000011,0]，远离 bridge 的 -8 下界。这个保守范围只用于说明当前 PRICE 映射不是通过强烈裁剪获得分数；它不是一般金融 NDU 支持界。

### 平均 Brier 改善并不充分

一个严格适用于该时间映射的合成反例：两行相隔一小时，\(n=2\)。

| | 父输入 | 候选输入 |
|---|---:|---:|
| 两行 Brier | [0,2] | [0.75,0] |
| 平均 Brier | 1 | 0.375 |
| 原生公式的 Q32 路径值 | -1580030169 | -1610612736 |
| 换成实数表示 | -0.3678794412408024 | -0.375 |

平均 Brier 下降，但早期错误增加，带时间折扣的效用反而下降。这是合成数学反例，不是当前 checkpoint 的新测评。它说明正确的 WSP 验证目标应是同一个实际递推请求，而不能只比较无权均值。

单改 ACT 而保持 PRICE 输出、固定行和时钟不变时，这个请求完全不变，因此目标适配仍需要新增真实动作后果与成本语义。当前 NDU receipt 不能证明已经完成了控制 DAG 的策略改进。

### 单位注册仍需单独闭合

审阅的仓库 bridge 仍使用字面标识 `fixed-discount-huber-units-v1` 和 `return-divided-by-100bps` 生成 coefficient/units digest，而 caller 送入的是负 Brier。数值单调性不依赖这些字符串的名称；但摘要非零或绑定正确不能证明它已具有 PRICE/ACT/金融目标的正确业务单位。源码中需要一个明确的 versioned 目标适配合同，且不得静默重解释历史 receipt。此项是源码层目标标识核验，不是本轮重新解析或重建已部署 native 二进制的声明。

## 7. 为什么不能推广为“一般 NDU 自动满足”

一般递归生成器可能不保序，特别是其离散化、噪声敏感项、估计条件期望、偏好状态与目标标量化都可能改变比较性质。即使连续模型有自己的比较定理，离散实现也须独立核验。

最小反例：共同两层 DAG，父子状态值从 0 改善到 1，但 root 聚合器为 \(G(v)=-v\)。root 在父 continuation 上的局部检查仍为 \(G(0)=0\)，子状态也改善；实际新 root 却由 0 降到 -1。因此没有坐标单调性，逐状态的一步不退步条件不足以支持归纳。当前 scalar API 明确拒绝负折扣，排除了这个反例，但并未因此证明其他 NDU 聚合器都排除了它。

对显式 Euler 形态 \(v+\Delta t f(v)\)，局部可微时至少要检查 \(1+\Delta t f'(v)\ge0\) 等相应条件；仅说生成器有界、Lipschitz 或连续系统稳定不够。多后继、Z 依赖与条件期望估计还需检查全部坐标与权重。无限时域、Reset 环或多重不动点需要另外的存在、唯一性/选解与比较证明。

## 8. 本次验证与复现范围

[verify_ndu_monotonicity.py](verify_ndu_monotonicity.py) 先核对四个实际来源文件的固定 Git blob/SHA，再使用 Python 精确整数与 `Fraction` 的 ties-to-even 进行独立检查：2,310 个极值/边界顺序对、50,000 个固定种子的顺序对，包含完整 signed i64 区间、折扣端点、舍入平台和裁剪。另生成上述平均 Brier 反例与非单调 DAG 反例。结果见 [NDU_MONOTONICITY_CHECKS.json](NDU_MONOTONICITY_CHECKS.json)。

全域主张来自第 4 节的数学证明；有限检查不是对无限域的穷举，也不是生产 Rust 函数重执行。运行环境未提供 rustc，因此本步骤明确标记 `native_rust_function_reexecuted=false`。没有模型训练、模型编辑、broker 请求或生产状态改变。

Q32 保序与有限 DAG 归纳的关键条件另经 runtime 子任务独立代数复核：非负折扣、整数端点舍入范围、i128 中间范围、共同状态/合法动作/law/终端，以及仅弱单调的结论一致。

复现示例（读取固定来源 checkout；输出到新的研究结果文件）：

```sh
python verify_ndu_monotonicity.py \
  --ci-root /path/to/hepta-private-ci \
  --price-native /path/to/heptatrader/research/neuron_learning/laya_cell/native.py \
  --bridge /path/to/heptatrader/research/neuron_learning/native/main.rs \
  --output NDU_MONOTONICITY_CHECKS.json
```

CI 文件必须匹配上述 `78fdb0…`/`07c9…` blobs；HeptaTrader 文件固定在 `ffec655e…`。不同版本或新的 HIA 乘法后端需要重新建立对应的保序与数值一致性证据，不能仅复用文件名。
