# 来源、版权与公开投影

## 可执行来源

本 pilot 重放 Konstantinos Skianis 与 Aristidis Likas 的公开最终补丁，来源为 [官方仓库](https://github.com/y3nk0/weight-space-programming-study)，固定 commit `82a218c340b4ba32b5f224d552100090cd70a69e`，访问日期 2026-12-30。论文：[Weight-Space Programming Writes In-Context Learning and Matches Fine-Tuning in Language Models](https://arxiv.org/abs/2611.26841)。

官方代码按 MIT 发布，版权行为 `Copyright (c) 2026 Konstantinos Skianis and Aristidis Likas`，完整许可必须与复制的源码一起保留，位于 `upstream/LICENSE`。本包包含原 common/tasks 与 capital 结果 JSON，以及这些原文嵌入的 task bundle。未修改官方源码；新封装、审核和报告不冒充官方作品。

官方 README 将 runs/*/run.json 中编辑器解释划入研究会话记录，并声明 CC BY 4.0。本最小包不分发这些会话文件；报告仅引用和概述其公开内容，链接至固定原出处。若后续追加会话内容，应同时保留作者署名、原链接、CC BY 4.0 链接和修改说明。

目标模型 [Qwen/Qwen2.5-0.5B](https://huggingface.co/Qwen/Qwen2.5-0.5B) 为 Apache-2.0。模型权重与 delta 二进制均未放入此包；执行脚本按固定 revision/commit 另行取得并核验。不能把脚本许可理解为模型许可的替代。

文献报告中的其他研究只给来源与分析，不转载论文全文。访问日期是核查日期，不代表所有研究已经过同行评审。新编写文件的最终仓库许可证由项目维护者决定；本说明不替维护者重新许可第三方材料。

## 证据语义

`minimal_replay.py` 与两个 wrapper、原始评分/数据源码保持字节一致。公开 v2 protocol、bundle、结果中的旧请求标签被通用名称替代，v1 的云临时目录在堆栈中被遮蔽；公共文件与原文件 SHA 都有记录。固定科学条件和所有逐样本输出/评分未改变。公开投影没有作为新实验执行。

运行账本只公开状态、成本与必要摘要，去掉账户、SSH 入口、机器路径和云 session/kernel/job 标识。原私有账本、完整操作回执和未解决状态仍保留。v2 成功和释放已确认；v1 的 reservation 与旧只读 PTY 管理状态尚未闭合。不能发布“所有资源管理 blocker 均已解决”的结论。
