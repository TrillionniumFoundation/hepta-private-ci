# 概率读出增量复核：43a9d311

**本增量修正了已知监督编码与概率输出坐标的错配，真实 Colab 结果支持这一局部收益；它仍没有建立相对 CE BP 或同训练池 bigram 的质量优势。** 本复核固定提交 `43a9d311d95a26157be6097b2ec529f88f7e5e67`。该概率读出子树直到观测到的 `4e0379b3f92693ddd21eb90363f334ccbe3b2c02` 没有变化；后者的其他增量不在本文范围内。证据汇总见 [probability_revision_increment_43a9.json](evidence/probability_revision_increment_43a9.json)。

本次只读取源码、保存结果及回执，并重新计算哈希、保存指标的算术、选模一致性和身份绑定。**新增模型执行 0、优化步骤 0、科学数值资格运行 0、云操作 0、语料获取 0。** 没有修改冻结源码、门限或已交付的 Runtime/HIA 审计。[E]

## 1. 概率修正确实有效，但强基线仍领先

新方法固定既有 HX/theta 骨干、金融参数与训练集归一化，只改变 `256 × 33 = 8,448` 个读出参数。直接臂对 one-hot 概率目标做带非截距 ridge 的线性回归，再经欧氏 simplex 投影和正概率平滑。每个种子预先固定 4 个 ridge × 4 个 alpha，分别按验证 Brier、验证 NLL 选择端点。匹配 BP 使用直接端点选定的相同 ridge/alpha 和同一原始平方目标，执行 200 步并从 0/50/100/150/200 步中选择验证最优 checkpoint；没有独立的 BP 超参数搜索。[P, S]

| 方法 | Alice NLL：30301 / 30302 | Oz NLL：30301 / 30302 |
|---|---:|---:|
| 旧 direct_projected | 4.769873 / 4.752126 | 4.771273 / 4.744948 |
| 旧头部解析幅度编辑 | 3.044970 / 3.041641 | 3.035621 / 3.077694 |
| 新 direct_nll_selected | 2.994752 / 2.997454 | 2.973213 / 2.991459 |
| 同平方目标 bp_nll_selected | 3.280389 / 3.200161 | 3.214407 / 3.193957 |
| 既有 head CE BP | 2.783355 / 2.787990 | 2.815711 / 2.847737 |
| 既有 embedding + head CE BP | 2.713810 / 2.703525 | 2.716044 / 2.723659 |
| 同训练池 bigram，两个种子共享 | 2.377333 | 2.445920 |

NLL 单位为自然对数/字节，越低越好。表格来自保存的实际推理结果，本次未重新推理。Brier 端点和 NLL 端点也不能互换：较弱正则的直接臂 Brier 更低，较强正则的端点 NLL 更低。种子 30301 的匹配 NLL BP 选中第 0 步，其 ECE 约 `0.003994`，但测试 NLL 仍为 `3.280389`；小 top-confidence ECE 不能替代条件概率质量判断。[R, E]

**bigram 的训练口径已修正并保持一致。** 集成阶段已改为只读取与模型相同的 512 × 32 个归档训练目标槽位；本修订的 `experiment.py::baseline` 继续使用完全相同的输入/标签字节对和固定 `0.1` 平滑，并对旧验证/测试结果设 `2e-12` 重现门。本次保存记录复核的 NLL、Brier、accuracy、ECE 差均不超过此门限。因此不能继续用旧自然文本实验中“bigram 看了全部训练章”的口径解释当前差距。新阶段也没有覆盖或改写原负结果。[L, S, E]

## 2. Oz 扩展了分布诊断，未恢复新盲测资格

固定的外部材料是 Gutenberg item 55《The Wonderful Wizard of Oz》，原文 SHA256 `969bffab7740d4d8a0bac332d78bd0152ad4a40a2efc52f06c74a9bb6120be75`，正文 SHA256 `abc777a4fe2ef6410dd10e44bf91728be48f9b4499c7a0b4473fd8822f503073`。保存协议与来源清单一致，覆盖 **217,466 个下一字节目标**。正文保留精确标记范围内原始字节，不归一化，每 32 字节窗口重置状态。[P, X, E]

源码先用训练/验证数据选择全部新端点并写入选模记录，然后才构造 Alice 测试与 Oz 特征缓存。Oz 不用于训练、归一化、ridge、alpha 或 checkpoint 选择；原八臂 checkpoint 只重新推理，未在本阶段重训。它提供一部额外书籍上的诊断，排序仍是 CE BP 和 bigram 优于新概率直接解。Alice 测试章已被先前阶段观察；两个种子共用同一语料与训练池，窗口可能重叠，不能当两个独立数据集。项目全部历史是否从未用过 Oz 也没有被证明。[P, S, R]

## 3. 完整成本不能缩成一个 SVD 时间

| 保存的计时项 | 30301 | 30302 |
|---|---:|---:|
| 共享 SVD + 4 个 ridge 权重构造 | 0.072082 s | 0.059129 s |
| 16 候选完整验证 | 11.785299 s | 9.854277 s |
| Brier BP 的 200 步更新 | 0.496619 s | 0.465231 s |
| NLL BP 的 200 步更新 | 0.460448 s | 0.613527 s |
| 完整单种子科学过程 | 86.108381 s | 80.591784 s |

每个 BP 端点另有 5 次验证，实测约 2.82–3.61 秒，且它借用直接网格的超参数。解析编辑本身约 0.00015–0.00021 秒，4 个平滑候选验证仍需约 2.27–3.28 秒。每个种子共享缓存 **77,149,264 字节**，包含外部书籍特征；旧 `bp_ce_all` 使用不同 embedding，还要重新计算自己的测试/Oz 特征。共享缓存、网格、多个端点和旧模型复评的计时存在共享关系，不能按独立作业相加。[R, S, E]

两种子的科学主体为 **168.802378 秒**，保存 driver 计时为 **181.097406 秒**，峰值 RSS **669,392 KiB**。源码还揭示一个必须保留的计时边界：`cloud_driver.py` 在第 79 行记录 `elapsed_seconds`，之后才打包并哈希 `PRIVATE_RESULTS.zip`、序列化 `RESULTS.json`；因此 181.097 秒也不是包含最终归档、进程冷启动和 router 生命周期的全部成本。BP 的 `train_evaluation_seconds` 已包含最终 checkpoint 写盘，不能再次加上单列的 `final_checkpoint.serialization_seconds`。[D, E]

保存回执的 run effect 请求至响应为 **272.392859 秒**，执行认领至资源完成回收为 **439.049556 秒**，计划创建至完成回收为 **523.753113 秒**；这些区间包含编排、等待和收集，不是纯算法开销或计费时长。执行使用 Colab CPU、一个 affinity 核、Torch/BLAS 单线程；没有 GPU 吞吐、稳定硬件基准、独立能耗或云账单测量。不能从单次求解与更新的局部时间比推导同质量全训练加速比。[E]

## 4. 原件身份与失败记录完整性

本次对发布清单列出的 **36 个文件**逐一核验长度和 SHA256，全部一致；实际科学快照声明的 **21 个源码哈希**全部与固定 Git 树一致。结果原件 767,829 字节，SHA256 为 `78a58ec491eb3d421859e8642042cc69d4a57acc49dcbb788c36e38985333130`；声明的科学快照 SHA256 为 `e9dfdcaba5d5024bc3b0dd959f1b9d91b158a145cfd01f80024c96f478c01205`。结果的 `source_commit=036e737...` 是旧源基线标识，不能代替新增修订实际运行的逐文件快照身份。[M, E]

标准库保存记录审阅重新得到 **7,638 项一致性检查**，原 4 项篡改负对照仍被拒绝；另外独立核对发布、源码、输入、provider 和生命周期的 95 项身份/状态条件。这些是保存记录检查，**不是 7,638 次实验或新模型测试**。历史云端资格为旧骨干 13 项和新概率 55 项，局部秩亏补充资格为 8 项，本次均未重新执行其数值过程。[E]

正式 request 为 `hcsn-hx-theta-probability-20261230-r2-v1`，Colab/tomas adapter job 为 `2f8239b5-835d-48d4-a2d3-48318790978b`。plan、execute、collect 的请求身份一致，输入原字前后 attestation 可正确绑定，最终为 `COLLECTED`、`release.phase=released`。首次 busy plan 拒绝、第一次不支持 `--json` 的执行 CLI 拒绝，以及补充资格中的 NumPy bool 序列化失败均保留，不能算作成功训练。[E]

私有权重 ZIP 的保存声明为 800,030 字节、SHA256 `8342bea2b2f851e306ed0710aa59be00dcc6a60ad6645ef7f67c8e20ad3678ba`，原完整性回执列出 24 个已核验权重文件。本次只复核回执与 collect/result 的绑定，未重新获取 ZIP、原始书籍或 checkpoint，不能宣称重新校验过这些私有原字。新审计 JSON 只发布字段白名单及原回执 SHA，不复制 endpoint/session/kernel 等运行环境标识。[E]

## 5. 对项目目标的实际含义

理论上，one-hot 平方损失的条件最优解是真实条件概率；中心化 SVD 只求解固定特征下的线性子问题。simplex 投影不增加到概率单纯形目标的平方距离，但不保证 NLL 改善，支持集变化处也一般不满足 C1。平滑给出的 `KL ≤ (K/alpha) × Brier excess` 在 `K=256, alpha=0.001` 时常数为 256,000，不能把小幅 Brier 改善扩大为可用的 NLL 优势。编辑扰动界和 ridge 标签扰动界属于精确实数、固定输入坐标下的结果，不是全浮点域、表示学习或泛化证明。[T, B]

本增量关闭的是已知标签编码的坐标修正、固定线性读出的求解/梯度一致性和相应可追溯实验。仍开放的是强基线上的质量优势、非线性骨干的直接构造、状态与记忆的独立因果贡献、长上下文/语义/多模态表现，以及完整 HIA 原生执行与 RSI 闭环。后续若以 bigram 条件均值为基础检验 HX/theta 上下文残差，需要新协议与无状态匹配对照；把已有 bigram 能力复制到输入通道本身不能计为 HCSN 动力学收益。[R, E]

## 依据

- **[E]** [本次固定增量证据](evidence/probability_revision_increment_43a9.json)，包含完整哈希、选定指标、成本分解、生命周期白名单与零新模型执行声明。
- **[P]** [冻结协议](../../tools/hcsn/integrated_operator_20261229_r2/probability_revision/PROTOCOL.json)。
- **[R]** [结果原件](../../tools/hcsn/integrated_operator_20261229_r2/probability_revision/RESULTS.colab.json)及[原报告](../../tools/hcsn/integrated_operator_20261229_r2/probability_revision/REPORT_ZH.md)。
- **[S]** [experiment.py](../../tools/hcsn/integrated_operator_20261229_r2/probability_revision/experiment.py)、[fit.py](../../tools/hcsn/integrated_operator_20261229_r2/probability_revision/fit.py)与[support.py](../../tools/hcsn/integrated_operator_20261229_r2/probability_revision/support.py)。
- **[D]** [cloud_driver.py](../../tools/hcsn/integrated_operator_20261229_r2/probability_revision/cloud_driver.py)。
- **[X]** [外部文本身份](../../tools/hcsn/integrated_operator_20261229_r2/probability_revision/EXTERNAL_SOURCE.json)。
- **[L]** [集成阶段原报告](../hcsn_continuation_20261229_r2/INTEGRATION_ZH.md)及[原结果](../../tools/hcsn/integrated_operator_20261229_r2/RESULTS.colab.json)。
- **[T]** [概率读出与解析编辑理论](../../tools/hcsn/integrated_operator_20261229_r2/probability_revision/THEORY_ZH.md)。
- **[B]** [误差传递与稳定性界](../../tools/hcsn/integrated_operator_20261229_r2/probability_revision/CALIBRATION_BOUND_ZH.md)。
- **[M]** [发布清单](../../tools/hcsn/integrated_operator_20261229_r2/probability_revision/PUBLICATION_MANIFEST_STAGE2.json)。上述上游材料均按 `43a9d311d95a26157be6097b2ec529f88f7e5e67` 核验。
