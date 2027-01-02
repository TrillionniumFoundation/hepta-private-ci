# Direct SSH owner qualification：原失败与 JUnit 路径修复 R1

## 原运行已确认的事实

原 run 53254708511、job 164919797538、attempt 1 对应提交 970ff81032e57ea2a376dc726f234421f5c9577b，终态为 completed/failure。完整原件已保存并复核，原运行未重试。

固定 Rust 1.95.0 的 locked/offline all-targets/all-features no-run 编译通过。nextest 0.9.137 的 metadata 组实际执行 7 项且全部通过：保存 stdout 含 7 个单项 ok，stderr 含 7 个 START/PASS，phase 退出码为 0。3470 个被 filter 排除的注册测试没有执行，旧 23 项 direct 组也尚未开始。

随后 owner 读取 retained/metadata_junit.xml 时出现 FileNotFoundError。原 metadata.junit=null、tests_passed=false、status=failed 均保留。旧 runner 正确位置的 XML 未收入 artifact，因此文本 PASS 不补作 JUnit 原件。

## 路径根因与最小修订

原读取表达式为 task/"target/nextest"/group/"junit.xml"。实际 nextest 完整 commit 为 75ddba7e911b44c5c0700dac0415d824403de9bd，其固定源码：

- [default-config.toml](https://github.com/nextest-rs/nextest/blob/75ddba7e911b44c5c0700dac0415d824403de9bd/nextest-runner/default-config.toml)：store.dir 默认 target/nextest，按 workspace 解析。
- [config/core/imp.rs](https://github.com/nextest-rs/nextest/blob/75ddba7e911b44c5c0700dac0415d824403de9bd/nextest-runner/src/config/core/imp.rs)：workspace_root.join(store.dir) 后追加 profile 名称。
- [config/elements/junit.rs](https://github.com/nextest-rs/nextest/blob/75ddba7e911b44c5c0700dac0415d824403de9bd/nextest-runner/src/config/elements/junit.rs)：再追加 junit.path。

因此该合同的目录是 repo/target/nextest/{metadata,original}/junit.xml；CARGO_TARGET_DIR=task/target 只规定编译产物路径。

R1 只将执行源码这一行的 task 改为 repo。核心长度保持 21635 B，SHA256 从 57db61672d4d38ad250ce93c5558588ef4686a33095747f93cbfb243fd79d7ed 变为 667e2765d6dab68aae7be093440531ada171b70a2805c13630074d202d04627e。Root 已逐字核对逆向替换还原原源码，并独立读取以上官方固定来源。

SOURCE_FREEZE.json 只更新 actions_once.py 的 SHA；其余 15 条不变。新 freeze 为 2551 B，SHA256 07eae6ccfeb433302345be7cf960f38dd01a03cc4b401d8d3e0afc3a536d374b。五个 Rust overlay、原 Cargo.lock、nextest 配置、7+23 精确名单、0 retries、独立子进程、JUnit 验收与所有资源界均未改变。

## R1 执行身份

新包放在 direct_ssh_owner_build_once_v1r1。新 workflow、TASK_NAMESPACE 和 artifact 名称使用 v1r1；新的 ADMISSION 绑定当前公开分支父提交、上述 source freeze、修订名和原失败 run。

程序组件 namespace 与 schema 保持 v1，适配原不变的配置合同；执行身份另外由 v1r1 路径、唯一 task 名、Git commit、run_id、attempt=1 和新的 exact admission 共同绑定。原 v1 的 ADMISSION 和 workflow 不改动，不触发旧路径重放。原包中 SOURCE_ONLY 文档按历史字节保留；此文件与新的 ADMISSION 说明当前修订。

准备与复核不等于运行通过。实际成功要求新的 7 和 23 项 JUnit 原件、完整源码后身份、空 owned child 集和完整 delivery manifest；任何后续失败仍按原规则保全。资格不部署生产 Runtime、不调用真实 SSH/provider、不采用整个 catalog，也不回放原 UNKNOWN Colab/HIA 请求。

## 原件、审阅与成本

原 artifact 18449787164 为 direct-ssh-owner-build-v1-53254708511-1；ZIP 3726762 B，SHA256 b848e519af0af8aa9e84b8ba198db86adb22e5c4106f9b25ad7066db8f3cd762，71 个 regular 成员、展开 15844139 B。Library ID 为 libfile_fde3_f-b25ffefa7e3881918ef8782352f9a29c_8da960a3c0b48191a74898256d846263。

独立接收 checker 实际 exit 0，313/313 检查通过；结果 58633 B、SHA256 592abc85382f0641b8d8d478221cc9a527a7a4740bcbba7d5de6d1d097786c97。范围覆盖 ZIP/manifest、准入/源/锁、11 个实际 phase 的终态与双流 EOF/长度/SHA、源码后身份及 owned-empty。原 baseline 库存 12519 项，overlay 后与最终 12521 项完全相等。未在 artifact 中保留的 975110008 B harness 只核 producer 保存的身份记录，不声称独立全文读取该二进制。

Root 另经 GitHub 接口读回 job 日志及终态，上传器记录的 artifact 长度和 SHA 与 Library custody 相同；Root 本次没有重复下载或执行测试。原下载 ENOSPC 后仅恢复同一 artifact 字节运输，完整 SHA 已通过；签名下载 URL 与下载配置不发布。

原 build whole-child：user 1764.155867 s、system 90.663978 s、含清理 wall 1839.467747486 s、RSS 7582860 KiB。metadata_run whole-child：user 0.287128 s、system 0.220515 s、含清理 wall 0.512913572 s、RSS 99500 KiB。nextest 内部 0.063 s 是另一计时范围。

GNU time 为 user 2173.49 s、system 129.04 s、wall 38:38.67；这些值与 phase/owner 有包含关系，不能相加。每个进程的 RLIMIT 也不等于整个进程树的硬总 CPU/RAM 限额。本次结果不支持生产效率比较。

完整原 ZIP 已进入 Library。独立接收小包在本地环境离线前尚未完成封装；源、日志及报告的缓存和原始 Library 包仍在。此处明确区分已持久保存的原件与待封装的补充审阅材料。
