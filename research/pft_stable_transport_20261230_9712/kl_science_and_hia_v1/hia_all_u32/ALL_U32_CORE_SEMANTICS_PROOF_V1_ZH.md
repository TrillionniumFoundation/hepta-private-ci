# 已冻结 60 操作 Core：全 u32 输入的逐指令语义证明

## 结论与证明对象

对 UNIT_MARGIN_F32.core.json 原始 7,231 个 UTF-8 字节（SHA-256 **10d468740291025b8175175c95c4f0e68c6d2de7947d7e18800eb51730209500**），在下文固定参考解释器的整数语义下，导出函数 unit_margin_f32_bits 对全部 \(2^{64}\) 个合法 u32 输入对均满足：

\[
\operatorname{return}(a,b)=
\begin{cases}
1,&a,b\text{ 都编码有限 IEEE binary32，且 } \operatorname{val}(a)-\operatorname{val}(b)\ge1,\\
0,&\text{其他情形。}
\end{cases}
\]

这里的差是在实数中求差，**不是**先做一次 F32 减法。对所有 raw（包括 Inf、NaN 与两个零编码），没有规定的算术 trap、整数 wrap 改变数值、无效移位或标量范围违规。此为从实际 42+18 条指令得到的数学证明，不是由 72 个样本推广，也没有执行 Core、求解器、模型或旧资格。

证明绑定公开参考实现 Hepta@**4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05**。它不证明该版本已经部署到旧 UNKNOWN 请求，不替代正式 admission、共享发射、supplied-ELF refinement、ABI 或原生执行证据。

## 1. 原始指令语义已经取得，范围仍需区分

固定源与完整快照在同包 sources/reference_4fd4ea8c/。主要依据：

- [hia_program_runtime.py](https://github.com/TrillionniumFoundation/Hepta/blob/4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05/hepta/hia_program_runtime.py)：81–93、213–265、443–476、494、546–612。文件 SHA-256 **db118314608168799a0d2c1210cec04ba38981a329e8da6cf4debcd07b267aa0**。
- [hia_opcodes.py](https://github.com/TrillionniumFoundation/Hepta/blob/4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05/hepta/hia_opcodes.py)：16–18、151–174、228–262。文件 SHA-256 **89b65445d62f2b2c1476a8b70bb7dddf432aedba9bc021793c66cdcb5e705a75**。
- [hia_program.py](https://github.com/TrillionniumFoundation/Hepta/blob/4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05/hepta/hia_program.py)：84–93、529–599、746–770、826–862、987–1027。文件 SHA-256 **be01d89f00518a23ebd229a6fa906fec9fac00607f4b451b501a37c8b61ede11**。

| 实际原语 | 固定参考实现的数值语义 |
|---|---|
| const | 返回经过精确标量类型检查的属性值；整数不是浮点近似。 |
| u64/u32 add.wrap、sub.wrap、bit.and | 先做整数运算，再取对应位宽的低位。下文证明所有本次加减本来就在范围内。 |
| shl.checked、shr.checked | 仅当 count 不在 \([0,\mathrm{width})\) 时以 overflow trap；左移随后 wrap，右移为整数右移。对本次非负值，右移是向下取整的除法，丢弃低位不 trap。 |
| int.cast checked | 检查目的整数类型范围；u32→u64 保持值。 |
| compare.lt/ge/ne、bool.and、select | 整数大小/不等比较、布尔合取、按布尔值选已求得的同类型标量。没有未选支的惰性执行承诺。 |
| call、ret | 先在调用者环境取参数值，再创建被调用函数的局部环境；返回指定 SSA 值。两次调用不会捕获同名的局部变量。 |

此前仅有 opcode 的 semantic_rule 名称，不能据此猜测 checked shift；这次实际读取参考解释器才补齐该项。已保存的 v8 opcode JSON 与本固定提交的 v8 文档虽空白格式不同，**全部 JSON 值相同**，内含 catalog_sha256 都为 94a65db4653777596572c8ceafe5a49448697c92077d2fe5ff6ddae29703362a。此 metadata 同一性不等于解释器的部署同一性。

源中两个函数各一个 entry 块、一个 ret；只有主函数导出。helper 参数是 (u32,bool)，返回 u64；主函数参数是 (u32,u32)，返回 u32。所有参数/输出类型、两处调用参数与返回类型均对应，两个 entry 参数列表逐项等于各自函数参数。两个函数声明 trap，覆盖 checked cast、checked shift 和调用效果。没有资源、循环、内存或浮点原语。

## 2. 记号、实际指令编号与不变量归纳

设
\[
S=2^{31},\quad H=2^{23},\quad Q=2^{24},\quad C=0x4b000000=150H,\quad B=2^{55}.
\]
源中的 B 是十进制整数 token **36028797018963968**，本包保留原字节，未经过 JavaScript/JSON binary64 数字往返。

helper 第 1–9 条首先得到
\[
r=\operatorname{raw},\quad m=r\mathbin{\&}(S-1),\quad n=[r\ge S],\quad
m_c=\min(m,C),\quad D=m-m_c.
\]
因此 \(0\le m_c\le m\le2^{31}-1\)，且
\[
0\le D\le D_{\max}=0x34ffffff<2^{30}.
\]
第 9 条是对已求出的 minimum 做减法，不计算可能下溢的未选中分支 \(m-C\)。

**INSTRUCTION_INVARIANTS_V1.json** 按原 entry 的 1-based ordinal 列出全部 42+18 个结果名、实际 opcode/参数/类型、值公式、范围与理由。此表与原 Core 结构作了静态一一绑定，不是另写一个执行器。下文按该顺序证明每个非平凡不变量；常量和布尔原语按表中类型立即成立。

## 3. 第 10–36 条：真实移位和四个符号/模式分区

由第 11、13、18–20 条，
\[
E=\lfloor m_c/H\rfloor,\quad M=m_c\bmod H,\quad
T=M+H[E\ne0],\quad e=\max(E,1).
\]
它们满足 \(0\le E\le150\)、\(0\le M<H\)、\(0\le T<2^{24}\)、\(1\le e\le150\)。关键相关性：**E=150 时必有 \(m_c=C,M=0,T=H\)**，不能独立取最大的 E 和 M。

令 \(v_c\ge0\) 为编码 \(m_c\) 的精确有限值。正常数和 subnormal 两种情况统一为
\[
v_c=T2^{e-150},\qquad Qv_c=T2^{e-126},\qquad 0\le v_c\le H.
\]
该式是 binary32 的指数/尾数定义，不需要任何宿主浮点运算。

第 21–28 条实际构造
\[
z=\min(e,126),\quad \ell=e-z,\quad R=126-z,\quad s=\min(R,24).
\]
故 \(\ell\in[0,24],R\in[0,125],s\in[0,24]\)，且 \(\ell R=0\)。两次 wrap 减法都减较小值。**R 即使超过 63，也不直接进入 shift；实际 count 是 s。**

第 29–32 条为
\[
q=\lfloor T/2^s\rfloor,\quad J=q2^s,\quad \rho=[T\ne J],\quad f=q2^\ell.
\]
因为 \(0\le J\le T<2^{24}\)，第 30 条左移值不溢出。按完整指数分区：

| 分区 | 源中运算 | 与精确缩放的关系 |
|---|---|---|
| \(126\le e\le150\) | \(s=0,q=T,J=T,\rho=0,\ell=e-126\) | \(f=T2^{e-126}=Qv_c\) 为整数。 |
| \(102\le e<126\) | \(\ell=0,s=R=126-e\le24\) | \(f=\lfloor Qv_c\rfloor\)，\(\rho\) 恰表示非零余数。 |
| \(1\le e<102\) | \(\ell=0,R>24,s=24,T<2^{24}\) | \(q=J=f=0\)；\(Qv_c=T2^{-R}<1\)，且 \(\rho=[T>0]\)，仍给出正确 floor/ceil。 |

所以在全部 raw 上
\[
f=\lfloor Qv_c\rfloor,\qquad f+\rho=\lceil Qv_c\rceil.
\]
第 33 条 compare.ne 作用于两个 bool，正是 mode XOR n；第 34–36 条加入相应的一位余数：

| negative n | ceil_mode | A = rounded_magnitude | 经最后符号选择后的值（暂不加 B、D） |
|---|---|---|---|
| false | false | \(\lfloor Qv_c\rfloor\) | \(\lfloor Qv_c\rfloor\) |
| false | true | \(\lceil Qv_c\rceil\) | \(\lceil Qv_c\rceil\) |
| true | false | \(\lceil Qv_c\rceil\) | \(-\lceil Qv_c\rceil=\lfloor-Qv_c\rfloor\) |
| true | true | \(\lfloor Qv_c\rfloor\) | \(-\lfloor Qv_c\rfloor=\lceil-Qv_c\rceil\) |

这一步直接证明了 mode 的方向，包括负数的 floor/ceil 交换。若 raw 为 ±0，则 T=D=0、余数 false，两种模式均返回 B；没有把负零当成更小的实数。

## 4. 第 37–42 条及主函数：全 raw 范围安全

先补第 32、36 条所需的相关范围：

- \(e<126\) 时，缩放是右移，f 和最多一次 increment 合计不超过 \(2^{24}\)。
- \(126\le e\le149\) 时，余数为零，\(A=T2^{e-126}<2^{24}2^{23}=2^{47}\)。
- \(e=150\) 时，前述相关性给出 \(T=2^{23}\)、余数零，\(A=2^{47}\)。

故始终 \(0\le A\le2^{47}\)。设 \(\sigma=1-2n\)。第 37–42 条精确得到
\[
X=A+QD,\qquad
\mathrm{helper}(r,\mathrm{mode})=B+\sigma X.
\]
所有移位 count 分别为 23、s、s、\(\ell\)、24，均小于 64；对应左移结果分别已界为 \(J<2^{24}\)、\(f\le2^{47}\)、\(QD<2^{54}\)。所以参考实现虽允许左移 wrap，本实例没有任何被截掉的高位。

进一步，
\[
0\le X\le2^{47}+QD_{\max}<2^{47}+2^{54}<B.
\]
因此 **B+X 与 B−X 两个实际被计算的分支同时安全**，均在 \((0,2^{56})\) 内；所有 wrap 加减都等于普通整数运算，不依赖 select 跳过危险分支。u32→u64 checked cast 也始终安全。

定义
\[
F_{\rm ext}(r)=\lfloor Q\sigma v_c\rfloor+\sigma QD,\qquad
C_{\rm ext}(r)=\lceil Q\sigma v_c\rceil+\sigma QD.
\]
上节四个分区和本节实际加减共同给出：
\[
\mathrm{helper}(r,\mathrm{false})=B+F_{\rm ext}(r),\qquad
\mathrm{helper}(r,\mathrm{true})=B+C_{\rm ext}(r).
\]
主函数第 3、4 条调用正好使用这两个模式。第 6 条仍安全，因为
\[
0<B+C_{\rm ext}(b)+Q
\le B+2^{47}+Q(D_{\max}+1)<2^{56},
\]
其中 \(D_{\max}+1=0x35000000<2^{30}\)。因此第 7 条无符号比较等价于整数不等式
\[
F_{\rm ext}(a)-C_{\rm ext}(b)\ge Q. \tag{*}
\]
这不是对 wrap 后值作未经证明的消偏移；两个操作数都已证明没有 wrap。

到这里的安全证明适用于全部 \(2^{32}\) 个 raw 和两个 helper 模式；未使用任何 finite 假设。NaN/Inf 在后置 finite 门之前也已安全处理。

## 5. (*) 与有限 binary32 精确单位差的等价

### 5.1 两数都在 \([-H,H]\)

此时 D=0，故 (*) 为
\[
\lfloor Qa\rfloor-\lceil Qb\rceil\ge Q.
\]
此式推出 \(Q(a-b)\ge Q\)，所以 soundness 立即成立。

反向设 \(a-b\ge1\)。若 \(|a|<1/2,|b|<1/2\)，则 \(a-b<1\)，矛盾；因此至少一个端点的绝对值不小于 1/2。有限 binary32 在 \([1/2,H]\) 的编码指数 E≥126，故该端点乘 Q 后是整数。

若 Qa 是整数，由 \(Qb\le Qa-Q\) 得 \(\lceil Qb\rceil\le Qa-Q\)。若 Qb 是整数，由 \(Qa\ge Qb+Q\) 得 \(\lfloor Qa\rfloor\ge Qb+Q\)。两种情况都得到 (*)。这解释了为何采用 floor/ceil 没有把真实 gap=1 的边界误拒。

### 5.2 至少一个端点满足 \(|x|>H\)

严格不等号不能省略：H 和 H−1/2 是两个相邻值，gap 只有 1/2；它们已在上一节处理。

定义在有限 binary32 值集合上的序保持变换
\[
\psi(x)=
\begin{cases}
x,&|x|\le H,\\
\operatorname{sign}(x)\bigl(H+m(x)-C\bigr),&|x|>H,
\end{cases}
\]
其中 m(x) 是原 word 的无符号 magnitude。正数的 E/M 编码随值严格递增，负数反序；因此 \(\psi\) 在实数次序上严格递增，两个零编码同值。同一外侧每跨一个编码，\(\psi\) 跨一个整数；第一个正外侧值映到 H+1，负侧对称。

根据实际 helper 的已证公式，对全部有限 x 有
\[
F_{\rm ext}(x)=\lfloor Q\psi(x)\rfloor,\qquad
C_{\rm ext}(x)=\lceil Q\psi(x)\rceil.
\]
如果 \(a\le b\)，序保持立即给 \(F_{\rm ext}(a)\le C_{\rm ext}(b)\)，所以 (*) 不可能成立。

如果 \(a>b\) 且至少一个端点在外侧：

- 两者位于同一外侧：\(\psi(a)-\psi(b)\) 是正整数，至少为 1。
- 正外侧 a 与任何不在正外侧的 b：\(\psi(a)\ge H+1,\psi(b)\le H\)，所以 (*) 成立。
- 任何不在负外侧的 a 与负外侧 b：\(\psi(a)\ge-H,\psi(b)\le-(H+1)\)，所以 (*) 成立。

三种情况覆盖所有有序外侧对，且即使中间端点不是 Q 网格点，上述 floor/ceil 端点界仍给出至少 Q 的差。

原 binary32 在正外侧 \(x>H=2^{23}\) 的相邻间距至少为 1；跨较高指数边界时内侧间距也至少为 1。负侧由对称性同样成立。因此，对至少一个严格外侧端点的不同有限对，\(a>b\) 当且仅当 \(a-b\ge1\)。结合上述变换，(*) 也当且仅当该条件。这完成所有有限输入的等价，不把压缩编码差当成原实数差的近似。

## 6. 第 8–18 条的非有限门、返回值与有限步数

主函数 magnitude_a、magnitude_b 都是去掉 sign 后的原 31 位 magnitude。由于
\[
0x7f800000=255\cdot2^{23},
\]
compare.lt 精确判定指数 E<255。指数 E=255 的 ±Inf、quiet/signaling NaN、任意 payload 均被拒绝。第 15 条是该 finite 合取与 (*) 的合取，第 18 条只返回 0 或 1。因此没有非有限误接受，也不存在将 NaN 赋予实数次序的步骤。

静态源计数是 helper 42、主函数 18，共 **60** 条；两个 call 各展开一次 helper 后是 \(18-2+2\cdot42=\mathbf{100}\) 条非 call 指令。不要把它与解释器 tick 混为一谈：

- 实际解释器的动态 opcode 数是 \(18+2\cdot42=102\)，仍计入两个 call。
- 三次函数进入各一 tick、三个 ret 各一 tick，合计 **108 个参考 VM ticks**。
- 最大同时活动帧是主函数加一个 helper，共 **2**；无递归、无堆资源。

所以在该固定解释器且 max_steps≥108、max_call_depth≥2、资源限制允许合法输入/源解析的前提下，不会因这段程序本身触发 steps/calls/heap 预算中止。预算设置过小、宿主失效、admission 选择器失败或外部资源不可用不属于上述“无算术 trap”结论。

## 7. 已闭合的 Core 语义与仍未闭合的执行证据

本次闭合的是：**实际冻结 Core → 固定公开参考解释器的逐指令整数语义 → 全 raw 安全 → 有限 exact-real 单位 margin 谓词**。每条指令的值/类型/范围都有对应不变量；两个未选 bias 分支、cap 前的 R、最大指数与尾数的相关性均已覆盖。

仍明确保留：

1. 固定参考解释器 SHA 与当前部署或某个正式 HIA receipt 的执行源身份没有在本次绑定；相同 opcode catalog 不能代替此绑定。
2. 没有调用正式 Core admission、共享 emit、ELF 验证或 native。参考解释器行为与实际 machine code、ABI 高位、进程结果之间的精化仍需原正常正式链。
3. 这是可复核的数学证明，未声称 Lean/SMT/QF_BV 机器检查。既有 Z3 缺依赖记录不被本次文字证明改写。
4. 72 对作者 oracle 的旧成功记录、旧 UNKNOWN 作业及其费用均保持原状态。本次 0 Core/模型/云/求解器调用，0 旧测试重跑；仅只读源检索、精确字节与结构元数据核对、写报告和归档。

这份证明不以 finite 分支短路保证安全，不以 oracle 断言替代 Core 指令，不把参考源审阅写成整语言或部署正确性证明。
