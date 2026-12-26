# Native26 实际入口独立源码审阅

## 结论与范围

对交付索引 `597a6ac073aef211d68332abad2b64ea3060d5d1` 所列 Native26 入口进行限定独审，**未发现新的确定正常路径阻断**。这不是实际编译或测试通过结论。原 unit29 与 CLI6 的五项 actual 槽仍全部为 null，AUTH.approved=false，REQUESTS.dispatchable=false；本审不填写这些槽。

本轮只用 Git 全文读取、会话 JavaScript 的 UTF-8 SHA256 / JSON 接合 / 字面差分重构和源码语义审阅；未调用 H、HIA、宿主文件、Python parser/import/AST、Cargo 或任何候选测试，未改 ref 或候选源。36 个不同 Git 对象合计 522401 B 首末全文取回并核同。20 个新 payload 为 318415 B；本轮还读取其 MANIFEST、两份交付索引、8 份父资料、3 个原 I/O 支持源和两份真实 Cargo/lib 父源码。原 8 Rust 核心从完整 SOURCE_CANDIDATES 中逐件验 pin；只复核接入与测试名，不重复先前数学核心独审。

完整定位见 READ_IDENTITIES.json；精确重构与接合结果见 STATIC_CHECKS.json。候选 MANIFEST 的准确文件名是 MANIFEST.json，blob 为 `8b13c2022d48dfab0f54ad0aa7f37a292dcb4e3c`。

## 1. 三份父适配与原字节

| 目标 | 固定父 blob | 目标 blob | 精确差分 |
|---|---|---|---|
| run_native26.py | 79020a025a497ab76dadcb2b3b6afbef03438b91 | 9327649ad8f8d252cf4eb6709390433a4ae46cb4 | 13 hunks，+252/−198 |
| native26_install.py | 98ddcc0966f92df2e4e67c1de5c0535d5c65f8b5 | 9499c4b8bc6560e448526f0bd4fcf6a6d753227c | 3 hunks，+98/−92 |
| native26_tests.py | e2cef4b32a8396d9b6344cefdf79a50eef8f8e25 | 558db6025187ae9b69d8517fa6ec1ba75fd8183f | 3 hunks，+130/−267 |

独立正向、反向零模糊重构均与完整原文相等，共 19 hunks、+480/−557。十个共同函数的函数体原字节不变；这里“函数体”排除函数之间的空白分隔行，不声称整个相邻源码区间未变。自 IO_before_result 起的 RESULT / 输出库存 / MANIFEST / 最晚失败尾部与父入口逐字相同。

原 Owner 是 source_v5 的 `add9c9520cfbf54fa8cacab0e5a03dda94cb9120`（11465 B），不是旧 v16 的 10535 B Owner。新入口先将 SOURCE、PARENT_SOURCE、OLD_SOURCE 加入搜索路径，再导入原 worker_checks；run_native26.py 488–503 核实际模块路径及 checks.run is loaded["owned_command"].run，因而原检查器确实调用这个固定 v5 Owner。旧 v16 Owner 只作为固定外部来源被读取，不替代执行 Owner。

## 2. 父 unit29 / CLI6 必须是真实成功

关键代码是 run_native26.py 317–407 的 admit_native35，以及 447–455 的 evidence：

- unit29 必须具备 RESULT、完整 SOURCE_TREE、H 三槽；CLI6 必须具备 RESULT、H 两槽。null 不可过 closed_h / evidence。
- H 槽是由 Root 事先核实并固定的终态摘要：exit0、complete、durable、terminal、双 EOF 及 job/digest。入口不自行查询作业，也不把这份摘要声称为另一个独立宿主观察。
- 两份完整 RESULT 必须匹配固定 v5 SOURCE_FREEZE，首末 source/input 相等，原失败身份保留；unit29 的 29 项、9 个 Owner 命令和 CLI6 的 6 项、4 个命令逐组、逐完整测试名核验。
- 原全部命令须 expected_exit=0，receipt 已 start / wait / ECHILD / group-absent、双 EOF、cleanup=null 并成功。CLI6 还须原真实 CLI 二进制首末 pin 相同、固定 AppServer/CLI 测试标记为真，而不是只读版本。
- CLI RESULT 的 unit29_parent 必须与新 AUTH 的 unit29 三槽完整相同。父 run_native35.py 475–506 确实按此 schema 保存它；不是从摘要推测字段名。
- 两阶段使用同一完整树清单、同三份默认 Cargo lib-test 产物。四个完整 compiler snapshots 被实际读取并与固定完整 profile 相等；两遍 2268 个 cache 文件的 pins 和 343508292 B 合计均核。
- parent source/所有 external pin 的存在及相等逐项检查，不能用少数字段相等替代父来源闭合。

这些是源码中真实存在的准入门；本审没有读取尚未产生的成功父结果，更没有为其预写通过。最新运行状态由 Root 单独处理。

## 3. source-map 和 feature 的接合

SOURCE_TARGET_MAP 仅有 10 个固定目标：8 个新 Rust 文件，加原 Cargo.toml、src/lib.rs 两个 hook 目标。八个原 Rust payload 为 73518 B；十个完整候选为 86117 B。两份真实父 hook 为 11605 B，净树增量 74512 B。

native26_install.py 78–153 先核完整父树 10494 文件 / 110737433 B，再读实际两个 hook 父文件并以严格坐标和原文重构三个插入 hunk；通过后才建立备份和落源。Cargo 一个 hunk +4 行，lib 两个 hunk共 +35 行，全部 −0；独立用 ORIGINAL_HOOKS.patch 正反重构，以及用 map 内 before/after 段重构，结果都等于原固定候选。新树是 10502 文件 / 110811945 B，完整读回；其余文件、锁文件、workspace profile、已有 audio 附着均受全树门约束。

Cargo 只新增空依赖 feature `finite-recursive-v1 = []`，没有 default feature 开启、没有新依赖或 lock 修改。lib 的模块与导出均显式 cfg(feature)。有限核的 tests 模块由 cfg(test) 和明确 path 附着。26 个 #[test] 方法的文字全名，与原 TEST_PLAN、执行计划、测试 helper 的 NAMES 四方逐个相同；包括 F1 修订后的 p06，未挪用旧未修核心。

安装保留每个 attempted target、已验证 writes 和两个原 hook 备份；部分写入失败不会自动重放或回滚。其 rename 前 pin 检查不是 POSIX 原子条件替换，此既有边界不被提升为无并发写入证明。源码 whole-tree 首末门与部分状态是实际判定证据。

## 4. 真正的 compile / list / run26

run_native26.py 543–598 的正常路径只有三个原 Owner 命令：

1. 一次固定 Cargo：test --locked --offline -p codex-hepta-ndu --lib --no-run --features finite-recursive-v1 --profile ci-test --target x86_64-unknown-linux-gnu -j 1 --message-format=json。
2. 从本次 Cargo compiler-artifact 的 executable 取实际二进制，对 finite_recursive::tests:: 做 --list。
3. 同一个二进制、同一个前缀，--test-threads=1 --color never --format pretty 实跑。

native26_tests.py 43–86 验唯一成功 build-finished、唯一匹配 lib-test、manifest/src/kind/profile、features 精确等于 [finite-recursive-v1]，真实路径必须在原 target 的指定 ci-test/deps 中，且全量读 pin / 九字段 metadata。run_native26.py 584–586 再排除三个默认产物路径。

list 必须得到精确 26 个全名和唯一 “26 tests, 0 benchmarks”，stderr 为空。run 必须实际出现 26 个唯一固定测试名、全部 ok、唯一 running 26 与 26 passed / 0 failed / 0 ignored / 0 measured 的总结。原测试被过滤的数量只观察，不预填。空过滤、重复名、未知名、缺名、ignored 都不能被计为成功。

原 TEST_PLAN 中 compile/discovery/run 是通用模板（含原 terse/nocapture 示例）；本包固定执行命令由 EXECUTION_PLAN 和新 helper 明确具体化。原 26 名称与参数/数值 profile 未改变，不能将两个模板 argv 字面不同误报为测试集扩大。

默认三产物在父实际阶段之间要求完整 pin 相同；在本次 Native26 内还要新取九字段 metadata，并于结束再次全文读取、比较 bytes/pin/metadata。父结果本身没有保存这份新九字段快照，因此不声称做了跨所有历史运行的 inode 不变证明。特征产物自身经历选择、测试前、测试 finally、外层结束四遍完整核验。

## 5. I/O、时间、磁盘与失败

复用 byte_inputs.py 的预留读取 / 累计写入 / full-stamp 门和 worker_checks.command 的 Owner stdout 独立预留。新入口的 caps、AUTH、BUDGET、请求模板逐项相等：

- H 1800 s，work 1680 s，final 1760 s；Cargo 1500 s，list 10 s，run 60 s；内存 8 GiB、CPU 200%。
- 普通读 8 GiB / 200000 calls，写与完整输出各 1 GiB；JSON 元数据总 8 MiB，文件最多 256。bootstrap 32 reads / 2 MiB。
- 固定 24 external 每遍 16037836 B；动态 7 件 actual evidence（两 RESULT、完整树、四 compiler snapshots）每件至多 8 MiB并做首末读取。
- 三次全树共 332361323 B；两 compiler pass 共 1275886842 B；两 cache pass 共 687016584 B。
- 默认三产物合计每遍≤1 GiB、两遍；新特征产物每遍≤512 MiB、四遍。三个命令 stdout 额外预留 18874368 B；完整 stdout/stderr/receipt 回读另计，不能把 Owner 内部读当免费。
- 十源落盘 86117 B，双备份 11605 B，正常源写 97722 B；正常固定输出 21 件，计 MANIFEST 后22件，测试残留仍进入完整库存。
- 保留原21根、20 GiB aggregate、12 GiB active，以及当前严格全扫描 A 后 F≥(12 GiB−A)+2 GiB 的准入。共享 meter 的1 s nominal free观察 / 4096次与10 s全扫描 / 600次帽原字节不变。

大块读取上界可核加和为 6758622597 B，距 8 GiB 尚有 1831311995 B；这不是所有分支最坏总 I/O 完成证明，剩余源、日志反读、RESULT库存、/proc及错误路径仍由同一实际累计帽决定。没有从源码推出实际磁盘足够、编译时间足够、全8MiB元数据必然成功，也没有新增放宽门。物理 Cargo/rustc 的全部内部 I/O 不等于 Python 的读写账；仍受既有 H/cgroup/Owner/磁盘门。

父 native35_proc 的两次观察继续保留 cwd 权限未知、非原子采样和 proves_no_retained_root_writer=false；不把 known unit absent 当全宿主互斥。新入口仅加两个已接受父 H unit 与指定三个输出根，未改扫描器。

## 6. 首错与晚期失败判定

正常异常在 phase 和 first_error 保存；close_check 不覆盖已有首错，记录后续 artifact/tree/cache/compiler/source/disk/cleanup 错误。测试命令失败时保存实际 item/receipt/日志，并在原 stdout pin 存在时有限地回读和观察已产生的测试前缀，不把未跑项目计通过。

RESULT 是深度 JSON snapshot，随后全文逐字读回；完整 OUTPUT 库存及 MANIFEST 再验预算和 pin，最后再做严格磁盘核。如果这一最晚阶段失败，进程输出失败并退出1；FINALIZATION_FAILED.json 仅在仍可写时尽力保留。磁盘/写入预算耗尽时该额外文件不保证存在。**已先写 RESULT 的 passed=true 不能单独覆盖后续 exit1 或失败尾部**，未来验收必须接完整 H 终态、双流和全部尾部事实。

## 本审界限

- 不重复旧 Rust26 数学源码证明，不声称现在已编译、链接或跑过26。
- 不重读旧多 MB历史实际报告；核它们固定 pins 和本入口消费语义，完整当前父实际授权由 Root 收口。
- 读取的 readonly Git 末次批次曾因本审记录字段 blob/blob_sha 命名不同而出现审计工具取址错误，随后用已有准确 blob_sha 归一并完成全部36件首末 pin 核同。该工具错误不是候选运行，也未影响或改写候选。
- 没有发现需修改本次冻结源码的确定问题；五 actual 空槽和完整父准入继续有效。若真实运行出现不同结果，应保留原件并另立实际诊断，不能将本报告当作预先通过。

拟审计目录：research/ndu_completion_20261219/general_recursive_ndu_finite_control_20261222/native_successor_execution_independent_review_v1/。这里只创建不可变 blob，正常 ref 发布由 Root 完成。
