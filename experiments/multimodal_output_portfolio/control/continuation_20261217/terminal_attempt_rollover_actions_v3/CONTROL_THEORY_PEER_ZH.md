# V3 rollover 完整 Agentd 工程门：独立静审

结论：PASS_STATIC_WITH_ACTUAL_GATE_REQUIRED。此包无本范围静态阻断；不是编译、测试、格式化或运行结果。

## 1. 精确对象与阅读

- helper ca80ea27fd3693aa8f841cddb34772fc38263a9d：387 行 / 28103 B；SHA256 0c040f325af428b876462b755bdad9fa0d9661ef6cb045ab37d82ab80d689d12。
- workflow 36f7a7a6936ad0fc2d4a8d66979cc1bd79bdd3c5：114 行 / 4795 B；SHA256 7e8c454db1bffa7dc693d0d39c05ec91f77c1baf135b92433532cf5041eef8e3。
- RUN 56f9295f28e2a3d843373bb87f12a5c2919bb545：37886 B；protocol 72fb82a3f19debcd82c15f0de62912bbbb834eee：76 行 / 9389 B。
- 精确 delta c40cad7ce9e75f87f03708cc71f0f88b4e5e8adf；normal observations ad8de7a416cd42a6b4e175866c5d0b8d5209772e。
- 已完整读最终 helper、workflow、protocol、RUN 的控制字段与输入表；原 normal 证据按 commit/compare/12 实源身份结构读取。本轮又从固定 ca42 正常取得 12 个 V3 源完整原字作身份核对，并读七个 storage 测试全文、native helper 全文及真实 harness 的 test 接线。
- 不把本次 12 文件全字哈希称为 86 文件全部重新逐行语义审计；产品原语义沿本人 d89 交付及 d5b6c98e06dbab66142ffc5f3badbf5fe4623af7 独审，仍须实际工程门。
- 本审纯文本/身份核对：fcf77e88ae29e19e1fabc9a277fe37e0306c51a2。

## 2. 独立差分与固定源绑定

从 Git 独取旧 helper 9cd3193564d5051cbc02353dd595ca83ae5e4579、WF ebd7784c4830ee9dcd4af64244c0a177ed0f8761、RUN f1b7d516e71acd248ac9a440e22ee2c77da090bf、protocol 1ab9dc467a88f1b4d4affa62ee259578c7c36f36。
11 个 helper、6 个 WF、13 个 protocol 替换逐项唯一/声明次数匹配，正逆重放与完整最终/前像逐字相同。14 个生命周期、IO、snapshot、JUnit 函数另作纯文本边界比较，全部原字不变。
固定 source ca42f670e3e2501363d22f952df578a314290b14，tree 7ce64db75d0180d7a24c036e37cf5c96f3d30d17，base 856d7e28dbc5bc5a542535f05688f4f2808e360e；运行仍必须实际 rev-parse、merge-base、rev-list 与 NUL diff。
本人正常 compare 独核 base→source 为 ahead16/behind0、233 paths、28 Rust；fc46→ca42 为 ahead2、32 paths，其中仅 12 Rust。
86 个唯一针共 1333478 B；旧 82 针中 74 个 tuple 不变且完整 compare 不触及，8 个更新，加 4 个新源。12 个实际 ca42 文件 bytes/SHA256/Git 均对应 RUN 和产品源；28 个变更 Rust 集合完全等于正常 compare，全部已列入 pin 表。
工程 helper/WF 的实际字节身份与 RUN 相同；fixed source 与新 engineering event 分离。旧 fc46 的 be456d9cdef0b96e3eaf74186ad04a779a609183 / run50406283311 不被改、取消或 rerun。

## 3. 实际命令与必要测试

仍在同完整原 workspace 和独立 target 先 cargo build --locked -p codex-cli --bin codex；全字核实际产物、真实 --version 后才绑定 CARGO_BIN_EXE_codex。
短独占 /tmp/ht-*、owner/mode/path 长度检查、禁 inherited release/runfiles/工具覆盖、固定工具和完整 docs 编译输入均保留。
随后原 whole Agentd just test --locked -p codex-hepta-agentd --success-output immediate，无表达式过滤，不改 features/profile/retries；再原 just fix 和固定 base 的 just fmt。
旧 15 个必要叶逐项原顺序保留，追加 8 个 V3 叶，总 23 且唯一；新增函数名字与实际 ca42 测试定义、helper 和 RUN 三者相符。
七个实际 storage tests 包括字节容量早于次数耗尽；native 叶经原 signed fixture exercise/recovery 接线，非空替身。没有把这 23 叶数当 whole-crate 总数；总数继续 null，须由实际完整 JUnit 观察。
所有 JUnit testcase 均不得 failure/error/skipped；必要叶还须属于 codex-hepta-agentd 唯一 classname/name。JUnit 最终通过不保证 nextest 的每次原 retry 都成功，完整日志仍需保留。

## 4. 预算、失败与后像

旧 RUN limits 与新 RUN 逐字段完全相同：job90min、step79min、共同命令4500s；CLI1800/test1800/fix600/fmt120/short30/cleanup2/final capture90。
每个命令使用共同剩余窗口，group cleanup 不确定阻断后续命令；CARGO_BUILD_JOBS/NEXTEST_TEST_THREADS/RUST_TEST_THREADS 仍均1。无物理内存或 aggregate CPU 硬界声明。
命令 window 与 finally90 不构成所有 Python/hash/fsync 的独立总时长证明；真实外层 step 覆盖收尾，硬取消可能仅留前缀，不能保证最后 JSON/ZIP。
测试前后必须 clean fixed source；fix/fmt 实际后像、原日志、JUnit、完整 patch 和最后 binary hash 保留。后像限制 Agentd src/*.rs，但不是自动语义认可。
postprocessed_content_tested=false 始终保留；Clippy 行为变化须 ROOT 另审真实 diff 与后续测试策略。本工程门不证明长期训练全成本、自然任务收益、全局 NDU 最优或新的 owner 授权。
V1/V2 永久只读恢复、V3 held/显式 resume/roll、unknown 原成本与旧错误保全的边界未由门修改。
本人没有 AST/import、编译、测试、fix/fmt、模型、H、触发或 ref 写入；源码只能在 ROOT 审查后形成新的唯一正常工程事件。
