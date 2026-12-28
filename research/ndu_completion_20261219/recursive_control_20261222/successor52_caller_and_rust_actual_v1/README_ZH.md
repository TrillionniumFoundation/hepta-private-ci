# 52 源候选：caller 修复与 Rust 实际验证

日期：2026-12-22（America/New_York）。H 原返回中的主机时间仅作来源记录。

## 当前实测状态

- 最小 caller 修复保留完整扫描域与原边界。24 项 QA 通过；6,705 个 Rust 文件与 50 个边界扫描通过，完整扫描 stdout 与此前正常扫描逐字节相同。
- 原冻结 TEST v2 只运行一次：454 个唯一 Rust 测试通过、1 个原有跳过项；44 个新增用例逐一对应源码和实际 PASS。成功输出重复打印两遍，908 行不计作 908 个测试。
- 唯一测试数分布：Bellman operator 70，NDU library 336，NDU modality-portfolio binary 48。
- 原任务保留 62 个节点、61 个 graph row、两个完整五项菜单以及 71 个 owned 返回，两个私有 counter 合计实际扣费 9,545,164；原 200,000,000 上限未改。
- 9,545,164 是该 target 实际 sizeof 下的结构费用，不是运行时间、FLOPs 或自然多模态模型收益。此前 10,435,668 是条件上界。
- FIX 完整 H0。日志报告 adaptive-counts 测试文件一项自动修复。
- FMT 完整 H1：原正常 Python formatter 入口创建 venv 后缺少 Ruff executable。失败不抹除此前 formatter 可能已产生的修改；最终源码快照尚未运行。

## 审核与后续依赖

Root 从原 H JSON 的十六进制字节重建三个阶段的全部双流，核原请求、wide-integer 指纹、完整/持久状态、连续 offset 与最终双 EOF，共 132 项一致性检查。FIX 的首次读取发生于日志仍增长时；其当时的 EOF 仅对应 6,760 B，第二次读取无缝接续到最终 10,746 B。

CALLER 的独立复核与源码接受记录一并保留。这里的 source、APPLY/CALLER、TEST、FIX/FMT 四份 archive 均为原完整文本；按 ARCHIVE_INDEX.json 顺序拼接即可恢复，分片没有删改或增加分隔符。

本检查点仍待锁定 Ruff 的私有环境恢复、一次新 FMT、最终源码捕获与常规 Git 源码提交。严格保留 TEST → FIX → FMT → CAPTURE 的顺序；不会在 FIX/FMT 后重跑同一候选的 TEST。

真实 Head VJP、cohort valuation/pullback 的后继源码资格另行合并；这些后继测试尚未包含在这里的 454 项内。这里不报告全模态 foundation-model 训练、全局最优已实现或所有 blocker 已闭合。
