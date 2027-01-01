# 固定 checkpoint 的快速特征消息 codec：静态包络与 binary64 接收器

## 状态和目标

这是新版本的待执行方案。旧精确 Fraction 参考及其已保存运行保持原字节，不把旧资格赋予新 decoder。当前 scientific executions=0；本文件证明算法在明确合同下的性质，源码仍需独立静审和唯一一次原运行验证。

使用原 reflected-network 的同一个 166 参数 initializer。只访问已保存的 8 维特征并计算 10 个线性 logits，不运行新的 body forward，不训练、不修改参数。5249 行（256/1495/3498）全部已经曝光；全批次 min/max 是明示的量化区间来源，不称 holdout。固定三个目标仍为 δ=1/4、1/16、1/64，不依据标签或原预测选择一臂。

新核心把每行 Fraction 量化/解码/仿射求值替换为整数 bin + 精确 dyadic 舍入到 binary64 + 真实 binary64 head。Fraction 仅用于一次静态区间/位数规划，以及封存所有输出之后的独立审核。CPU 改善尚未测得。

## 1. 原 head 与数值合同

原 network.rs 的布局为：

\[
h_c(x)=\beta_c+\sum_{i=0}^{7}W_{ic}x_i,\quad
W_{ic}=\mathrm{values}[76+10i+c],\quad
\beta_c=\mathrm{values}[156+c].
\]

原实现先置 bias，再依特征顺序进行分开的乘法和加法；严格大于才更新 argmax，所以平手保留首类。所有源码、166 个 binary64 原数值及三份已曝光 CSV 均按原 SHA256 固定。旧 trained_raw.hcsnq 只作为来源 pin，不冒充 reflected profile 的可直接加载模型。

以 captured binary64 数值的精确实数值为定义。运行环境须满足 radix=2、53 位有效数、binary64 指数范围、当前 round-to-nearest、渐进下溢。每次运算不是 fused multiply-add。实际 CPython 分开执行两个操作；原 CSV 只有在封存后才独立逐位检查其相同顺序。任一环境或原始重放不一致均拒绝资格。

记

\[
u=2^{-53},\quad \mu=2^{-1075}.
\]

在不溢出的 round-to-nearest binary64 运算下，采用统一模型

\[
|\operatorname{RN}(z)-z|\le u|z|+\mu.
\]

这里 μ 保留半个最小 subnormal 的绝对项，不用仅适合正常数的相对界替代。所有界在 Fraction 中精确形成；不把向下舍入的 float 当上界。

## 2. 一次静态逐乘加包络

固定有限区间 \(I=\prod_i[\ell_i,r_i]\)，端点本身是已曝光原输入中的有限 binary64 数。令 \(X_i=\max(|\ell_i|,|r_i|)\)。对每类 c，从

\[
B_{c,0}=|\beta_c|,\qquad E_{c,0}=0
\]

开始，逐维精确计算

\[
P_{c,i}=|W_{ic}|X_i,\quad
p_{c,i}=uP_{c,i}+\mu,
\]
\[
A_{c,i}=B_{c,i}+P_{c,i}+p_{c,i},\quad
s_{c,i}=uA_{c,i}+\mu,
\]
\[
B_{c,i+1}=A_{c,i}+s_{c,i},\qquad
E_{c,i+1}=E_{c,i}+p_{c,i}+s_{c,i}.
\]

每个 bias、乘积界及加法前实数界必须不超过 MAX_F64/4；这是保守、明确的溢出余量，未通过就拒绝整个域。因为乘积与加法误差只作相加，归纳得到对任意 \(x\in I\)：

\[
|\widehat h_c(x)-h_c(x)|\le\eta_c:=E_{c,8}.
\]

它只依赖固定 weights 与区间，不读取任何行的原预测或原 logits。原 head 和新接收器 head 都使用这个域上的同一 η。

## 3. 精确 bin 和一次正确舍入的 decoder

对于 \(M_i=2^{b_i}\)、非恒定区间，定义

\[
k_i=\min\left(M_i-1,\left\lfloor
\frac{(x_i-\ell_i)M_i}{r_i-\ell_i}\right\rfloor\right),\qquad
m_i=\ell_i+\frac{2k_i+1}{2M_i}(r_i-\ell_i).
\]

上端点包含在最后一 bin，故两端点同样满足

\[
|x_i-m_i|\le\frac{r_i-\ell_i}{2M_i}.
\]

b=0 是一个 midpoint bin，仍有同一公式。恒定区间固定 b=0，直接返回原 lo，包括其 signed-zero 字节。范围外不截断到边界，进入原 64 字节 fallback；缺失 mask 不补零。

所有有限 binary64 都是 dyadic。用 float.as_integer_ratio 得到精确整数与二的幂分母，将 lo、hi 对齐为整数单位 \(L2^e,H2^e\)，每行仅经整数移位/除法求 k。中点可写成

\[
m=\bigl(2^{b+1}L+(H-L)(2k+1)\bigr)\,2^{e-b-1}.
\]

新 decoder 直接按此整数 n、指数 e 构造 IEEE bits：

- 正常数按 bit_length 定位首位，保留 53 位；余数小于/大于半格分别向下/上，恰半格按保留尾位奇偶取偶。有效数进位则同步推进指数。
- 下溢区域直接在 \(2^{-1074}\) 的 subnormal 格上做同一整数 ties-to-even；允许进位至最小正常数，负非零数下溢为 -0。
- 只把最终 64 位按 struct 解包成 binary64，避免先转巨大整数再 ldexp 导致的双重舍入。
- 非有限、指数溢出、非法 bin、损坏 padding 等均拒绝。由真实 binary64 端点与 b≤16 导出的整数/指数处于源码明示上限。

这是算法正确舍入的逐分支理由；预声明控制仍会独立核对正常数 ties、subnormal ties、最小正常数进位、两端极值相消及 b=0..16。有限控制不是对全部实现状态的形式化机器证明。

设 \(x_i^r=\operatorname{RN}(m_i)\)。因为 RN 单调且端点本身可表示，\(x_i^r\in[\ell_i,r_i]\)，所以新 head 的输入仍在原静态域内。对非恒定维定义

\[
d_i=uX_i+\mu;\qquad d_i=0\ \text{若区间恒定}.
\]

则 \(|x_i^r-m_i|\le d_i\)。无需先计算每行原预测来选 d。

## 4. 补全两个 head 与 decoder 的总误差

令

\[
a_i=\max_c|W_{ic}|\,(r_i-\ell_i)/2,\quad
Q(b)=\sum_i a_i2^{-b_i},
\]
\[
\rho_c=\sum_i|W_{ic}|d_i,\qquad
\Gamma=\max_c(2\eta_c+\rho_c).
\]

逐项插入 exact head \(h(x),h(m),h(x^r)\)，三角不等式给出

\[
|\widehat h_c(x^r)-\widehat h_c(x)|
\le 2\eta_c+\rho_c+\sum_i|W_{ic}|(r_i-\ell_i)2^{-b_i-1}
\le \Gamma+Q(b).
\]

两个 η 分别是原 binary64 head 和新 binary64 head；ρ 是 midpoint 解码舍入传播。旧 Fraction decoder/head 参考只需原 head 的 η，不能把旧界原封不动贴到新接收器。

位数规划仍用相同 bit 成本的最大下一步误差下降 greedy，精确 Fraction 比较，最低维索引打破平手。冻结预算为 \(Q(b)\le\delta-\Gamma\)。若负预算或 b=16 仍不满足，则该臂全 raw；不松 δ、不删臂。这里只求一个足够的统一误差包络，未声称逐类/逐行最紧。

## 5. 严格动作保持，不用原预测作门

发送端实际计算新 binary64 head \(z=\widehat h(x^r)\)，取其首个最大类 j。若

\[
z_j-\max_{c\ne j}z_c>2\delta
\]

且静态总界不超过 δ，则对任意 c≠j：

\[
\widehat h_j(x)-\widehat h_c(x)
\ge(z_j-z_c)-2\delta>0.
\]

因此原 binary64 head 的首最大类也是 j。门失败、区间外或位数不可行时发送原 64 字节特征，由接收器按相同 binary64 顺序求值。

门比较不使用 float 相减，也不调用每行 Fraction：把两个 binary64 的 as_integer_ratio 交叉相乘，与精确 \(2/\text{denominator}\) 比较。等号严格拒绝。这也避免真间隔略大于 dyadic 门但浮点减法恰舍入到门时产生不必要的拒绝；不虚构此特定 dyadic 门必然存在向上舍入越门的问题。

所有 compressed 和 raw 报文先完整写入并 fsync/封存；之后实际 receiver 完成全部解码/head、写出逐行十六进制输入与 logits 并封存；最后才访问 CSV 的原 logits/prediction。标签列永不解析。原 oracle 只做验证，不控制 bin、bit、模式或 fallback。

## 6. 有界消息与完整成本

新 magic/version 是 HCQ2/HFCSTR2，避免误用旧 exact decoder。逐行仍 46 字节完整 header：magic/version/mode/split/mask/sample ID/context SHA/payload length。context 全 JSON 与 12 字节前缀计入每批实际 wire bytes。压缩 payload 为 ceil(sum(bits)/8)，raw 为64字节，所有 mode/fallback/identity bytes 都计数；mask 与 ID 不作有损压缩。哈希不等于源权限。

接收端已有且固定同一 checkpoint；本切片的 wire 成本是特征消息和其所需 context，不是分发基础模型的成本。静态证书另存审计原件；接收器以固定源码/weights/ranges可重算它，不隐含未计数的每行 proof 数据。

计时分开记录：输入/区间/静态界、每臂 planning、完整编码与写流、实际 receiver、不在 receiver 内的输出审计文件保存、后置精确审核、worker 总 CPU/wall、外层 wall/CPU/RSS。旧 V1 的每臂约2.3–2.6秒是 encoding 加 decode-and-audit；其中 encoding 约1.33–1.35秒。因此新结果同时报告历史 encoding 对比，以及新 codec+独立审核对旧组合的观察，不把只扣除新 audit 的数字冒充完整同比。历史两次运行不是成对重复 benchmark；是否更快是结果，不是改阈值重试的理由。

固定最多8N次 binary64 head、4N次 exact head，共12N；整数 quantize≤3N、reconstruct≤6N（N=5249）。科学窗口150秒，CPU120/130秒，单文件4MiB，总输出32MiB；不新增不受支持的 Mac RLIMIT_AS 声明。保留所有失败前缀，不自动重试。

## 7. 资格边界与来源

本稿只覆盖冻结 readout 的单次消息，不覆盖量化 recurrent feedback、未知分布、真实网络时延/能耗、HIA/native、owner authority、reward、PoUW 或新模型训练。所有3个 δ 和已曝光样本全保留；无新官方 test 数据。

原模型源码与 CSV 来自已有固定 publication_002，输入摘要在 INPUT_PINS.json；old reference core 原字节复用，SHA256 45c3144618425e43ab4df7ecab4c1a391039d511acb31139d695793db32775ac。原实验结果 SHA256 9ed8cd214c817341ebba40c8c56170bccd8d8f7ac9dabbda288d8875bd189773 只在封存之后解析作历史成本比较。

仅采用官方语言资料说明所用 API：Python [float.as_integer_ratio](https://docs.python.org/3/library/stdtypes.html#float.as_integer_ratio) 返回与原 float 精确相等的整数比；[struct](https://docs.python.org/3/library/struct.html) 的 d 字段为 IEEE binary64；[sys.float_info](https://docs.python.org/3/library/sys.html#sys.float_info) 给出本解释器格式信息。当前 rounding mode 和渐进下溢另作实际运行准入检查。以上文献不是对本代码执行成功的证明。
