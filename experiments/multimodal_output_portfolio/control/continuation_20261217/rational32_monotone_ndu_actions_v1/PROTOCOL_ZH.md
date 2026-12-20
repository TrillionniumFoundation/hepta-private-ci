# Rational32 monotone whole-NDU 工程门合同

## 固定输入与本次范围

1. 产品 source 固定为 230a08cd239560cfb8340f0e3c2912bb8752e0aa，root tree 3d38f24f7ee38a79e86665a36e1d6890e72959b0；format/history base 均为直接父提交 b6178b6a7310b0b705a25d91adfe8a95ff7c997c。工程事件使用随后发布此门的独立 commit，不能用事件 SHA 替代产品 source。
2. 正常 Git commit/compare 确认距父 1 commit、完整 16 个变更路径。仅三 Rust 路径有产品变化，其余 13 件是声明/审阅/状态材料；不把材料计作 Rust 实现。
3. write allowlist 仅 rational32_monotone_step_shadow.rs、rational32_monotone_step_shadow_tests.rs、lib.rs，均位于 codex-rs/hepta-ndu/src/。本次没有 archived Rust。
4. 新三源分别 3710af4a00da94ec6e82fb9f435cf82a7f3f44fc、a4bb1d4f36a354197a411caf0ece7c8022fd5c4e、27c37e40095a78304653b75ba5ccb355280d40c6。其他源按实际固定 tree 取回；Signed32 tests 已是格式后像 bbf0753042278d8203b6425af4f5583e02741786。
5. 全部 80 个显式源针重新正常 Git 取回并独算原字身份，共 1,177,055 B；包括 NDU 的全部 64 Rust 文件与 16 个既有工程/依赖控制文件。11 个完整非递归目录树、462 条 entry 独立重哈希。该身份覆盖不等于重新全文语义审阅整个 workspace，也不声称 80 件是全部传递依赖源码。
6. 保留真实完整 workspace sparse checkout（.cargo、codex-rs、docs、scripts），根 AGENTS 与 justfile 由正常 checkout 保留；额外完整 ls-tree 原件在运行中收集。source 和 engineering checkout fetch-depth 均保持 64；实际父距 1。
7. 固定依赖原件包括真实 Cargo.lock、Cargo.toml、toolchain、nextest、format.py、run-nextest.py、just-shell.py。无安装算法、源语义或库版本变更。

## 原顺序与验收

8. 单次 push、固定研究分支、run_attempt=1；没有 workflow_dispatch、schedule、自动 rerun 或取消其它作业。
9. 完整命令依次是 just test --locked -p codex-hepta-ndu；just fix -p codex-hepta-ndu；just fmt --base b6178b6a7310b0b705a25d91adfe8a95ff7c997c。无 test filter。
10. 保留旧 55 个必需叶，追加 10 个 Rational32 叶，合 65；源码内逐叶定义唯一，原全 crate 测试照常运行。全 crate 实际测试数量、skip 数量与结果均待原始报告，不预填 204 或任何推测数量。
11. 原始 JUnit 全字保存，required leaf 必须唯一且无 failure/error/skipped。原 repository nextest/retry 配置不改；required 检查不替代 whole-crate 的退出状态。
12. test 后 source 必须完全未变。fix/fmt 后不允许 untracked 文件或三路径之外改动，protected_lines 的完整实现原字不变，继续保护 DENY_ALL、grants_any 及 cfg/cfg_attr 行。
13. 真实 formatter 仍通过已有 --base 接口选择路径；本次直接父 diff 的三 Rust 与 allowlist 全等。未发明显式逐路径 formatter 接口。
14. before_test、after_test、after_fix、after_fmt、final 五份完整快照与完整 patch 保留；最终 gate 必须同时核 test、不变源、fix/fmt exit0、原 JUnit、最终快照及保护范围。
15. postprocessed_content_tested=false 保持。若产生后处理差异，须另读原件；即便 stage exit0，也不把后像宣称为已测试。
16. 原 Signed32 run 50556593614 的 194 测试及 55 required 只属于旧 source c55ae4…；已应用其纯格式后像，不将该旧成功覆盖 Rational32 新源。

## 不增加的资源边界

17. 使用原 Rust 1.96.0、CPython 3.12.16、just 1.51.0、cargo-nextest 0.9.143；四个 action 继续绑定已审完整 commit。
18. job 45 分钟；gate step 36 分钟；helper command deadline 2040 秒。test 1200、fix 600、fmt 120、short 30、cleanup 2、final_capture 90 秒均不变。
19. Rust toolchain 安装 step 5 分钟；日志发布与 metadata 各 1 分钟。安装属于原正常工程入口，不推断固定版本在每次环境必可获取。
20. CARGO_BUILD_JOBS、NEXTEST_TEST_THREADS、RUST_TEST_THREADS 皆为 1；create-only 私有 /tmp/ht-* 长度≤24。沿用原隔离及禁止继承执行覆盖项。
21. 每快照≤160路径、单文件≤8 MiB、该快照总量≤64 MiB。当前源及五份未改变快照合 7,062,330 B，仅为未变源的实际大小算术；不冒称异常输出或总 artifact 的全局硬上限。
22. 8 GiB free-disk 门只是当时观察。工程 gate 没有新增 cgroup、MemoryMax、聚合 CPU 保证；单线程设置不冒称组级硬限制。
23. test 失败仍尽力保留原 JUnit、receipt、全部源/日志/patch。最终捕获单独 90 秒不把失败改成成功；正常 upload-artifact 始终保留可写前缀。

## 原字日志与工件

24. 保留原五件日志出口：execution_receipt 2 MiB，artifact_manifest/final patch/JUnit/after_fmt patch 各 1 MiB，总 raw 6 MiB。
25. 8192-byte chunks 最多 768，逐块 offset/size/SHA256、整件 size/SHA256/Git 与完成标记不变。NDU_GATE_ORIGINAL 前缀和原始字节编码保持。
26. 日志 encoded 硬界 12 MiB、index 256 KiB；独立字节枚举保守界为 8,554,227 B / 95,910 B，含错误字符串最坏转义余量。
27. 日志子进程原 AS 128 MiB、CPU 20/25 秒、alarm45、FSIZE256 KiB/CORE0 保持；这仅约束该收件程序，不替代工程 gate 的资源事实。
28. 传输 complete/transport_verified 与 gate_passed 分开。missing/超限/失败会保留原 prefix，不据三个阶段通过改判整体通过。
29. 正常 artifact 包含完整 source、engineering、logs、snapshots、JUnit、receipt 与 workflow metadata，排除 gate/work；30 天保留、compression-level6、overwrite=false 不变。
30. 当前只准备并静态检查 helper/workflow/RUN。未 AST、导入、编译、Rust 测试、模型、H 或 CI 执行，未改 ref；由 ROOT 审阅后发布独立事件。

## 独立核与继承范围

31. 从已成功门 bc5d17e2ebcb88e848cf00b71a74950000559f5f / 31272207ba6728f61bdb7b8f71c34e56fc8f1b67 / bab350152c67b1eb40098070fd5b939b91410e2a 派生；helper 21 组、workflow 8 组 literal 与 RUN 16 顶层字段完整正反恢复。
32. 16 个原辅助函数全文相同；日志只更版本身份和固定 source/tree/base，原解析/收件算法不改。新 65 个 required 的定义和其实际文件 blob 已绑定。
33. 纯数据读树第一版把二参 concat 误作 variadic，导致本地重哈希错误；已保原负记录并仅修 reader 折叠，11 树随后全等。输入与候选未据此改变。
34. Rational32 源码独审 DELIVERY a71be3e40f7a39d32775984ba4c7096d4d229370 与保存数据证明不代替此工程执行。新 source 的成功/失败须以新正常 CI 原件为准。
