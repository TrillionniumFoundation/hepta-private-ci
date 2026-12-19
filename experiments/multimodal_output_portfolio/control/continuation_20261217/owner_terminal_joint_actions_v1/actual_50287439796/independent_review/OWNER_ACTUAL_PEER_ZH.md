# Owner Rust 工程门实际原件独立验收

结论：固定 bc450909 源码的真实 crate 测试、随后 fix/fmt 的工程流程，以及本次完整 ZIP 接收，均有原件支持。
本审没有重跑测试、科学、fix、fmt、Rust 或 AST，没有 H / tree / commit / ref 写入；仅本地原件 IO、JSON/XML/哈希和文本 patch 核对。
后处理四份源码仍明确 postprocessed_content_tested=false；不能把原测试成功改挂到它们的新字节。

## 1. 绑定与完整接收

- run50287439796，job155108820359，artifact17228462456，attempt1。
- engineering event：2cdf545726dc38f81e572c9be0cb5ba79e2f62af。
- 测试 source：bc450909458a68e53d38d0dfb5d0023eb1411456；tree0e642cf1ad8d380185fccc7bc4794b7ee0ece056。
- format base：e8732f21ade84a250128a8cf9a8cb3cf168d1da7；原 git stdout 的祖先距离为19。
- 原 ZIP：1466256 B，SHA256 a1d30f2a0978c9dc94b7f14c06fabe212f022ee4e39b744fa8d4e6de48dff929。

已逐一读取全部332个唯一普通成员，复算各自解压大小、CRC32、SHA256、Git blob；解压总量5576957 B。
原 artifact_manifest 的326项身份全等；另外6项恰为 manifest 自身、两份 rustup日志及三份 workflow元数据，均另列完整身份。
没有将 manifest 不含自身/外层 setup 的范围误报为漏件；没有截断日志、忽略损坏成员或改写原 JSON/XML。
原 source28针、engineering2针及 RUN 与实际原件、原 ls-tree 观察相符；全部5阶段×28文件的原/后身份逐一核对。
全 source tree NUL 原件保留身份；base差分实际176路径，其中Rust恰为原RUN指定5件，并非声称全仓仅变5件。
ROOT首次receiver因旧256成员上限失败是收到ZIP后的接收程序限制；本审不改写该历史，也不将其当作CI或科学失败。

## 2. 全部 JUnit 与完整原日志

JUnit原件为12110 B，Git482abe6b8724909d87565947b2a46c12b628bd2e，SHA256203564556cd47e3828b7adaf3bd82dc8a5aa1f42e1efbc1eb0d7ab9abe764585。
XML顶层、唯一suite、全部59个唯一testcase及原stderr中顺序1至59的PASS行逐项一致：59 pass、0 failure、0 error、0 skipped。
全部testcase均无失败/跳过/重试子元素；原stderr没有FAIL/RETRY/SKIP/TIMEOUT记录。本轮未观察到nextest重试，仓内retries=1配置没有被改掉。
不是仅从workflow success推断：原test stderr完整读取，实际编译完成后启动59 tests across1binary，最终summary与XML全表对应。
四个owner fixture与旧loaded回归fixture均独立核唯一名称、原属性和成功记录：

| fixture leaf | 原JUnit耗时 |
|---|---:|
| action_coverage_and_original_unit_raw_bounds_are_not_weakened | 0.093s |
| actual_freeze_units_and_new_fit_use_clocks_cancellation_and_support_are_enforced | 0.072s |
| actual_owner_pairs_survive_reverse_outcome_order_and_change_risk_ranking | 0.102s |
| new_rows_do_not_enter_old_cut_but_real_correction_invalidates_fit_and_use | 0.078s |
| distinct_process_load_changes_prediction_and_rolls_back_without_retraining | 0.035s |

另有joint_world_model六项与joint_entropic六项在这59项内全部通过；本审没有据此升级为真实自然任务收益、总体统计界或生产授权。
原日志含unused imbl patch及若干metadata package-ID warning，均保留；它们没有令本次命令失败，不能写成“零警告”。

## 3. 三阶段与原资源观察

| 阶段 | 真实 argv（just之后） | 原returncode | 原命令elapsed / timeout |
|---|---|---:|---:|
| test | test --locked -p codex-hepta-bellman-operator | 0 | 32.130535603 /1200s |
| fix | fix -p codex-hepta-bellman-operator | 0 | 9.433987617 /600s |
| fmt | fmt --base e8732f21ade84a250128a8cf9a8cb3cf168d1da7 | 0 | 0.214843750 /120s |

三者cwd均为原source/codex-rs，顺序各一次；之后只有只读取证命令，没有再次测试后处理字节。
全部46条原命令JSON与receipt内条目一致，stdout/stderr完整身份一致；每条exit0、completed、回执group_absent=true，无timeout/cleanup_error/error。
这是对当时正常owned-group观察的验收，没有以本地reader冒充远端当前进程检查，也不证明一切可能逃逸后代的全局枚举。
helper发布前elapsed43.182012805s，self+reaped children CPU40.479811000000005s；self maxRSS26238976 B，children maxRSS399368192 B，二者不相加。
保留2040s命令窗口、90s最终取证窗口、step36min/job45min的原定义；不把43s快照当作包含setup/排队/上传的整个job时长。
无新增CPU quota/cgroup/RSS硬限主张；这些是原件所报真实观察。

## 4. 真实需要应用的四件变更

before_test/after_test patch均为空，原28针逐字未变，因此59项成功确实绑定bc450909测试前源码。
after_fix只有owner_terminal_joint.rs的一处Clippy改写；after_fmt/final patch逐字相等，共47859 B，Git5c05c42b827a7c5bcfb8ae74e17927798c40e6ed。
本审用纯文本patch逐hunk核原上下文/增删行数、重建每份after字节并核Git/SHA，与原实际快照完全一致，没有调用git apply或Rust。
四件没有untracked，保护cfg/权限行序列相等；完整1099行差分另经runtime_compute_v2独立全文审阅，peer36f89e4345d1929016a05c7305ef76928058bd68。

| 文件 | 必须匹配的原Git blob | 实际final Git blob |
|---|---|---|
| lib.rs | 7f71245e6812f12273ef1d89b966dcf936b627ae | 59662e4c76e1a7c2627b8b1a432ba0037048acb1 |
| loaded_tests.rs | f6481d1868e9930059e7317c2bfc586d37e6c7d2 | 991a6f8e9187b1eae220b7fa831781bf1cd468a4 |
| owner_terminal_joint.rs | 090af9af66f2bafd7bcc068251923d952a8b5457 | b8cb19cedd210d01cafb9876bb7c3213cf9c6446 |
| owner_terminal_joint_tests.rs | e98ecd47068b900aa2ed1c273d9bab3b306e4f95 | ca1c907ab84ac9007733ed50b98f4345f9bda5f1 |

唯一非排版变化将AuthenticatedOutcomeV2 arm内的insert(...).is_some()移至同variant的match guard。
对实际三分支，outcome仍只insert一次；重复返回同一错误，非重复经空通配继续；键、值、事件digest不变。当前有限结构未发现行为差异。
其余为相同pub use重排、换行/缩进/尾逗号；没有改pretty_assertions宏、目标、assertions或owner权限门。
ROOT可在当前对应路径仍匹配表中原SHA时应用这四份实际原字；若已有新修改，应重新审差分，不覆盖并行工作。
不因为后处理而刷测；本报告保留原工程合同的“原source已测、后处理静审但未测”两种身份。

## 5. 本次reader实际执行范围

冻结只读reader fae4a7361fb7388fe483d7a3bff2284387440dae 为265行，SHA25686e0fbf9a27a1d871149d42313afb8a3b2c6794eb146294111b2412a2129c725。
实际仅运行一次 python3 -I -B verify_original_archive.py，exit0；5095项归档/原件一致性检查完成，报告发布前接收耗时0.149002692s。
这不是新增科学实验或重跑原模型/测试；此前的只读选择性打印与后续文件传输也没有调用原仓库程序。
RECEPTION_VERIFICATION.json 保存全部332成员身份、5阶段、完整检查清单；JUNIT_VERIFICATION.json保存59项全表；ACTUAL_PHASES.json保存46条原命令。
原ZIP继续作为332件的完整来源；本目录另留指定原JSON/XML/日志/patch、四份preimage与四份postprocessed原字，全部可核。
