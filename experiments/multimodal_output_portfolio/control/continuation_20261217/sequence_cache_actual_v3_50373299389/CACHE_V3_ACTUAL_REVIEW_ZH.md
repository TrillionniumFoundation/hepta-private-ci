# Cache V3：完整原件复核，236项测试通过，fix超时

## 实际结论

run `50373299389` / job `155405562985` / attempt1 的整体结论是 failure。
完整 JUnit 独立解析为 **236/236 pass，0 failure/error/skipped**；6个新增 cache 用例及既有 native fixture 共7个必需项均唯一出现并通过。
实际失败发生在其后的 `just fix`：600.097060918808 s 命中本轮600 s单命令上限，SIGTERM后returncode143，owned process group已消失。
`just fmt` 未启动。完整工程门仍为 false；本次没有格式化后测试，也没有可应用的源改动。

## 固定来源与原件

product source `f6c34307bdd884b577783bac6e5617779eaaaae9`，tree `d0f02b1772c101b8aea870df5e1fe3b1b362dfce`。
engineering event `7c6aef7e557b5397e68ec01f46d9dca82f81df26`；format base `c3955df63675bcfdb759974d914d585e21980731`。
artifact ID17266259202；原ZIP1461857 B，SHA256 `33c88aafaa4994989a9b620f2df54063310734eba88799c2ada4290469772109`。
完整ZIP Git `d7d50b22862c1a7133bc57312a271ab1072082e1`。正常Git工具返回原件URL，只用于这次纯数据接收；未保存临时签名URL。
全部319个原成员、5894317 B解压量已逐字读出并核CRC、大小、SHA256和Git blob；313项gate清单加清单本身及5个outer原件完全闭合。
34个product pins共778174 B、2个engineering pins、独立RUN原字均完整保留；已与原配置和receipt逐项核对。
42条原命令的JSON、stdout/stderr身份、实际returncode和group_absent都完整核对，没有重放候选命令。

## 四阶段实际返回

| 阶段 | 实际命令 | elapsed s | returncode / 状态 | group_absent |
|---|---|---:|---|---|
| CLI build | cargo build --locked -p codex-cli --bin codex | 1203.0998902320862 | 0 / completed | true |
| 全双crate test | just test --locked -p codex-hepta-infer-core -p codex-hepta-infer-worker-host | 922.1446831226349 | 0 / completed | true |
| scoped fix | just fix -p codex-hepta-infer-core -p codex-hepta-infer-worker-host | 600.097060918808 | 143 / timed_out | true |
| fmt | 未启动 | — | exit_code=null | — |

fix原stderr65380 B，Git `9470c70ebfc2dfc330ca4b8a66ccbf7d7e0f06bc`。
其唯一以error开头的行是“recipe fix was terminated on line58 by signal15”；前面仍在依赖/工作区Clippy检查。
本次原件未显示另一个Rust编译错误导致失败。该判断只覆盖已保存stderr，不预测若继续会出现何种lint或修改。
本次command_deadline4500 s尚有余量，但独立fix上限600 s先命中；不能把总窗口余量说成已授权本次继续。

## JUnit分组与必要案例

| 原suite | 通过数 |
|---|---:|
| codex-hepta-infer-core | 89 |
| codex-hepta-infer-worker-host | 138 |
| final_use_process | 1 |
| runtime_codex_crash_matrix | 4 |
| bin/hepta-infer-worker | 4 |

五个新cache核心叶分别覆盖借出的payload/mask、替换/过期计费、epoch/generation水位和fence容量。
第六个新consumer叶为 `cached_sequence_read_revalidates_epoch_and_preserves_the_whole_observation`。
原XML实际模块名为 `model_worker::sequence_cpu_v3::tests::...`，按冻结唯一leaf规则匹配旧配置名称；原完整name/classname保留，没有改写XML。
既有 `real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone` 也真实通过，短TMPDIR和同source实际CLI已被使用。
原重试政策保持；本XML非标准retry/failure子标签统计为 {}。这236是原最终testcase数，不是模型样本数或新的科学收益。

## 原字前后与资源口径

before_build、before_test、after_test、final四快照的34个pin全相同；每份完整source.patch均为空，tracked_changed/untracked均空。
final worktree clean。超时之后没有隐藏可应用的自动fix，不能把未运行fmt说成已完成。
实际CLI由固定原source构建，报告version codex-cli0.0.0；可执行文件1452899712 B，SHA `e3761826671c9dcac58d82a8ae0814a9b76d9e17fe743647f480fcad99d6c0e7`，测试前与final身份相同。
这是普通unbound build的真实checkout/命令链，不是二进制内部自动签名了产品commit；原ZIP未包含1.45 GB可执行文件。
父pre-publication elapsed2738.317569463 s；reaped child aggregate CPU2041.904386 s。原usage窗口完整保留，峰值RSS不可相加，未宣称严格全进程聚合CPU或物理内存上限。
最终capture完成，postprocessed_content_tested=false；production_authority=false、scientific_trial=false保持。

## 独立接收与后续最小动作

原字读取器仅stdlib ZIP/JSON/XML/散列，没有执行工程helper、Rust、候选测试或科学模型。
完整复核实际exit0：**1302项证据一致性检查，failed_checks为空**；这与原工程gate失败是两个字段。
FULL_REVIEW Git `b437aedee05bc257bcc7383f8083bdf5cd363e35`，244240 B / SHA `f31f584ce3a3852a0ae40bc901285e8c1eeffdd0aff5e729b866520bd04a2479`。
本轮不rerun、不改源码/refs。后续如获ROOT准许，应在相同f6c源/pins上新建独立fix→fmt事件，引用本次完整236测试证据并给fix合理有限时间。
后处理若改变源码，其原字diff、preimage、postimage必须另审；语义变更需要新测试策略，不能将本次236自动外推到修改后内容。
