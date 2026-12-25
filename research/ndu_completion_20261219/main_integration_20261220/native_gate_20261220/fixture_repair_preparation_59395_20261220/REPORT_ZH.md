# 59395 两处 fixture 修复的原生准备结果

本阶段在固定提交 `59395d7289d05f54dd4830a0a5c2d1843af79cd3` 完成必要格式、两个包的 `just fix` 和最终格式检查，全部返回 0。完整机械差异为空，工作区保持干净；493 项输入的准备前后清单完全一致。**本阶段没有执行测试，也没有构建 codex helper。** 三项精确回归和后续诊断分别保存结果。

## 源码和原执行

准备源的树是 `ebb3f3afdb65f217a43c0dbf047c202583f60734`。相对先前 `054cc78a4c32295b627f464f465b5c44ebefd54d`，功能路径只涉及两个测试文件：组合 journal fixture 补齐 extended dispatch 同组字段，以及 signed fixture 对 legal candidates 排序以与 intuition 候选保持同序。原组合容量断言、Rejected/no-run/active-zero 断言没有放宽。

此准备任务为 `1a2937600e1-774e-c4ba`，只启动一次。它在旧 infer、signed 和独立 objective phase 均已有终态与身份检查结果后，使用相同的未插桩 checkout 正常切换源码。三份旧结果的原始 `just` 返回值均为 100，仍保留各自失败范围；准备成功不会把旧门改写为通过。

两个已发布精确 Git pack 均通过 `git index-pack --strict --stdin`。第二个包补齐 17949 到 59395 的 signed fixture 修复；其身份与第一包分别保存在结果中。

## 实际必要检查

| 步骤 | 退出码 | 实际耗时（秒） |
| --- | ---: | ---: |
| `just fmt --base 054cc78a…` | 0 | 0.413491 |
| `just fix -p codex-hepta-infer-core -p codex-hepta-agentd` | 0 | 309.704200 |
| 最终同范围 `just fmt` | 0 | 0.683228 |
| `git diff --check 59395d72…` | 0 | 0.018455 |

`FIX_FMT.patch` 为实际取回的 0 字节文件，SHA-256 是 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`。准备前、准备后清单各为 92,145 字节，SHA-256 均为 `ef73f3e1fcd4be1b471e55ff4036e6d77b8f18a356880a9c41b4943f0e41ba3e`。二者分别从不同原生文件以固定版本分页取回，独立校验分块与完整身份后确认逐字节相同，因此公开目录只存一份 `SOURCE_MANIFEST.json`。

随后用于 helper 的 `PUBLISHED_SOURCE_MANIFEST.json` 是相同的完整字节复制。首次 upload commit 回读及一次 file info 出现 SSH 255；沿原 upload 身份再次 commit 查询确认已发布 92,145 字节、相同 SHA。它们属于文件传输回读历史，没有重启准备、helper 或测试作业。这里不把后续 helper 构建纳入准备耗时。

## 原件、公开表示与边界

实际 stdout 7,845 字节，stderr 58,094 字节，完整终态为 0，日志 complete/durable，未截断、未自动重试、未发生外层任务 timeout。两条完整流只替换已声明的私有主机 home、配置目标、地址、邮箱与 launch nonce 后无损 gzip；没有删除警告、行或原始空白。`IDENTITIES.json` 同时绑定原始、投影和压缩字节的身份。

公开 exit/witness/receipt 是派生表示，nonce 已替换为 `<LAUNCH_NONCE>`。witness 内的 SHA 仍绑定私有原始 exit，不应当拿它核对脱敏后的公开 exit。`PREPARATION_DRIVER.redacted.py.txt` 是非执行的公开文本投影，实际执行身份为 9,566 字节、SHA-256 `d49a3e39714982d2cd28579cb13d4366381f5ea7a148e678c07778791b7deea2`。

准备前后观察到旧 helper 字节没有变化，但这不替代新源上的正常 helper 构建资格记录。565,222,704 字节可执行文件的 hash 是原生主机实际观察值，本地没有下载该完整二进制。格式、fix 与清单核对均不计为 tests；测试数量与失败修复结论必须来自后续真正的 nextest 输出。
