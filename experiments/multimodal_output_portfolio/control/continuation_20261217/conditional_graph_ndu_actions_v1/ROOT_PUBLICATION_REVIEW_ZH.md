# 合并 whole-NDU 正常工程事件：ROOT 发布复核

本事件绑定产品提交 `6a6e9c0d5569af86f5b7842150af0e639d0d0be0` 与 tree `e2cf765eabc74b729d04d6237c49f58df36fb4f4`，按正常 push 触发完整 `codex-hepta-ndu` 测试、限定范围 fix 与正常 formatter。最终作者索引 `8aaa9a27779424d936bb90055903a7d6eb86ebff` 纳入独立 208 项核验。

ROOT 已全文审阅 412 行 helper、114 行 workflow、65 行协议及 RUN 字段。19 个 helper 替换、8 组 workflow 替换、17 个 RUN 字段逐字正反复核通过；独立 peer `763af631331dc78633ab7c985825ea60041b4c92` 已完整读回。固定源的父为 `94cbc4dc385117568aa7c613319955f79719b5c9`；该父控制实际 `just fmt --base`，`218d0d500b3f8aac28a0495dbfd792be188e4ef4` 仅作为菜单历史来源。

本门保留完整 crate 测试，26 个指定叶只是额外必需项，不是预报总数。五个 NDU 文件允许受控后处理，另外五个 crate 的历史文件只读；所有 dirty、untracked、diff 和原源快照在相应阶段保存。旧菜单单独门未触发。测试、fix、fmt 的 1200/600/120 秒与共享 2040 秒均保持；45 分钟 job、36 分钟 gate 保持。

发布只产生工程事件，不产生测试通过事实。实际耗时、测试总数、后处理 patch 与 artifact 大小等待原始运行结果。`postprocessed_content_tested=false`，不能以修改前测试覆盖尚未产生的后处理版本。此前 worker c911 的 150 项测试与旧 600 秒 lint 超时属于不同固定源与事件，不混入本门结果。
