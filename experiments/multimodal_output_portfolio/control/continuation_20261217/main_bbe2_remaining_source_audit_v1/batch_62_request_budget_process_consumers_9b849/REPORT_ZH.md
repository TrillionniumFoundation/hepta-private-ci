# B62 完整静态源码审计报告

## 结论与范围

50 件固定原文已全文阅读：708,110 字节、19,224 行。177 个有效显示范围覆盖每一源行恰一次；3 个原截断事件保持零信用，新身份补读已完整覆盖。本批没有新增已确认生产缺陷。实质结果是核准 F60 的真实正文预算 consumer，并具体定位产品请求/预算/进程/恢复接口与研究数值模型之间的接线边界。

固定提交 `9b849ab60cb26677831b3fcac409317093e9585e`、根树 `87bc796d1993c52fb13ebd1a45edd7b0cc446af2`。初始正式2993+B61待验的历史不变；封存期间 ROOT 已接受 B61，正常回执 `e790eb4cca6a32a56cc4ef7930ad8f6c086e78fb` 全文取回。最终正式前置3043，本批50待验，候选3093/12636，余9543。原217分类未决保留；不自动转移到DD25/current main。

## 实际发现

**F60 的单位由原集成断言支持。** 原 core/tests/suite/agents_md.rs，blob `297bc1d60f54505633cc209e62f9807fd301b9cd`，1003–1068以7个正文字节跨两环境保留 ABCDE 和 VW；标题/包装在正文预算外。1194–1226的 invalid UTF-8 是 global case，未覆盖 project cap 的 lossy 扩张。新增补充确认 F60 原范围，不改变其三后像、旧测试、cap 或分隔，也不算新增缺陷。

**控制面目录和状态不能替代数值计算。** catalog_processor.rs（`1a20b3518751a9f24c1af3099ab24cd635cdc948`）是模型/技能元数据；plugins/search.rs（`842d80b377e3e1a102ec04c262f34b74eafd1976`）257–270返回disabled发现结果；initialize_processor.rs（`442b71f335ac83c2ecd698aea0f11a74fdc4a495`）初始化协议。这些是真实产品功能，但不是本地 encoder/forward/NDU。

**预算已有真实消费者，仍需单位适配。** token_budget.rs（`7f15e858bc5b7ad91256b973ca13cb20a561dbf4`）覆盖窗口预算/换模/摘要与治理；rollout_budget.rs（`d9fc921348a71b85e918e9ca25e9815a75ae1b17`）覆盖共享子代理usage、exhaustion、compact不额外重试、rollback不退费。未来四输出资源策略应显式消费适配后的单位，不把这些预算直接称作NDU最优选择。

**图像与恢复边界可定位。** truncation.rs（`974f59b9ffe1f5914da27035af41238483040661`）456–579保留结构化input_image；extension_sandbox.rs（`b6d99659c1164168ed2c6c20f3edccb50d600511`）合法授权后调用外部图像服务。resume.rs（`dcd9af433d7a67a1ed180cca85f45aa039aae246`）恢复会话历史；prompt_cache_key.rs（`5e258a936f542c5342612c11bf76d4471472f390`）处理session/cache键。这些不证明基础encoder和数值checkpoint已接入。

**进程责任窗口仅列待补查。** process_exec_processor.rs（`9057e25e482dda7fbc56df77ffd96c2c00854754`）295–360依次map登记、await spawn、显式Err移除、await响应、后台owner。尚未完成 caller取消与PTY Drop 合同，所以没有生产缺陷结论或postimage。连接关闭发Kill、移除map并不单独证明OS终止。详细证据及下一步见FOLLOWUPS。

## 测试证据不外推

所有 test 源只作静态阅读，实际执行为零。cli_stream.rs（`6c533ebf9ac609531a02dd7eb224f51a9a3d53a0`）依赖真实跨crate codex可执行文件；exec.rs（`355711e34516b4ce586dece4143f4bed27e4766c`）是macOS条件测试。没有重跑ROOT既有构建/gate。

stream_error_allows_next_turn.rs（`39d80bbddd8e63a04dae37adf3c5ead90dea13ad`）注释retry0而真实1/1，仅是文档跟进。resume_warning.rs（`a02519282260ed9d6bdd05e09f0eb8b16cf7db9e`）末尾sleep不是shutdown回执。current_time_reminder.rs（`03d06b90db7fc295c396f69fd9fa7ac779a77947`）的fake provider记录十二小时sleep后立即返回，不能作为十二小时真实运行。未改测试门/deadline/retry，旧失败/UNKNOWN全部保留。

## 可重建交付

SEMANTIC_NOTES逐文件记录；GOAL_INTEGRATION给输入→初值→四输出forward→递归NDU→训练/冷加载→HIA接口的实际/缺失映射，并保留研究已四输出joint mean/min、max2 refine的既有事实。COVERAGE_DELTA只新增50和前继引用，不复制几MB旧coverage。METADATA_RESULT仅为字节/范围/集合核验，不是Rust、科学或ROOT接收。

NEXT_SCOPE固定50件/720249B，补PTY/ProcessHandle和exec-server accepted/recovery/session消费者。F61错误传播修复另包准备。所有原源码不改，H/project/test/science/ref/tree/commit/本地文件写入均为零。
