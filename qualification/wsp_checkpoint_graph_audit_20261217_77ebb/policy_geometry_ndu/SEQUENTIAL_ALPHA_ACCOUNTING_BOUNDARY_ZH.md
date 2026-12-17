# 后续序贯验证的 alpha 核算边界

本附录是对未来协议的数学与来源审阅，不是新实验、准入记录或已经实现的序贯 Campaign。没有抽取新世界或新熵，也没有修改现有协议、账本或旧回执。

## 两种记录必须区分

**Fresh128 是研究协议。** 原冻结 `PROTOCOL_FROZEN.json` 的 SHA-256 为 `936b046ef829a258bea8c729490a5a4fb21ed89924d5b8e260c7736dfa69e893`。它为两个域乘两条 law 的四个主要 endpoint 各分配 `alpha=1/128`，合计 `1/32`；每项的抽样单位是该域的 64 个完整世界。四项未通过，不等于该次已声明的错误率预算可退还、换方法或反复重测。后续比较不能把这些已曝光世界重新当新证据。

**Runtime Campaign 是本次合成软件资格所用的真实本地账本。** 只读核对的 `paired_ndu.py` SHA-256 为 `c8989b296e09943eb7bb71c648b2c7d2f62112e674ecab73cf7b474f2b29a496`，实际副本位于 `cohort_ndu_integration/gate-install/paired_ndu.py`。它在一个 campaign 目录的 `plan.json`、`lock`、`slots/` 中记录固定父模型、评估器、候选和 request 身份。先持久化 slot/intent，再产生新种子；不完整的同 request 返回 `unknown_consumed`，已完成的同 request 复用原回执。其 alpha 保证只针对这个不可变 campaign；任意创建新目录、改 baseline 或复制目录，不自动获得跨研究的总错误率保证。

这两者不是同一批实际消费事件。不能追写一个声称 Fresh128 曾通过 Runtime 执行的伪 slot，也不能拿合成资格 slot 代替科学尝试的记录。typed cohort 适配仍复用其原 Campaign 账本；本附录不建立第二个运行账本。

## 若要声明覆盖全研究的 family

应先按既有冻结协议列出已有的正式统计尝试、预算、候选、数据曝光与失败状态，并保留原记录。理论汇总可以引用既有研究协议；它不能伪造历史执行事件。只在总 family 预算和既有分配均明确后，才能确定未来尚可分配的预算。不能因结果未显著、进程失败、资本归零或选择了另一候选而返还已经暴露的尝试预算。

当前原 Campaign 的精确公式是

\[
m_j=b+\lceil\log_2(j(j+1))\rceil,\qquad
\alpha_j=2^{-m_j}\le \frac{2^{-b}}{j(j+1)}.
\]

因此在其明确的单一 family 内，\(\sum_{j\ge1}\alpha_j\le2^{-b}\)。源码把 \(j\) 限于 1–1024；\(b\) 限于 1–32。把新 e-process 接入时，应沿用同一个未来 slot 身份、消费和 unknown/reconciliation 语义；不能再额外开一个从 \(j=1\) 开始的序贯账本。更改已绑定实现会触发现有 `IMPLEMENTATION_CHANGED`；任何版本扩展都需要明确兼容边界，不能把新实现追认为旧回执所执行的代码。

若某未来 slot 要同时报告四个独立的 endpoint 保证，可以在上述 \(m_j\) 上再加 2 bit，再对任意 endpoint/slot 的错误结论用 union bound。若预声明的唯一结论只是“四项全部严格改善”，intersection-union 允许每项使用同一 slot 水平；但这不等价于同时给出四项各自可单独引用的结论。不能在看到结果后从前一种声明改成后一种以回收旧预算。不同 endpoint 共享同一个世界并不妨碍 union bound，不应假称它们相互独立。

## 现有整数 e-process 能证明什么

对未来固定候选、固定目标和固定抽样分布，令 \(D_i\) 是一个完整配对 episode/world 的候选减父模型效用。选定正尺度 \(s\)、阈值 \(\delta\ge0\)，并从理论支持界预先给出整数 \(B\)：

\[
q_i=\lfloor sD_i\rfloor,\qquad G=\lceil s\delta\rceil,\qquad
-B\le q_i\le B,\quad 0\le G\le B.
\]

条件零假设 \(\mathbb E[D_i\mid\mathcal F_{i-1}]\le\delta\) 蕴含
\(\mathbb E[q_i\mid\mathcal F_{i-1}]\le G\)。
因此 \((B+q_i)/(B+G)\) 是非负、条件期望不超过 1 的乘子。现有核的整数资本

\[
S_0=2^k,\qquad
S_i=\min(2^{k+m}+1,\lfloor S_{i-1}(B+q_i)/(B+G)\rfloor)
\]

是非负超鞅；floor 和 cap 只把资本向下压。以
\(S_i\ge2^{k+m}\) 为第一次触发事件，Ville 不等式给出错误概率至多 \(2^{-m}\)。合法的适应性停止无需再按每次查看分配 alpha；失败后重新初始化资本则是新尝试，不能免费重启。

核已限定 \(1\le B\le4096\)、\(m\ge1\)、\(k\ge0\)、\(k+m\le49\)。合法状态下乘积最多
\((2^{49}+1)8192=2^{62}+8192<2^{63}\)。
未来 slot 计算出的 \(m\) 若无法同时满足精度 \(k\) 与这个范围，应在抽样前拒绝；不能临时降低 \(m\) 以获得较宽松阈值。

该结论依赖条件均值零假设。固定候选且世界确按冻结分布独立产生时，可以将它解释为该分布下的均值检验。不能把同一世界的相关状态行当作独立 episode，也不能通过重排、挑窗口、看到部分结果后丢弃世界或更改候选来伪造条件假设。

## 功效与工程范围

当前乘子是固定的最大线性 bet。\(q_i=-B\) 会使资本永久归零；正均值也不保证正的期望对数增长。例如 \(B=4,G=0\)，\(q=1\) 的概率为 0.8、\(q=-3\) 的概率为 0.2，均值为 0.2，但 \(0.8\log(1.25)+0.2\log(0.25)<0\)。有限资本的逐步向下取整还可能消除微小的增益。因此它不统一优于固定样本 Hoeffding，也不能仅因“anytime”就承诺更少数据。

HIA step/status 资格仅证明整数算术核。正式接入仍需由同一个可信 owner 绑定原 slot、候选、完整 episode 顺序、原始效用/量化值和资本前缀；核不能从调用者给出的数值自行认证模型、数据、独立性或完整历史。当前 `paired_ndu.py` 仍是固定 episode 数的 Hoeffding Campaign；本附录没有声称它已经执行 e-process、覆盖所有研究历史或准入任何现有 checkpoint。
