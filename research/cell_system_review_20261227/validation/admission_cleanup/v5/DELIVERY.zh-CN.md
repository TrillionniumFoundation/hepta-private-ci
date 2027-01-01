# v5 admission cleanup 候选交付

本候选处理新建 run 在 context 准入失败后留下半准入状态的问题。发现、设计、源码引用、回归等级和剩余边界见 `FINDING_AND_DESIGN.zh-CN.md`。

## 输入链

按顺序应用：

1. 仓库基线 `9f1ae4287ce04762858634d5551618aa94c6cfb4`。
2. 精确 Objective / Prompt 3bb 补丁，SHA256 `3bbfb27ed2617242f9e89b468f1a9a12e11c1aeaa1c533067aa2117dd9e0781c`。
3. v4 core + 真实 runs 锁回归组合补丁，SHA256 `e324ecbbbcdaa1f858e8b51f4fbd0e60a731394cef589da0d01b4f2afb71c7e0`。
4. `admission-cleanup-v5-from-v4-lock.patch`，SHA256 `f2361dc43d55860468092afbfe2bd09052292850a72630fb8832382182c17681`。

readiness `876d4ccf19d7d18a42bb5dd7b457096c364c1d90ab91418e40e74216ad38eba2` 可在步骤 4 前后应用；已在独立 index 核对两种顺序同一 tree。不要重复应用 core、lock 或其组合补丁。

## 内容与验证状态

- `SOURCE_IDENTITY_V5.json`：7 个源码、补丁、源码归档、前置链、8 项必跑测试。
- `STATIC_CHECKS_V5.json`：实际静态 Git 检查与联合补丁结果。
- `SOURCE_EVIDENCE_V5.json`：精确源码引用及前后不变部分的字节比较。
- `admission-cleanup-v5-source.tar.gz`：7 个修改／新增源文件原字节。
- `NUMSTAT.txt`：增量规模。
- `MANIFEST_V5.json`：交付文件和冻结脚本清单。

Rust、nextest、Clippy、`just fmt`、Bazel 和 mutation 均未执行。源码仍需独立复核；执行门必须接续精确前置，不能把合成本地 commit 当作远端生产提交。
