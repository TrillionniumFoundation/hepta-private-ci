# AgentD 实际运行时程序接线与资格

日期：2027-01-02。基线：a83ff5aeca7ebdc27dfd401766277a150c3f9a60。

## 变更与行为

AgentD 测试启动真实 Codex 和 inference worker。此前依赖计划缺少完整的可执行程序归属，canonical runtime 还可能把当前测试程序当作 Codex；已有 cognitive Codex 环境覆盖也能保留一个未经验证的旧路径。

本次在既有 runtime helper 中补齐两个实际依赖，按 Cargo manifest、target、kind、profile、路径和文件摘要校验构建产物。测试环境同时绑定 Codex 和 worker 的既有入口，运行前重新检查字节。canonical runtime 使用仓库既有 cargo_bin("codex") 找到真实程序并保留实际错误信息。权限、来源、输入准备和原测试时间窗保持原合同。

## 实际资格

| 范围 | 原始结果 |
| --- | --- |
| Native012 原生源码 | eda77f7848d1e17c45947f4077f5572cea13a001 |
| 格式后源码 | 97cd4944c7e0deeb2426822fd5a80d467c027def |
| CLI 与 worker | 真实构建、原 owner/字节校验通过 |
| 原三项失败专项 | 3/3 通过，23.364 秒 |
| 完整 AgentD 套件 | 816 通过、34 原有跳过、0 flaky；包装 513.622 秒，Nextest 511.272 秒 |
| Python 回归 | 精确旧源码路径污染反例失败；修复后 FULL_002 实际 61 通过，包装 14.392 秒 |
| just fix -p codex-hepta-agentd --locked | exit 0，284.582 秒；三个源码文件未改 |
| just fmt --base a83ff5aeca7ebdc27dfd401766277a150c3f9a60 | exit 0，0.664 秒；仅 Python 测试逗号、换行、空行，AST 相同；格式后未再测试 |

Native012 使用本作业串行测试、800% CPU 上限和实际 bind 检查过的短 Unix socket 根。原场景超时与原自动重试配置不变。此前失败保留，没有通过独立因果实验把每项改善都归因给 CPU 预算。

## 原始失败

| 跑次 | 实际结果 |
| --- | --- |
| Native007 | 786 pass / 27 fail / 3 timeout / 34 skip；真实程序和资格输入等接线缺口 |
| Native008 | 60 Python 通过；未提交候选被原源码身份守卫拒绝 |
| Native009 | 运行器漏传原 target/TMPDIR，临时编译空间失败，exit 101 |
| Native010 | 两个程序成功构建；TMPDIR 过长影响 Unix socket，676 pass / 139 fail / 1 timeout / 34 skip |
| Native011 | 短路径后 813 pass / 1 fail / 2 timeout / 34 skip、5 flaky，exit 100 |
| Native012 | 新路径覆盖修复、完整输入及本作业配置下，816 pass / 34 skip / 0 flaky，exit 0 |

GREEN.json 是历史文件名，实际 exit 为 1；当时缺少未修改的原 scope helper，恢复原件后 FULL_002 才完整通过。证据上传阶段另有 base64 截断、末尾空行摘要不符及 git diff --check 拒绝，均在正常提交前被发现并保留作业身份；检查没有被停用。

## 证据与范围

MANIFEST.json 固定压缩包、canonical JSON 和最终源码摘要。AGENTD_RUNTIME_EVIDENCE.json.gz 保存 132 个原始成员，包括实际运行日志、收据、旧失败、资格输入摘要、精确红例、通过例及格式审阅。标准库 gzip/json/base64 可逐成员重算长度和摘要。NATIVE012_RESULT.json 与 PYTHON_FULL_002_RESULT.json 提供便于直接阅读的原收据。

资格资产用于测试，不授予生产模型的训练、部署或收益资格。34 项跳过保留。另已逐字节核验 main 19ad85d782f3e5dcbf0ba391ef1d6a324ff1caa0 的三个原文件与 a83 基线相同；这个结论不覆盖其他已变化的依赖。远端 CI 与合并结果单独记录。
