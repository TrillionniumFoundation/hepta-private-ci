# HIA portfolio Rust80：第二 context 的最小隔离后继

本包是对 5af4b7b50b503d8eb01ead54d92449a39113e863 的最小源码后继。旧五次 retention 已真实完成，旧 context 的 Core 验证因编排总墙时过期而 rejected，完整原件保留；这里没有将它写成通过。只有新 context/candidate/verify/emit/verify 五步待 Root 实际完成。新的 ELF、加载器身份和 Rust80 结果仍为空。本文与候选未执行 Python、Rust、HIA、模型或宿主命令；没有改正常 ref。

## 1. 原有成果与本轮范围

固定 Rust 候选为 efbd7eca8777c6e5f56b6e03155ec7b94a0fc844。其 HIA 源、原 DP、safe adapter、隔离 unsafe loader、四个测试均不改。原 neuron 的 forbid(unsafe_code) 保留。测试中的 unsafe 只在 integration harness 中解析一个固定符号，ABI 是 SysV AMD64 的 (u64,u64,u64,u64,u64)->u64，没有 Rust 引用、模型、预算凭据或 continuation 指针跨越 ABI。

原 portfolio 实际 b39bae672901ccbba7d6d90ac995ca77436e88e1 的三个测试及五个 Owner 已成功。本轮完整读取该 RESULT 与 OUTPUT_MANIFEST，核原 source/profile/lock、完整三个 case 与五条 closed command，再接自己的新阶段。原输出的其余完整原件和 H 运输由 Root 已独立核收；本 runner 不再次读取或执行那些旧 case。原 at_q52 的 80 次 native 调用和后来 618 次 generator FFI 仅是接口先例，均不充当本轮资格。

HIA 只从已核定、同单位的四个有限 DP backup 选择动作。共同偏置、legal mask、R0/R1/E0/E1 的平局次序和拒绝码由原 Rust 候选固定。它不学习 utility，不生成 continuation value，也不替代连续 NDU 求解器。返回码通过原比较后才调用原 owner.step；原 held reservation、失败收费、两个 child 的状态和 paid Emit 都由原 owner 管理。

## 2. 固定树与独立写域

新根为 /home/qian-qi/.cache/ndu-pen-portfolio-hia-282018167c22-v1。

| 域 | 合同 |
|---|---|
| source_v2 | Root 按 map create-only 物化十个固定 UTF-8 payload 与 freeze；runner 仅读。 |
| source_v1/libpen_portfolio_select_v1.so | 原 Rust loader 编译期固定路径。只允许 Root 在该路径尚不存在时写入第二 context 新生成、完整证明且批准的 ELF；不复用旧 ELF、不覆盖任何文件。 |
| transport_v2 | Root 提供 AUTH.json 与 HIA_ACCEPTED.json；runner 仅读。 |
| run_v2 | runner create-only 新建；只在此创建 workspace、vendor、cargo_home、target、tmp 和证据。 |
| 原 portfolio / point / trace / Native35 | 不写、不复制旧 target、不重放旧测试。 |
| 原 24 个 .crate | 原锁 checksum 完整读取，展开到新的私有 vendor；不下载、不改旧 cache。 |

183 个父文件、1,987,197 B，变为 186 个文件、2,021,952 B。五个完整目标共 60,955 B，其中两替换、三新增，净增 34,755 B。原候选 map 的 delta_bytes=60955 是五个全文总量；本包不将它叫作净增。loader 使用原 inline 目标和 6cd73156… 全文字节，不依据旧 source_name 中不存在的 _v2 别名去找文件。

相对本次父 Rust80 包，四个 source bundle、prepare 与 checks 全部原字复用。父包相对 portfolio 的树变化是 183/1987197 到 186/2021952；必须在任何 workspace 写入前完整核定四个 bundle、唯一路径、mode、SHA、完整目录和原 Cargo.lock。原三个 crate、全部 default features、ci-test、offline、locked、-j1 和原依赖集合不变。

## 3. 新 HIA 原件准入

HIA 操作仍由原 HeptaRuntime Owner 单独完成。本 runner 不发 HIA 请求，不运行 h_request_result，也不合成服务器 artifact/context/candidate reference。

异步协议另见 de1474b656f59eb514c73f19c65b018917cb3d15。accepted 只代表收到 original operation；必须沿该 host/job_id 读取 status 和 stdout/stderr 的独立 cursor，保留完整 bytes_hex、双 EOF 与 terminal/durable/complete 证据。tool report 的 report.response.result.build_receipt 才能投影为本地 build.receipt。Core/native 验证分别投影 result.verification_receipt，不能取整份 response。

Root 保留五条已经完成的 retention，再仅调用五条新的 v2 请求，将十份完整 worker report 与精确 typed request 汇成 HIA_ACCEPTED.json。每条同时保存原 operation、Root 明示的 terminal normalization 以及原 report 的 publication/path/pin。AUTH.hia.publication 是包含全部十个文件的最终正常 commit；前五份 report 仍保留原路径、完整字节及 ab190cee0c95786a977a15b23a99777ebe32984a 的首次出处。binding 将它们与固定 plan 中的完整 report、operation、path/pin 逐项相等比较，不能重新 retention 后替换身份。原 status/read 运输由 Root 完整核验并出版；runner 不把 normalization 说成它自行检查过宿主。模板的未来实际字段保持 null。

准入逐项核：

1. 五个原 UTF-8 输入的完整 bytes/SHA，包含原大 u64 工作负载文本；不解析后重写其数字。
2. 所有 request_key、固定 profile/catalog 参数，以及 context/candidate/verification/build 的实际响应链。
3. 完整 Core 的 core_admission 与 behavior_equivalence；必须是同 canonical Core 身份。
4. 完整 final ELF 的 encoding_check 与 lowering_refinement，均 proved，逐项绑定同 candidate/context/base/backend/native artifact/build receipt，保留所有 assumptions 和 unproved obligations。
5. 当前固定 checker/backend/worker/profile 身份。新 final ELF 的 SHA 必须等于 emit 和 native proof 的引用。
6. 新 ELF 是完整普通单链接共享 x86_64 ELF。Root 批准 ELF pin 进入两个环境变量；没有观察自身 hash 后自行授权的回退。
7. ROG 的固定 ld-linux 新完整 pin，以及已接受 compiler profile 内的 libc/libm/libgcc 三完整 pin。本轮全部首末字节和 metadata 核验，加载器 fd 内再核三遍。没有把构建主机 x230 的库身份当 ROG 的身份。

完整新 HIA report 文件上限 1 MiB、ELF 上限 262,144 B、ld-linux 上限 1 MiB。任何缺失、unknown、非 proved、字段/身份不符或超帽，在 prepare/Cargo 前失败。原 proof 明示 execution_authority_granted=false/global_safety_proved=false；真正执行许可来自 Root 的本轮 AUTH，有限资格也不会变成一般安全证明。

### 3.1 明确的第二 context

旧失败完整出版为 cfdfbab5e43bfd94efdf7587527d9d2f63cc41c1。原 operation8 是 x230/1a2b18fab84-d253-2e08b：进程运输完成而 worker response 为 rejected E_HIA_BUDGET，消息为 context total wall budget has expired。旧 300000 ms context、candidate、请求及失败原件均保留，Core proof/native 尚未完成。

本次唯一 HIA 数值变化是 max_total_wall_ms 从 300000 变为 1800000 ms，明确用于原工具链操作之间的编排等待。max_candidates=1、max_memory_bytes="268435456"、max_model_tokens=0、max_native_wall_ms=60000 均原字。五个新 key 固定为 ndu-pen-portfolio-hia-282018167c22-v2-context / -candidate / -verify-core / -emit / -verify-native。第一至第五请求的原 key 与内容不动且不可重派。第六至第十全部使用实际新 context/candidate/receipts 的别名；新的 context 和 candidate ID 不能等于旧失败链。后续 proof 仍严格绑定同一新 context/candidate/base/ELF/build，不允许混接旧 Core proof。

原十槽是消费顺序，不代表十次新调用。新增五次 HIA 操作由 Root 单独调度；本 Rust runner 的 HIA 调用数始终为零。源级历史只读固定事实与完整 pin，未预填新成功。原 worker profile aggregate 保持 697defc1481eceb601c23d14c7f15013dbb2b94fe1cc1a3de75eb44f572ac28d，与具体 component profile 分列。

## 4. 唯一六条原 Owner 命令

| 顺序 | 命令 | 子限额 |
|---|---|---|
| 1 | cargo test --offline --locked -p codex-hepta-neuron --test hcsn_pen_portfolio_hia --no-run --profile ci-test --target x86_64-unknown-linux-gnu -j1 --message-format=json | 420 s；每流 16 MiB |
| 2 | Cargo JSON 确认的同一实际 artifact --list | 10 s；每流 1 MiB |
| 3 | hia_scalar_domain_masks_and_ties --exact --nocapture --test-threads=1 | 30 s；每流 1 MiB |
| 4 | hia_fifteen_coordinate_budget_boundaries --exact --nocapture --test-threads=1 | 同上 |
| 5 | hia_real_two_output_owner_matches_original --exact --nocapture --test-threads=1 | 同上 |
| 6 | hia_rejection_unknown_prefix_and_child_failure --exact --nocapture --test-threads=1 | 同上 |

所有 argv 的完整 cwd、环境和路径在 plan/日志中固定。编译必须且只能得到该 target 的一个成功 Cargo artifact，build-finished=true；artifact 全文大小最多 512 MiB，完整首末身份相同。四个列表名字必须精确，不接受空 filter、遗漏、额外测试、ignored 或 skip。各 --exact 必须是 1 passed / 0 failed / 0 ignored / 3 filtered out，且对应同一名字。

原 Owner 6b52886a069e834bb7a76ec6302da90ab971b423 原字复用。returncode、wait、ECHILD、process_group_absent、双 EOF、receipt 和两流 SHA 等所有门都保留。某个 Rust 断言 ok 但 Owner 不闭合，不能计为一项完整资格。只有完整的 Owner、record、harness 三者通过才递增该 case 的 passed。无 Cargo 重试、无新 key 重放。

## 5. 新记录与费用

预期新 FFI 是 70 + 0 + 9 + 1 = 80。每个精确测试的 raw stdout/stderr/argv/stdin/receipt 全量保留。JSON 可与原 libtest 前缀同一行；parser 仅接受该精确前缀、完整有界 JSON 和指定 schema，不接收额外尾文本。

87 个 JSON 包含 80 条 FFI intent、3 个 native ledger、4 个 case record。完整解析内容只保存一次到 HIA_RECORDS.json（总 262,144 B 帽）；RESULT 只存其 pin、索引和计数，不重复嵌入。intent 的五个整数、顺序和每次 returned tuple 全部与 ledger 相连，Python 另用有限整数比较核 legal-mask/first-max 规则。三个真实 loader 计 open/load/lookup/close，九次完整 ELF fd hash；所有三份 stamp 必须等于本轮外层最初读到的同一完整身份。

原 shared 15 维预算、两原始 PEN 输入、3 次模型加载、26 次 child begin、6 个完成 point、1 个 partial point、12 个付费 head，均保留冻结测试定义。原两个 real portfolio/reference 计算的费用不合并成一次。原神经操作向量和 FFI、DP、比较、复制、Hash、I/O、JSON、加载开销分列；46 Core ops × 80 只是声明的 Core slot，不是实测 CPU 指令或物理价格。

失败 case 包含四种错码、一次返回 callback error、一次 panic 留下的 unresolved prefix，以及一次真实 child 数值失败。它们与实际 FFI 计数分开；synthetic callback 不伪称 native。已解析 intent 立即计入，即使随后缺 ledger 也保留。未返回的 intent 不等于 completed FFI。失败进程可能留下未解析 raw prefix，不能补零。完整关闭的成功 ledger 才能填写相应原生 fd 实际读数；其余 actual 保持 null。

## 6. 有限预算与收尾

外层 H 600 s，work 540 s，final 580 s；内存 8 GiB，CPU 200%。单命令上限之和是 550 s，但每次实际 deadline=min(命令上限,共享 work)，没有额外十秒。原采样式 run_v2 2 GiB 磁盘门、每次完整有界扫描以及首末 strict scan 保持；它不是连续无超调保证。source_v2/transport_v2 及固定 source_v1 ELF 的输入另有全文清单，不允许借此写未声明生成物。

完整受控正常读取保守上界为 3,186,856,473 B，小于原 8 GiB。两个 compiler snapshot 各 727,040,806 B，包含 97 个实际对象、12 个 fixed/manifest 的重复完整读取和 TOOL_PLAN。还计入两个完整输入端点、源树/vendor 三次、512 MiB artifact 两端、全部 Owner 流/receipt/直接返回 stdout、最终 inventory/readback 和新 Rust fd。每个 FFI 进程启动前从同一个 read/call 帽预约 3×(ELF_BYTES+1) 与 32 calls；bootstrap 与原 Owner 直接读的 calls 也预约。正常完整块读取的保守计数为 65,224；短读仍由 200,000 硬门截断。

上述上界针对固定输入、普通正常读取；变更/超大文件或短读不会得到扩大的失败预算。剩余额度不足时保留已写前缀与 first error，H 非零。它不是 Cargo、操作系统 page-in 或动态加载的总物理 I/O 认证。

8 MiB 受控 metadata 的全部预约为 8,255,828 B，保留 132,780 B 余量；Owner 六份各 1 MiB receipt + 64 KiB argv 独立预约。PREPARATION 786,432，两个 compiler snapshot 合计 129,364，记录 262,144，RESULT 131,072，HIA admission/manifest/late failure 各 65,536。输出共正常 37 文件，最多 64 文件/64 MiB。Python 写帽 1 GiB；私有 vendor 的 inflated/member/文件帽与原 prepare 相同。

收尾完整重读 51 个输入角色、compiler、workspace、vendor/config 和 artifact；Python close 错误及 late put/inventory 错误均可令外层失败。RESULT 在最终 MF 之前写出并不是成功证明；Root 必须接受终态 H0、完整 MF 与所有原件，不能只依据一个早先写入的 passed 字段。

## 7. Root 的后续步骤

先完成新 context 的五步和 ELF 取回，将旧五份完整 retention 与新五份报告按 ACTUAL_INPUT_CONTRACT 汇合，填四个新 AUTH.hia 实际槽。原科学程序或机器证据不确定时保留原 key/原件；不得重放旧失败 identity。随后正常发布此 v2 源，批准 AUTH.source_publication/approved，按 map create-only 物化十一源文件、AUTH、HIA_ACCEPTED 和指定原路径的 ELF，共十四文件，全部全文读回。最后只用 REQUEST.root.json 的 v2 唯一 key 启动本隔离资格。

本后继的十个静态 payload 共 2,286,008 B，比父包增加 13,961 B；输入两端额外 27,922 B，正常 read-call 另保守预约 6 次。所有硬帽、51 输入角色、186 文件树、四个测试、80 FFI、六原 Owner、15 维计量不变。新 HIA 五步、Rust 编译、4 case、80 FFI 与物理代价均未填写；新的成功只能来自独立实际链。
