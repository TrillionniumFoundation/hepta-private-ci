# 有限有理向量生成的 STOP 相对分区界

这是待验收的有限域工程候选。当前只交源码、推导和预声明检查计划；尚未执行样例、Torch、模型、训练或新的 HIA 调用。它将一个**外部已准入的完整有限终点库**转换成数值保守的界，不凭参数格式宣称真实模型的所有后续行为已被覆盖。

实现是 [rational_geometry.py](rational_geometry.py)，复用未修改的 [partition_quantization.py](../quantization_bridge/partition_quantization.py)。该依赖的权威 Git blob 为 `99e9b2fb1b982166f6da0fb5fafd22f512ee1a73`。记录此引用并不等于运行时验证依赖身份；后续 gate 的源码清单仍须绑定它。

## 1. 调用合同

固定同一个 root、模型、状态、目标和严格正的风险参数 \(\eta\)。即时 STOP 输出为非零向量 \(y_0\)，所有可行 continuation 的终点由按顺序编号 \(1,\ldots,K\) 的有限库覆盖。允许在这些终点间随机选择，但不得遗漏新的动作分支、随机后续输出或 decoder。终点数由调用方另外显式提供，不能单由所给列表长度推断。

令 \(v_j=y_j/\|y_j\|\)，未知 target 的单位向量为 \(t\)。理想质量是
\[
Q_j(t)=\tfrac12(1+\langle t,v_j\rangle).
\]
实际质量与由输入有理向量定义的理想质量之间，须有对所有准入 target 同时成立的绝对误差界 \(e_j\ge0\)。输入的 \(e_j\) 是**质量值误差**；未经转换的坐标误差或某次观测残差不满足这个合同。STOP 有独立的 \(e_0\)。

终点 \(j\) 的 `additional_remaining_fee_lower` 记为 \(a_j\)，含义是
\[
c_j^{\rm unpaid}-c_0^{\rm unpaid}\ge a_j.
\]
它是相对即时 STOP 的**额外未付成本下界**，允许保守的负数。不能把绝对总成本直接代入。共同已付计算须从两臂同时移除；若完整终点库早已缓存，不能再给 continuation 独自加上生成该库的旧费用。获取库、证明数值误差、构造本界、量化和 gate 的实际费用须由宿主在其预算中另外计入。

调用方提供恰好七个有界非空来源标签：objective、model、state、coverage、cost_ledger、vector_provenance、quality_error。函数只保留这些标签，不验证其真实性，也不把标签当身份签名。

## 2. 无浮点的根号包络

所有输入数值必须是实际 `Fraction` 对象；拒绝 float、bool 和隐式数值转换。所有向量、终点库为 immutable tuple。范围固定为：

- \(1\le D\le768,\ 1\le K\le64\)；所有向量同维且非零。
- 每个输入有理数的约分后分子绝对值和分母，位长均不超过 256。
- 保留的中间有理数位长不超过 4096；越界立即失败，不截断、饱和或换精度。
- `sqrt_bits` 为整数 1–256，默认 128。4096 位是保留有理数的上限，不能当成所有临时整数的上限；根号缩放分子至多约 4608 位，而 Cauchy–Schwarz 平方比较的交叉积可达约 12288 位。所有临时运算仍受输入、保留值和固定步数的限制，保留结果超界立即拒绝。
- 数值范围不保证所有合法小输入组合都可接受；异分母累积也可能触发中间位长限制。这是公开的有限定义域。

对非负 \(x=n/d\)，先用 `isqrt` 检查分子、分母是否都是完全平方数；若是，返回精确根。否则取 \(q=2^p\) 并令
\[
k=\operatorname{isqrt}\!\left(\left\lfloor nq^2/d\right\rfloor\right),
\qquad \ell=k/q,\quad u=(k+1)/q .
\]
则 \(\ell\le\sqrt x<u\)。实现再次用精确平方验证包络。极小正数允许下界 \(\ell=0\)，不会为了得到非零下界而改动原输入或精度。

## 3. 距离上界与正负内积

精确计算 \(n_0=\langle y_0,y_0\rangle\)、\(n_j=\langle y_j,y_j\rangle\)、\(s_j=\langle y_0,y_j\rangle\)，并对 \(\sqrt{n_0n_j}\) 构造上述 \([\ell_j,u_j]\)。Cauchy–Schwarz 保证真实 cosine 在 \([-1,1]\)。

cosine 的下界按符号选择：
\[
\underline c_j=
\begin{cases}
s_j/u_j,&s_j\ge0,\\
s_j/\ell_j,&s_j<0,\ \ell_j>0,\\
-1,&s_j<0,\ \ell_j=0.
\end{cases}
\]
再截到已知合法范围 \([-1,1]\)，仍为下界。特别地，负分子除以较小正分母会更负；取向不能反过来。正的范数乘积必有 \(u_j>0\)。

由
\[
d_j=\tfrac12\|v_j-v_0\|
=\sqrt{\frac{1-\langle v_j,v_0\rangle}{2}}
\]
得到
\[
d_j\le\bar d_j
=\min\!\left(1,\operatorname{sqrt\_upper}
             \left(\frac{1-\underline c_j}{2}\right)\right).
\]
最后的截断由真实 \(d_j\le1\) 支持，不是对任意越界输入的补救。固定绝对 dyadic 网格下，任意原向量缩放可能改变包络松紧；实现不声称数值输出完全尺度不变。

## 4. 覆盖所有 target 和终点的分区界

Cauchy–Schwarz 给出逐 target、逐终点的界：
\[
Q_j(t)-Q_0(t)\le d_j,\qquad
R_j(t)-R_0(t)\le\bar d_j+e_0+e_j-a_j.
\]
设
\[
m=\min_{1\le j\le K}(a_j-\bar d_j-e_0-e_j).
\]
则每个准入终点都满足
\[
e^{-\eta R_j}\ge e^{\eta m}e^{-\eta R_0}.
\]
因此任何只在该完整库内选终点的可行随机停止策略均有
\[
Z_\pi\ge e^{\eta m}Z_{\rm STOP}.
\]
如果 target 本身随机，该逐 target 不等式在同一条件分布取期望后仍成立。

无需知道 target 或实际 \(Z_{\rm STOP}>0\)。在**同一比较中共同使用**正尺度 \(1/Z_{\rm STOP}\)，可取
\[
U=1,\qquad L=\max(0,1+\eta m)\le e^{\eta m}.
\]
这里用的是 \(e^x\ge1+x\)，没有浮点指数。\(m<0\) 时界可能退化到 0；即使 \(m>0\)，量化也可能抹掉严格间隙。相同 root 内共同缩放不改变分区最小化的比较，却不能被当成跨 prompt 训练目标等价。

统一正量化单位 \(\Delta\) 下，旧量化器返回
\[
u=\lceil U/\Delta\rceil,\qquad l=\lfloor L/\Delta\rfloor.
\]
若 \(u\le l\)，在外部前提成立后可推出 STOP 弱支配。\(L>U\) 是有用的支配情形，**不是反转非法区间**；这两个数分别属于两个不同动作集合。u64 溢出、负单位等由既有量化器拒绝，不 wrap。

## 5. 函数结果与准入边界

结果保留原始有理向量、每个终点的 norm/dot/根号包络/cosine 下界/距离上界/误差/费用/margin、来源标签、公共尺度及量化记录。其 `record()` 始终写：

- `external_admission_established_here=False`；
- `bounds_valid=None`；
- `native_execution_performed_here=False`。

函数不构造六元原生调用。外部审核完成后，宿主才可显式调用旧 `PartitionBounds.arguments(..., bounds_valid=...)`；传入真值是宿主对来源和覆盖的事实声明，仍不是语言或本 helper 证明了真实 critic/模型正确。

计数和编号检查只能拒绝**相对声明**不完整的库。若调用方谎报 K 或漏掉真实动作后改小 K，函数无法发现。若未来还存在未展开的随机场或动作，必须补齐覆盖或另供能罩住它们的合法界；不得把本有限库的最小值当整个模型下界。

当前没有 native integration、付费 lookahead 接口、实际模型权重包络或 F32/F64 误差验收。该候选不宣称这些工作已经完成。

## 6. 预声明检查计划：尚未执行

后续执行必须先冻结源和检查器，再由 root 准入；不自动触发 HIA、模型或训练。

| 组 | 固定输入/检查 | 预期及解释 |
|---|---|---|
| G1 | \(y_0=(1,0),y_1=(119/169,120/169)\)，\(\eta=3,\Delta=1/65,e_0=e_1=0\)，分别 \(a_1=2/5,1/5\) | 精确 \(d=5/13\)；分别 \(m=1/65,-12/65\)，量化 \((u,l)=(65,68),(65,29)\)。这是解析预期，尚非函数执行。 |
| G2 | 给 G1 的第一种情形增加 id2：\(y_2=(-1,0),a_2=0,e_2=0\) | 全库最小 margin 为 \(-1\)，不能沿用第一终点的 STOP 支配界。 |
| G3 | \(y_j=(1,1),(-1,1)\)，以及 \(y_j=(-2^{-200},2^{-200})\)、sqrt_bits=128 | 分别检查正/负内积取向；最后一例下根为 0，使用 cosine 下界 -1，避免除零。用独立高精度/平方不等式核 containment，不靠同一分支复算。 |
| G4 | 在固定 G1 递增 e0/ej；单独把已缓存后的额外费设 0 | 误差增大不能提高 L；已付费用移除会削弱支配，但不能由本 helper 识别未声明的假费用。 |
| G5 | ID缺口/重复/错序、K不匹配、零向量、维度错配、D=769/K=65、float/bool、负误差、eta或unit非正 | 均须显式拒绝；来源标签缺项/空串亦拒绝。 |
| G6 | 输入超过256位、构造中间超过4096位、\(\Delta=2^{-65}\) 导致 u64 溢出、sqrt_bits越界 | 拒绝，不能静默更换单位或精度。 |
| G7 | 结构合法且 G1 正例，检查结果的准入字段、依赖身份字段和 native 调用计数 | 不自动授予 bounds_valid，不声称已验证 provenance 或执行原生 gate。 |

G1 的反例 target 可固定为 \(t=(-5/13,12/13)\)。此时 \(Q_0=4/13,Q_1=9/13\)，当 \(a_1=1/5\) 时 continuation 净回报多 \(12/65\)；因此 code4 的“不排除继续”有实际数学理由。实际 native code3/code4 的执行结果仍不在本候选的已完成范围内。

