# Z 原坐标桥工程门：完整 ZIP 独立数据验收

## 结论与固定范围

本次完整原件验收通过。原作业 run 50455357053 / attempt 1 / job 155682577901 在固定 source 428e2a64f20735bbf05ddaa560ee40251677462e 上实际执行 whole codex-hepta-ndu 的 test → fix → fmt。JUnit 155 个用例均成功：library 149，modality-portfolio binary 6；XML 的 skipped=0 与 nextest 原 stderr 的 0 skipped 相符。四指定叶各唯一成功。

工程事件为 2d32129016f78f1ca5005445d9ae059eca57d381，source tree 为 03dcc28c9ed65df522990ad613663e0672bbdc25，format base 为 7ff9f589df37f749516012f453e64ed727470555。完整 RUN 078c260ede6e343a9767297163c7b17fac81f57e、workflow acf384006372ec36f6c1d704fe3402946b02071a、helper 6c91bb11ba0f0d88294489234713cccb88dcc55a 均与此前正常 Git 事件原件身份相同。

## 完整性与独立检查

ROOT 提供的原 ZIP 保留在 /workspace/scratch/722d298732ac/ndu_data_checks/ndu_original_coordinate_50455357053.zip；2,120,022 B，SHA256 571095e492fb8af7c6cd973b6cbf579fc0b67ac285bf9df4ff2c8b1cb019175f。本次未重新下载。
584 个唯一普通文件全部完整读取并经 ZIP CRC 检验，解压字节和为 8,324,961 B；路径拒绝绝对路径、回退组件、符号链接及重复成员。578 个 artifact_manifest 成员与 gate 集合精确相等，另外是 manifest 自身与五个 outer workflow/setup 原件。
每个 manifest 成员的 bytes、SHA256、Git blob 均独算匹配；两条 outer metadata checksum 也对应完整原字。
70 个固定 source pins、两 engineering pins、46 份原 command JSON 与 stdout/stderr、五阶段共 350 份 source snapshots 全部核对；各命令实际 completed/exit0/group_absent=true。
原 source tree/head/base-distance stdout 与事件、RUN、receipt、workflow context 相符；检查未导入或执行 ZIP 中任一 Python/Rust/测试源码。
独立数据 receiver f34a1b2ec683d3991319a5183b9160168661af6f 实际一次 exit0，产 3,771 个通过的纯数据谓词；这是接收验证，不是新增工程测试或数值实验。

## 实际命令与后像

| 原命令 | wall 秒 | exit | 原进程组消失 |
|---|---:|---:|---|
| just test --locked -p codex-hepta-ndu | 46.78939414024353 | 0 | true |
| just fix -p codex-hepta-ndu | 17.562861919403076 | 0 | true |
| just fmt --base 7ff9f589df37f749516012f453e64ed727470555 | 0.6662065982818604 | 0 | true |

before_test、after_test、after_fix、after_fmt、final 五阶段的完整 patch/status/changed names/untracked stdout 均为空。350 份 pinned snapshots 均与固定 source 原字相同，最终补丁为 0 B / e69de29bb2d1d6434b8b29ae775ad8c2e48c5391。没有需应用的 fix/fmt 后像。
原 receipt 的 postprocessed_content_tested=false 原样保留；本次仅另外证明该范围内后处理没有改变受测源码字节，不称后处理之后重新运行过测试。

四指定叶为：
- evaluator::tests::invalid_scalarization_is_rejected_for_every_frontier_shape
- owner::tests::owner_rejects_invalid_scalarization_before_opening_projection_store
- coefficient_profile::tests::solved_regression_projects_original_coordinates_for_increment_and_rate_profiles
- coefficient_profile::tests::solved_regression_rejects_whitened_profile_without_disabling_whitened_conversion

原 stderr 包含未用 imbl patch 及部分 Cargo package metadata warnings，已保留完整 26,709 B，未将 warning 隐去或描述成零警告；这些未导致本次门失败。

## 范围与成本

原 receipt 报 aggregate_reaped_cpu_seconds=63.8891；self maxRSS=25,239,552 B，reaped children maxRSS=580,792,320 B。它们不是可相加的全进程峰值，也不是某次独占训练分配上界；物理内存/总 CPU 硬上限未由此声称。
本门只覆盖 source 428e 的 whole NDU 与两源 Z 坐标修复，不外推为 Neuron/Agentd、后来 carry/Route A、自然模型训练收益或完整四模态生产准入通过。
ZIP 全文件原字保留；本 Git 小包只发布列明的 receipt/manifest/XML/日志/数据索引与接收脚本，不把仅算出的 ZIP 或其余成员 Git ID 说成已经上传。
本次只执行自有纯数据接收器；未执行候选、AST/import、Rust/test/fmt、H 操作或 ref 修改。
