## Root 复核结论

已逐条复核原稿 363 行的条件与代数：同 eta 的递归坍缩、终端条件指数矩、随机动作的根聚合、局部与路径全导数、tilted occupancy、原概率律下的风险、共享 actor 的可实现性边界，以及局部 critic 误差界。原始 Markdown 的 23,675 字节与 SHA256 041bba2c375def66c76572b489a8080093459f627cca2dc35f151e297e2329bd 已从保存页重新提取核对。它是有限程序条件下的解析推导，真实全模态训练仍需实际接线和数据。

特别明确跨输入目标：令 C_theta(c) 为给定 context 的 conditional CE，mu 为固定输入分布。完整 global CE 和 conditional CE 的均值有不同的梯度：

```math
J_{global}(\theta)=-\eta^{-1}\log\int e^{-\eta C_\theta(c)}\,\mu(dc),\qquad
\nabla J_{global}=\mathbb E_{\widetilde\mu_\theta}[\nabla C_\theta(c)].
\qquad
J_{avg}=\mathbb E_\mu C_\theta(c),\quad
\nabla J_{avg}=\mathbb E_\mu\nabla C_\theta(c).
```

mu 固定只去掉输入分布自身的 score；encoder 初值、生成状态和后续联合概率律的参数导数仍然存在。main 的单个 state/action 估值函数没有定义这个跨 context 的外层目标，实际 caller 必须固定其语义。

原稿和其字节归档均保留。新增推导当前已持久保存，GitHub API 限流期间尚未推送；此前研究分支最后一次成功提交为 bc11dea196d917d187cabf52c91b3cf79004bf45。
