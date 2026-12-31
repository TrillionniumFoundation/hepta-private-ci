# 单独 v1.2 建议：logcosh 逆函数的切线上界

状态 SOURCE_ONLY。原 v1.1 三件及新的 v1.1 28 项资格菜单均不改变。本篇不执行新的逆函数、超越函数或数值实验。

固定 h(v)=A*v+lambda*Delta*logcosh(v)，A=1+rho_pref*Delta=(a+b)/2，lambda≥0、Delta≥0、a=A−lambda*Delta>0。于是 A>0。对所有实数 v，logcosh(v)≥0，故 h(v)≥A*v。令 v=h^{-1}(x)，直接得到

\[
h^{-1}(x)\le x/A\qquad (x\in\mathbb R).
\]

这个推导没有乘除负数，不需把 x≥0 与 x≤0 拆成不同结论。原斜率下界 I_-(x)=min(x/a,x/b) 保留。由于逆函数单调，整个 [xl,xu] 的新包围是

\[
[I_-(xl),xu/A].
\]

对 xu≥0，xu/A≤xu/a；对 xu≤0，xu/A≤xu/b。因此新上端不大于原 max(xu/a,xu/b)，下端完全不变。lambda*Delta>0 且 xu≠0 时，上端相对原斜率上界严格收紧；xu=0 或线性情形相同。对实际 point inverse，非线性且 x≠0 时也因 logcosh(v)>0 得严格不等式。

**这不把全域 inverse Lipschitz 从 1/a 降到 1/A。** 非线性负半轴的 h′ 在 v→−∞ 时趋近 a，全域导数界仍需 1/a。端点上界与两点距离界不是同一命题。

新 helper 调用原已冻结 h_profile_box / continue_value_box，保留全部类型、profile、费用和严格单调拒绝门；复制返回对象，只收紧 value 上端，并另外保留 prior_global_slope_value、tangent_slope、strict_upper_improvement、bound_kind。machine_implementation_qualified 继续为 false。helper 不调用 exp/logcosh/sqrt/求根。

以 rho_pref=1、lambda=1/2、Delta=2 为纸面例，a=2、A=3、b=4：输入 [2,4] 的旧盒 [1/2,2] 收紧为 [1/2,4/3]；输入 [−4,−2] 的旧盒 [−2,−1/2] 收紧为 [−2,−2/3]；输入 [−4,2] 的旧盒 [−2,1] 收紧为 [−2,2/3]。这些仅是手推预期，不是候选运行结果。

仍保留原 a>0 门，不能仅检查 A>0 就用于全实域逆函数。原 budget_boxes 仍调用原 v1.1 helper；旧多层记录不能因新源码存在而自动改标。未来若迁移多层递推，需要另立版本、保留全部父件并重新资格。本包没有 v1.2 可执行测试菜单或实际通过声明。
