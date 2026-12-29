# 实际仓库格式门回执

日期：2026-12-29。已在实际仓库 `hepta-private-ci/codex-rs` 执行 **`just fmt`，exit 0**，stderr 为空。

```text
No changed files need formatting. Use --all for a full repository check.
```

这是当前仓库格式路由器对实际变更范围的执行结果：10 个变更/新增路径均在 `tools/hcsn` 或研究 Markdown/JSON 内，路由器选择 0 个 formatter group。它不表示 Ruff 已格式化这些数值源码，也不代表执行了全仓 `fmt-check`。

- 本地真实 HEAD：`26b5b860643ba82f8ce475b364257d4a92e355b2`。
- 从固定 `1301606` 原样补齐 `AGENTS.md`、`justfile`、`scripts/format.py` 和 `scripts/just-shell.py`；四个 Git blob 与本地 HEAD 完全相同，格式规则未改动。
- 原仓库没有 index；使用 `git read-tree HEAD` 建立真实索引，22,789 个 tracked 路径中 22,780 个实际缺失路径标记为 skip-worktree。staged 变更为空，缺失文件没有被当作删除。
- partial clone 的两个预检查因原 oracle blob 缺失而失败；随后将 9 个现存 tracked 路径的精确 HEAD blob 写入 object database，原始数值工作文件未替换。失败与来源均保存在 JSON 回执。
- 只读复用已经安装的 `just 1.60.0` ELF，并核对其 wheel RECORD 摘要。没有安装全局依赖或修改其他任务文件。
- 执行前后全部既有工作文件摘要一致，冻结数值源码未变；没有执行 `git add`、完整 checkout、规则替换或远端发布。

完整命令、标准输出、路径清单、前后 SHA256 和失败留存见 [FORMAT_GATE_RECEIPT_20261229.json](FORMAT_GATE_RECEIPT_20261229.json)。基线对象来源见 [FORMAT_GATE_BASELINE_OBJECTS_20261229.json](FORMAT_GATE_BASELINE_OBJECTS_20261229.json)。
