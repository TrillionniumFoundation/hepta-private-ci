# 有限 N2 保存数字数据的严格值区间

## 1. 命题与已有工作

把完整端点中保存的有限 binary64 词、硬质量有理数、费用、事件增量、系数和 log-law 词视为明确的精确实数数据。本片包围这些数据定义的有限递归表达式。它不重新运行生成器、encoder、codec、目标评分、native 线性化或 ψ；不证明浮点网络等于某个实数网络，也不证明梯度。

已有 `cf764998…/de_evaluate.py` 是完整旧两行 N2 严格值核，使用归一 routing CE 和旧 16 static + 8 paid ABI。本片复用其 `dyadic.py`、`words.py`、`de_math.py` 算术函数体，仅显式改包内相对导入；新 profile、现代 9 terminal 拓扑和 raw-J 接线另立身份，旧包不改。

每行是 Stop 与四个 paid 动作，每个 paid 动作有两个真实 child，共 9 个 terminal；两行共有 18 terminal、8 C0。五个 gross terminal 列为 joint、T、I、A、V。

* `literal5`：保存的五个标量本身是精确输入。如果它是 F64 terminal CE，只证明其外层递归的实数值。
* `law5`：每个 terminal 给完整固定 2 或 94 个真实 outcome 的五质量表与原 logit 词，再求该有限律的归一 CE。`original_hard_fractions` 要求原 Fraction；`retained_numeric_atoms` 则按各显式标签使用原 word/Fraction。这两者不能混称相同舍入语义。

来源哈希只是引用。真实生成、输出封存、target release、完整 saved reader 及字段投影仍须独立准入。本库不把调用方填入的摘要当作这一证明。

## 2. 基础有向包络

令 S=2^192，`I(l,u)` 表示 [l/S,u/S]。加减使用整数端点；乘法枚举四个端点积再向外除 S；正分母除法枚举四角商再向外取整。因此每一步保持包含。binary64 由原 64 位符号/阶码/尾数精确解码，不经过 float 或 JavaScript Number。

原 exp 点核令 t=|x|/64∈[0,1]，求 0..128 阶正 Taylor 和。第 129 项后的项比至多 1/130，故尾和≤`term_129*130/129`；代码向上取整该上界。六次有向平方恢复 exp(|x|)，负 x 时取正倒数。区间 exp 由两端点及 exp 单调性包围。

新 `exp_nonpositive` 仅处理 [-1024,0]：先向外除 64，在原核 [-16,0] 子域求 exp，再六次有向平方。exp 区间非负；真实 exp(x)≤1，所以与 [0,1] 相交合法。不能因理论 exp>0 而伪造正下界；log 下界不足原核域门时明确拒绝。

log 把正端点写成 2^k m，1≤m<2；t=(m−1)/(m+1)，使用

\[
\log m=2\sum_{j=0}^{127}\frac{t^{2j+1}}{2j+1}+R,
\quad 0\le R\le\frac{2t^{257}}{257(1-t^2)}.
\]

t 与所有幂均向外保留，原核允许 t≤1/2。ln2 用 t=1/3 同式求一次；k<0 时乘负数交换端点。log 原域 [2^-128,2^128] 逐端点检查。没有把普通浮点、mpmath 或 Decimal 近似当作严格界。

## 3. raw log-law 质量项

固定 η=4，令 N=LSE(ell−4v)、D=LSE(ell)：

\[
C_{raw}=-N/4,\quad C_{norm}=-(N-D)/4,
\quad C_{raw}=C_{norm}-D/4.
\]

每个 LSE 取 c=max(参数区间上端)，返回 `c+log(sum exp(argument−c))` 并完整保存 c。c 对所有被包围的实数参数都是合法公共常数，无需等于未知真值参数的最大值。不能丢 raw 的 c 或 D。两 LSE 的共同依赖只会扩大区间，不破坏包含。

源码意图并非任意未归一自由能：`gc_forward.generate_row` 调 `visible_modal_critic.soft_policy`；后者先归一 exp 得 policy，再用 `np.log(policy)` 保存 log_policy。context 保存 `-np.log(2)`。`gc_objective.evaluate` 对 J 用 raw，对 H 用 normalized；`gc_cells.evaluate` 的 normalized 分支明确 raw−zero。把保存 log 词视为精确实数后，源码没有证明 sum(exp(ell))恰好等于1，因此这里必须保留 raw mass correction，不能悄悄改原 J。

归一 CE 位于输入值的最小与最大值之间，来自正权指数加权平均。可与该已证明范围相交。raw 在未计质量修正时不享有同一范围。

## 4. C0：全局单调的是待解标量方程

保存正权 q,p 后使用 q/(q+p)、p/(q+p)。H 的保存 event-log 词是另一组输入，不拿它们替换这两个权。对 xm<0<xp、d=xp−xm>0，任何正两点归一律都满足

\[
\operatorname{Cov}(x,u)/\operatorname{Var}(x)=(u_+-u_-)/d.
\]

这是消去协方差、方差的共同因子 qp/(q+p)^2，未假定 covariance=1。原 gross child 扣同一 terminal fee 得 u，定义

\[
m=\bar q u_-+\bar p u_+,\quad z=(u_+-u_-)/d,\quad
r=m-A\tanh^2z,\quad ay+\kappa y^3=r.
\]

`a_definition` 须预先固定：`exact_one_plus_rho` 为精确 1+rho_word；`rn64_one_plus_rho` 先用整数 RN-even 得到该加法的 binary64，再把推得词看作精确实数。后一词明确是 derived，不冒称原 producer 已捕获。原 `_solve_cubic` 的 `linear=1+rho` 对应舍入表达式，但本片没有重演其浮点乘加和有限迭代。

a≥1、κ≥0，故 F'(y)=a+3κy²≥1；F 在全实轴连续、严格递增且满射，每个 r 有唯一根。这不要求 C0 对每个 child 单调，风险项确可使部分 child partial 为负；不能据此推出 greedy Bellman 正确。

terminal∈[0,1]，terminal fee≤1/4，因此 u∈[-1/4,1]；A≤1/4，risk∈[0,1]，因此 r∈[-1/2,1]。初始 [-2,2] 包住根；代码仍对两个 rhs 端点以精确整数多项式核初始符号。各作194次二分，初始格点宽4S=2^194，终宽≤1。最后再核左右多项式符号和宽度，完整保留决策字。按 r 的单调逆像合并两端括，得到整个 rhs 区间的根包络。

## 5. 费用与有限拓扑

行 i、动作 m 按原位置计算：

\[
q_{i,0}=T_{i,stop,J}-f_{stop},\qquad
u_{i,m,\pm}=T_{i,m,\pm,J}-f_{terminal,m},
\]
\[
q_{i,m+1}=C0_i(u_{i,m,-},u_{i,m,+})-f_{current,m}-f_{dynamic\_root}.
\]

J_raw 在 action 层用 raw CE 后扣 critic，再在 context 层用 raw CE。J_normalized 是另列参照，两层均归一，不是原 J 重命名。H 在 event/action/context 都归一，不进入 C0、不扣 cash。所有列来自同一18-node表；保留原行、节点、支持顺序。

每个 primitive 包含真值，有限 DAG 逐层组合仍包含真值，不需要 child 单调。如果全部域、来源、保存与计数门成立，六个最终区间包围声明的数字问题。trial.lo>before.hi 才认证严格改善；trial.hi≤before.lo 才认证不增；否则是无法分开。区间中心或 F64 点差不替代证明；单 J 也不替代四模态质量约束。比较函数只报告，不更改冻结三臂或 B 的接受标准。

## 6. full94 尾界接线

`ndu_full_ascii_support_theory_snapshot_v1` 是94类尾质量及8个C0/CE的误差传播器，不是完整值计算。它默认 a=精确1+rho、原 hard Fraction、同一 terminal fee 与 raw 外层 CE。只有这些定义及同一 retained logits/support/事件全部一致，才能附到这里的 `law5/94` 结果。其 big-endian word 文本须显式转换成这里 little-endian bytes并保留转换来源，不能直接把字符串混用。舍入 a、payoff F64 词或 literal terminal CE 都须单独核定义差异。

## 7. 当前状态

本片只写源、手核公式、AST/compile-only、文件身份和归档元数据。没有调用新 exp/log/cubic/evaluate/compare、模型、codec、target、native 或 H。未来首次 evaluate 是新的数学实验，不是无算术 saved reader。没有实际区间、精度达成、耗时、内存或改善结果可预填。
