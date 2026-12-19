# monotone-yz whole-NDU 正常工程门合同 v1

1. 固定实际产品提交为 `f7d7d2317c8745c24d57e3c294e0e71ae20f0935`，root tree `59714cdba9199c303b104b8b0e6c3c04774e9b47`；format/history base 同为唯一实际父提交 `fe66932432d7967e2e50e3b19487f3f2a215a502`。新工程事件 SHA 由 ROOT 发布后观察，不能替换固定 source。
2. 正常 Git commit/compare 已全文接收；ahead=1，完整差分为9路径、3个真实 Rust 路径，另6条为准备/审阅材料。没有其它 crate 的 formatter 输入。
3. 测试整包 `codex-hepta-ndu`，命令为 `just test --locked -p codex-hepta-ndu`。不使用测试名过滤，不跳过新模块，不增加科学/模型运行。
4. 保留原38条必需测试及其顺序，追加 monotone 9条，合47个唯一必需 leaf。每条须在实际完整 JUnit 中恰好一次且没有 failure/error/skipped；全包 just test 的原退出码也必须为0。实际全包测试数待运行，不能由旧177或源码计数预填。
5. 随后仅 `just fix -p codex-hepta-ndu`，再 `just fmt --base fe66932432d7967e2e50e3b19487f3f2a215a502`；不在 fix/fmt 后重跑测试，`postprocessed_content_tested=false` 始终如实保留。
6. 三个明确写许可为 `codex-rs/hepta-ndu/src/{lib.rs,monotone_yz_step_shadow.rs,monotone_yz_step_shadow_tests.rs}`，其初始 Git 原字针在 RUN 中。ARCHIVED_RUST 为空，没有宽松目录授权。
7. 实际 justfile 与 scripts/format.py 已全文读；正常 formatter 的 `--base` 接口确实覆盖这三个路径，不假造显式 paths 参数。修复步骤后有新文件、其它文件变字节或保护行改变均仍拒绝。
8. 原 `protected_lines` 对 DENY_ALL/grants_any/cfg/cfg_attr 的逐行原字比较完全不变。旧仿射门因格式换行而失败的原件/判断保留，不能忽略断言或改判历史通过。
9. 原16个辅助函数全文完全相同；helper 仅版本/源针/路径/数量/错误说明等26个精确替换。workflow 相对旧114行是8组15处替换；其中新增88行的原字日志回收，RUN 为17个完整字段替换。
10. 全部76个实际 source pin 已从正常 Git 读取完整原字并分别核 bytes/SHA256/Git；共1,127,821B，60个 NDU Rust。11个正常树的458 entries 已重建 Git tree hash，与当前 source 一致。
11. 上一条是完整字节覆盖。此工程门不宣称又全文语义审核60个 Rust 文件；新 monotone 数学/类型范围沿已发表709827与ROOT028233，本文审完整 gate、formatter 与依赖身份。
12. 根 AGENTS 原件 faa57 全文已读；相关11树中的祖先没有另一个 AGENTS。全 crate 编译依赖来自完整正常 source checkout，76针只声明明确验证和归档的源集合，不冒称所有 rustc 输入闭包。
13. 原45分钟job、36分钟gate、2040秒command deadline、test1200/fix600/fmt120、short30/cleanup2/final90全不变。build/test thread均1，短私有TMPDIR不变。
14. 原snapshot上限160路径、单文件8MiB、合64MiB不变。原完整JUnit准入上限8MiB不变；初始源加五个未变化快照的字节投影为6,766,926B，不是全artifact上界。
15. 新日志只回收5个实际原件：receipt≤2MiB，manifest/final patch/JUnit/after_fmt patch各≤1MiB，合≤6MiB。完整artifact仍正常upload；日志专用JUnit 1MiB界没有改变原gate的8MiB界。
16. 原字按8192B分块、每块offset/bytes/SHA256/base64，且每文件开头/结尾都有整bytes/SHA256/Git。最多768块；含保守错误字段的ASCII日志投影8,554,354B小于12MiB硬界，index投影96,025B小于256KiB硬界。
17. 日志编码器由已审103 GHA carrier的正常log方式适配，只用标准库；单step1分钟，AS128MiB、CPU20/25秒、alarm45秒、FSIZE256KiB、CORE0。没有H、SSH或operator主机调用。
18. 5原件传输完毕后核 receipt 的source/tree/format_base及false科学/生产权限/后处理测试标记；另核原manifest内四个已传业务原件的完整身份。index中 `transport_verified` 与原receipt `gate_passed` 分列。
19. `all_complete` 只表示5文件原字传输结束；不覆盖随后身份失败，也不改写原gate失败。缺原件/超日志界/身份不合保留已输出prefix并使日志step失败；原gate退出和artifact仍保留。
20. GATE_ORIGINAL_LOG_INDEX.json位于外层输出目录，不加入或重写原gate artifact_manifest。原workflow平台steps/context和正常artifact上传继续执行。
21. 正常 push/attempt=1、contents:read、固定 checkout/setup-python/install/upload action针与工具版本保持。新engineering仅helper/WF/RUN；不给仓库写权限，不触发重试或取消其它运行。
22. 本包没有Rust/AST/编译/测试/模型/H执行，未改产品源码/branch/ref。实际CI结果、全包用例数、后处理patch仍为null，必须之后独立接收完整原件确认。
23. 原被拒绝的纯文本编辑器一次BASE匹配记录保留：未锚定选择器同时匹配HISTORY_BASE，在创建任何候选blob前停止；改为完整换行锚点后正反恢复原字。不是产品运行失败。
24. 归档总量可能超过16MiB；后续接收必须使用真实artifact大小/解包长度准备边界，不能以5个日志原件界代替完整archive验收。
