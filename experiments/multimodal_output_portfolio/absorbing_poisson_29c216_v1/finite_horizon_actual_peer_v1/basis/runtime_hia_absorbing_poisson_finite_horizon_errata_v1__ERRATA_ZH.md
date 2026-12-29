# 有限时域 THEORY 第5节排版勘误

仅适用原包 runtime_hia_absorbing_poisson_finite_horizon_v1，SOURCE_MANIFEST SHA a8b55dea667f81cf863181d62eaea558acc22ed40fccd1699ee2bf088675d614。原40成员、manifest及所有已封源保持不变。

原 THEORY_ZH.md 第5节 D 递推展示式在第二项和第三项前各缺一个加号；不是相乘。正确式为：

\[
D_{k+1}\le \frac{D_k}{1+\rho h} + h[\delta_k+(K_J-\rho)E_k] + \tfrac12(K_J-\rho)M_Ih^2,\qquad D_0=0.
\]

三项依次为已有loss的耗散传播、局部真实witness gap及中心误差转移、整格最优轨迹移动余项。代码中的 next_loss 明确用两个加法连接这三项；AST 与上式对应表达式精确相同。该 helper 与原 absorbing-Poisson theory 的源码逐字一致。

调用方保持 mode='dissipative'，使用共同策略域 J 的 K_J、最优域 I 的 M_I，返回后 D 向上192bit舍入并传给下一格。此勘误不改数学、源、固定 T/N、原输入、计数或资源，也不触发任何候选/实例/数值运行。
