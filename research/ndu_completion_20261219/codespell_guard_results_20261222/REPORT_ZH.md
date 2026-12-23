# Codespell 固定输入修复与实际扫描

## 已观察结果

原 CI merge e188958e6638321b17688c3ebb94f00f0c862fc9 的完整扫描使用同一 Codespell 2.4.3，实际返回 65，复现全部 876 项。路径、行号、词和建议的多重集合与原 CI 日志完全相同。

在隔离目录上覆盖固定 head 33558a107fd0fbd635f08b1ddf91d3d85705ec8a 的 52 个精确路径增量及本次 7 件候选后，新门完整扫描实际返回 0，耗时 55.478972 秒。真实扫描器的 10 项回归实际通过，耗时 2.899 秒。

这是原 merge 加精确增量的合成字节覆盖验证，不冒称 Git 已生成新的 merge。扫描后核对 22,661 个输入、415,961,057 字节，全部与原 merge、固定增量或候选身份一致。没有重跑科学、模型或远端 CI。

## 原发现的分类与保留

876 项中有 169 项位于与当时 live base 17568f4011b1947a3731dbc764689244b6ef0ac5 完全相同的子树，另 707 项来自分支新增子树。169 项单独保留在 BASELINE_FINDINGS.csv.gz，不能称为本分支新引入的错误。

FINDINGS.csv.gz 包含全部 876 条，覆盖 151 个路径；每条保留原路径、行号、词、建议、固定 Git blob、来源、类别和理由。分类详情见 CLASSIFICATION.json，未分类为零。经过逐项上下文核对，没有确认需要改写的作者正文拼写项。模型生成文本中的拼写错误仍是原始观测，没有编辑成正确英语。

## 精确的例外范围

- 31 个完整原始产物按精确路径、长度和 SHA-256 核验后排除拼写输入。缺失、改名、字节变化或符号链接均拒绝。
- 10 个冻结 Python 编码封套只在临时副本中掩码长 base64 字符串字面量；原文件不改，相邻代码、注释和正文继续扫描。
- 28 个有说明的合法术语仅适用于 111 个明确文件，包括词表自身。它不是全库忽略词表；其他文件出现同词仍会报告。
- 原 .codespellrc、.codespellignore 和三个既有精确 CI 排除保持。旧排除没有因此变为新的字节绑定范围；两个研究目录均未整体排除。
- 产物和策略文件在扫描后再次核对。扫描器错误、超时和身份变化均失败；新增文件默认进入检查。

本次发现 22,661 文件，依原规则跳过 3,774，固定产物排除 31，实际向扫描器提交 18,856 文件、166 批。10 个编码字面量被掩码。完整 stderr 保留对部分二进制文件的编码警告和逐批零计数，不能说 stderr 为空。

回归覆盖同长度证据篡改、无关正文错误、术语跨文件滥用、编码字符串旁注释、缺失文件、符号链接、重复与越界路径、原目录排除语义、扫描期间证据变化，并包含实际正例。

## 原 CI 其他失败的边界

Rust 格式和 Windows 大小写路径冲突已由根代理发布最小修复 f9efcb52d9cd8c7188f0ffe1a3796f8fa39cc092，本包不重复改变它们。

Architecture 原事件基线与实际 prospective merge 第一父提交不一致，严格门在架构验证之前退出；没有削弱此门。cargo-deny 仍缺原失败日志：官方日志连接两次中断，原 check 注释数量为零；ROG 正常 PATH 及三个既有常见位置未发现 gh，没有安装或登录。不能推断依赖漏洞，也未修改依赖。

本地拼写门成功不等于远端新 CI 已通过。根代理统一发布，之后以真实 CI 终态为准。

## 可复查来源

- [原 Codespell 作业](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51301598163/job/158477963907)
- [原 architecture 作业](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51301597660/job/158478262523)
- [原 cargo-deny 作业](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51301598163/job/158478333716)
- [固定增量终点](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/33558a107fd0fbd635f08b1ddf91d3d85705ec8a)

本包完整压缩保留原版扫描、新门扫描和回归输出。ACTUAL_RECEIPTS.json 是从真实工具记录派生的公开投影，不是原始工具回包。回归仅有工具合并输出，不虚构 stdout/stderr 分离。私有交付另外保留原 CI 日志、准备失败和完整逐项来源身份。
