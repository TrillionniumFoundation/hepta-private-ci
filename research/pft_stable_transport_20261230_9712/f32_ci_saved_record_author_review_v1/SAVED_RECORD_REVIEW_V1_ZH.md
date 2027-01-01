# F32 全词表 Cell 适配器：原 CI 作者的保存记录复核

## 结论与作者身份

保存记录支持以下限定结论：固定四份 F32 适配器 Rust 源在真实 codex-hepta-types 类型依赖、实际 Rust 1.100.1 下完成一次隔离编译；九项指定合成接口测试全部通过。七个受管理阶段都报告正常退出、完整 pipe EOF，来源、锁文件、阶段快照、依赖日志和测试记录互相一致。

我是原 CI 源码作者。本报告是作者另写只读程序进行的保存记录一致性复核，不是第三方实现审计，也不代表整个生产工作区、真实 owner/HIA 分派、模型推理或 CAS 激活已通过。

原 [Actions run 53118138258](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53118138258) 对应提交 f6181e51d938506becbc9c2e0fcdabb8805c2b4e、job 164487012826、artifact 18393790789。本轮读取的 run API 明确 completed/success、run_attempt=1。直接 job/artifact API 路径被连接器允许路径规则拒绝；不能把这些工具错误写成额外权威观察。job/artifact 身份与完整下载依据 Root 保存的原回执。

## 1. 两次元数据检查及第一次留存缺口

本次没有重跑 Rust、Cargo、原九项测试、CI driver、模型或 HIA。元数据 reviewer 只比较文本和摘要，曾调用两次，必须分开记录。

1. **第一次**在 functions 的 V8 中完成，工具可见输出为 completed_passed、929/929、0 失败。完整结果当时为 81,619 B，host JavaScript wall 为 2,974 ms。随后原 ZIP 加 27 个成员的前后 SHA 检查也显示 28/28 相同。再下一次工具调用时 functions runtime 被替换，完整结果只存在易失 store 中，未及持久化而丢失。没有保留下来的逐项 JSON 不能被现在重建为“第一次原件”。
2. 原因和可见摘要先保存为 attempt_1/PARTIAL_RECORD_V1.json，独立 tree ccea27bef94174fdb5431625e614c8772a2db687，正文 blob 5c26fc9b274bd62778b6197162418a5f02ebef0f，2,665 B。Root 随后明确准入一次相同只读元数据恢复检查。
3. **第二次**采用同一 25,919 B reviewer 原字节和同一输入清单。46 个输入原字节全部按第一次已持久化的 SHA/长度恢复并匹配；没有改变断言。它在本地 Node v24.24.0 中一次完成，仍为 929/929、0 失败。完整结果先以 create-only 文件写入并 fsync，再输出回执；随后上传 Git 并全文读回。
4. 第二次完整结果为 81,619 B，SHA-256 48c92e75ac23f48ced638747a4e2c22837e08d947fcd5df86e58db1907564b65，blob c40c173878ee6ac59b8ace1afe9aea8cc20724ec。它是第二次的新结果，不能改写第一次 PARTIAL_RECORD。
5. 第二次结束后原 ZIP 和 27 成员再核，28/28 原件与原 pin 相同；reviewer、输入清单和协议也与执行前 freeze 相同。

第二次记录的 elapsed 到 receipt 为 0.991826985 s；Node process user/system CPU 至该截止点为 1.150300/0.463746 s，max RSS 为 108,460 KiB。该 CPU 包含 Node 进程到记录时的成本，不是只统计 reviewer 函数；截止点在完整结果 fsync 后、receipt 序列化/写出和 Node 退出之前。外部 exec 返回 exit 0、等待 wall 1.27984326 s。第一次 OS CPU/RSS 未测，仍为 null，所以两次元数据检查的完整总 CPU 未知。不能用第二次覆盖第一次费用或称只有一次元数据检查。

## 2. 读取范围与原件身份

Root 收取的原 ZIP 为 1,378,043 B，SHA-256：

58d7b58bc57f03b75399c55d0e8dcf7d9d07bc536ea79172c5be991e3185c4f3

原 DOWNLOAD_READBACK.json 记录 27 个成员、CRC/字节读回通过，展开共 1,374,271 B。本轮完整读取全部 27 个 UTF-8 正文，包括 185,913 B 的 CI_RECEIPT.json、七个阶段快照、prepared.json、十四份日志及四份 Cargo/工作区原件。初次 CI_RECEIPT 终端展示曾截断；后来完整读取取得全文，未把第一次截断视为全文覆盖。

输入还包含九份实际 CI 源文、四份候选 Rust、原作者 driver、Root 修订/准入记录、run API 的有限投影等，合计 46 个文本、1,599,921 B，最大单件 426,853 B。源码字符串仅作为数据，不 import 或执行。逐件身份见 REVIEW_INPUTS_V1.json。

执行前 reviewer 四件已在 tree 2416e83b3232a458c37ffcb57514eae8b877ca31 逐字读回。主源 blob 0a7f55e73be29040a8187948bca1bc4678e2c89d，25,919 B，SHA 9e9cbac08dc3a91f56f8d31488a768407efe6b1138a6109cbbd5e8f314879a6f。新函数设输入总量 4 MiB、单件 512 KiB、64 件、4,096 检查记录等界限；没有增加原科学资格。

## 3. 来源、staging 和 Root 的 35 B 修订

生产来源固定为 [hepta-private-ci@92d7285263766dce888f7d18ec46f4e5f1960fa1](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/92d7285263766dce888f7d18ec46f4e5f1960fa1)。实际 CI 来源见 [f6181e51 的 ci_v1 目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f6181e51d938506becbc9c2e0fcdabb8805c2b4e/research/pft_stable_transport_20261230_9712/f32_full_vocabulary_cell_adapter_v1/ci_v1)。

| 类别 | 数量 | 具体核对 |
|---|---:|---|
| 候选 Rust | 4 | 正文重新哈希，对照 freeze 与 actual before/after |
| CI/workflow/清单/协议 | 9 | 实际发布版本全文哈希，对照 updated freeze 与 before/after |
| 固定生产来源 | 226 | 前后记录逐字段相等，path/bytes/Git blob 对照 SOURCE_INPUTS；有预置 SHA 的项也核 SHA |
| 临时 workspace staging | 228 | before/after 相等，逐项推导 222 原来源副本 + 4 候选 + 2 工作区/锁文件 |

226 来源共 1,206,099 B。228 staging 是复制和接线关系，不是额外 228 个实现。生产源码正文未全部收入 CI artifact，本轮没有重新完整阅读这 226 件正文；四份候选和九份 CI 源确实全文读取。

Root 发布前明确删除原 29,800 B driver 中单行 from __future__ import annotations 及 LF，共 35 B。原作者版 SHA 为 5c524e9ba557ab51934da87d55554d4d7dbf9709fad6102c7d58949e7129c416；实际 29,765 B 版本 SHA 为 5d29e6e6a2a3221fca6ed191b6826cef3276ea103a04a2bad0c7690cb9062fc6，blob a8c5a0bac25ffa1486c5f5294508bdb56238d601。本轮核实了完整文本“仅删除该行”的关系，并对照 Root 准入 blob 7e87feb117bc65698fed6d5f6a5bf4d4c4cc046f。四份候选 Rust 没有变化。实际 updated freeze 为 a34df8bc2cd6b126e3bcd379d94cd1a8224aaefe。

这是临时最小 workspace 的兼容性构建。真实 types 源码与其原 Cargo.toml 沿用，选中 registry 版本/checksum 保留；没有将结果冒称 codex-rs 全工作区的 just test、Bazel 或所有生产 CI 通过。

## 4. 实际工具链、锁文件和编译产物

完整版本日志记录 Rust 1.100.1、Cargo 1.100.1、LLVM 23.1.5、Python 3.12.3；runner 元数据为 ubuntu24 / 20261129.29.1。生产声明 Rust 1.96.0 仍然保持。只能说实际安装 stable 环境的兼容性编译，不能说 1.96.0 复现。

SCOPED_Cargo.lock 为 4,123 B / SHA 19650b9623011d0ffb1dcfd82a46e55986edd44b6d781edaec6f14d3e8fa2a5f，含 19 package 项，其中 17 个 registry 包。reviewer 逐项连接 scoped checksum、原 Cargo.lock 同名同版本 checksum、固定官方 registry metadata checksum、实际 cached crate 的 reported SHA 和下载日志。

| registry 包 | 版本 |
|---|---|
| block-buffer / cc / cfg-if | 0.10.4 / 1.2.55 / 1.0.4 |
| cpufeatures / crypto-common / diff | 0.2.17 / 0.1.7 / 0.1.13 |
| digest / find-msvc-tools / generic-array | 0.10.7 / 0.1.9 / 0.14.7 |
| libc / pretty_assertions | 0.2.192 / 1.4.1 |
| sha2 / sha2-asm / shlex | 0.10.9 / 0.6.4 / 1.3.0 |
| typenum / version_check / yansi | 1.20.0 / 0.9.5 / 1.0.1 |

17 个下载包与固定清单一致；压缩 cached crate 记录总量 1,452,854 B，cargo home 逻辑量 10,265,709 B。这不是总网络字节，registry index、HTTP/TLS、checkout 等未完整测量，wire bytes 保持 null。cached crate 正文也未随 artifact 上传。

compile stdout 的 21 条 compiler-artifact 与 receipt 的 package/version/target/kind/features/profile 逐条相同，结尾 build-finished.success=true。实际编译涉及 17 个不同包：16 registry 包加真实 codex-hepta-types；libc 已下载但没有出现在该编译记录中。types 的 features 为空，没有用假的 Digest32/StableId 替代真实类型。

sha2-asm 的 build script/library 及 sha2 的 asm feature 确实编译。codex-utils-hia-native 和 hia-native feature 未启用。准确结论是“未启用 HIA native feature”，不是“没有机器代码/汇编”。platform-types-registry-bench bin 也被编译，但七阶段 argv 表明未执行该 bin。

编译保留两条非致命 warning：F32PortError::Unavailable 未构造、F32ControlOwnerV1::read_original 未使用。它们不构成测试失败，也不能被省略后宣称这些分支及生产恢复链已经覆盖。

## 5. 九项测试与二进制留存边界

原 test binary 只执行一次，参数 --test-threads=1 --nocapture。完整 stdout 为 9 passed、0 failed、0 ignored、0 measured、0 filtered out，并逐名匹配冻结测试源：

1. absolute_patch_preserves_every_other_row_and_does_not_accumulate
2. bundle_and_token_changes_are_rejected_before_owner_admission
3. indeterminate_retention_stays_pending_without_second_dispatch
4. invalid_query_falls_back_but_gate_errors_never_run_head
5. live_fences_block_or_keep_raw_output_without_acceptance
6. payload_and_late_geometry_failures_are_rejected
7. returned_bad_body_and_head_payloads_survive_validation_failure
8. route_one_uses_absolute_rows_and_duplicate_never_dispatches
9. route_zero_preserves_complete_logits_and_uses_parent

测试支持这些合成情形中的绝对行替换、不累加、未编辑行保留、一次分派、局部拒绝和失败返回保留。它们不等于真实模型执行、真实 owner CAS/租约切换或多机 HIA 集成。底层类型真实编译与上层 trait/mock 测试范围必须同时说明。

原编译后二进制记录为 10,504,368 B，SHA：

39e8a2e88d55ac99a5c09a519eba744d953a9364d3f504db5880811ad95176ca

Cargo JSON 的 executable 与 test stage argv 一致。但是 artifact 内没有 ELF。该 SHA 是原运行回执中的身份，本轮不能声称独立读到了这份二进制正文，也不能声称完整可运行构建目录已归档。

## 6. 七阶段终态、日志与完整费用边界

七个阶段 popen_attempted/popen_returned 都为 1/1，exit=0、failure=null、terminal_unknown=false；all_pipes_eof 和 complete_child_cost_available 均为 true。wait4 行与 CPU/RSS 汇总一致，group kill 为 false、pidfd signals 为 0。每个阶段快照保留精确阶段前缀和调用计数；中间状态 entered 正确，最终 receipt 才补齐 after 身份。

| 阶段 | wait4 CPU s | 至收尾结束 wall s | wait4 RSS KiB | stdout / stderr B |
|---|---:|---:|---:|---:|
| 定位 rustc | 0.008021 | 0.066170 | 16,420 | 74 / 0 |
| 定位 cargo | 0.004508 | 0.030478 | 16,428 | 74 / 0 |
| rustc 版本 | 0.014128 | 0.137171 | 27,188 | 198 / 0 |
| cargo 版本 | 0.014904 | 0.570707 | 16,428 | 337 / 0 |
| 依赖获取 | 0.122554 | 0.773332 | 31,924 | 0 / 565 |
| 编译 | 3.858113 | 14.626466 | 221,796 | 20,471 / 1,522 |
| 九项测试 | 2.645222 | 2.715578 | 103,820 | 952 / 0 |

显示表的 wall 已舍入；完整原值见结果 JSON。十四个日志合计 24,193 B，seen/file/retained 的 bytes/SHA 全部相符，没有截断。

七阶段 CPU 以十进制微秒相加为 **6.667450 s**。父进程至最终 JSON 序列化前为 **0.531498 s CPU、19.692961631 s wall**；已知子阶段加父截止点 CPU 为 **7.198948 s**。checkout、artifact upload、最后 receipt 序列化/写出及 stdout 不在该父截止点内，故不是整个 workflow 总费用。各阶段顺序 wall 合计 18.919900582 s 已包含在父 wall 中，不能重复相加。

最大阶段 wait4 RSS 221,796 KiB，父记录 RSS 58,776 KiB。它们不是同时进程组峰值，不能相加。七个受管理直接阶段不代表只创建七个 OS 进程；Cargo 可启动编译器/build-script 后代，本报告沿用原 owned-child/wait4 口径，没有补造逐后代轨迹。

原限额：定位/版本 CPU 5/10 s、wall 15 s；fetch CPU 15/20 s、wall 60 s；compile CPU 120/125 s、wall 150 s、AS 2 GiB；tests CPU 90/95 s、wall 120 s、AS 256 MiB、FSIZE=0。测试输出走 pipe。affinity=[0]、cleanup=5 s。记录未超出预算；RSS 与 AS 的比较不构成额外虚拟内存峰值测量。

原 source/metadata helper I/O 为 reads attempted/returned=999/999、validated=936、read_bytes=54,998,404；writes attempted/completed=240/240、write_bytes=1,959,960。scope 明确排除 streamed pipe、子进程 I/O 和末尾 receipt，不能称全过程机器费用。两次新元数据检查成本另在第一节列出，不并入 Rust/CI 的上述成本。

## 7. 可发布结论及尚未证明内容

可发布：固定四源与真实 types 在实际 Rust 1.100.1 完成一次隔离构建，九项指定合成测试通过；原七阶段正常终态、完整日志、来源前后身份和测得成本已保存。新增作者记录复核两次均有工具可见的 929/929 结果，其中第一次只保留 PARTIAL_RECORD，第二次有完整逐项原件。第二次恢复没有再执行原实验。

不可由此发布：Rust 1.96 复现、整个产品 CI 通过、真实生产 owner/CAS/native/model 已接通、全输入证明或全部构建正文已永久保存。artifact 保留日志、锁、清单和快照，不包含 ELF、crate bodies、完整 Rust 源树/target/cache；源正文另由固定 Git 提交提供。

929 项比较检验保存记录之间的一致性，不重新证明编译器、OS 或 GitHub 平台可靠性。source before/after 原观察来自原 driver，本轮核的是其关系及固定来源 pin。对本地原 ZIP 和 27 个实际成员，前后 SHA 确实重复只读核验并保持相同。

## 8. 精确证据导航

- 原 run 提交：f6181e51d938506becbc9c2e0fcdabb8805c2b4e。
- 生产提交：92d7285263766dce888f7d18ec46f4e5f1960fa1。
- actual driver blob：a8c5a0bac25ffa1486c5f5294508bdb56238d601。
- actual freeze blob：a34df8bc2cd6b126e3bcd379d94cd1a8224aaefe。
- Root 修订/准入 blob：7e87feb117bc65698fed6d5f6a5bf4d4c4cc046f。
- 原作者 driver blob：b3327edd916dfea79935194bda2d319424a9bb5e。
- CI_RECEIPT.json：185,913 B / SHA f6fc36a8cf842d29944c3cb467fcd6c74faab30a3ba866fb85cd957d9c1bc13b。
- synthetic_tests.stdout.log：952 B / SHA 56d9772bdf6424bc0d28dbe05b5c21b6618f06e173e5176ef2ca779288f130ba。
- 第二次完整记录 tree：b79bded269346b5d33d71f3fe4d27470d3f792f8，五件全部全文读回。

REVIEW_INPUTS_V1.json 列出全部逐件输入身份；attempt_2/REVIEW_RESULT_V2.json 列全部 929 项、成本原值和范围；attempt_2/REVIEW_EXECUTION_V2.json 列新增元数据成本截止点；attempt_2/ORIGINALS_UNCHANGED_V2.json 列回查原件；PUBLIC_MANIFEST_V1.json 是发布白名单。原失败/留存缺口不因第二次恢复而消失。所有 Git ref 变更仍由 Root 执行。
