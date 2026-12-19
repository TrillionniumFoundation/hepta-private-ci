# 微批失败观察：whole worker-host 工程门 V1
状态：固定实际产品源的静态准备。ROOT 唯一发布新正常 push 事件；此包没有执行候选、Rust 或 CI。

## 1. 固定实际源与格式化范围
source=c911cf56783ae461e2ec4093f47adedd97829958；tree=586e42cf07337bc51c2e6673ab13a70e61a28ea2。
format-base=9d0250c8af9915117496c477f81f51f38988fd38，是该实际应用的直接父提交；正常 compare 为 ahead1/behind0、完整13路径。
其中只有 neuron_microbatch.rs、neuron_microbatch_observation.rs、neuron_microbatch_tests.rs 三份产品 Rust，其余十份为已审记录。
另一正常 8bb7→c911 compare 返回完整274路径（小于API300文件界），codex-rs 也恰为上述三份；不把实验归档算作产品变更。
父提交作为 fmt 基线，只主张覆盖本次三源及该 crate 内实际 fix 变动；不主张把旧 native-history/Group 或其它产品的历史格式全补完。
本门无新产品修改。旧四 crate 事件 b16de362/run50474887641 固定8bb7，ROOT此前报告queued；本准备未重新查询其状态，也不把它算作 c911 的验证。

## 2. 原始输入与快照容量
保守沿用旧 V2 的327针：325原字不变、两微批源更新、增加观察模块；当前328针共5,106,012B。
四份既存 crate 树仍完整保留：Agentd192/2,829,324B，infer-core23/305,059B，worker-host43/708,292B，intelligence52/672,108B。
合310文件/4,514,783B，另18基础设施/CLI输入；这些保留针不意味着本门测试另外三份crate。
正常完整 codex 树11,585 entries 无截断；1,205 codex子树及根树的原Git tree对象均重新按mode/name/blob字节重哈希。根AGENTS原faa57，完整树无该修改路径的nested AGENTS。
旧325完整内容身份来自此前封存RUN/原件，本次以实际固定树核身份和大小；新三源与八外部基础设施原文fresh取回。这里不冒称重新全文语义审阅325文件。
原384路径上限不变，328针之外56观察槽；dirty/untracked同计。单件8MiB、单snapshot64MiB、成功JUnit8MiB均不变。
原source加六份完全未变snapshot的正文合35,742,084B；日志、JSON、patch、JUnit和工程原件另计。aggregate artifact上限仍null。
旧16MiB总展开接收器不能直接复用；实际归档必须另核中央目录、总字节和成员。finally保留失败XML不受成功JUnit验收界替代。

## 3. 真实CLI、whole测试与必要叶
保留同source/target的 cargo build --locked -p codex-cli --bin codex，完整binary字节身份、实际--version及终末重核。
真实 native_app_server_tests.rs（fdfed42f）514–616 的physical app-server fixture确实优先读取HEPTA_COGNITIVE_TEST_CODEX_EXE，否则cargo_bin("codex")；不能删掉CLI预构建。
继承的CARGO_BIN_EXE_codex、HEPTA_COGNITIVE_TEST_CODEX_EXE及其它原override仍拒绝，构建后两个变量只指向同实际binary；不假造embedded release身份。
原 Linux tests/final_use_process.rs 还调用本crate Cargo登记的test_final_use_issuer；由whole crate正常构建图覆盖，不借另一binary替代。
唯一测试命令为 just test --locked -p codex-hepta-infer-worker-host --success-output immediate。无fixture filter、features、retry或ignored策略变动。
13必要叶=原worker physical fixture1＋原microbatch9＋新增失败观察3；完整模块名、固定binary及实际函数行对应列在RUN。
新增三叶核backend Err保留/无授权重派、拒绝值仍属未验证原返回、metrics写失败保原返回与未ACK提议并保持重开不重派；Unix叶在本Linux runner适用。
JUnit仍沿旧匹配算法：固定完整classname下按函数末段唯一匹配，所有实际XML case无failure/error/skipped方可通过；不改变成宽松后缀类别匹配。
whole总case数null，必要叶数不是whole数。XML外nextest skip须按实际stderr单列，不能称全scope零skip。
旧四crate required中的其它crate条目在这个独立单crate合同中不再宣称覆盖；原四crate事件与失败原件原样保留，没有删改其验收条件。

## 4. 原顺序、失败与后处理
同源CLI成功后 whole test；确认测试前后原source均干净、原pins未变，才执行 just fix -p codex-hepta-infer-worker-host，再执行 just fmt --base 9d0250c8...。
后处理仅该crate src/和tests/下tracked .rs；Cargo/lock、其它crate、工程/文档、untracked均不允许变化。本source/base的受控非Rust输入为空。
三个changed Rust都实际物化且全针，archived Rust恰0；完整13路径与git diff -z精确比对。源码准入、formatter owned分类及实际路径枚举算法不变。
原错误、所有已产生日志/JUnit、前后快照和最终patch全部保留；不删失败测试、不重派旧event、不把静态修复说成实测通过。
postprocessed_content_tested=false始终保留。fix/fmt后的内容由ROOT读实际patch后决定是否需要新的测试，不能自动套用前测结论。
微批新增观察仍仅process-local/raw/unvalidated、DENY_ALL；工程成功也不会使该数据成为耐久成本结算或新的生产权限。

## 5. 完全沿用资源与生命周期
90min job、79min gate、同4500s绝对命令窗；build1800/test1800/fix600/fmt120/short30，命令派发仍受同剩余窗减5秒预留。
TERM/KILL总2秒与group_absent门不变；cleanup未确认不再派下一命令。finally原90秒捕获窗，binary重核、receipt和manifest publication仍受外层79/90分钟控制。
短独占/tmp（mkdtemp ht-、最长24B、私有mode）、CARGO_BUILD_JOBS/NEXTEST_TEST_THREADS/RUST_TEST_THREADS均1；不使用长workspace socket临时路径。
8GiB free disk只是准入观测，不声称物理memory或aggregate CPU硬限额。未增加运行预算，也不保证冷编译与实际whole测试能在窗口内完成。
ubuntu24.04/CPython3.12.16/Rust1.96.0/just1.51.0/nextest0.9.143及所有Actions pins不变；工程fetch64/sourcefetch128保持，实际源距仅1。
新workflow、concurrency、output与RUN事件独立；attempt1保持。ROOT唯一执行/refs；本包不改旧门。

## 6. 可逆性与准备结论
helper408行，从旧beba26以18组精确文本替换派生；workflow114行，以9组替换派生。正反重建精确恢复旧原文。
15个辅助函数（包括snapshot、retention、process cleanup、binary identity与JUnit）正文原字复用；main仅固定身份、scope、计数和两个crate命令替换。
RUN各修改字段、原/新完整身份、source树/compare、资源对账和必要叶源表独立保全，可用纯文本/JSON核回。
初次纯文本WF反向检查因concurrency与artifact新标签重名而报count5≠4；该未发布草稿已保负记录，改为独立concurrency标签后正反检查全同；RUN字段重放首轮还因reader多取一行换行报错，修正提取边界后精确正反恢复。两者均无候选执行。
实际CLI/test/fix/fmt、wall/CPU/RSS、JUnit与artifact均null；无AST/import/编译/测试/H/ref。
