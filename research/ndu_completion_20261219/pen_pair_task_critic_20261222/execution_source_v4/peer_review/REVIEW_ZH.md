# PEN v4 产物双名称准入独立源码审阅

## 结论与精确范围

对 DELIVERY_INDEX 7e267a3e14ff93340a11ce8571700fda6cd3938d（36,992 B / SHA256 3943a58035786a0412c0df6ab8a98e5b8965033064f97239f85c55141ec9934a）及 MF 32db7410c54d4dd401f0993b7447ab9ed3dcd09e，完成本次限定独审，未发现新的确定性正常路径阻断。

本结论覆盖三份运行源的精确父差分、局部 Cargo 链接准入、首次保全/最终回读接合、十份受影响元数据、原失败证据与成功 data 复用。原四份科学核、Rust 模型/菜单、通用 byte_inputs、Owner、Epoch、exp 区间实现仍按既有审阅和本次身份映射复用；本次不把它们重复列成新执行资格。没有执行候选、编译、模型、H/HIA、宿主命令或写 Git ref。

41 个不可变 Git 对象共 1,440,748 B 完成首末全文回读，相同。完整清单见 READS.json。STATIC_REVIEW.json 保存 27 项原失败事实检查、110 项清单/身份/预算检查及逐文件正反差分结果；这些是保存值和源身份检查，不是候选测试。

## 1. 已发表 v3 失败事实

本次完整读取 cd92ece2f1fa83d928751f674a9d30569bcdae9a 下 build_failed_v3 的 ROOT_REVIEW、RESULT、MANIFEST 及第一条 Cargo 的 argv、receipt、stdout、stderr、stdin，共八件，逐项接合六成员 manifest 与嵌入 receipt。

原 H 为 1a2b14d6f3c-d253-2d85f，request digest 49a36eb824d1c258c42fec1bfa1042941f66d8bab179b6baccfa9339563889de。第一条 Cargo returncode=0、build-finished success=true、无 compiler error；Owner 的 wait/ECHILD/进程组消失/双 EOF 闭合。整体 H exit1，first_error 为 ordinary_file_link_contract；第二次 Cargo、八个 wire tests、模型调用均未发生。

失败时唯一 retention attempt 的 source_pin、source_metadata、目标 pin/metadata 都是 null，complete=false，保留 1,620,192 B reservation。不能把后来 file_info 的 metadata 补进这条失败记录。

独立的后续只读观察显示原主路径文件 1,620,192 B，SHA256 d7cd2999ab3d34891c0f98376724d5895afaccf9733be8f13535ddd221c0d949，inode 51567594、nlink2、mode0700。原 Cargo JSON 只提供主可执行名称，不提供第二个别名。因此 v4 必须在自己的新 target 中观察第二个名字；历史材料不足以直接预填它。此事实与原失败时刻严格分开，详见本包复用的 PEN_V3_HARDLINK_FACTS.json（blob 66459d1e9eeee3229429e424d2634f9dbbb88150）。

## 2. 三份运行源与局部链接门

| 文件 | 本次 blob | 完整字节 | 差分 |
|---|---|---:|---:|
| pen_pair_build.py | 5884fce5d65e0f656ff09101bb4a0861115b5d53 | 20,905 | 5 hunks，+108/−8 |
| run_pen_pair.py | a50e989d38718078eeca5e66be202b8fa70ca97d | 20,526 | 4 hunks，+7/−7 |
| pen_pair_transport.py | bce28a77cd301fc09932a36dac785d7b547ee3bc | 10,108 | 1 hunk，+1/−1 |

相对父 6299e431890763b6325ec4945f57b4a005c5adc1、e22ac3c2fe98f3fe2393155e7750976d7ce1c609、12ddee2e52d4cc787080e8928ed2a56b75b25899，CARGO_LINKS_AND_PATHS.patch 的 10 hunks +116/−16 均正反逐字精确。entry 与 transport 仅迁移明示新目录；未改科学分支。

pen_pair_build.py L30–113 的 read_cargo_artifact 仅用于 inference/wire_tests 的 retain/after 四个唯一槽位。目标限于本次 target/x86_64-unknown-linux-gnu/ci-test 中固定主名称或其直接 deps 子项。原 source 必须是有界大小 regular file，nlink 仅允许 1 或 2。

nlink1 路径仍走原 bio.read_file(single=True)，不扫描别名。nlink2 路径进行固定目录内的有界观察：最多 4096 个 deps entries，必要时另核固定主名称；匹配同一 dev/inode 的条目必须是 regular file，九字段 stamp 全同，最后恰有两个不同名字，且都为 canonical path。超过两名、少一名、符号链接、metadata 不同或超帽均拒绝。仅这个局部已经建立的 source 调用原 bio.read_file(single=False)，通用 reader 源未改。

完整读取后，两个精确名字的 stamp 再核为原值，profile/deps 目录自身的首末 stamp 也核同。只有全部通过 row 才 complete=true。第一条观察、工作计数和 first_error 随失败保留，不将失败检查当授权。

L115–147 的 retain_artifact 在首次完整读中接收上述 pin/raw/stamp/source_links，随后 create-only 建独立副本、readback、fsync，副本固定 nlink1、mode0755，inode 与原件不同。原 source 不改权限或内容，不创建新的原 target 别名。

L299–307 的 artifact_after 重用同一个 read_cargo_artifact，并传入首次 source_links。最终必须是同一对名字与原九字段 stamp，再完成原字节 SHA/size 比较。L308–335 再核两个独立副本的完整字节和 metadata；副本始终适用通用 single-link 门。

这一门证明的是所观察普通 owned namespace 中、这些观察时点的 exact pair。它不提供 POSIX 原子 namespace-CAS，也不排除所有未知并发 writer。正文、plan 已保留此范围。没有把 nlink2 放宽成任意多链接，也没有为未知外部名称授权。

## 3. 保全与 science 生命周期

原 Cargo 路径、完整 pin、metadata、compiler-artifact/build-finished 原件保留；新 copy 位于 compile_run_v3/execution_artifacts/inference 与 wire_tests。list 与八个测试使用 wire 副本，science 使用 inference 副本。原 target 文件以后消失不能由 source 审阅预测，但 science 的执行依赖已经转移到有完整 manifest 和首末身份的独立副本。

run_pen_pair.py 的 science 前置要求同一 current SOURCE_FREEZE 的 accepted complete build、八个原 wire 名、四条闭合 Owner 命令、原 Cargo 与 retained/after pin 一致、manifest 成员闭合、当前副本 metadata/pin 相同。它不把原 Cargo 单次成功或源码 approval 当整体 build 成功。

新路径为 source_v3 / compile_run_v3 / science_run_v3，AUTH 为 AUTH_build_v3.json / AUTH_science_v3.json。source revision4 与 native directory revision3 已明确区分。已失败的 source_v2/compile_run_v2 和更旧实际保持原字。当前 build/science 及其 H/RESULT/MF/binary pin 尚未知，AUTH approved=false、publication=null，request dispatch_ready=false。

## 4. 清单、数据与十份元数据

METADATA_CARGO_LINKS.patch 的十文件 60 hunks +823/−410 均正反逐字精确；本次这些父/子文本均有末尾 LF。连同运行源共 13 文件、70 hunks、+939/−426。

49 个交付 payload 合计 2,819,025 B；32 个 native 成员合计 2,493,967 B。SOURCE_FREEZE 恰列 31 个非自身成员，map 再含 freeze 自身。index/MF/map/freeze/实际源字节 pins 完整接合。32 个 native 中 27 个相对 v3 原字不变；变化仅 build/entry/transport、EXECUTION_PLAN、SOURCE_FREEZE。32 成员均固定目录、0600、create-only。

最终 SOURCE_FREEZE 为 f464cadfebe78bfd5c5da766a7fa2510a08deaa9，4,511 B / SHA256 31b1d074cdf975938dffb994583d8ca6351a19fb811384a14a92f318b64a912c。ARTIFACT_INTERFACE 为 de424700818ed3f6b9b6f92460f1660b8db350aa，11,036 B / SHA256 c018aea67146aa4899866185251c39e6a3f578b1d83ac7d780428f98dc06392e。

成功数据仍严格绑定 4859a5202773a46abf2224fa6bfa193d5556d764、H 1a2b13457a7-d253-2d53f、data_run_v1 和原 DATA_MANIFEST 678 B / ea34edc31fd2bbbb89d48427603f379c896d0922f089dfd57ad50cab8f6ead75。四份原 data payload pins、H/digest 和 Root acceptance 与父版本相同。没有新 data request、data replay 或重做 split。当前 requests 仅 build/science 两项。

185 个 workspace 源 / 2,008,492 B、24 个固定 archives、31 个原 external inputs、固定模型与八测试名不变。FIT、teacher、critic、QUALITY 及所有科学字段原字继承。actor 后继只应迁移 source freeze 和 science_root；α=1/8、512 fit、三截距、菜单与验收门不应随本修订变化。

## 5. 有限工作与失败范围

新增链接 helper 最多 4 次检查、4 次 scandir，每次不超过 4096 entries；next 尝试含 EOF/被拒 overflow sentinel 上限 16,388。显式 lstat 上限 16,432；正常最坏 4×(4096+8)=16,416，留 16 次余量。canonical 显式调用上限 16。Path.resolve 内部系统调用和原 reader 的 metadata 调用不计入这组 helper 显式计数，文档没有称它们免费。

原 artifact payload 仍是首次两个完整读和最终两个完整读；别名仅查 metadata，没有新增 payload 全读。retention 的独立副本三遍读、文件/目录 fsync 与合计16 MiB copy 上限保持。没有新增模型、reward exp、全盘扫描或未知目录写。

三份 runtime 净增 5,865 B，plan 净增 7,758 B，native 总增 13,623 B；源码首末两遍新增 27,246 B。已接 IO 预算。

正常 accepted evidence 上界为 34 MiB stdout +34 MiB stderr +4 MiB receipts +32 KiB argv +6 MiB RESULT +16 MiB copies +64 KiB manifest =98,664,448 B；96 MiB 帽余 1,998,848 B。Python build write 上界 261,105,068 B，距1 GiB帽余 812,636,756 B。新增4条紧凑链接记录落在原6 MiB RESULT预留内，不保存整个 deps inventory。

该正常 evidence 上界以 receipt/argv 验收大小门为条件，不能改写为所有失败子进程原件都在写前受相同接受大小保证。首错、partial copies、已写输出前缀、原 Owner 收尾仍完整保留；超帽或晚错拒绝，不自动重试/扩帽。

H600/build540/final580、science480/final540 以及原8 GiB/2 GiB请求上限保持。一次旧 Cargo 的13.531520471秒既不是新构建完成证明，也不证明新运行RSS/时间充足。

## 6. 审阅边界

这是限定源码与不可变保存值审阅。它没有运行新的 Cargo、两产物保全、八测试、teacher/fit/quality，也没有宣称真实外部效用改善或物理资源价格已知。已发表 v3 失败与原 artifact-lifetime F1 记录保留；新实际须由 Root 独立闭合 H、原件、完整源身份、保全链和科学结果。当前未发现需要修改这份冻结 v4 源的确定阻断。
