# Laya：缺失父 ACT A 与累计 LoRA 秩

## 观察事实与可构造的六张量表示

真实父 adapter 只有四个 scorer 张量（9572B）；当前候选有六个张量（9988B）。父文件没有 ACT A/B。固定历史 resident_model.py 用 CPU generator、种子 2026100801 新建 A[1,64]，B[2,1] 初始化为零；scorer-only restore 保留这一新建 ACT。已知的是父 ACT 有效增量为零，不是观察到历史 ACT A 的文件字节。[S1]

在理想实数模型中，BA=0 蕴含 B(Ax)=0。保留四个真实父 scorer 并补全正零 A/B，可以构造六张量的理想局部功能等价表示。它是新的字节对象，不能称为历史原件。固定种子只是再生过程的一部分；还需相同 RNG、Torch、默认 dtype 和实际校验，且结果仍应标为 reconstructed。

本轮冻结的事务诊断目标并非这个补零对象：它采用真实父 scorer，但逐字保留当前候选 ACT。逆写恢复事务开始前真实当前候选的全部9988B，不是恢复历史父策略。

## 实数恒等式与 F32 的区别

实际源执行 base(x)+linear(linear(x[:64],A),B)，没有 B=0 的跳过分支。取有限 A 为最大正 F32（原词7f7fffff），有限 x=2，B=0：理想 BA=0，但内层 F32 溢出为正无穷，随后0×∞为NaN。这个合成标量反例否定无条件 F32 前向等价；它不是实际 Laya 已发生溢出的证据。

A=B=0能避免有限输入下上述非零 A 的中间溢出路径。在标准常规舍入、有限输入、非 trapping 模型下分支数值为零；逐字一致仍不无条件成立：-0加+0会得到+0，非有限输入又有0×∞=NaN。实际GEMM/dispatch也未在本轮新执行。

原随机 A 在真实输入域的安全性，需要其再生校验、hidden 界或获准后的真实输入捕获。缺少 hidden 不能用 logits/概率反推补足该前提。完整策略还需绑定 base、输入 profile 和 calibration；权重的局部等价不能补回这些状态。

已见32行PRICE中，父/子匹配校准后 Brier 增益约2.021803e−7（13行改善、19行恶化），原始概率的增益约6.9987827e−4。这些是历史TRAIN重放，不是留出结论。[E1] ACT在此源码中是 ACT/ESCALATE 对冻结父答案正确性的判断，不是 BUY/SELL 或 Call/Put。[S1]

## 累计 rank-2 的父子之差为 rank 4

本轮使用真实 F32 因子的精确二进制有理值计算理想 BA 并消元，没有数值秩阈值。scorer.1 父累计 Lp 与子累计 Lc 都恰为 rank 2，但 Δ=Lc−Lp 恰为 rank 4；前四列已有四个 pivot，矩阵又只有四行。scorer.3 父/子/差均 rank 1，父 ACT 有效零到子 ACT 的差 rank 1。[E2]

可实现的更新类应约束 rank(Lp+Δ)≤r，而非 rank(Δ)≤r。一般差秩至多2r；只允许任意 rank≤2r 增量又过宽，因为累计和可能超出r。本次实际训练终点已构成这两类约束不等价的具体证据。

直接在原 shape 的累计 A′/B′ 中求解能保持理想累计秩上限。若先解有效矩阵再截断 SVD，分解与 F32 舍入可能破坏目标或保留约束，应验证最后真实因子。保持理想 BA 的 gauge 变换，也可能改变 F32 舍入、溢出和因子范数。理想 BA 合并为单层，不能冒充原两次 F32 linear 的逐字实现。

## 原生编辑合同

1. 分开标识观察到的父、当前候选、新构造补零表示及混合诊断目标，独立记录来源、SHA和用途。回滚恢复真实事务前像全字节。
2. 保持累计 F32 因子原 shape：scorer.1 A[2,768]/B[4,2]；scorer.3 A[1,768]/B[1,1]；ACT A[1,64]/B[2,1]。2379因子词与3968理想有效坐标不是同一预算；ACT的64可编辑列来自实际256维输入。[S1,S2]
3. 约束累计因子秩、支持和真实存储值；保持原两次 linear 顺序。最终验证分解、舍入后的实际候选。
4. 原每层0.005/全局0.0025相对门，以父参考 effective pretrained weight 为基础，源码先F32构造effective weight，再double算差范数；不是因子L2门。只有小adapter时不能声称重新通过依赖base/reference的门。[S2]
5. 捕获三层实际 pre-hook 输入。上游scorer变化会影响下游scorer/ACT输入，固定激活闭式目标只是条件代理，最终仍需完整原Actor与冻结质量对照。
6. 原生层检查exact F32词、有限性、长度与保护区。当前诊断保留ACT66词和header。内存资格、受控异常恢复、持久化和质量分别报告；未知active hash拒绝覆盖。
7. 历史TRAIN与新留出区分，记录求解、投影、前向、验证和恢复成本。没有hidden或当前准入时保留未闭合条件，不声称真实模型已修复。

## 来源

- [S1] 历史 resident_model.py，4248B，SHA 5d4c0dc65fd5b765f4f01e949220854a352ef5cb2e984e5551d2470ec4f34cdb。
- [S2] 历史 model.py，11087B，SHA 64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d。
- [E1] 真实校准重放 SHA 8c00bc473e8146a2587cfa3c447c7a55fb9df1a44ac8b50a151605d32323e644，独立审查 SHA e35080c4c7d772b9bc2a63f321a0cddec1cc029d3c2be4a31ae714fb781b29a2。
- [E2] EXACT_FACTOR_RANKS.public.json，2043B，SHA 7bb746c8cf6bef9f3e85f96e431b94112dcb79603cec87e8f21f92977905fa6f。

本文没有新增模型、GPU、world或native调用；代数条件及合成标量反例不是实际完整前向验证。
