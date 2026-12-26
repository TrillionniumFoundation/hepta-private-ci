# CLI8：原产物恢复后的六项独立 CLI 验证

## 1. 范围与执行前件

本包以 CLI7 的冻结源码为父，增加对原产物恢复实际证据的严格消费。
当前仅有源码，AUTH.approved=false，artifact_recovery 的 result、manifest、
authority、H、root_review、publication_commit 六槽均为 null，root_reviewed_success=false。
不得据源码、恢复请求已启动或磁盘中出现同名文件提前填写成功。

原两组三项 exact 测试、两次完整 inventory、六个独立进程、八次原 Owner 调用保持。
完整测试名和命令名仍由 TEST_PLAN.json 固定；没有新增、删减、改名或跳过。
本入口只允许 cli6 stage，保留的 unit29 编译代码分支不能由此阶段触发。
CLI8 不运行 Cargo、不安装 overlay、不重跑 29 个单位例、不重放 artifact recovery。
同一个实际 unit29 的三个 lib-test 产物是来源；真实 CLI 固定为 0.159.2、
286754152 B、SHA256 1748767b230ebfc3d4ab7e4e254920d0c0ad9691fd8c11f190e7d44511a4a92e。
其 --version 已通过不代表 AppServer 六项通过，实际 AppServer 接线仍由这六项检验。

## 2. 原 CLI7 失败保留

CLI7 实际 H=1a2b0602144-d253-2bb46，request digest
ac50ee4ea842247dc63e56bf5988c79b1c178021a563b855fc9a947d2ec4a400，
exit1、完整持久终态、双 EOF。原件正常发布在 f5b7bce96078d1ddae9cdd45e965758aeb03cd6b。
RESULT 1291488 B / 1291da2b391c675aa54820ca12b1c4f2f9e22ccb748c3517bfa2500f0f71a6bc；
OUTPUT_MANIFEST 533 B / 03e05236d26c67ac1529170ec84f7870a8b0838663c2462dd453bbe6d5013f68。
两个 compiler 快照均为原 64682 B / 76838ac4a887583ed26d785d22e16ccd753a23a59ba40fd8c6b860de63116ee4。

新入口完整读取这些四个原件，核 0 Cargo、0 Owner、0 tests、原 core ENOENT，
以及收尾的三个原产物 ENOENT。原 source/input 首末、完整树、compiler 和缓存记录保留。
这里只陈述原失败时缺失，不推断删除原因，不推断当前仍缺失或已恢复。
CLI5、CLI6 的原失败及真正 unit29 成功前件继续逐字继承。

## 3. 恢复生产者与实际消费合同

生产者固定 source index 9a220bf5b582cd6c354feeb40edc63906694a3a0，
consumer contract d15a5d093cceb6a89033eed22a7de5744adb0d7b；
SOURCE_FREEZE 为 9339 B / a793070066b705690463eb369dba9ea9d7aa598356d997ecf8a12b4fdfbb5189。
其 SOURCE/OUTPUT/AUTH 分别为本 Native35 总根中的
source_artifact_recovery_v1、artifact_recovery_v1、
transport_artifact_recovery_v1/AUTH.recover.json。

Root 必须全文核收并在 AUTH.artifact_recovery 中填写：
原 RESULT 和 OUTPUT_MANIFEST 的 bytes/SHA，实际批准 AUTH 的 bytes/SHA，
闭合成功 H 的 job_id/request_digest/exit0/complete/durable/terminal/双 EOF，
单独 ROOT_REVIEW.json 的绝对只读路径及完整 pin，正常 publication_commit，
以及独立完成全文复核后的 root_reviewed_success=true。
入口不制造 Root review 的未知字段结构；完整 JSON 对象原件、pin、明确授权和闭合 H
共同绑定审阅事实。它不能替代下列逐字段程序准入。

完整 manifest 必须恰含八件：
RESULT.json、COMPILER_BEFORE.json、COMPILER_AFTER.json，
及唯一 compile_native35_three_lib_tests 的 argv.json、stdin.bin、stdout.bin、
stderr.bin、receipt.json。所有八件全文哈希和 inventory 总量必须相符。
加上 manifest、批准 AUTH、Root review，共十一份动态普通输入，首末完整读回。
RESULT 必须 passed=true、0 cases、1 Cargo/Owner/start、三个阶段全部 completed，
没有 first_error/cleanup/python_cleanup，source/input 首末相同，完整树仍是原 unit29。
原编译 argv、cwd、空 stdin、所有 streams/receipt pins 及完全关闭的 Owner 均核同。
该恢复产生零项新测试；tests.stage=null/groups={} 是明确合同，不能要求它重跑 29 项。

三个产物路径及 bytes/SHA 必须逐一等于 unit29_v5，完整 Cargo artifact row
除真实 fresh 布尔缓存标记外必须相等。恢复 after 必须三件 present/matches。
保留 unit29 OUTPUT_MANIFEST 的全部 50 个名字/pins；原 unit29/tmp 仅给唯一 Cargo
临时写，runner 不 mkdir/删除，before_compile/after_compile 均完整、同原身份且为空。
既有 scope 的 source_writes=0 只指 runner overlay，不冒充 Cargo 全部磁盘写入为零。

恢复两个 cache snapshot 的 2268 个 primary 名称及内容 pin 全等原清单；
仅原 CACHE_LINK_PAIRS 十个 primary 的 metadata 跨次变化按原门保留，
其它 primary 元数据必须相等。这不是全 cache 对象逐字段相等要求。
实际 CLI8 仍执行未修改的原 cache_snapshot 前后门：完整 payload、nlink1 /
声明两名且 nlink2、alias canonical/stamp/完整哈希、原非 pair 首末 metadata。
十个 alias 的额外 77310790 B 也计费。恢复证明与当前 live guard 分列。

## 4. 当前路径与保留目录

新 source：/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/source_cli6_v8
新 authority：/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/transport_cli6_v8/AUTH.cli6.json
新 output：/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/cli6_v8
新 short：/home/qian-qi/.cache/n35c6-282018167c22-v3

source 与 authority 由 Root create-only 物化和完整读回；output 与 short 必须不存在，
由唯一 runner 创建。旧 short v1/v2 都保留，原身份分别为
(66306,47633450,16832,1000,1000) 与 (66306,47710550,16832,1000,1000)，
每个 strict sample 都须完全空，首次当前 metadata 记录后在本轮保持相同。
不清空、不删除、不搬移旧短目录，也不把原失败时的 mtime/ctime 倒填为当前值。

全量磁盘根 24=1 assets+20 retained+3 active。
active 仍为 warm v6、Native35 总根、新 short v3。旧 CLI7 output 和恢复 output
位于已计量的 Native35 总根内，不重复添加独立根；唯一新 retained 是旧 short v2。
aggregate20 GiB、active12 GiB、F≥(12 GiB−当前A)+2 GiB 准入、
1秒 free/10秒完整扫描、600 full-scan/4096 free-sample 都不变。
这是采样合同，不证明外部 writer 不存在、独占 free 或实时反应上界。

native_cli6.py 仅 v2→v3 短路径变化，42 字节长度不变。
原 101 字节 agent socket /78 字节 authority socket 推导、精确 tempfile 形状、
UID1000/nlink1/size0 及三类活动 socket 白名单不变。
socket 仅在非 strict 活动扫描允许；准入、进程之间、最终必须完全空，
runner 不删除运行中或残留 socket 以换取通过。

## 5. 原费用与新增读取

H600/work540/final580 秒、8 GiB 内存、CPU200，以及原所有编译/测试/磁盘/IO 数值帽保持。
CLI8 10 件 payload 207848 B，连 9505 B freeze 共 11 件/217353 B；
17 次 bootstrap，已知原文加最大 65536 B AUTH 为 393415 B，小于原 2 MiB/32 次帽。
四件新 runtime 数据（3 Python 加 TEST_PLAN）、freeze 为新件；六件完整原 payload 复用。

静态 external 从26增为32，原26全部原值。新增 CLI7四原件、原 unit29 MF、
恢复 source freeze，共1437483 B，一次末尾复核后合计2874966 B。
十一动态恢复原件各受既有8 MiB evidence输入帽，双读最多184549376 B。
相对于 CLI7 的固定加动态新增读取上界187424342 B，仍进入原8 GiB/200000 read统一账。
两份既有 cache recovery 原件、四份 unit29 原件及原 tree/cache/backups/artifacts/
CLI/compiler 读取继续计费。若实际恢复任一原件超8 MiB，明确失败，不能截断。
成功完成和耗时不预保证；统一上限可在保留首错后停止。

正常八 Owner 命令各五件，共40，另 compiler2、RESULT1、manifest1，共44件。
原1 GiB write/output、8 MiB metadata、256文件帽保持。
新增 RESULT 只保存提取事实、pins、metadata、关闭状态，不重复嵌入整个旧大 RESULT。
原 FINALIZATION_FAILED best-effort 仍受同一累计帽，不覆盖已写原件。
任何失败保留首错及后续 cleanup/partial；不自动重试、回滚或清理。

## 6. 静态资格与后继边界

本次四目标 21 hunks、+298/−21 已逐字正反重构；三 Python 为20 hunks、+297/−20。
原 Owner 原文、六复用 payload、所有 exact 测试和命令表保持。
run 中原 closed_command/closed_h/saved_parents、旧失败准入、cache recovery、
environment、limits 十个函数逐字相同。
这些只说明源/JSON 一致性；未运行候选 Python、AST、H、Cargo、模型或 Rust 测试。

Root 核收实际恢复后，按 REQUESTS 唯一新 key 发起一次 CLI8，最终必须全六项通过、
八个 Owner 正常闭合、完整首末 guards 同时成立。
恢复成功不等于 CLI8 成功；旧 CLI7 失败不更名。
Native26 v3 仍冻结在其原前件，需单独明确的 CLI8 成功绑定后继，不能直接声称可派。
