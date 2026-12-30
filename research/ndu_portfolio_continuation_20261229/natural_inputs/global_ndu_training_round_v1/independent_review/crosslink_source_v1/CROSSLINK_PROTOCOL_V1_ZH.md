# 四臂训练公开证据三联结补充审计 V1

## 1. 当前状态与目的

本候选为 SOURCE ONLY；未导入候选、未运行补充审计、未读取私有 Tensor。原科学作业 H1a2c53287b0-49c7-1d024 已唯一完成，原 V1 公开审计 H1a2c5408a67-49c7-1d279 已完成 208966/208966。两者原件、冻结源、失败历史与结果均保留。本补充不再次执行训练或完整 V1 审计。

在 V1 源审与其获批执行交错期间，发现三处独立读审的联结覆盖不足。它们不是已经观察到的科学结果错误。根审决定保留 V1，再以本候选只补这三个联结。原 peer 报告 c879c82f0a8e08f2bcbba3a7002a66d2d922d9e5480346f6ef577299d6f20fd1 记录了发现与时序。

## 2. 三项固定检查

1. 对每个实际更新，逐字段连接 RESULT.old_value、同 label 的 scalar.global_cotangents 与首遍 full_distribution.forward_complete 的 generation。对每条实际试探，连接 RESULT.trials、optimizer.trial_decision、同 trial label 的 scalar.value、实际完整前向的 generation，并检查已有日志先后。不重新计算原生根、前向或旧 V1 的全部矩检查。
2. 对每个真实 model_backward.begin/finish，将其 generation 同对应 replay prediction.finish、该 update 首遍 full_distribution.forward_complete、RESULT update generation 逐字连接；global_gradient.complete 也必须连接同一首遍世代。Fence label 是 generation 身份的一部分，不合并不同臂。检查全部实际反传及完成梯度的覆盖。
3. 两个 preflight 记录分别要求正好两个原 mass error，并保留每项非负且不超过 2e-12 的原门。对公开 alpha16 与 aggregated_alpha128 分别用 math.fsum 重算质量，连接各自公开 value16/value128 的 1/(1.02+.005*tanh(value))，误差仍不超过 2e-12。聚合后 16 个数的 fsum 不是重建原 Torch 对 128 权重的逐位归约，不要求其诊断误差与原字段逐位相同。

## 3. 输入与只读边界

入口先按外部 SHA 验证本目录 SOURCE_FREEZE_V1.json 与四件源，才导入本目录 audit_support.py。该 helper 是原 V1 的 9180 B / f21f249c2f876e945c436bb182253c2b76052aed8cc4bf305242d1632e7e9f97 逐字副本；原路径不改。

固定原 V1 REVIEW 为 123366 B / 20dde423da6c2ad61d002ba5e8fb5e7e14e05203de21a2101e2b9ff096f32f51，原 SOURCE_FREEZE 为 1186 B / 4b091bd3956ba230563a2b536cff4607fc5bc64c52f1e153ba125cfdd82fb137，原 RESULT 为 391831 B / d0ee406e8cf6815687c17364471b66a2acc812c700e134a5f590fa4dcb9dc080。日志只接受原 REVIEW 已固定身份、确切 WORK/results 下连续 EVENTS.000.jsonl 起的记录；不读取重复 public_review 副本或任意新 glob。每件不超过 2 MiB，最多 16 段、10000 行。原 helper 拒绝重复 JSON key/nonfinite、检测读前后身份。

不读取 ZIP、PT、原始像素/PCM、数据库，不导入科学模块、Torch、native，不算新根，不加载旧模型。常量公式和公开 JSON 上的算术是证据一致性诊断，不是新的科学实验或严格舍入包围证明。

## 4. 资源、部分取证与执行权

预声明资源为一个实际可用 CPU、逐进程 AS 512 MiB、外部 60 秒墙钟；未声称 aggregate cgroup。运行仍由 runtime 唯一执行，须先通过根源码门。入口不会自动重试。三检查各自记录异常并继续另两项；输入门失败也尝试保存已取得的证据。原 helper 的 bounded REVIEW 包含检查计数/类别摘要/流 SHA、最多 128 个失败、阶段和有界异常、读前后原件身份。输出必须是全新独立目录，禁止写入原 actual、V1 审计或本源目录。

固定命令为 python3 -I -S -B SOURCE/crosslink.py --source-freeze-sha256 NEW_FREEZE_SHA --output NEW_OUTPUT_DIRECTORY。NEW_FREEZE_SHA 由本次源冻结给出；该占位不是科学身份，实际执行前必须绑定真实值。审计成功要求三项检查无失败且无异常。无论结果如何，V1 和原科学原件不变。

## 5. 解释边界

本补充不重新宣称 V1 全部检查由其独立覆盖，也不把 SOURCE ONLY 写成已经通过。最终 readout 保留四臂全部结果：每臂六次更新是功能结果；NDU 相对 mean 的验证/测试共同 U 略低、original 语音误差恶化、silence 基线更低均不得因补充通过而省略。质量、非凸全局最优、四模态共同语义及训练泛化均不是这三个证据门的结论。
