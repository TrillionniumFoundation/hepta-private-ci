# Codespell 修复候选的首次完整扫描

PR #8950 的既有 required workflow 已实际执行。
run 53255111474 / job 164921074146 / attempt 1，候选 head 8db6a41da371a273f0b1af4762735a9f11d29f81。
实际 checkout 是 merge 4a3f7d4fc96a4322a57325336eab805f56f52f32，主线侧为 3bbac8992ff765e9b13e9871f9a4895c5028babf。

## 结果

- 65 项维护单测通过。
- 原历史 220 条与冻结 addendum 4 条，共 224 条，精确匹配；独立离线提取再次核对完整 Counter 相等。
- 当前完整仓库实际输出 1012 条，既有受审 875 条全部保留；新增或超额 137，缺失或过期 0。
- 当前编码警告通过未改 checker 的精确比较；失败发生在诊断 Counter 比较。
- clean worktree 步骤通过。
- 因新增诊断尚未逐项审阅，job 仍为 failure，Codespell 阻塞尚未关闭。

## 原件与离线清单

原日志 255841 B，SHA256 e0403d741c58e170caf1a1d0290aa9502d1cb73cc9b682a12ed3f43c349a10c7。
MANIFEST 记录原始 Git blob 与无损 gzip；gzip 解压后与原日志逐字节相等。
未删除时间戳、错误注释前缀、ANSI 字符或任何日志行。
UNEXPECTED_137.json 仅为派生清单，每条保留原日志行号和诊断 digest。
解析器移除 GitHub 行前缀用于匹配，原件保持不变；提取失败与固定输入恢复记录也保留。
GitHub 提供的是合并 job 输出，不能将该文件冒称为两份分别捕获的 stdout/stderr。

新增诊断集中在 17 个路径，主要包括字节 carrier 与源码、数学记录。
具体文件和计数见 SUMMARY.json；是否为拼写错误、受保留数学标识或载荷字节，须逐条核对固定原文。
日志尾部的 FBSDE/PDF 提示属于既有受审诊断，未计入这 137 条。
本材料不新增 ignore、不接受新诊断、不修改任何 review、不重跑 scanner。
