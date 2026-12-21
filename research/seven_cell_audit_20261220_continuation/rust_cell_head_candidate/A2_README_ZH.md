# A2 恢复入口

A2 的方法、边界、两套 17 项真实验证见 [A2_CONTRACT_ZH.md](A2_CONTRACT_ZH.md)。原 README_ZH.md 和 CONTRACT_ZH.md 保留原 A1 阶段内容，不把历史说明改写成新证据。

最终实现为 credit_update.rs；六项直接验证为 credit_update_tests.rs，两项真实 CellPartitionOwnerV1/propose_cell_update 验证为 outer_update_tests.rs。lib.rs 注册新增模块，candidate_tests.rs 仅开放已复用的测试 fixture 可见性；原 A1 实现和九项测试保留。

Codex 环境离线后，最终 Rust、Cargo.lock、原始运行日志、来源清单和格式化记录从原授权 ROG 目录恢复。本文与 A2_CONTRACT_ZH.md 依据已核实事实重写，不声称与离线工作区文档逐字相同。RECOVERY_PROVENANCE.json 区分直接读取的原文件、相同输入 pins 支持的恢复、工具执行记录中的脚本及新整理的说明。

没有在恢复时重跑训练或测试，也没有由恢复步骤产生额外科学结果。HIA native=0；17/17 功能通过不等于真实来源接纳、持久发布、采纳或 RSI 已闭合。
