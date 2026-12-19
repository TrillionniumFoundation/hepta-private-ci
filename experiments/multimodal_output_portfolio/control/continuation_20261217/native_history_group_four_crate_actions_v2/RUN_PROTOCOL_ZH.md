# SharedFeature 与 vertical 修复：whole 四 crate 工程门 V2
状态：固定源码准备，未执行；ROOT 唯一正常推送新工程事件。原失败及所有旧事件不改。
## 1. 实际 source 与 format-base
source=8bb7cbbd3a7f6febd787b23226546614663a245c；tree=ababcc866f75f6a965f6c2412b4d185b2755acd3。
format-base 仍 e47f45d15d08381d606d7f10c87109f3b0358979。正常 compare 实得 ahead10/behind0，完整268路径，小于API300文件截断界；9Rust+1Cargo+258其它路径。
保留e47f是因为原native-history/Group七Rust在旧失败门未走fix/fmt；本次再加SharedFeature与vertical_tests两Rust，不能只用最近parent漏掉前七文件。
相对原测试source e096905059ce961ff6c96b56d84f7b17aefd5a56，另一次完整compare实得240路径；codex-rs只有上述两文件变化。未把branch上归档/报告计成产品变更。
SharedFeature原main单文件962147b3d3e517d7ce1fcc8364e313135a03a624已由ROOT于04fd2c6应用；vertical_tests d5dd7470e3689bf252775fcb36abf93d73ae3e9e已于8bb7应用。
旧RouteA、Group核、九科学源、Z源不因本门改写。public Fenced新增variant对仓外穷尽match的兼容风险仍在，本仓四crate测试不覆盖仓外。
## 2. 旧实际失败不改写
run50466428852/job155717516002/event67e13bb020d20175f796afa5e7bdf8af41a12e16已completed/failure。
完整接收DELIVERY8d11f413a76b93ef431406ecb0eb3c289b251f25：1436ZIP成员、24031522展开B、1430manifest、329针、36commands与三327快照独核。
CLI build exit0，whole test exit100；JUnit687=685成功+2失败、XML skip0；nextest另7skip，原日志没有七个确切名，不编造。fix/fmt not_started，所有源快照不变且final patch空。
两失败均vertical public fixture单轴权重1/2被NDU完整权重门拒绝。新fixture改有效权重ONE，新增ZERO/half重新绑定Objective后仍精确拒绝回归；生产scalarization门未降低。
本次不能将旧685成功或main测试嫁接为8bb7已通过，也不从静态修复预测新whole数。
## 3. 固定输入与容量
完整四crate树：Agentd192文件/2829324B，infer-core23/305059B，worker-host42/693274B，intelligence52/672108B。
合309文件/4499765B，另18原基础设施/CLI文件，仍327针；新总5090994B。旧325针原字保留，恰2针更新，无新增遗漏文件。
新source非截断codex递归树、root树重哈希；327路径逐树身份/大小对应。旧327全文来自实际ZIP的source原件，另两新全文正常fetch计算SHA/Git；不把身份广度称全仓语义全文。
workspace/.cargo/docs/scripts仍完整checkout，Git全source tree保留。327针不是完整传递编译依赖或工具链闭包。
路径限额384沿旧批准不增加，327针之外57观察槽。单件8MiB/单snapshot64MiB/JUnit成功验收8MiB保持。
初始原source加六份未变snapshot正文为35636958B；日志/JSON/patch/JUnit/engineering另计，aggregate ZIP cap仍null。
不得沿用旧16MiB展开接收器；后续接收按实际中央目录/成员/字节另固定。JUnit成功cap不覆盖finally原失败XML保留。
## 4. 同源CLI与whole四crate
正常cargo build --locked -p codex-cli --bin codex先行，同source/target实构建，完整binary SHA/Git与--version及终末重核保持。
实际Agentd/worker fixture确用该CLI；继承CARGO_BIN_EXE_codex或HEPTA_COGNITIVE_TEST_CODEX_EXE等override仍拒绝，构建后同时绑定同一真实binary。
一次just test --locked -p codex-hepta-infer-core -p codex-hepta-infer-worker-host -p codex-hepta-agentd -p codex-hepta-intelligence --success-output immediate。
无fixture/test filter，无features/retry/ignored策略变化。whole用例总数null，按原完整JUnit与nextest日志分层观察。
## 5. 39 required 与精确binary更正
保原33叶语义；历史独立binary只把错误键native_terminal_capture_durable_history改成实际codex-hepta-agentd::native_terminal_capture_durable_history。
该叶cold_history_preserves_outcome_ack_without_claiming_relation_admission在旧XML实际成功；键错未导致旧exit100，因为test先失败。新门保持完整classname精确比较，不加后缀或通配放宽。
另加SharedFeature三叶：late_producer_cannot_reinsert_a_revoked_epoch、late_producer_cannot_rollback_a_generation_fence、exhausted_fence_capacity_seals_future_cache_access。
另加vertical原两失败叶及新vertical_rejects_incomplete_scalarization_before_unique_pareto_recommendation，完整binary/模块/fn/source映射在RUN。
39=27Agentd单元+5infer-core+1worker+5intelligence+1独立Agentd history。每个required在完整XML固定binary下唯一叶命中，全部XML均无failure/error/skipped才通过。
此XML条件不把XML外skip称运行。原7skip只作历史事实；新skip数须另收stderr。required数不是whole数。
## 6. 后处理与边界
whole test成功并确认source worktree干净后，同四cratejust fix，再just fmt --base e47f；不追加后测。
后处理只允许四crate src/及tests/下tracked .rs；不允许Cargo/lock/其它crate/工程源/文档或untracked变化。原Cargo只作为source/base精确受控输入。
9个changed Rust全部materialized并固定pin，archived Rust恰0；完整268路径仍需与实际git diff -z全等。原owned分类和formatter实际枚举不放宽。
失败时保原命令/已有快照/错误，不能删除失败测试或省略fix。postprocessed_content_tested=false始终保留，任何fix/fmt后像另由ROOT审阅。
## 7. 原资源和生命周期
90min job/79min gate step不变；同4500s绝对命令窗，build1800/test1800/fix600/fmt120/short30。每次派发受同剩余窗约束。
每命令独立进程组，TERM/KILL总2秒，原5秒预留保持；group_absent不明不再派后续命令。
finally原90秒捕获窗、最后binary重核、receipt/manifest publication保持；外层79min与job90min仍约束实际收尾，不把命令和当无限外层预算。
短独占/tmp、最长24字节、private mode保留；三并行度变量均1。8GiB free space为观测，不声称硬内存或aggregate CPU限额。
工具ubuntu24.04/CPython3.12.16/Rust1.96.0/just1.51.0/nextest0.9.143与Actions原pins不动；工程fetch64、sourcefetch128沿旧，足以覆盖本次已观察ahead10。
全新V2 workflow/concurrency/output与RUN事件，attempt1不改；不取消或rerun旧事件。
## 8. 机械差分与验收范围
helper443行，原437增加六required行；14处精确文本替换。workflow114行，5处精确替换。生命周期、命令、snapshot、JUnit匹配函数正文原字不变。
RUN保原327路径，只更新两身份及source/tree/距离/完整diff/required与旧失败依据；schema/新工程身份级联单独列明。
自身初次数据核误用JSON.stringify比较不同对象键序的失败保留；修正为三命名身份字段比较，未运行候选。
SOURCE_BINDING/STATIC_CHECKS仅文本、哈希、tree与已保存JSON核。0 AST/import/编译/test/fmt/H/ref；实际wall/CPU/RSS/新JUnit/archive均null，只有后续正常工程原件可证明。
