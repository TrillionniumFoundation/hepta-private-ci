# Riccati 负向外端点：八分片原语的上层接合

日期：2026-12-22（America/New_York）。这是新接合推导与独立参考验证；真实 HIA 原语的编译和有限验证另行进行。

## 1. 接口及完整数值域

令 \(Q=2^{32}, S=2^{48}\)。上层接收
\[
 S\le e<\frac52S,\quad 1\le M\le64,\quad 0\le z\le4QM,
\]
其中 e 是 Q48 指数端点的整数表示，负条件均值为 \(-z/(MQ)\)。
定义
\[
 N=4ezQ,\qquad D=4SMQ+(e-S)z,\qquad G(e,z,M)=N/D.
\]
对应负 Q32 原始值为 \(-G\)。这个定义与已发表 Rust flow_endpoint 相同。
八分片函数返回整个商和余数；32 位 ABI 返回只报告执行状态。

## 2. 为什么 128 位原语足够

\(e<2^{50}\)、\(z\le2^{40}\)，所以 \(N<2^{124}\)。
分母的第一项最多 \(2^{88}\)，第二项小于 \((3/2)2^{88}\)，因此
\[
 0<D<\frac52\,2^{88}<2^{90}.
\]
所有乘法中间量和分母加法都在无符号 128 位内。
它们满足已固定原语的除数域，不需要修改通用除法或忽略高分片。

更强的输出范围来自精确等价关系：
\[
 N\le4QD
 \iff ez\le4SMQ+(e-S)z
 \iff z\le4MQ.
\]
因此 \(0\le G\le4Q=2^{34}\)。
由于 \(4Q\) 本身是整数，floor(G) 与 ceil(G) 均不超过 \(4Q\)；
端点 \(z=4QM\) 的值恰为 \(4Q\)，不是严格小于它。
这是显式检查结果高分片、再转换为 i64 并取负的依据。
将结果收窄为 u32 会丢掉合法输入，不能因为 ABI 状态是 u32 而这样处理数值。

## 3. 一次除法和正确的负向外舍入

执行一次 \(N=qD+r,\ 0\le r<D\) 的整数除法：
\[
 L=-\bigl(q+\mathbf1_{r>0}\bigr),\qquad U=-q.
\]
余数非零时使用 checked add-one；随后核幅度界。
于是 \(L\le-G\le U\)，端点宽度为 0 或 1 个 Q32 tick。
一般负数的截断除法不能代替这个构造。
本接合重用同一个商/余数，避免为 floor 与 ceiling 各做一次长除法。

## 4. 指数区间与均值区间的交叉端点

把 \(e,z\) 暂视为连续实数，固定 \(M\)。分母始终为正，
\[
 \partial_eG=\frac{4QzS(4MQ-z)}{D^2}\ge0,\qquad
 \partial_zG=\frac{16eSMQ^2}{D^2}>0.
\]
因此负值 \(-G\) 对 e 与 z 都单调不增。

若指数 \(e_-\le e\le e_+\)，且均值范围由
\(z_{\rm lower}\ge z\ge z_{\rm upper}\) 表示，则外包围是
\[
 \left[
 -\left\lceil G(e_+,z_{\rm lower},M)\right\rceil,\;
 -\left\lfloor G(e_-,z_{\rm upper},M)\right\rfloor
 \right].
\]
下端必须交叉使用较大的指数与较负的均值。不能把同名的 lower 字段机械配在一起。
前述论证覆盖整个连续矩形；有限参考点验证检查实现接合，不代替单调性证明。

## 5. Counted law 的必要转换

当前 counted law 可有 \(M=16384\)，不能把原始
\(z=-\sum_i n_i u_i\) 和这个 M 直接传进本 M<=64 接口。
那会失去刚证明的乘积与除数范围；改变 API 的 mass 上限不是证明。

既有 Rust counted kernel 先对精确计数加权均值作带方向的整数包围：
\[
 \ell=\left\lfloor\frac{\sum_i n_i \ell_i}{M}\right\rfloor,\qquad
 u=\left\lceil\frac{\sum_i n_i u_i}{M}\right\rceil.
\]
再令 mass=1、z_lower=-ell、z_upper=-u，进入上述交叉端点构造。
这样保留原始计数的意义；整数均值包围的误差必须继续保留，不能抹掉或重新解释成均匀隐藏世界。
这里不推导自然数据分布或模型标定；只接合已声明条件律的数值路径。

## 6. 独立验证和下一步原生连接

REFERENCE_COMPOSITION_BODY.js 只在计算端调用已固定 v2 八分片 add/multiply/divide。
独立 BigInt 参考验证 140 个点、27 组交叉区间、8 个域拒绝，共 175 项，全部通过。
27 个区间各检查端点及内部点；算式证明仍是全域结论的依据。
当前版本共 194 次分片 divide 调用，恰为每点一次及每区间两端各一次，未调用 ceilDivide。
原先重复做两次除法的 v1 参考与结果保留；v2 重新验证接合后才接受。
原 539 项基本原语参考没有重跑；没有新 Rust、HIA 机器码或模型执行。

原生接合应先等当前 word128 原语的真实固定目录通过，再固定一个独立 flow-entry：
逐参数核域、计算 N/D、保留余数、检查幅度、最后提交 signed i64 端点。
指数的 40 项向外包围、完整 counted owner 和真实解码器各有自己的接合要求；
本文件不把这些后续环节记成已完成。
