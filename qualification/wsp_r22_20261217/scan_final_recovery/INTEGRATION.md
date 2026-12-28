# 父报告整合说明

## 可直接替换的 blocker 状态

**SCAN 冻结后的正式 F 比较已闭合。** R22 从 ROG 恢复原 2026-12-16 finalwords amendment 作业 `1a27e9673ac-10ced-20f68` 的完整保留结果；权威 H 终态 succeeded/exit0，原 stdout 199 B、stderr 0，owner 确认 worker 正常及时退出且已回收。F_RESULT 与原 F_READER.stdout 逐字相同（7414 B，SHA `3f504e166aa5c749e1505c9e1b11b33479caa66a59e78c4af0e21760351d8aec`）。原 C selection SHA `0428edde92b08778a655dc505c83fea8c1e412ec6a8235af779f84c5aa2997b5` / commit `8bc33a377165789463f9b27851df00e8dfda1d38`、8 份原 archive 身份、8 个唯一模型和 10 个标签均一致。本轮新增 F/模型前向/训练/LLM 为 0。

direct 在公开 F 的 new/old 为 **2563/2568、996/1000**；预先冻结的 rules1024_plus_experience65/program_mask_257/C 为 **2502/2568、996/1000**，new 配对 direct-only=61、other-only=0。完整 10 标签表见 README，不能只保留最有利的两行。原 C 旧任务门为 old EM≥0.992；C 的排序与 fallback 完全保留。rules+experience/full/fixed 在 F new 为2527，但 old986，且原 C old987不满足保护门。

这是对原已完成执行的恢复。实际使用的 read_final_words.py SHA `2a7136eeed99374549d30ee5839fa5c2d80461a66af1af7f03ab178e571763a4` 仅替换原 reader 的 child 物化：用保留的257个最终F32词恢复完整child SHA `6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0`。原 delta archive 仍未恢复，没有重放作者程序；F内容、评分、predict、顺序和选择不变。不要写“未修改的原reader文件直接执行”，应写“明确披露物化修订，原评分逻辑不变”。

## 必须保留的限制

- 公开 F 不是新鲜独立 holdout；作者无标签 grammar forwards 有已披露的 old-F 输入重合风险。
- 64 是冻结超参数/步数单元，不是64个独立种子；本轮没有根据F重选模型、补训练或做事后显著性搜索。
- 60.2879 s 是8模型共同F读出成本；120.3753 CPU-s、61.5131 s owner elapsed。不能当作direct构造成本，也不能推出完整LLM发现/梯度训练的成本倍数。
- 该结果支持这个公开SCAN实例与既定控制范围内的直接编辑效果，不构成Hepta NDU、真实交易收益或生产准入证据。
- 旧两次 preflight transport timeout 不计为F执行。旧静态 prepared/source-only 文档不回写；由这次恢复说明追加后续终态。
- 本包只提供关键源码及证据核验，不含权重/稀疏词载体/完整执行环境。省略文件明确列在 VERIFICATION。

## 发布操作范围

父节点可按 MANIFEST.json 精确列出的文件发布到新的 CI qualification 目录，保持相对目录结构。不要递归上传整个 wsp-r22-scan：evidence 还有定位期间的无关任务元数据，未列入发布清单。所有列入文件的完整内容已在本子代理 functions store `r22_scan_publication_artifacts` 保存；本地每项 SHA 与清单一致。

父节点负责 Git commit/ref 更新；本子代理未更新任何 Git ref。共享原 F_started 必须保留，本恢复包不提供重评授权。
