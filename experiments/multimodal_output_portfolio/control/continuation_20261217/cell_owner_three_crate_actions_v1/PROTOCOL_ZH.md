# Cell owner：固定源 Neuron / NDU / Agentd 三个完整 crate 的一次工程门

状态：只准备静态候选及固定输入；未 AST、import、编译、测试、fix、fmt 或触发。ROOT 独立审查后决定唯一新 push。

## 1. 唯一产品身份和格式化基线

source=645aa9e4724c38eda9284b0ce0ed22b5d16152ff，tree=52291311fcac6799fb66983468d6cd070b746f33。
base=856d7e28dbc5bc5a542535f05688f4f2808e360e；正常 Git compare 证明 ahead66/behind0、merge-base=base。旧 source checkout fetch-depth64 已不足本次祖先距离，唯一源码检出深度改为128；engineering checkout仍64。compare的files列表为300项，不能用作完整路径证据。
作者对固定两棵 Git 树逐级读取未截断目录、按相同 subtree SHA 跳过无变化内容，得到2022个不同叶路径；这是完整身份比较，不是2022件语义审计。本轮重核旧268树原件并正常新读59树，全部Git tree SHA相等；旧1687路径全保留，新增335项。5fb→645完整差为340路径，其中恰六份Rust。
base 取 Stage1 的真实父提交，覆盖尚未由后像测试证明的早期 Agentd、V3、F32 stem、F32 Cell、as_str 编译修复、既有双错误修复、5fb fixture修复与本次数值carry；只取00da或7b34会漏掉更早 Agentd 格式输入。
完整变化中69项为 Rust：51项在真实 codex-rs 工作区，18项为 experiments 下的原源码/实际后像归档。全部69项和完整2022路径集合均绑定在 RUN，运行时重新保存并严格比对全树 NUL diff；原18归档逐字段保持。
18项归档逐项固定实际 Git blob和mode；原稀疏检出不含 experiments，门在准入及每个 snapshot 检查这些路径不存在且非符号链接，另用原 source 的 ls-tree 核mode/type/blob。
实际 scripts/format.py 的 changed_paths 仅纳入存在的文件或已删除格式配置；本源没有格式配置变化。因此 just fmt --base 仍按真实工作区输入运行，不会把归档副本当产品源码。
这项归档识别不删除全树差异，不改 formatter，不放宽其它新增 formatter owner 门；任一意外物化归档或未声明 owned 路径均拒绝。
产品 checkout 必须等于固定 source/tree，工程 checkout 必须等于独立 GITHUB_SHA；两者不可混用。旧各门的成功、失败、queued 与后处理未测范围原样保留。

## 2. 完整输入与正常工具链

保留原 .cargo、完整 codex-rs workspace、全部 docs、scripts 和根 AGENTS/justfile，不制作裁剪 workspace，不改 Cargo.lock、feature、cfg、nextest profile 或测试选择。
280重点输入共6,153,854 B，保留旧275路径，并加入五份实际carry源码的固定输入。原320路径/64MiB每快照上限不变。
相对旧5fb门，274项Git blob/长度/SHA256逐字段原样保留，只更新lib.rs。旧275表未包含三个既有intelligence_product/stage-runner/tests文件，因此除两份新numeric模块外必须另补这三个实变输入；不能只加两针冒称全部carry源已固定。六份Rust本轮按645完整取回与已审源逐字一致，全部280项按本次实际Git树核映射。
这些固定输入不是完整编译依赖的语义审计；运行仍保存原工作区完整 ls-tree inventory，并用普通 Cargo 解析原锁定依赖。
51个实际变化 Rust 全在280表中。编译期 module_catalog.rs 与 docs/modules/MODULES.json 两针及完整 docs 检出保留，避免已发生的 include_str! 缺输入。
根 AGENTS.md=faa57cc0db48123e1011f1eb47692cd3bbbcfc3a 保持原针；完整 base→source 树差异没有 AGENTS 改动，沿用已核相关嵌套404范围。
Ubuntu24.04/x86_64，CPython3.12.16、Rust1.96.0含clippy/rustfmt、just1.51.0、cargo-nextest0.9.143；四个 action 完整SHA沿原已审90分钟门。
复用原workflow及RUN路径，以一次新push事件触发；原concurrency及cancel-in-progress=false、仓库、研究分支、push、attempt=1门逐字保持。新事件不重跑旧run，只有ROOT应用/触发，不取消或修改旧事件。

## 3. 四阶段与完整原始返回

先在固定 source/新target执行 cargo build --locked -p codex-cli --bin codex；对实际产物完整核SHA/Git、记录版本，再把同源路径传给 CARGO_BIN_EXE_codex。
Agentd旧真实测试依赖该CLI，故保留真实预构建；不伪造另一二进制、release身份或继承runfiles。构建、测试和后处理共用同一4500秒窗口。
随后一次 just test --locked -p codex-hepta-neuron -p codex-hepta-ndu -p codex-hepta-agentd --success-output immediate。
选择三个完整crate及它们原有所有test targets，不过滤必要叶、不跳过旧失败，不把依赖正常编译说成另一个crate的unit suite已运行。
然后 required just fix -p codex-hepta-neuron -p codex-hepta-ndu -p codex-hepta-agentd，再 just fmt --base 856d7e28dbc5bc5a542535f05688f4f2808e360e。
fix 原recipe为 cargo clippy --fix --tests --allow-dirty；其编译test不等于再次运行test程序。fmt/fix后不重跑测试并混用原source结果。
fix普通非零也先留真实变化并允许fmt，最终gate=false；timeout或进程组清理不确定时停止后续命令。
每条命令的原argv/cwd/stdout/stderr、真实退出码、timeout、pid/pgid及清理事实均保留；未启动的阶段与实际失败严格区分。

## 4. 必要叶与全部 JUnit

固定45个必要叶：旧5fb的42叶逐字保留，再加三项carry回归；RUN逐条给真实测试源和blob。旧42含原Agentd23、真实Fleet重开1、NDU2、F32stem7、F32Cell5、双错误2、lost-ACK扩展2。新三叶为prepared_numeric_facts_do_not_admit_a_run、admitted_result_retains_original_utility_checkpoint_and_calibration_requirement、mismatched_numeric_predecessor_still_fails_before_admission。
Agentd23包含真实owner→fit→publication→load/use、process-memory、store/config/capacity/prompt/V3，全部保留。NDU两原名字逐字保留。
Neuron新增范围包括实际Q24输入和owner同输入/只读恢复、时钟/字节范围拒绝、双返回及缺queue重开、batch完整Arc原结果保全；不从这些fixture推四模态端到端。
按 codex-hepta-agentd / codex-hepta-ndu / codex-hepta-neuron 的实际 classname 与唯一leaf同时匹配，保留原name/classname/time等全部属性，三unit binary必须各有结果。
保留全部其它unit/integration binary，不只保存45叶。实际总case数预先为null；不得借旧153、136、236、391或814填本门数量。
原XML位于source/codex-rs/target/nextest/local/junit.xml，与独立CARGO_TARGET_DIR无关；启动前必须不存在，之后保存完整原XML。
全部XML testcase不得含failure/error/skipped；完整nextest stdout/stderr另用于审查XML未列的ignored/skip与自动retry。没有出现在XML的ignored helper不因此被称已执行。
retry/profile原样；最终JUnit通过不代表每次自动attempt都通过。实际接收须分别报告平台步骤、命令、完整XML和nextest汇总。

## 5. 90分钟预算与进程生命周期

job90分钟、gate step79分钟、helper共用绝对command window4500秒，沿旧90分钟门不增。CLI build1800、test1800、fix600、fmt120、短命令30秒。
每次wait取单项上限和共同剩余窗口的较小者，并留5秒；TERM/KILL属主进程组清理至多2秒，任何残留或不确定结果阻断下一条。
四主命令名义合计4320秒，不能分别重新开始总窗口；三crate是否能在1800秒test内结束只能由真实回执判断，不能预先保证。
finally另有90秒source/binary捕获窗口。4500+90=4590小于真实step4740；剩余150秒不是全部Python/hash/fsync/JSON耗时已被证明的上界。
没有新增Python全进程alarm或物理memory/aggregate-CPU限额；真正79/90分钟外层覆盖实际收尾，硬取消仍可能只留前缀而无最终receipt/ZIP。
CARGO_BUILD_JOBS、NEXTEST_TEST_THREADS、RUST_TEST_THREADS均1。TMPDIR仍正常mkdtemp(/tmp,ht-)短私有目录，长度≤24B、属主/mode核验；保留路径但不归档测试临时内容。
所有预算、清理、真实binary绑定和工具安装方式不因本次固定源更新而放宽。

## 6. 原快照容量和完整原件接收边界

本次保持原三crate门每snapshot最多320路径；更早Agentd160和Neuron224上限只作历史记录，280输入不要求本次新增容量。单源文件8MiB、每snapshot源码合计64MiB、JUnit8MiB验收门保持原值；旧finally可保留超出该XML门的完整失败原件，不能把它称所有失败收件的硬字节上限。
构建前、测试前、测试后、fix后、fmt后、finally六份实际源码快照及最初280原件全部保留，包含完整binary patch和NUL状态。
每次names是固定针、所有tracked dirty及untracked的并集；删除保before与null after，新tracked脏路径先从HEAD取原件。归档异常也先留差分/status及有界快照再拒绝。
仅280输入的原件加六份完全不变快照就有43,076,978 B，尚不含日志、RUN、XML、patch和外层metadata。因此旧16MiB接收器不兼容，绝不能静默复用。
本helper沿原流程没有全artifact字节硬上限；不虚称320路径或64MiB单快照限制能界定所有日志/patch/归档总量。新原ZIP的压缩大小、成员数与总解包量必须按平台实际metadata另冻结接收预算。
不删除/截断失败日志来满足旧reader；若后续数据receiver容量不足，保留原ZIP与失败历史，再由ROOT审实际有界纯数据接收方案。
原320路径cap与全部字节上限保持，不增加编译/test/fix/fmt窗口、并发数或物理资源声明。
允许后处理变化仅三个选定crate的src/*.rs，禁止untracked、其它crate/Cargo/profile/工程源改动；raw差分一律保留并由ROOT单独审，不自动应用。
base范围另有6项infer/ledger已采用实际后像的源码，本轮仍完整固定和保留；它们若再被formatter改变，门拒绝范围并保留差分，不能把其它crate改动静默准入。
postprocessed_content_tested永久false；Clippy若有实质行为变化，ROOT需按真实差分另定新固定源测试，不把测试前通过覆盖后像。

## 7. 精确验收及产品边界

成功须真实CLI构建和前后产物身份、三个whole suites、所有报告case及45叶、测试后clean固定源、fix/fmt零退出、完整final snapshot和允许范围全部成立。
manifest不含自身、work/cache及外层workflow metadata；接收必须全ZIP CRC、逐member身份、所有manifest项与外层原件同时核对，不能凭绿灯代替。
本门不新增producer认证、不填未知费用、不修改DENY_ALL/grants或cfg；原Result保全仅证明control调用返回，raw Ok仍须原验证，未知queue/恢复HOLD和不重派约束保持。
F32数值/20维与Cell新布局不等于全局状态充分性；实际四模态producer、动态NDU与真实自然收益尚未由本门证明。

## 8. 原实际失败与本次最小修复

旧run50426317393/job155588655119/source3a8/event3ab的结果保持失败：JUnit814项中788成功、26失败，nextest另报6个skip而XML skipped为0。
26个failure正文及自动retry均在shared_terminal_runtime_test_support.rs:220的Fixture构造阶段报attach same owner/FleetIo ENOENT；含clock用例，不能把该失败写成已执行clock断言。
旧CLI build实际exit0，test exit100；fix/fmt未启动。ROOT完整原ZIP1231成员/28,048,134B解包证据和原receipt/stderr/JUnit全部保留，不沿旧16MiB接收上限。
修复只在两个测试文件注册真实source Fleet owner后打开其Memory，保持Stopped初值、工作区隔离和原生产/时钟/签名断言；新增真实Fleet重开回归。两Rust合+61/-1，生产逻辑未修改。
旧5fb门run50445407677保持自身source和事件；本包不推断它的最终状态或结果。不能以静态根因判断把旧26项或旧42必要叶当已通过；本次645 whole计数仍为null。
原test_source_unchanged=false保留其原回执值；独立收件的同275针快照/空diff观察另记，不回写旧执行结果。后处理后像未测试的边界永久保留。

## 9. 本次实际数值carry源与新的工程事件

645aa9是ROOT已经提交的独立产品源：六Rust合+261/-7，四既有文件和两新模块均原字绑定。它保留真实NDU EvaluationReceipt与Sparse checkpoint/signal，并在原admission完成后提供私有只读结果；prepare仍不写admission持久状态，不新增模型调用或授权。
三新增fixture覆盖无提前admit、原实际NDU/稀疏结果跨Ready/admit保留、predecessor不一致拒绝；它们目前仅源码候选，须在本门原whole Agentd实际通过且无skip。此前缺pretty_assertions依赖的单import已按ROOT指令删除，未加Cargo依赖。
原utility→pure sparse顺序未变，getter不表示同轮neural→utility反馈；预算仍elapsed门，未知失败成本未补零。真实四模态producer/训练部署共同profile与完整失败账仍需后续独立接线。
本次仅替换同一工程helper/workflow/RUN/合同并由ROOT一次新push；旧5fb/3a8事件及负结果全部保留，不rerun、不取消、不借覆盖。source depth128是覆盖已核66祖先距离的明确调整，原90/79/4500/1800/1800/600/120/90秒与320/64MiB容量不变。
