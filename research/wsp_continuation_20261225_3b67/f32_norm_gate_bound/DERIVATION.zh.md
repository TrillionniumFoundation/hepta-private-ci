# F32 有效权重的 F64 范数 gate：外包围与精确候选核验

## 固定问题与合同

实际 model.py 的 norm_report 先把有限 F32 candidate 和 reference 扩展到 F64，计算 delta、delta.square().sum() 和 reference.square().sum()，转为 Python float，再比较 (n/d)**0.5 与 PROFILE 中的 F64 limit。当前源码为 64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d。以下处理逐层 gate；全局 gate 还有其他层约束，逐层外包围是全部接受类的超集。

设一层共有 1≤N≤2²⁰ 个元素，实际 F32 原字分别为 X、W，D=ΣWᵢ²>0，S=Σ(Xᵢ−Wᵢ)² 为精确实数平方范数。固定算术合同为：F32→F64 精确扩展；F64 基本运算 nearest-even；每个非负项只进入一次二元归约，沿任一项的加法路径至多 N−1 个非精确节点。采用 FMA、平衡归约或顺序归约均可被此上界覆盖。缩放归约、低精度累计或其他算序需另给合同。

u=2⁻⁵³，γₖ=ku/(1−ku)。下面的 pow 误差参数 ε 是额外外部合同：

    |pow(q, 0.5) − √q| ≤ ε√q,  0≤ε<1.

本工具不默认设定 ε，不以 Python 的语法把 pow 当成 IEEE sqrt。它也不从几个测点推断整个后端的误差合同。

## 1. 这些 F64 运算没有指数范围异常

有限 F32 都是 2⁻¹⁴⁹ 的整数倍，绝对值小于 2¹²⁸。因此非零精确差至少 2⁻¹⁴⁹，绝对差小于 2¹²⁹；F64 相减可以舍入，但不下溢或溢出。平方位于可表示的 F64 normal 范围。N≤2²⁰ 时全部平方和也远低于 F64 最大值。只要 reference 非零，分子非零时 n/d 大致处于 2⁻⁵⁷⁴ 至 2⁵⁷⁶ 之间，因此除法和平方根结果同样不接近 F64 的指数边界；分子零单独对应 S=0。

“两个 F32 的差在 F64 中永远精确”并不成立，例如最大 F32 和最小正次正规 F32。证明仍保留相减误差。相反，一个 F32 自身的平方最多需要 48 个有效二进制位，指数范围也合适，故在精确扩展后其 F64 square 是精确的。

## 2. 从 gate 的分子、分母到精确 S

每项 delta 的相对误差最多 u，square 又有一次相对误差；delta 的误差平方后计两次。加上至多 N−1 个归约节点，可得保守界

    n ≥ (1−γ_(N+2)) S.

reference 的单项 square 精确，只剩归约，故

    d ≤ (1+γ_(N−1)) D.

这些界保持向外。这里 γ 的选择略松于直接连乘，避免生成不必要的巨型有理分母。

F64 除法 q=RN(n/d) 给 q≥(1−u)n/d。若实际 gate 接受、pow 的上述误差合同成立，并且 limit=L 是配置中那一个精确 F64 值，则

    S ≤ d L² / [(1−ε)²(1−u)(1−γ_(N+2))].

若 d 的具体原字未固定，换成其外上界，得到整个固定 reference 的接受类外包围

    S ≤ D L² (1+γ_(N−1))
        / [(1−ε)²(1−u)(1−γ_(N+2))].

实际 d 可用于某个已绑定的调用；若归约在不同运行中可能产生不同 d，不能把一次观测的 d 无条件当成全类常量。实现返回精确有理平方半径，再用 Q80 向上整数平方根转成半径。该 Q80 是绝对向上格点，小值时可能很松，但不会错误缩小集合。

## 3. 与 ACT rank-one 界的连接

N 对应原 gate 的完整层；ACT 为 2×256=512，不能擅自改成只编辑的 128 个元素，因为分母使用整层。若编辑仅影响前 64 列，该块的精确变化范数不超过整层界，可以传给已发布 rank-one 界。

若 W 是新 job 的当前 child reference，而 rank-one 界用原始基座 W_base，先向外加入 ‖W−W_base‖。历史训练的 restore_parent 发生在其 PRICE 阶段前；没有证据说同一 job 的 ACT 阶段又重置 reference。旧父预算与下一 job 的 child 中心必须分别记录。

此处理只把一个已经成立的 norm gate 合同转换成半径，不建立 ACT 点积、激活、base logits、标签或其他质量合同。

## 4. ε 未建立时可以确定什么

exact_candidate_norm 直接从全部实际 F32 字节计算 S、D 和 S≤L²D，不使用任何 float norm 或 pow。它可以给每个具体候选增加更严格的精确核验，并与原机器 gate 同时执行。通过的是两者交集；不能把这个额外条件偷偷称为原 gate 本来就实施的规则。

没有 ε 或等价的 pow 输入接受集合外包围时，拒绝生成声称覆盖原机器 gate 全类的半径。仍然可以报告精确理想预算子类的不可达性，以及每个候选的实际机器 gate 和精确核验结果。若使用声明的 ε，只能报告以该合同为条件的结果。

## 来源与目前后端证据

- CPython v3.14.4 的 float_pow 在常规正有限路径调用 C pow；固定 Git blob 为 1b04696752993465e5c83a1798dbda67ab377ad3。源码：https://github.com/python/cpython/blob/v3.14.4/Objects/floatobject.c 。
- glibc 2.42 的通用 double pow 实现记载约 0.54 ULP 的误差分析，blob 为 3d6933137c3558fd2f55972d76c8dd09003764f3。该文件没有针对 y=0.5 直接调用 sqrt 的特殊路径。源码：https://github.com/bminor/glibc/blob/glibc-2.42/sysdeps/ieee754/dbl-64/e_pow.c 。
- GNU 官方手册区分 sqrt 等 IEEE 运算与一般 libm 函数，并不承诺所有一般函数正确舍入或单调：https://sourceware.org/glibc/manual/latest/html_node/Errors-in-Math-Functions.html 。

这些来源说明不能省略 pow 合同。尚未把特定 ROG 的已加载 libm/IFUNC/构建身份与上述通用实现逐项绑定；0.54 ULP 或 ε=2u 不能仅凭版本号自动升级为已验证的实际机器性质。
