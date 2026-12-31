# HIA 稳态半径切换：整数契约、误差方向与独立本地审核

日期：2026-12-31。该工作独立于已冻结的 affine migration Core 和 Colab morphology runner；未修改它们，未访问 x230，未发起原生提交。新增的是一个可复用的六词纯算术候选、生成器、冻结输入和独立 oracle。**本地解释不是 native 执行或 qualification。**

## 1. 新核心覆盖什么

旧 affine Core 计算迁移上界：

\[
U=\lceil A H/65536\rceil+b.
\]

本核心继续完成新的稳态参考半径下的正部截断：

\[
N=[U-S_{\rm next}]_+
  =\max(0,\lceil A H/65536\rceil+b-S_{\rm next}).
\tag{1}
\]

这一步对应分段定理中的“迁移后总误差包络 → 下一段初始超额”。它能覆盖半径增加导致超额变零、半径减小导致新的 forcing，以及有舍入的边界。它不求真实迁移矩阵范数、不观测实际 delayed history，也不证明任何 owner 的消息队列、epoch/fence 或采用行为。

新程序只有 26 个 op，使用与旧 19-op Core 相同的六种算子：const、int.sub.checked、int.mul.wrap、int.add.wrap、compare.ne、select。参数为六个 u64，单个 u64 返回值，无 buffer、指针、shift、除法或浮点算子。六词 scalar ABI 与已有 CMOV 工作的接口范围一致；这只是进入已知算术范围的候选，最终是否通过原生验证仍取决于实际 admission、lowering 和独立机器验证。

## 2. 精确输入契约

令 \(Q=2^{16}=65536\)，\(L=2^{40}-1\)。六词参数按固定次序为：

| 参数 | 范围 | 含义 |
| --- | --- | --- |
| gain，记为 A | \(0\le A\le2^{20}\) | 有效放大因子 \(\alpha=A/Q\)，最大 16 |
| history，记为 H | \(0\le H\le L\) | caller 已证明的完整延迟历史误差包络，以共同状态单位计 |
| quotient，记为 z | \(0\le z\le2^{44}-1\) | 不可信见证；必须等于 \(\lfloor AH/Q\rfloor\) |
| residual，记为 b | \(0\le b\le L\) | 同一单位下向上包络的迁移残差 |
| radius，记为 S | \(0\le S\le L\) | 同一单位下的**精确整数参考半径** |
| side，记为 t | \(t\in\{0,1\}\) | 不可信次序见证；1 要求 \(U\ge S\)，0 要求 \(U\le S\) |

在 \(U=S\) 时两个 side 值都合法，返回值均为 0。side 描述的是已经向上舍入的 \(U\) 与整数 \(S\) 的关系；不能把它解释成未舍入实数表达式的严格符号。

所有输入先做范围 guard。六词 u64 内违反任一上述语义条件即 trap。负数、浮点数、bool、超过 u64 的值或错误参数个数在调用前拒绝，它们不是本原生 ABI 的值域。

状态单位可以是 caller 选定的任意正数 \(u\)，但 H、b、S、N 必须使用同一单位。若跨版本采用不同范数或物理单位，其变换必须已包含在 caller 对 A 的上界证明中。不能把不同单位的数值直接相减。

## 3. 不使用新比较算子的精确正部

首先计算 \(P=AH\) 与 \(B=zQ\)，再执行两次 checked subtraction：

\[
r=P-B\ge0,\qquad Q-1-r\ge0.
\]

所以接受的见证恰好满足 \(zQ\le P<(z+1)Q\)，即 \(z=\lfloor P/Q\rfloor\)。随后用 compare.ne 和 select 计算 \(\delta=1\) 当且仅当 \(r\ne0\)，得到 \(U=z+\delta+b\)。

为避免引入尚未核验过的新 unsigned-order 算子，用 side 选择减法方向：

\[
{\rm larger}=\begin{cases}U&t=1\\S&t=0,\end{cases}
\quad
{\rm smaller}=\begin{cases}S&t=1\\U&t=0.\end{cases}
\]

对 larger−smaller 使用 checked subtraction。因此：

- \(t=1\) 仅在 \(U\ge S\) 时通过，并返回 \(U-S\)；
- \(t=0\) 仅在 \(S\ge U\) 时通过，并返回 0；
- 次序见证错误会 trap，不能偷偷截断成 0；
- 相等时两个合法分支都返回 0。

于是按这些 Core 算子的声明语义，返回值精确等于式 (1)。这段推导不是实际 ELF 的精化证明；仍需四项原有 required claim 的真实结果。

## 4. u64 溢出界

| 中间量 | 对所有通过前置范围 guard 的输入成立的界 |
| --- | --- |
| \(AH\) | \(2^{20}(2^{40}-1)=2^{60}-2^{20}<2^{64}\) |
| \(zQ\)，包括错误的范围内见证 | \((2^{44}-1)2^{16}=2^{60}-2^{16}<2^{64}\) |
| 通过余数检查的最大 z | \(16L=2^{44}-16\) |
| \(\lceil AH/Q\rceil\) | 不超过 \(16L\) |
| \(U\) 与返回值 \(N\) | 不超过 \(17L=18,691,697,672,175<2^{45}\) |
| radius | 不超过 \(L<2^{40}\) |

因此两次 wrap multiplication 和两次 wrap addition 在已验证前提下不会发生实际回绕。差值运算则必须维持 checked 语义，不能因其结果暂时未被使用而删除 guard。

quotient 的前置上限必要：若允许 \(z\) 增加 \(2^{48}\)，则 \(zQ\) 在 u64 wrap 算术中会增加 \(2^{64}\) 并回到原值，余数检查单独无法排除这种错误见证。独立审核保留了这一算术反例。

输入 history 扩到 40 位，因此旧 affine Core 的最大返回值 \(17(2^{32}-1)\) 可以直接作为本核心 history。反过来，本核心的返回值可达 45 位，**不保证能再次作为 40 位 history**。每次调用必须重新检查域；禁止通过截断、取模或无预算重置来继续迭代。

## 5. 半径的舍入方向必须与命题一致

### 推荐方式：选择一个有证明的整数参考半径

若下一段真实比较系统满足 \(q_{\rm next}<1\)，归一化扰动界为 \(R_{\rm next}\)，最小常量半径为

\[
S_*=\frac{R_{\rm next}}{1-q_{\rm next}},
\]

可选整数 \(S=\lceil S_*/u\rceil\)，并把该段的参考半径**定义为** \(\bar S=uS\)。这里改变的是参考半径；不是用整数 S 冒充原本的最小实数半径。

\(\bar S\ge S_*\) 时，段内同样成立：

\[
[qH+R-\bar S]_+
 \le q[H-\bar S]_+,
\]

因为 \(R-(1-q)\bar S\le0\)。所以原有完整延迟窗口的充分条件仍可使用这个更宽的参考半径，重新定义 \(M=\max_{\rm history}[e/w-\bar S]_+\)。

若 caller 已证明实际完整窗口误差不超过 \(uH\)、实际迁移放大 \(a\le A/Q\)、实际残差不超过 \(ub\)，本核心保证迁移后的超额满足

\[
M_{\rm next}\le uN,
\]

其中超额是**相对于 \(\bar S=uS\)** 定义的。总物理误差的下一段包络仍需加回 \(\bar S\)。N 变成 0 只表示误差被较宽半径覆盖，不代表误差归零，也不代表系统性能改善。

### 错误解释的反例

迁移后包络为 1，原最小实数半径为 \(1/2\)。把半径向上取整为 1，本核心会返回 0；但相对于原半径的超额仍为 \(1/2\)。因此不能同时声称“用了向上取整半径”和“输出仍是原最小实数半径的超额上界”。

若确实要求上界相对于原实数半径的超额，可在减法中使用向下舍入的半径，或另补一项半径量化误差。**向下舍入的值通常不能同时作为段内稳态半径**，因为它可能小于 \(R/(1-q)\)。这两种角色必须分开记录。

精确事实 memory 的 q=1 不适用上述分母或严格收缩结论。核心可计算某些整数表达式，不会把调用者的 q=1 命题变成 q<1 的证明。

## 6. 两次调用得到完整分段递推

选定共同单位后，令：

- M 为旧段初始超额的整数上界；
- \(S_o,S_n\) 为旧、新两段的整数参考半径；
- \(c=q^{\lfloor T/(B+D)\rfloor}\) 为旧段驻留期间的理论衰减因子；
- \(C=\lceil Qc\rceil,\ \chi=C/Q\)，并由 caller 保证 \(0\le C\le Q\)；
- \(a\le A/Q=\alpha\)，b 为整数迁移残差上界。

对新核心第一次调用时取 gain=C、history=M、residual=\(S_o\)、radius=0、side=1，得到

\[
H=S_o+\lceil \chi M\rceil.
\tag{2}
\]

第二次调用使用 gain=A、history=H、residual=b、radius=\(S_n\)，得到

\[
N=[\lceil\alpha H\rceil+b-S_n]_+.
\tag{3}
\]

每次 quotient 都是独立的不可信 floor 见证，并由核心检查；第二次 side 也由核心检查。两次调用前都要检查输入域，尤其要求式 (2) 的 H 不超过 \(2^{40}-1\)。有界数据域、gain 上界、c 的来源和半径条件不是 Core 能替 caller 确认的事实。

令

\[
\varepsilon_p=\lceil\chi M\rceil-\chi M,\quad
\varepsilon_m=\lceil\alpha H\rceil-\alpha H,
\quad 0\le\varepsilon_p,\varepsilon_m<1.
\]

则式 (3) 精确等于

\[
N=[\alpha\chi M+\alpha S_o+b-S_n+
       \alpha\varepsilon_p+\varepsilon_m]_+.
\tag{4}
\]

这与 morphology 理论的 p、d 关系为

\[
p=\alpha\chi,\qquad
d=[\alpha S_o+b-S_n]_+,
\]

\[
N\le pM+d+\eta,\qquad
\eta=\alpha\varepsilon_p+\varepsilon_m<\alpha+1\le17.
\tag{5}
\]

这项 \(\eta\) 是**选定量化系数之后的算术舍入预算**。A、C 对真实 a、c 的向上近似、b 对真实残差的向上近似，以及输入 M 本身的保守程度，可以额外放宽包络；不能把所有物理误差都塞进“少于 17 单位”。

当两次乘积都整除 Q 时，\(\eta=0\)。一般情况下不能忽略它后仍声称严格实现无噪声的 \(pM+d\) 递推。若 \(p<1\) 且 forcing 有统一上界，可继续用带 forcing 的分段界；若 \(p\ge1\)，或者只是通过提高半径令 N=0，则不能推出收缩。量化后的 \(\alpha\chi\) 也需重新检查，而不能直接套用未量化的 ac<1。

如果实际状态写入也采用该整数算术，其状态量化/模型误差还需单独进入比较系统的扰动 R。当前输出仅是误差预算，不是实际 cell 状态。

## 7. 与已有物理例子的精确对应

取共同状态单位 \(u=1/8\)，旧段 \(q=1/2,R=1,S_o^{\rm physical}=2\)，初始总误差 3。超额 M=8 个整数单位，旧半径为 16；一次段内调用返回 H=20，即物理值 5/2。迁移 a=2、b=2 个单位，故 incoming=42 个单位，即 21/4。

| 新物理半径 | 新整数半径 | 新整数超额 | 新物理超额 | 下一次 q=1/2 段内更新包络 |
| --- | ---: | ---: | ---: | ---: |
| 10 | 80 | 0 | 0 | 10 |
| 1 | 8 | 34 | 17/4 | 25/8 |

本例两次乘积都整除 Q；新增核心准确覆盖主线独立审核要求的正部截断及 d>0 两分支，没有改变原 Colab runner。

## 8. 独立审核与实际结果

既有 17,112-case affine review 使用另写的 u64 解释器，但期望结果调用旧 builder 内的 Fraction reference。它支持“独立执行语义对照 builder 中规格”的限定结论；本工作不修改该源码、报告或 Core。

新 review 不导入生成器，也不调用其 reference。它独立写出 Fraction 公式、输入界和次序见证判定，直接读取冻结 Core JSON；同时逐条核对 workload 自带的 expected。所有 JSON 都由 Python 任意精度整数读写，保留包括大于 \(2^{53}\) 的 u64 反例，不能经过 JavaScript Number 重序列化。

| 检查 | 实际结果与范围 |
| --- | --- |
| 新 Core | 26 ops；算子集合与旧 Core 相同 |
| 冻结 HIA workload | 512 个唯一输入，291 returned、221 trapped；尚未在 HIA 服务执行 |
| 独立 u64 interpreter 对独立 Fraction oracle | 21,087 个唯一输入；4,576 returned、16,511 trapped；0 mismatch |
| 两调用组合检查 | 1,024 组；d=0 为 671 组，d>0 为 353 组；零输出 530 组、正输出 494 组 |
| 已知物理例子 | 第 7 节两个半径切换分支完全一致 |
| 半径误舍入反例 | 明确检出“向上取整半径却仍声称原实数半径超额”的错误解释 |
| 缺陷注入 | 删除 quotient guard、删除 side guard、删除次序 checked subtraction、改为向下舍入；四种均被独立 oracle 检出 |

512 个冻结输入已包含在 21,087 个唯一输入内，不能相加为更大的独立样本数。组合检查、数学推导与有限输入比较承担不同作用。没有把本地耗时或 case 数当作性能优化收益。

源身份：

| 工件 | SHA256 |
| --- | --- |
| 旧 affine builder，前后核对未变 | 5689e2edfa6a1d59b718d5e802c421e8dbc7b560128e945e68d2a9f978881b7f |
| 新 radius-switch builder | 84e061915354478d4acabc7770823d08fed25442da13faa3d7cfdd74fbf149bd |
| 新独立 reviewer | 7fb738c90e17536c1a234b345d699817321fcc07f9278141fa166d3fdd2e08ec |
| 新 Core | 2e9299892a6fec746e19ffda9b77e991461ead9eab163d00eab438df77745090 |
| 新 workload | b916d78a2bf437dbd0a15b56beb8bdedb0ede4deec3e2151b928cab7b2b7193b |

所有 required claims 原样保留：core_admission、behavior_equivalence、encoding_check、lowering_refinement。objective 采用 self-baseline 资格准备设置，allow_unchanged=true，expected_invocations=0；未知外部成本仍为 null。该配置不产生净优化或采用结论。

当前状态明确为：native_admitted=false、native_executed=false、agentd_qualified=false、universal_equivalence_proved=false。本文有条件算术推导不替代实际机器/加载器/ABI 精化。x230 未被访问，没有换身份反复提交，也没有更改冻结 Core 或 Colab run。

## 9. 工件与复现

- [生成器](../../tools/hcsn/cell_morphology_20261231/build_hia_radius_switch_bound.py)
- [独立 reviewer](../../tools/hcsn/cell_morphology_20261231/review_hia_radius_switch_bound.py)
- [输入契约](hia_radius_switch_inputs/CONTRACT.json)
- [Core 原件](hia_radius_switch_inputs/radius_switch_bound.core.json)
- [冻结 workload](hia_radius_switch_inputs/workload.json)
- [原始文件身份](hia_radius_switch_inputs/SOURCE_MANIFEST.json)
- [独立审核结果](HIA_RADIUS_SWITCH_INDEPENDENT_REVIEW.json)
- [原 affine 生成器](../../tools/hcsn/cell_morphology_20261231/build_hia_migration_bound.py)
- [原 affine 本地 review](independent_hia_affine_review.py)

从仓库根目录执行，输出选择新的未占用路径：

    python3 -B tools/hcsn/cell_morphology_20261231/build_hia_radius_switch_bound.py --output /tmp/radius-switch-inputs
    python3 -B tools/hcsn/cell_morphology_20261231/review_hia_radius_switch_bound.py --inputs /tmp/radius-switch-inputs --output /tmp/radius-switch-review.json

生成器拒绝覆盖已有输出目录，reviewer 拒绝覆盖已有结果文件。上述命令只在本地准备/检查纯数学工件，不调用 HIA 服务、云资源或 Agentd。

## 10. 仍由真实系统承担的前提

本核心的具体新增用途是：有界地算出迁移后、相对于新参考半径的初始超额，并保留舍入方向；可以用同一核心的 radius=0 特例先做段内衰减包络。它没有把以下未知变成已知：

- 真实 T 与正权重产生的迁移上界 a 是否有效，残差 b 是否覆盖实际迁移；
- 完整 delayed history、在途消息 disposition、epoch/fence 是否与原理论相符；
- \(q,B,D,R\) 是否来自真实系统及相同状态/范数；
- 选定半径是否满足稳态条件，或者跨版本改变权重是否隐藏了物理误差增长；
- 生效参数工件是否真实被后继消费者使用，学习/性能/RSI 是否改善。

这些前提与原生算术资格均需独立证据。把一个正部截断算对，可以关闭这一具体的算术缺口；不能关闭整个细胞系统的科学和运行时 blocker。
