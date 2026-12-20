# 固定14例的目的和独立接收要求

全部输入都是预先给定的合法 u64 小整数；解析期望字段不是 native 观察结果。当前无实际调用。未来每例固定16个 greedy 比较，总224个；不得因旧反例“不好看”而删例或改数据。

- 全零与unused-high-payoff检查概率端点和无效分支值不参与结果。
- 两个deterministic-one覆盖最大真实C=1，并检查交换(p,a,b)→(Q−p,b,a)的对称。
- 最大variance两例使N恰2⁶²，检查最重乘积和完全相同的交换 law。
- rare-unit和rare-tiny的真实U严格正而网格输出0。后者需区分“下界为0”与“真实utility为0”；新exact方案不丢掉其CE余数。
- equal-payoffs-exact-root使用a=b=37120，所以C=145/256，而F(1/2)=145/256，必须输出32768。它验证fraction equality比较采用≤，并验证N=0且p无关。
- both-remainders及其交换有非零S%Q和N%D，覆盖borrow表示。p=32769,a=Q,b=1时S%Q=32767；N为奇数，所以N%D非零。
- moderate-exact-C给μ=5/8、variance=3/64、C=157/256，检查非对称概率下恰好整除的编码。
- MONO两例保留旧失败设计的精确输入，旧454→453必须改为新454→454；平台值不属于单调性失败。

建议接收器不运行新的R/inverse或优化器，直接用独立整数/Fraction算术：

1. 读取真实native标量k并保留source/profile/compiled artifact/input/output的原始pins及正常终态。
2. 独立重建S,N和真实有理C，不信producer保存的中间布尔值。
3. 核canonical C_floor、C_rem；若函数只返回k，说明这些是接收器的参考中间值，不冒充native额外输出。
4. 精确核 \(0\le k<Q\) 及 \(F(k/Q)\le C<F((k+1)/Q)\)。该夹逼本身给出真实floor和严格误差<1/Q，不需要数值求根。
5. 检查已给精确根、对称pair、旧反例修复及正真实utility但零编码输出。
6. 分开记录数学整数实现证明、有限native实际测试、encoding、以及工具全域lowering_refinement。完整核超过ROOT实测64-ops profile，最后一项不得标成功。

原native verifier支持哪些乘除/比较/编码、最终HIA源码是否准确表达这些操作以及编译后lowering是否保持语义，仍依赖ROOT实际profile及原件。静态代数审阅不代替该工作。两点CE不具备任意pair折叠等价性，不扩大到当前多分支目录、原32κ或原全参数质量/最优性证书。
