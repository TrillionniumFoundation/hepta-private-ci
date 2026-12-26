# Native26：实际 Native35 完成后的单 crate opt-in 资格入口

## 当前状态

本包仅是可审源码。Native35 v5 的 unit29、CLI6 实际结果、完整树及 H 收据仍为空，授权模板 approved=false。没有执行、安装、编译或 26 项实际通过记录。原 Native35 失败、旧 v16 失败和分开的 6+1+33 旧40覆盖均保持原义。

本入口只接受固定 source_v5 freeze（5977 B，SHA256 c6bdbc3a4edde8864c4da9d4cf143db28a3677d503c45a66d9ad4c0133795dd7）产出的成功 unit29_v5 与 cli6_v5。若前序另作新版本，必须另审路径/源 pin 后继；不能只把其它 H 填进当前空槽。

## 真实前件与顺序

admit_native35 完整读取两 RESULT、各自 before/after compiler JSON 和 unit29 SOURCE_TREE。逐项检查 29+6 精确名字、9+4 已闭合原 Owner 命令、原同源/输入首末、实际默认三产物、完整 2268 文件 cache、独立 CLI AppServer 组真实通过。CLI --version 不是这个门。这里只保存这些原件的 pin、读元数据和明确成功摘要，不把两个旧 RESULT 全文重复嵌入新 RESULT。

本 H 随后重读同一当前 compiler 的 97 路径/对象、当前 cache 和三个默认产物。沿原 process observer 两次有限当前观测，保留不可读 cwd=unknown 及历史 group_absent=false；未声称全机无 writer。增加前序 v3、v5-unit29、v5-cli6 的精确 unit/cwd 范围。

完整 21-root scan 与增量空闲门在写源码前完成：A 为本 H 新完整样本，G=12GiB-A；新鲜 F 必须满足 F>=G+2GiB。v5 Owner/meter 原字外部复用，含名义 1s cheap-free、完整 scan 控制点与原 kill/drain/wait/ECHILD/EOF。该余量没有独占可用盘、外部写者或硬实时反应保证。

## 唯一源码安装

installer 先在宿主完整 tree_identities 核对已通过 Native35 的 10494 文件 / 110737433 B，实际读两 hook 父文件并逐字重构原 3 个 insertion hunks。确认 8 新路径不存在，再将两个原 hook 全文备份到本次 output。

随后仅创建 8 个冻结 Rust 文件，并一次性替换 Cargo.toml 和 lib.rs 的已核候选。10 个候选全文 86117 B；备份 11605 B；净增 74512 B。所有其它文件保留原字，预期完整后树 10502 文件 / 110811945 B。两处旧文件以新 staged 普通文件、同文件系统、原 pin 再核、rename 和目录 fsync 处理；每步 attempt/verified/write 留痕。失败保留部分树和备份，不自动 rollback 或重放。

Rust 数学核、26 用例、8 个模块、原 cfg feature 与 3 个 hooks 全部来自原冻结包 1e410d69eaef6a5c39bfb09ae3c16ec58f6824f6 / core986b3a7047681f007a8632c45df685ddb79a863b，未修改算术、oracle、名称或预算。旧规划 bf208da65a9b8fe44feb4347957778e3f5752937 的旧建议 v1 路径不再作为实际前件。

## 三条命令及产物

复用原 worker_checks.command 和 source_v5/owned_command.py，不创建新 Owner：

1. 单次 cargo test --locked --offline -p codex-hepta-ndu --lib --no-run --features finite-recursive-v1 --profile ci-test --target x86_64-unknown-linux-gnu -j 1 --message-format=json。
2. 从该次 Cargo JSON 唯一成功 lib-test 产物执行 finite_recursive::tests:: --list --color never。
3. 同产物执行同前缀 --test-threads=1 --color never --format pretty。

feature 默认仍关闭，没有新 dependency 或 lock 修改。只接受实际 manifest/src/lib.rs、target.kind=[lib]、profile.test=true、features=[finite-recursive-v1]、非空 executable 和 target 内原路径；完整 pin 与 metadata 从选出到执行后保持。新 feature 产物路径必须不同于三件默认产物；这三件旧默认产物也在本 H 前后全读核同。旧产物不会被当作新 feature 资格。

发现列表必须恰是原 26 个完整名字，运行必须恰有 26 个独立 PASS、无 ignored/失败/空过滤成功。旧同 crate 测试只被编译并过滤，未宣称重跑通过。原 Rust TEST_PLAN 模板中的 terse/nocapture 不是本次 argv：EXECUTION_PLAN 明确使用已有 Owner 的 pretty 完整名字解析形式，测试主体和集合不变。

## 收尾与预算

8 个 native 源文件 181576 B（7 payload+freeze）；另由 Root 填写一份 AUTH。固定外部 24 文件共16037836 B/遍，动态实际证据7件，各受原8MiB单文件证据帽，全部前后全文与 metadata 核同。Bootstrap 18 次读取、固定355234 B加实际AUTH，仍32次/2MiB。

H1800s、work1680s、final1760s、8GiB memory、CPU200；compile1500s/list10s/run60s 都受统一剩余 work。原8GiB Python read/200000 calls、1GiB Python write、8MiB累计 JSON metadata、1GiB output/256文件、aggregate20GiB/active12GiB均保持。原 source/profile/cache/tree/产物门仍可能因时间或 IO 上限拒绝；本包没有编造完成所需峰值或时长。

正常固定输出基数21 regular成员+OUTPUT_MANIFEST（3命令×5原件、两个compiler快照、完整SOURCE_TREE、两个父源backup、RESULT）；真实临时残留也必须进入原有输出枚举。RESULT先冻结 strict JSON snapshot，再核原序列化字节与解析对象。原 RESULT/manifest/late-finalization 尾段逐字复用；任何晚期 gate 失败仍失败，不把已观测26 PASS升级成整体成功。

## Root 唯一执行

Root 审全包并正常发表；只有同一 v5 两前序真实成功并完整核收后，才能填 AUTH 的两 result、一 tree、两 H 空槽，approved=true，记录其真实 hash。固定源码全读回后按 REQUESTS 唯一新 key 执行一次。当前模板不可派发；本作者未写宿主、未运行 H/Cargo/模型、未修改 ref。
