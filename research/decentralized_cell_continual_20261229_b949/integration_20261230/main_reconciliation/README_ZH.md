# 主干合并与实际 Python 验证

记录时间：2026-12-30 15:12 America/New_York。固定组合源码为 `b05b25b1fd5481637bcc5d2122c0f88c82228bd7`，tree `07a27b662c6b43e68dc807b2ea6dc5eeb610bada`。

## 合并内容

以主干 `8f76f94205906ce70aeb6d8c558cb5b1524d609b`、已执行原生回归的工作提交 `1348b181d54615afa0bd6aba4c30b104e034c953` 及共同祖先 `489409ae14c07c2c8cded4b9ecb9719625cb45ad` 做三方目录与文件比较。主干新增的 Bellman/NDU 整个源码树原样纳入，主干的文档、实验、脚本、研究目录和工具更新同时保留。

`tools/hcsn/qualification_20261229/run_cpu.py` 是 tools/hcsn 中唯一的双方修改冲突：保留主干 v4 的输入 preflight、输入回执匹配、阶段记录、失败落盘和执行范围；保留工作分支对 revision 6、48 项控制、完整控制名称及真实源哈希的验证。其余原有数值方法没有在合并时改写。

44 个新增或更改的 Rust 源码 blob 已在固定提交回读匹配；Bellman 树与主干固定树完全一致。这是源码一致性证据。该组合源码的 Mac 原生测试另行执行和记录。

## 实际执行

| 执行 | 实际结果 | 范围 |
| --- | --- | --- |
| 原有 retention 单元回归 | 6/6，exit 0，测试报告 0.051 秒 | 数值保留门及针对实现变异的控制 |
| theta-memory revision 6 qualification | 48/48，exit 0，程序计时 1.2740482079971116 秒 | 合成数值构造、物化权重保留门、核近似、固定读出编辑 |
| 合并后 runner gate | 6/6，exit 0，程序计时 0.08658999500039499 秒 | 实际结果通过；旧版本、旧计数、源不符、重名和遗漏必要控制被拒绝 |

完整结果、原始过程输出、源哈希和可重放脚本保存在本目录。未执行整个 CPU qualification orchestrator。

## 结果对训练目标的含义

合成固定读出编辑中，40 个训练样本 SSE 从 0.0004089174662814314 降到 1.9848285619242233e-15，2 个保留样本的物化误差约 2.22e-15；81 个留出样本 SSE 却从 0.000559764022414708 升至 0.9458473568062479。因此实际 heldout gate 为 false，candidate_admitted 为 false。48 个数值控制通过并不构成模型能力收益。该控制没有使用真实用户轨迹，也没有执行 foundation model 训练、生产采纳或奖励结算。

重放时在包含固定源码的完整 checkout 中执行本目录的 `verify_merged_gate.py`；脚本向上定位真实 repository tools，并读取同目录的实际 qualification JSON，重新校验源哈希。
