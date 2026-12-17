# SCAN final64 原执行结果恢复与核验

## 结论与执行边界

**原正式比较已经完成，本轮恢复关闭了 F 结果缺失这一 blocker。** 完成的是 2026-12-16 保留的 finalwords 修订执行；本轮没有启动新的 F 评测、训练、作者程序或 LLM。原 H 作业为 `1a27e9673ac-10ced-20f68`，固定 key 为 `wsp-r21-scan-final64-finalwords-20261216-5177-v2`。原生终态为 succeeded、exit 0，输出完整且持久，未超时；对应终态时间是 **2026-12-16 06:23:03.632 America/New_York**。[原 H 终态](recovered/original_H_job/exit.json)和[权威状态读取](evidence/original_F_status.json)均保留。

原 H stdout 199 B、stderr 0；stdout 精确绑定 2396 B 的 owner 成功收据。owner 确认 child 返回 0、及时完成且已回收，没有强制终止清理。worker COMPLETE、F_RESULT、原 reader stdout 与共享 F_started 的全 SHA 链一致。[原 stdout](recovered/original_H_job/stdout.log)、[owner 收据](recovered/attempt_v1/OWNER_RECEIPT.json)、[COMPLETE](recovered/attempt_v1/evidence/COMPLETE.json)、[F_RESULT](recovered/attempt_v1/evidence/F_RESULT.json)

F_RESULT 与 F_READER.stdout 逐字相同，均为 7414 B，SHA-256：

`3f504e166aa5c749e1505c9e1b11b33479caa66a59e78c4af0e21760351d8aec`

本轮仅用只读目录元数据定位、指定文件读取及标准库哈希/AST/计数核验。43 项核验通过，不是 43 次模型实验。[核验结果](VERIFICATION.json)；运行 `python verify_retained_final.py` 只会读取本包证据，不导入或执行模型、reader。

## 全部预定标签：10 labels / 8 unique models

C 的 new/old 数量为 **2569/1000**；F 的 new/old 数量为 **2568/1000**。下表的 C 是原冻结选模信息，F 是原已完成比较，不能互相替代。两个 full/C 标签都选择原模型，因此标签总数 10、唯一参数身份 8。[冻结选择](recovered/source_v2/selection_64.json)、[原 C 计数](frozen/selection_logic/scan_validation_cube.json)、[原 F 全量结果](recovered/attempt_v1/evidence/F_RESULT.json)

| 原标签 | 修改参数数 | C new / old 正确数 | F new 正确数 | F old 正确数 | F new：direct 独有 / 本模型独有正确 | F old：相对原模型新增错误 |
|---|---:|---:|---:|---:|---:|---:|
| original | 0 | 0 / 997 | 0 / 2568 | 996 / 1000 | 2563 / 0 | 0 |
| direct | 257 | 2565 / 997 | **2563 / 2568** | **996 / 1000** | 0 / 0 | 0 |
| experience65/full/fixed | 745866 | 0 / 799 | 0 / 2568 | 782 / 1000 | 2563 / 0 | 214 |
| experience65/full/C | 0；退回 original | 0 / 997 | 0 / 2568 | 996 / 1000 | 2563 / 0 | 0 |
| experience65/program_mask_257/fixed | 257 | 0 / 997 | 0 / 2568 | 996 / 1000 | 2563 / 0 | 0 |
| experience65/program_mask_257/C | 257 | 35 / 997 | 44 / 2568 | 995 / 1000 | 2519 / 0 | 1 |
| rules1024_plus_experience65/full/fixed | 758612 | 2535 / 987 | 2527 / 2568 | 986 / 1000 | 36 / 0 | 10 |
| rules1024_plus_experience65/full/C | 0；退回 original | 0 / 997 | 0 / 2568 | 996 / 1000 | 2563 / 0 | 0 |
| rules1024_plus_experience65/program_mask_257/fixed | 257 | 2391 / 997 | 2426 / 2568 | 996 / 1000 | 137 / 0 | 0 |
| rules1024_plus_experience65/program_mask_257/C | 257 | 2482 / 997 | 2502 / 2568 | 996 / 1000 | **61 / 0** | 0 |

直接编辑的 F new exact match 为 **99.8053%**；规则加经验、257 参数掩码的 C 选择模型为 **97.4299%**，相差 61 条，即 2.3754 个百分点，F old 都为 996/1000。所有预定 direct 配对的 other_only 均为 0；这里只报告原 reader 的预定配对计数，不增加事后显著性检验或重新选模型。

规则加经验、full/fixed 虽达到 2527 条 new 正确，old 降至 986，新增 10 条旧任务错误；其 C old 987 也低于原 C 保护门。不能只截取 new 分数把这一控制描述为满足旧任务保护。反之，C 中满足保护门也不保证 F 完全不退化：experience65/mask/C 在 F 上新增 1 条旧任务错误。

### C 选择规则保持原样

每个数据 × 参数范围组有 16 个学习率/步数单元；四组共 64 个单元。学习率为 0.0001、0.001、0.01、0.1，步数为 10、30、100、300。这不是 64 个独立随机种子。

原规则先保留 C old EM ≥ original C old EM − 0.005，即 **≥ 0.992**；加入 original fallback 后，按 C new EM 最大、C old EM 最大、步数最少、学习率最小依次排序。fixed 对照全部预定为 lr=0.001、300 steps。[原选择规则](frozen/selection_logic/scan_extension.py)、[64 单元冻结程序](frozen/selection_logic/inspect_arms.py)

最终 experience65/mask/C 为 lr=0.1、30 steps；rules+experience/mask/C 为 lr=0.01、300 steps；两组 full/C 退回 original。本轮没有根据 F 改动这些选择，也不将两个 fallback 标签算成两个新模型。

## 原 reader 与 finalwords 修订的关系

原 reader SHA 为 `03712fa73fc7ddf3c344a26845f4ffd289335d06055ca1ab6036c79571f87dab`，有效修订 reader SHA 为 `2a7136eeed99374549d30ee5839fa5c2d80461a66af1af7f03ab178e571763a4`。**二者不是同一个文件。** 修订只替换 child 的物化方法：因声明路径中的原 delta archive 未恢复，改为把已保留的 257 个最终 F32 words 写入经完整 canonical SHA 验证的原 parent，再核完整 child canonical SHA。未重放作者程序、未生成新候选，也没有声称取回旧 delta NPZ。

固定 child 身份仍为 `6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0`；parent 身份仍为 `9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc`。803975 个参数中仅 257 个词和值改变，约 0.03197%。载体全 SHA、3 个指定 tensor、索引唯一性、F32 有限性、parent 不变与完整 child SHA 均由原 worker 验证。[物化源码](recovered/source_v2/child_words.py)、[原模型身份收据](recovered/attempt_v1/evidence/MODEL_IDENTITIES.json)

本轮静态核对和另一个代理的独立只读核对一致：保留的 patch 逐字等于两个 reader 的 unified diff；manifest AST 完全相同；从 child canonical 检查起，整个 evaluate 后续 AST 完全相同。F 分区、模型次序、batch=64、predict、指标和 paired_vs_direct 均保持原样。[精确差分](recovered/source_v2/reader_materialization.patch)、[原 reader](recovered/source_v2/read_final_original.py)、[有效 reader](recovered/source_v2/read_final_words.py)

原程序会在预验证阶段物化一次 child，reader 内再物化一次相同 child。不能把它描述成仅写过一次 257 词；这两次都是从同一 parent 恢复同一既有身份，不是两次 F 评测。

共享原 F_started 是 create-only 门，原 worker 在完整输入与模型身份检查后才创建，随后进入唯一 F reader。标记、COMPLETE 与 owner/原 H 终态均已恢复，因此现在应保留原门和原结果，禁止换 key 再评测。[共享启动标记](recovered/shared/F_started.json)、[原 worker](recovered/source_v2/worker.py)、[原执行绑定](recovered/execution_v1/EXECUTION_BINDING.json)

## 成本和运行环境

| 保留的成本口径 | 数值 / 范围 |
|---|---|
| 原 Dec16 F reader wall | 60.28793690004386 s；包含全部 8 个唯一模型的 F 读出 |
| 原 worker CPU | 120.375252426 s |
| 原 owner elapsed | 61.513094919966534 s |
| 原 worker max RSS | 174124 KiB |
| 配置 | 2 CPU quota、4 GiB cap、线程环境=2、CPU affinity [0,1] |
| 数值 profile | Python 3.14.4、NumPy 2.3.5；Python/NumPy/BLAS 文件 SHA 在 binding 中 |
| 原既有公开程序 replay | 81.71778504300164 s，含已缓存输入核验，来自较早另一数值环境 |
| 本轮新 F / 训练 / LLM | 0 / 0 / 0 |

60.29 s 是所有比较模型共用的验证成本，不是 direct 编辑构造成本。前述 81.72 s 不包含最初的 LLM 程序发现成本，也不是本次 finalwords 物化成本。本轮没有重算原 Colab 梯度训练总 GPU 成本，不能据此给出 direct 相对训练的端到端算力倍数。[成本原件](recovered/attempt_v1/evidence/COMPLETE.json)、[owner 原件](recovered/attempt_v1/OWNER_RECEIPT.json)、[较早 replay 收据](recovered/source_v2/PREVIOUS_REPLAY_RECEIPT.json)

16 个 partition-level predict 和 28544 个 row-model evaluations 是由原源码和完成的 8×(2568+1000) 推导的计数，内部 decoder/forward 微步未独立计数。线程数是环境配置，未独立查询 threadpool 实际线程数。新 profile 单独记录，不能声称与更早 Python/NumPy 环境的全部预测逐位相同。

## 证据适用范围

1. **这是已公开、有既往曝光历史的 F。** 作者程序的无标签 grammar forwards 可能覆盖 old-F 命令输入；测试本身公开。不能称为新鲜、独立、未见 holdout。
2. 梯度控制同时提供经验 65 条与规则 1024 + 经验 65 条两个条件；direct 程序还利用结构知识和额外无标签 forwards。结果不能说明所有方法拥有相同信息预算。
3. 比较范围是冻结的学习率/步数/数据/参数掩码组合，不能推广为直接编辑普遍优于充分调优的梯度训练。
4. 本例是小型 SCAN 模型的结构化局部编辑；不证明 Hepta 的 NDU、真实价格模型或端到端交易收益通过。
5. 原 prepared/source-only 文档保持原历史内容；它们的早期“未执行”状态不覆盖后来的真实 COMPLETE。旧两次 preflight 传输 timeout 也不能计为两次 F 执行。原 preflight 已按原身份恢复成功。[管理链](recovered/MANAGEMENT_PROOF.actual.json)

## 包内容与复核方式

`MANIFEST.json` 是唯一发布清单；它只列本任务证据、关键读出源码和原选择规则，不包含原始权重、稀疏词载体、无关任务 request、宽目录清单或临时定位进程输出。被省略的 sealed 文件名在 VERIFICATION 中逐项列出；因此本包是**读出证据与关键源码复核包，不是自包含的模型执行环境**。完整原 source seal 及远端原路径保留为来源。

RETRIEVAL_MANIFEST 记录每个原小文件的 size、SHA 和读取版本；读取是独立文件快照，并非跨文件原子快照。全链一致性由保留的执行绑定、前后 source/input 校验、结果/COMPLETE/owner/H 收据和本轮哈希核对共同支持。本包不会修改原 source、参数、marker 或结果。INTEGRATION 给出父报告可直接采用的收尾文字。
