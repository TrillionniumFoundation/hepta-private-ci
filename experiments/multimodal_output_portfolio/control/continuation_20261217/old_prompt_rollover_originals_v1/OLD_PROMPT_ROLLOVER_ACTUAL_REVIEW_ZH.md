# 旧 Prompt / Rollover 工程门真实失败闭合

## 结论

两个门都在 Agentd 的 cargo test --no-run 编译阶段以 101 结束，未执行测试。唯一实际编译诊断均为 E0277：Sha256Digest 不实现 std::fmt::Display。旧代码把 workspace_binding_digest(...) 直接放入 {}。这不是 Prompt 状态机断言失败，也不是 V3 rollover 行为测试失败。

当前固定 source 3a8ad6dff4b1f2c38da2d84dd6f7c46475c26183 的相同文件已正常 Git 全文取回，blob d0a2a558ca394fd94a5f5cbedc6c87ee8b206dc4；该表达式已改用公共 .as_str()，与此前 b891 窄修一致。本次没有发现需要重复修改的同一编译阻断；未编译当前源码，不能据此宣称整个新门通过。

## 两门实际身份与阶段

| 项 | Prompt | Rollover V3 |
|---|---|---|
| run | 50406283311 | 50410430082 |
| source | fc46c116600bc1e40e1c3308d6c57624887a4213 | ca42f670e3e2501363d22f952df578a314290b14 |
| event | be456d9cdef0b96e3eaf74186ad04a779a609183 | fce24774605f9db73032f501c27c46024afe3640 |
| artifact | 17281227780 | 17282666363 |
| ZIP bytes | 1844841 | 1886627 |
| ZIP SHA256 | 6c5e309d67fc7c24a6555e23c74ec8c5bb7a7e1150191a82ed6ae6e2e17f0aba | 914988d53c39cd90603d61bd69c7f9660f1a92b31771ebc5cd52e9044efe7fab |
| 原 ZIP 文件成员 | 455 | 471 |
| 解压原字节 | 7261789 | 7411353 |
| manifest 成员 | 449 | 465 |
| source / engineering 针 | 82 / 2 | 86 / 2 |
| 原真实 CLI build | exit 0，1286.817628 s | exit 0，844.564443 s |
| just test | exit 101，780.002515 s | exit 101，493.603928 s |
| 诊断位置 | settlement.rs:34:32 | settlement.rs:36:32 |
| fix / fmt | 均 not_started | 均 not_started |


两门真实 test argv 均为 just test --locked -p codex-hepta-agentd --success-output immediate；原 stderr 末尾明确 cargo test --no-run --message-format json-render-diagnostics --package codex-hepta-agentd --locked 返回 101。每份 test stderr 完整 64684 B / 944 行；stdout 为空。两门均无 JUnit 文件，不填测试通过数、不把未运行记作零失败通过。

## 原件和身份复核

ROOT 已各一次正常 Mac 下载并运行纯数据接收器；本审阅只经正常 H file_info / binary_read 读取保存后的 RECEPTION、artifact_manifest、execution_receipt、test stderr / command JSON，不再下载、解压或执行 receiver。完整 RECEPTION 的 3 个连续页及 manifest / receipt 各页均核 chunk SHA、相同 version、连续 offset、全字节数与全 SHA；每份所取文件的 Git blob 也与 RECEPTION 完全一致。

ROOT 接收器实际报告全部 ZIP CRC 通过，分别 455 / 471 件。本人的新增复核是将 manifest 的全部 449 / 465 行与原 RECEPTION 每成员 size/SHA/Git 逐一对齐，未重复执行 ZIP CRC。每门恰有 manifest 自身以及 5 个 outer 文件不在 manifest：setup/rustup.stderr、setup/rustup.stdout、workflow_context.json、workflow_metadata.sha256、workflow_steps.json；没有未列 gate 文件。

两份 receipt 各 36 条真实 command；全部 group_absent=true，所列 stdout/stderr 身份逐项与完整 manifest 对齐。build/test 的原 exit、时间、pid/pgid 与独立 test command JSON相同。原命令上限 build1800、test1800、fix600、fmt120、command_deadline4500、final_capture90、cleanup2 保持原报告，不把 snapshot 时间宣称严格全部 wall 或物理内存上限。

before_build、before_test、final 三个快照的所有 source pins（分别 82 / 86）均 before==after，manifest 中对应文件身份同；三份 patch 均为空，tracked_changed/untracked 均空，worktree_clean=true。receipt 的 test_source_unchanged=false 原字段完整保留，它没有执行到测试成功后的设置点；不把该 false 解释为发现源码改变，也不改写成 true。postprocessed_content_tested=false 始终保留；没有本次可应用的 fix/fmt 后像。

## 接收请求与范围

ROOT 报告最初 Mac 请求的 CPUQuota100 被平台拒绝且没有分配 job；随后仅移除不支持的该字段、改新 key，以同源码 RLIMIT_CPU(10,12)、FSIZE64MiB、alarm60 和正常外层 60s 完成。两个成功接收 job 分别 1a28c1a4bf9-774e-6f9d、1a28c1a5ba9-774e-6fa0；START/status 原字由 ROOT 保全，本审阅不冒领这些运行。

该 receiver 没有 AS / 物理 memory enforcement 声明，RECEPTION 原 memory_scope 不变；这与编译门的实际资源记录分开。原 ZIP 保留在 ROOT 已给的 canonical 路径，ZIP Git ID 在 RECEPTION 是计算身份；本包未把它们冒称为本人已上传的 ZIP blob。

本包只保存完整原数据、纯文本/JSON交叉核验与静态修复定位。0候选 AST/import、0测试/编译/重放、0H mutation、0Git tree/commit/ref。两个旧 gate 保持 failure，不取消/重触发；当前统一门仍独立验收。
