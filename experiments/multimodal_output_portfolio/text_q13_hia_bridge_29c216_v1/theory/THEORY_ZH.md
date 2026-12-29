# 共同幅度文本头到 unsigned Q13/Q26 标量核的条件桥

## 0. 对象、输入与尚未完成的门

本片是独立的 `ndu.text-q13-hia-bridge.v1` 数学与 SSA 设计。只读取已保存的 `root_direct_shared_text_construct_v2` 源码、协议及根已保存的 HIA 契约。未调用任何候选、量化器、参考前向、编译器、模型、codec、H 或 Git；没有计算新的 margin 或预报 8/8。

构造 V2 的 `make_slot` 在每个 slot 上给两个目标类相反的共同幅度权重，其他 92 类给幅度 4 的共同符号权重。完整 `forward_reference` 仍按 94 类分别保留顺序乘加、bias、beta 和 head 后的机器词。其检查代码另存 `real_output_of_rounded_candidate` 及 `F64_minus_real_output`。这些结构允许建立本桥；源码只检查共同 beta 在 `(0,1]`，**不等于已经检查本桥需要的 beta=1、feature L1、head 范围或实际误差余量**。

本片不读取这些数值数组来替根完成数值准入。以下每条必须由根后续针对实际保存词逐项验证，失败则本桥不适用：

1. 固定某一 row/slot/class，16 个实际 F64 权重对应的精确实数满足 `W_j=alpha*s_j`，其中 `0<=alpha<=4`、`s_j∈{-1,0,1}`。alpha 可以因 class 而不同，不要求 94 类共用同一个 alpha。
2. 实际 beta 词精确等于 1；`sum_j |f_j|<2`；`|H|<=32`；`|b|<=4`；所有词有限。这里的 H 是该类原 head 的实际保存词。
3. 数值对象是实际保存 F64 词的精确实数投影。不得把构造前的理想 Fraction 参数、打印的十进制近似或另一个 row 的词替代它们。
4. Q13 使用最近舍入、正好中点时 ties-to-even。分别量化 alpha/权重、feature、H、b；不 clip、不换精度、不先把 H+b 相加后当成两个已分别量化的输入。

原对象为

\[
L=H+\sum_{j=0}^{15}W_j f_j+b.
\]

它只是固定特征、固定 head 的一类 affine logit，不是完整生成网络、94 类 argmax、硬 codec 或 NDU。

## 1. 零权重的预处理是 ABI 的一部分

令

\[
g_j=\begin{cases}f_j,&s_j\ne0,\\0,&s_j=0.\end{cases}
\]

则 `W·g=W·f`，且 `||g||_1<=||f||_1<2`。本 ABI 只有一个 sign bit，无法在同一 bit 中区分 `+alpha`、`-alpha`、`0` 三种系数。必须先按**当前 class 的零权重位置**将 feature 置零。各类支持不同，四个 packed feature 参数因而可能不同；不能盲目复用未屏蔽的四个输入字。

也可以先量化原 feature，再把零权重位置的整数设为精确 0，两者因 Q13(0)=0 而等价。原 feature 原件不得改写，屏蔽后的副本和零位置应另存。正负零权重统一按精确数值 0 处理；不能只读取 IEEE sign bit 当成是否非零。全零权重可规范地设 alpha=0、所有 feature 整数为 0、sign mask=0。

令 `q=2^-13`、`delta=q/2=2^-14`，`Q(x)=q*RN_even(x/q)`。取

\[
\alpha_q=Q(\alpha),\qquad W_{q,j}=s_j\alpha_q,
\qquad g_{q,j}=Q(g_j),\quad H_q=Q(H),\quad b_q=Q(b).
\]

ties-to-even 的对称性给 `Q(-alpha)=-Q(alpha)`，故这个共同幅度实现逐坐标等于分别量化 W。零坐标的实际乘积为 0；在整数核中其 sign bit 可取 0，因 feature 已为 0 而没有附加项。

## 2. 对精确 affine 的严格误差界

记 `e_W=W_q-W`、`e_f=g_q-g`、`e_H=H_q-H`、`e_b=b_q-b`。每个被量化标量的误差绝对值不超过 delta，零 feature/零权重还具有精确零误差。由恒等式

\[
W_q\cdot g_q-W\cdot g
=W\cdot e_f+e_W\cdot g+e_W\cdot e_f
\]

直接得到

\[
\begin{aligned}
|L_q-L|
&\le \delta\bigl(\|W\|_1+\|g\|_1+2\bigr)+16\delta^2\\
&\le \delta\bigl(\|W\|_1+\|f\|_1+2\bigr)+16\delta^2\\
&\le 68\delta+16\delta^2.
\end{aligned}
\tag{1}
\]

最后一步用了 `||W||_1<=16*4=64` 与 `||f||_1<2`。写成非严格的统一上界便于准入。常数 2 来自分别量化 H 和 b，16 来自 16 项交叉误差；不能省掉任一部分。共同 alpha 带来的误差相关性不破坏三角不等式。本界未使用独立误差假设。

如果根保留 class 级范数和有效支持大小，可用更小的、同样事前确定的界，但不得在失败后改用未经证明的误差估计。beta 不等于 1 时，(1)和当前整数 ABI 都不是原表达式；不得把“接近 1”当成等于 1。

## 3. 与保存的顺序 F64 输出比较

令 `L_hat_c` 为 V2 完整返回的 class c F64 输出对应的精确实数，`L_c` 为同一实际保存输入词的精确 affine。令

\[
\epsilon_c\ge |\widehat L_c-L_c|,
\qquad B_c=\delta(\|W_c\|_1+\|f\|_1+2)+16\delta^2.
\]

epsilon 必须来自原返回与 exact-affine 的真实残差，不能从 q 推断，也不能把理想构造的 pair margin 当成全部 94 类的实际 margin。三角不等式只加一次残差：

\[
|L_{q,c}-\widehat L_c|\le B_c+\epsilon_c.
\tag{2}
\]

对固定目标/原赢家 t 和任意竞争类 c≠t，若

\[
\widehat L_t-\widehat L_c
> B_t+B_c+\epsilon_t+\epsilon_c,
\tag{3}
\]

则 `L_q,t>L_q,c`。必须对全部 93 个竞争类验证；若使用统一上界，也必须证明该统一界覆盖所有类。保存 margin 不是正值、(3)等号或无法覆盖时，本版本不作严格保序结论，不靠 firstmax tie rule 掩盖差距。

这个命题保留固定 94 类中的 winner。它不宣称其他原 decoder 类也被比较，不宣称实际 owner/serializer/hard output 已运行，更不宣称新 7 视频或未见输入的正确率。8 个 row-slot 只是待根逐项验证的有限矩阵，不是本片的既成成功数。

## 4. 六个 u64 输入的精确定义

下文 `Q=8192=2^13`。定义整数

\[
t_j=RN_{even}(Qg_j),\quad A_Q=RN_{even}(Q\alpha),
\quad B_Q=RN_{even}(Qb),\quad H_Q=RN_{even}(QH),\quad C_Q=B_Q+H_Q.
\]

**H 与 b 先分别量化，再把两个整数相加。** alpha 是 unsigned Q13；alpha=4 对应 32768，绝不能按 signed i16 解释。

对 k=0,1,2,3，前四个参数按低 lane 在前打包：

\[
P_k=\sum_{i=0}^3(t_{4k+i}+32768)2^{16i}.
\]

第五个参数 M 的第 j 位在 `s_j=-1` 时为 1，否则为 0。零权重位置取 0。第六个参数为

\[
P_5=A_Q+2^{16}(C_Q\bmod2^{20}).
\]

feature lane 用的是 `t+32768` 偏移二进制，**不是**把 signed i16 的 two's-complement 原位直接塞进lane。相反，base的20位确实使用two's-complement。这两种编码不能混用。

规范输入要求 M 的高 48 位和 P5 的高 28 位为零。符号/幅度/零支持都来自同一个实际 class 权重向量，且 16 个 feature 不能换 row/slot。原字节传输还应固定端序；这里给出的数学 ABI 是 u64 数值的位 lane，不把机器 native-endian 读取作为定义。

数值范围为

\[
|t_j|\le16384,\quad
16384\le t_j+32768\le49152,\quad
0\le A_Q\le32768,
\]

\[
|B_Q|\le32768,\quad |H_Q|\le262144,\quad
|C_Q|\le294912<2^{19}.
\]

这些界成立是因为量化域的闭端点本身在 Q13 格点上，最近舍入不会把域内数越过端点。feature 的严格 2 边界仍可能舍入成 ±2，故整数端点 16384 必须允许。

## 5. helper 的中心化与主函数的符号扩展

`sum4(word,codes)` 对四个 16-bit lane 提取 raw。每个 raw 若相应 codes bit 为 0，选择 raw；否则选择 `65536-raw`。四项相加后减 `131072=4*32768`。因为 raw=t+32768，两个分支分别满足

\[
raw-32768=t,\qquad (65536-raw)-32768=-t.
\]

因此 helper 在 `Z/(2^64 Z)` 中返回四项 signed feature 和的剩余类。最高 lane 直接使用 unsigned `word>>48`，它天然落在 `[0,65535]`，不再加冗余 AND。低三个 lane 仍需要 mask65535。

`65536-raw` 的结果仍是u64；不能再截成16位。对任意输入raw=0，这个结果为65536，后续中心化仍有正确含义。业务范围虽然不会提供raw=0，也不应以此破坏全输入的环语义。

主函数依次以 M、M>>4、M>>8、M>>12 调用 helper，得到总和 T 的剩余类。alpha 用 `P5 & 65535` 提取。base 必须这样取：

\[
c_{raw}=(P5\mathbin{>>}16)\ \&\ 1048575,
\qquad c=(c_{raw}\mathbin{xor}524288)-524288.
\]

后一减法是 u64 wrap。若 `c_raw<2^19`，结果为 c_raw；否则结果同余于 `c_raw-2^20`。显式的 20-bit mask 防止未用高位进入符号扩展；本设计没有依赖它们恰为零来证明 ring 等价。规范 host 输入仍应拒绝非零的未用位，而不是默默把不同输入身份视为同一输入。

主函数返回

\[
N\equiv A_Q T+8192\,C_Q\pmod{2^{64}}.
\tag{4}
\]

所有 add/sub/mul 都必须用 wrap；将乘法或减法换成 checked 会使合法负数的 u64 表示触发错误。右移是 unsigned 的逻辑右移，常数 4/8/12/16/32/48 均小于 64；select 只选择数值，没有 source CFG 分支。

输出按 signed i64 解码，再乘 `2^-26`。由整数定义，精确得到

\[
2^{-26}N_{signed}
=\sum_j(s_j A_Q/Q)(t_j/Q)+(B_Q+H_Q)/Q=L_q.
\]

没有最后除以 Q 的整数截断，没有重舍入为 Q13。把 wrap 后的 u64 直接按 unsigned 大小排序会把负 logit 排到正数前面，因此 host argmax 必须使用 signed 解码后的整数顺序。

## 6. wrap 为什么没有模糊最终实数

每步环加法、减法、乘法保持与相应整数表达的同余。正确性不要求中间 u64 都是小正数。唯一需要检查的是最终整数代表落入 signed i64 的唯一范围。

在本桥的数值域内，

\[
|T|\le\sum_j|t_j|\le Q\|g\|_1+8<2^{14}+8.
\]

使用非严格安全端点可得

\[
|N|\le 2^{15}(2^{14}+8)+36\,2^{26}
=44\,2^{26}+2^{18}<2^{32}<2^{63}.
\tag{5}
\]

所以 signed i64 解码无歧义。不能换成 signed i32，因为 (5) 不是小于 2^31。

还可给更强的、独立于业务输入域的 ring 范围说明：对任意六个 u64 参数，mask 后的 raw 在0..65535、alpha在0..65535、signed20 base在[-2^19,2^19-1]；T的绝对值至多2^19。因此最终整数绝对值小于 `2^35+2^32<2^36`。这有助于全输入整数语义，但不使任意六字输入自动满足与真实文本 affine 的量化桥。

## 7. 两函数、63 条显式操作的设计

`source_design/OPERATION_PLAN.json` 列出两个单块纯 unsigned 函数的全部操作，作为设计级 SSA 而非已经 HIA 验证的 Core。

| 类别 | helper sum4 | main |
|---|---:|---:|
| const | 11 | 8 |
| 逻辑 shift | 3 | 4 |
| bit.and | 7 | 2 |
| bit.xor | 0 | 1 |
| compare.ne | 4 | 0 |
| select | 4 | 0 |
| wrap sub | 5 | 1 |
| wrap add | 3 | 4 |
| wrap mul | 0 | 2 |
| call | 0 | 4 |
| 合计 | 37 | 26 |

共63条显式 ops，call sites4；函数参数分别2个和6个，只有main计划导出，调用图无环。ret是term，不在该ops清单内。将4次helper展开，连同main的call本身也保守计入，为 `26+4*37=174` 条；若展开器删除call节点则170。两者都低于已读声明的256，但实际 checker 的返回才决定正式计数。

这个设计用省去最高 lane 冗余 mask 的1条操作，容纳了 main 明确的20-bit base mask。原估算的38+25/177不是这里的精确清单，也不是任何实际测量。

已保存 manifest/指南声明的 scalar_calls profile 支持2–4个reachable unsigned straight-line函数、每函数至多6参数、总source ops64、expanded ops256、source call sites32、expanded calls128。普通 single-function validation profile不能替代它。当前没有实际 assemble/verify/emit/native artifact，也没有 lowering_refinement 或执行权限。有限容量吻合不证明机器实现、全profile或生产部署已通过。

## 8. 结论和剩余闭包

可确认的是条件误差证明、整数环等价和显式操作计数设计。剩余事项依次是实际词准入、全94类误差/margin检查、正式HIA Core语法与完整profile验证、retained object/ELF的独立lowering refinement，以及根另行授权的固定工作负载执行。原构造V2参考8项通过与否不能代替这些门。

host端的class级零屏蔽、量化、pack、输入传输、signed decode、94类argmax及原件保全都有真实成本，不计入63条内核ops，不应记作免费。此桥不包含任何模型/目标训练，不更改原费用，不把文本局部保序当成生成质量、NDU收益或新七视频泛化证明。
