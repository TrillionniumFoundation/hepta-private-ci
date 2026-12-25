# Rust build-only v5 有限差分独立审阅

## 结论与实际范围

限定源码审阅未发现新的确定阻断。这不是实际编译或八项 Rust 测试通过，尚未执行的 1278 文件与配置门仍须由 Root 的实际请求完成。
候选根：/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v5/source_v1。
SOURCE_MANIFEST.json：2912 B / fc60dfab18ab3c17b8aff1cf58da3fa107ccf35fde33f0b23406de7e96023319。
SOURCE_FREEZE.json：13573 B / 0bae7132e5494e1765054fc3c7e1945721c1695b4beb8b19dfa317e3ce2c8bc1。
完整读新25件230407 B、14件固定v4父源136764 B、12份实际owned配置3495 B；共51件370666 B，首末全文/SHA/version相同。
封报告前会话exec曾重置；此前语义与精确patch审查已完成。重置后只读恢复上述51件并重新完整首末核同，下面清单记录恢复后的真实版本。
本轮0 H作业、0 Git、0 Cargo、0候选import/AST、0安装/下载。未重读3.65 MB v4 RESULT、1278全owned缓存或旧v2/v3 RESULT；这些实际来源仍由固定程序和Root原件承担。

## 补丁与来源

REVISION_05.patch 22316 B / 06242081309b02988181b9321c7788a12c768488d4c357aee0adc58b1b703aa8 已正反精确重构，五Python共17 hunks、+151/−58：

| 文件 | hunks | 新增 | 删除 |
|---|---:|---:|---:|
| byte_inputs.py | 1 | 1 | 1 |
| run_stage.py | 1 | 1 | 1 |
| build.py | 4 | 5 | 5 |
| owned_cache.py | 5 | 87 | 37 |
| resume_admission.py | 6 | 57 | 14 |

owned_command、cargo_disk、prepare_cache、build_profile、CACHE_PLAN、TOOL_PLAN、CACHE_LINK_PAIRS七件与v4逐字同。
SOURCE_FREEZE的51个external_files恰一换一：旧v3 RESULT换固定v4 RESULT，其他50项pin不变。
SOURCE/BUILD_ROOT/transport AUTH/target_v5/key明确新身份；byte_inputs.ROOT仍为v2已物化树。run_stage仅接受build，没有新materialize入口。
REQUEST的freeze SHA、-I -S -B及v5入口相接；AUTH模板保留占位而不能冒充实际授权。

## owned快照两遍

原成功物化CACHE_MANIFEST继续给出1278个原bytes/SHA。当前输入是owned副本；个人source/stamp仅历史，不再read_file(row["source"])。
观察明确personal_current_read_attempted=false、personal_current_observation=null，不把旧个人metadata当新观察。
此范围只指个人Cargo缓存正文；固定工具链和原ancestor配置metadata检查仍在，不声称任意第三方build script的OS级隔离。

CHECKS先追加状态；最多两遍。首遍全部1278、十对和配置检查完成才置complete。
末遍使用首遍所有owned_reads的observed_metadata，键集必须等于copied；首遍失败不能补齐或重设。
普通文件保留canonical/no-symlink/regular/nlink1与单次fd/path稳定门；每遍必须原bytes/SHA，末遍另须本次首遍metadata相等。
每项读前记录attempt，返回后先保存pin/metadata再作业务比较；拒绝仍保留已返回观察。
读本身失败保留attempt与returned=false，不捏造pin。build首错与final_error分列，最终非零/未完成语义保持。

十对pack仍由固定五Git id/commit重建primary/alias，与原copied pin/source相接，名称无重叠。
两名称同regular inode、恰nlink2、uid/gid1000、mode0600；十inode互异。两名全文pin及读前/中/后stamp相等，末遍整份pairs等于首遍。
nlink2由两个已知名称用尽，不放宽为任意hardlink。
唯一matcher/LICENSE→../LICENSE、固定nucleo commit的两mode/blob、普通目标SHA、原probe和CargoDisk均未改。
整个ASSETS仍包含缓存和所有旧/新target，不仅统计target_v5。

## 配置门

本轮独立读取12个真实配置3495 B，精确匹配CONFIG_CLOSURE，首末全文/version相同。
两Cargo项目配置为原SQLite Linux旗标与原Windows target flags；五bare Git配置为固定公共origin，五checkout origin为对应owned file URL。
这些完整正文无include/includeIf、source replacement或外部alternates；不是按宽松过滤接纳未知配置。

12存在/29缺省路径由固定CACHE/TREE和原五Git id/commit重建，要求计划同集合且无重复。
29路径最坏lstat组件数独立求和349/遍，小于1024/遍；仅FileNotFoundError算缺省。
已有目标、途中非目录或symlink拒绝，权限及其他异常传播；不修复、不删除。
作者CONFIG_READ_IDENTITIES的12历史pin与本轮实际pin相同，29条历史Path-not-found响应与精确路径相接。
本轮没有新探测29缺省；程序首末各真正重查，保存访问计数/first_missing_component，历史观察不当新运行通过。
配置正文pin及metadata首末严格同；缺省门不锁父目录mtime。首末采样不是并发互斥锁，这个范围已明示。
原ancestor Cargo config、empty_git_config、显式env、owned CARGO_HOME、--locked --offline、GIT_NO_LAZY_FETCH保持。
原缺档案不填为可用；若编译解析需要仍真实失败，不从个人cache或网络补料。

## v4/v3/v2失败谱系

本次固定完整v4 RESULT：3653915 B / 589e507fddaded699004b95ed5a55f26ddae5560c63a692c830d295170be6617。
H=1a2ab243d8b-d253-228ae，digest=4d45d940a228074a4586cb6fc4463df6f0e9c02d11a2f80c98f68e75965e0018；代码要求原H1、完整终态/双EOF和原request。
要求fiat原FileNotFoundError、首遍49owned/48personal/十对、49个人观察与28drift、末项只尝试未返回；末遍0/0/0且首遍未完成。
五阶段全not_run、cleanup空、source与10453树首末同继续强制。
经完整v4.lineage核v3 H/pin、original_cache_input_unchanged、21/20/十对与五not_run，再核v2失败/成功物化及3376 B probe。
原925 B compile receipt仍直接全文读并与lineage相同；旧v2/v3 RESULT本次不重读，不能称这两原件被本轮直接全文核验。
v4首末错误/phases/partial checks/IO/IO_before_result/wall保存至missing_cache_work；v3 cache_failure_work不归零。
本独审核的是源码关系与固定pin，不据未重读实际RESULT发出新的实际数值结论。

## 预算、八例和收尾

H600、work540/final580秒、4GiB/CPU200、全ASSETS2GiB、read8GiB/200000calls、write1GiB、metadata32MiB、bootstrap64/4MiB均未扩大。
每遍owned子账1278主文件+10alias=1288完整读取；实际字节继续原IO登记。
声明每遍236710254 B、两遍473420508 B来自原清单，本轮未重新读全缓存求这个总数。
配置每遍12正文3495 B、CONFIG_CLOSURE8735 B，额外CACHE_PLAN两读59640 B；349/1024元数据子账与声明一致。
v4代替v3每次+47992 B，三次+143976 B明确计入原帽。删除计划2556个人读取不是实际费用或速度减免。
真实cargo仍codex-hepta-ndu lib、原锁/BUILD、ci-test、x86_64-unknown-linux-gnu、-j2、--locked --offline。
产物须真实lib来源、唯一成功artifact及owned target内无symlink executable，随后原8名字过滤器和完整8 passed摘要。
原进程组/双EOF/cleanup、磁盘owner、receipt及not_run/incomplete保留；Python40不作Rust资格。
末次source/tree/compiler/cache/AUTH/materialization/binary/empty-config/磁盘检查，PRE_RESULT/RESULT完整回读、stdout flush后deadline不变。
晚期失败单列FINALIZATION_FAILED/actual_success=false并返回非零，早期RESULT passed不能替代H实际终态。

## 交付边界

没有追加资格、重物化或重试旧H，没有修改冻结源。本报告是source-only。
实际v5文件/配置门、编译、八例及H收尾仍由Root唯一执行；未来结果另列，不回写本次未执行状态。
