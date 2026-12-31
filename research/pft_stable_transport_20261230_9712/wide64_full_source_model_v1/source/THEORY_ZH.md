# 两个无符号 64 位乘积的完整源程序比较：数学与范围

## 对象与结论

输入 a,b,c,d 为四个任意 u64，按非负整数解释。被审源是原始 wide64.core.json 两函数完整程序；SHA256 为 24448f579f54653e3bb8c390eb97161c656386309ff5c1fca4ab09baca142f29。返回 0、1、2 分别表示 a*b 小于、等于、大于 c*d。以下证明不假定输入值小于 2^32，也不把输入高位清零。

使用的隔离 Core 模型原字节 SHA256 为 04721073e033eb47e4f40b8b0ad7ab7de7e9493053b43008028eadbdfe2e42eb。它是已完成单位资格的 SHR32 最小源码补丁；本次不安装补丁、不改变 live profile。代码只允许 u64 被本函数中的 u64 字面量 32 作逻辑右移。

## 1. 高低字分解

记 B=2^32，W=B^2=2^64。对任意 x,y∈[0,W−1]，定义

x=x1*B+x0，y=y1*B+y0，0≤x0,x1,y0,y1≤B−1。

原源的 bit.and(value,B−1) 得到低字，逻辑 SHR32 得到高字。固定计数 32 小于 u64 位宽，因此 checked shift 无越界 abort。此结论包含最高位为 1 的输入，不使用算术右移语义。

## 2. helper 每个中间值都不溢出

原 helper 顺序计算：

p0=x0*y0；carry0=floor(p0/B)；
t=x1*y0+carry0；
r0=t mod B；r1=floor(t/B)；
t2=x0*y1+r0；carry1=floor(t2/B)；
high0=x1*y1+r1；high=high0+carry1。

逐项上界为：

| 中间量 | 非负整数上界 |
|---|---:|
| 任意两个 32 位 limb 的乘积 | (B−1)^2=W−2B+1 |
| carry0 | B−2 |
| t | W−B−1 |
| r0 | B−1 |
| r1 | B−2 |
| t2 | W−B |
| carry1 | B−1 |
| high0 | W−B−1 |
| high | W−2 |

证明：前三行直接由 limb 界得出；t≤(B−1)^2+B−2=W−B−1，故 r1≤B−2。继而 t2≤(B−1)^2+B−1=W−B，carry1≤B−1。最后 high0≤(B−1)^2+B−2=W−B−1，high≤W−2。每个实际 int.mul.wrap 和 int.add.wrap 的 helper 运算都在 [0,W−1] 内，因此其模 W 语义等于普通整数运算。此处没有把 wrap 运算一般地等同于非截断乘法；等同仅由上述特定中间界支持。

## 3. helper 返回乘积的高 64 位

令 l0=p0 mod B，l1=t2 mod B。由定义，

xy = x1*y1*B^2 + (x1*y0+x0*y1)*B + p0
   = x1*y1*B^2 + (x1*y0+x0*y1+carry0)*B + l0
   = (x1*y1+r1)*B^2 + (r0+x0*y1)*B + l0
   = (x1*y1+r1+carry1)*B^2 + l1*B+l0。

又 0≤l1*B+l0≤B^2−1<W，欧几里得除法的唯一性给出

high=floor(xy/W)，low=xy mod W。

因此 helper 的单个 ret 返回正确高字。main 中独立的 int.mul.wrap(x,y) 返回正确低字。main 的乘积允许溢出至模 W；高字已经另行保存，不丢弃完整乘积比较所需的信息。

## 4. 两乘积的词典序比较

若 P=Hp*W+Lp、Q=Hq*W+Lq 且各低字在 [0,W−1]，则

P<Q ⇔ Hp<Hq 或 (Hp=Hq 且 Lp<Lq)，
P=Q ⇔ Hp=Hq 且 Lp=Lq。

如果 Hp<Hq，则 P≤Hp*W+W−1<(Hp+1)*W≤Hq*W≤Q；反向及相等情况同理。这证明原 main 的 high_less、high_equal、low_less、low_equal 与随后 bool.and/or 组合的正确性。

原 main 的 equal 和 less 不会同时成立。not_less=select(equal,1,2)，answer=select(less,0,not_less)，故完整 main 单个控制流 ret 的三种数据流返回情况恰为：

- P<Q 时返回 0；
- P=Q 时返回 1；
- P>Q 时返回 2。

不存在第四种合法输出。此处证明覆盖 main 的全部 select 和两次完整 helper 调用，不只覆盖一个 helper。

## 5. 独立 SMT oracle 与输入域

四个任意 64 位 bit-vector 先分别 ZeroExt(64,·) 得到 128 位，再两两相乘。任意真实乘积≤(W−1)^2<2^128，所以 oracle 的 128 位乘法不会截断真实非负整数积。随后对两个 128 位值作 unsigned less/equal/greater，与上面的数学比较一致。

完整反例查询不加入本说明的中间界或进位恒等式作为约束。四个输入自由；以冻结 Core 的实际完整程序表达式直接与 oracle 比较。最终查询还含正常覆盖、abort、内存不变和返回范围条件。终态单独查询与三个固定返回见证可发现接口/覆盖问题，不能替代完整四输入自由查询。

反向控制使用 (a,b,c,d)=(B,B,1,1)：真实 P=W>1=Q，正确返回 2；仅比较两个低 64 位乘积会比较 0<1 而返回 0。因此该固定控制确认正确实现不会被“只比较低字”的错误 oracle 接受。它不修改原源程序。

## 6. 实现边界

原程序共 34 项静态操作、两次 helper 调用、五处静态 SHR32。冻结 _scalar_call_profile 的完整独立调用展开得到 50 项非 call 操作和十处 SHR32，所有原函数从唯一 export 可达。调用展开使用原函数参数与返回引用，两个调用分别完整展开。

checker 从冻结 Core 源中加载 AST_SELECTION_V1.json 指定的 14 个完整顶层节点。完整 _Theory 类、完整 _scalar_call_profile 及其内部嵌套函数保持原字节；checker 自己的固定文档形状与类型审计不是官方 CanonicalProgram admission。选取整个节点不等于导入整个 checker 模块，也不等于官方 HIA 链已经接受该程序。

即使本次全输入查询 UNSAT，所得结果仍依赖此有限 Core Python 模型、Z3 实现、闭合文档审计与精确字节身份。它不构成 x86/ELF refinement、硬件 ISA 定理、native ABI 验证或 HIA 正式 admission。最新 upstream emitter ABI 的改变必须在未来 native 链另行审阅。

当前未执行新查询。数学证明本身不能把后续 SMT unknown、超时或部分结果升级为通过。
