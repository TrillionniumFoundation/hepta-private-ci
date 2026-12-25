# 主线增量复核：2026-12-19 23:55 America/New_York

本轮最初读取的 `main` 为 `47601b765ac1f6831bb0403a64cb42200729850b`。工作期间主线推进到 `e0385bd113d27568abcb475562941a243409f9c0`，新增两个提交、涉及七个文件，共增加 1,411 行。最新主线树有 12,601 个 Git blobs、239 个 Cargo manifests。文件身份和观察时间保存在 [MAIN_REFRESH.json](MAIN_REFRESH.json)。

本研究源码与实验的起点仍为 `aa7b639acd3b3708f004fc6ee0c9791af3797a39`，该固定研究快照含 13,294 个 blobs。两个计数来自不同树；它们不是审计丢文件或同一目录前后删减的结论。本地是浅克隆，未在本次增量复核中重建两条完整祖先图。

## 新增主线的实际职责

- `8e76d87d` 增加 `hepta-cell-population` 有界 native consumer，安装完整 host-selected 模型表，打开请求并固定所用版本，执行保留的 Q24 仿射 reference head。命令行模块明确区分模型表安装与学习资格，纯数值 evaluate 不是工具调用或普通 Agentd 自动启用。
- `e0385bd1` 增加 `CellPopulationRunV1`。一个 run 绑定完整 Cell definition table 与已有 witnessed journal，沿已有 `enter → inference.control → decide → commit` 路径执行。重新打开 run 保留原始定义表；完成请求可读取原收据，pending 请求走原 request readback，不能用新请求替代恢复。

这些变化推进的是群体参数版本的使用和可恢复执行。`cell_population.rs` 的源码明确要求 host 继续认证原 RunStart、principal、source/artifact selection，并由所接 control port 在 dispatch 前检查当前 lease 和 deadline；该模块不构造这个 port。它也没有新增本研究所需的自然多模态 decoder、NDU 权重训练、内容 critic 或普通 Agentd 完整启动。

本次读取了新入口和 `CellPopulationRunV1` 的完整源码，核对了七个变更文件的 Git blob 与本地 SHA-256。没有在本环境重跑这七个文件涉及的 Rust/CLI 测试，不能把其中已有测试源码计为本次执行通过。此前研究分支上的 completion/worker/native generation 接入状态仍按 `CURRENT_AUDIT_ZH.md` 中的固定快照理解。

## 对当前研究的影响

内容生成训练接入这条主线时，应把 encoder、generator、critic、tokenizer/codec 和外部评价的版本作为一个兼容集合处理。一个旧 run 应保持原集合；新参数获准采用后从新 run 开始，并重新校准后继内容核与费用。新主线的固定 definition table 提供了这项集成的基础，但还没有替本研究完成兼容性与自然媒体验收。

本轮新研究已经推到独立分支和 PR #8679，PR 的 base 是既有研究分支，不是 `main`。因此没有将研究结果或当前新主线增量混称为已合并、已生产启用。
