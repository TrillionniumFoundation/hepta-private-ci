# F32 真实类型编译及九组合成测试：一次入口 V1

状态 SOURCE_ONLY：0 CI、编译、测试、模型或生产注册。四份 Rust candidate 保持原 tree 7fa4d34c39d4b428eadf8334bd8f942c9a46c3fe 字节。本包不是科研模型重跑或生产 owner/CAS 的资格。

## 触发及取源

仅仓库 TrillionniumFoundation/hepta-private-ci、分支 research/pft-joint-transport-20261229-9712，candidate 路径为 research/pft_stable_transport_20261230_9712/f32_full_vocabulary_cell_adapter_v1/candidate/。push paths 只有四份 Rust 和本工作流；不因文档/其他数据触发。无 workflow_dispatch/schedule/PR。job 要求 run_attempt=1，concurrency 排队不取消原作业。错误/UNKNOWN 不自动重跑、不换锁/工具链或删断言。将来改 CI 配方须同时更新 workflow 并重新审阅。

基线固定 92d7285263766dce888f7d18ec46f4e5f1960fa1。仅 sparse 取 226 文件、1,206,099 B，加四 Rust 36,425 B。真实 types 与可选 hia-native 的 Cargo.toml/src/build.rs 原字节；原根 Cargo/lock/config/toolchain 同时保全。non-cone sparse、depth1、LFS/submodules=false；已读官方 checkout 实现，sparse 默认 fetch blob:none。Git pack/tree 元数据、动作内部网络/重试不在上述源码字节中，不把它当网络实测。

新 RUNNER_TEMP create-only workspace：原 types 清单和源不改；四 candidate 按原相对路径放其 src/tests，不注册 lib.rs。根继承 edition2024/version0.0.0/Apache2/resolver2、四依赖、lints、dev debug/sha2优化均从原根摘取。members 只有 types 与可选 native，只选择 types，--no-default-features。native 不构建/执行，其外部 include/build 闭包未取得，不声称已验收该 feature。真实 types 自带 benchmark bin 可能被 Cargo 为 integration test 构建，但不运行；不执行旧单元测试、doctests 或 benchmark。

Digest32/StableId/sha2/pretty_assertions 都是真实依赖，无mock类型。is_zero(self) 与 into_iter().any / Option.is_some_and 的函数签名兼容仅是静态结论。Linux x86_64 原 sha2 asm feature 必须在实际 Cargo 输出中出现。

## 锁与补丁

4,123 B scoped Cargo.lock 不是原 426,853 B lock 原字节；含2真实本地package及17 registry package。每个版本/source/checksum同时核原锁及官方 crates.io-index；REGISTRY_SOURCE_METADATA.json 保留完整对应版本记录和Git blob。

17包为 block-buffer0.10.4、cc1.2.55、cfg-if1.0.4、cpufeatures0.2.17、crypto-common0.1.7、diff0.1.13、digest0.10.7、find-msvc-tools0.1.9、generic-array0.14.7、libc0.2.192、pretty_assertions1.4.1、sha20.10.9、sha2-asm0.6.4、shlex1.3.0、typenum1.20.0、version_check0.9.5、yansi1.0.1。

PATCH_CLOSURE_ANALYSIS.json 逐项保存原24 patch 的表/原文字/选中闭包相交结果，交集为空。cc不启用parallel/jobserver，digest不启用mac/oid/dev，generic-array不启用serde/zeroize，crypto-common不启用rand_core；因此不经这些可选边引入getrandom等原补丁。版本未升级；删除的是全workspace feature union的无关边。cpufeatures跨平台libc及native可选libc/sha2锁边仍保留，不表示本次实际编译。

完整原 Cargo.lock、真实 types Cargo.toml 与 scoped lock 进入结果artifact；每份.staged源及全部原源在编译前后读回核身份。Cargo若要求锁更新则保留失败，禁止自动generate/update或去掉--locked。

## 单次调用与网络

唯一获取：cargo fetch --locked --target x86_64-unknown-linux-gnu。
全新 CARGO_HOME、sparse registry、NET_RETRY=0、HTTP_TIMEOUT=20。此阶段确有公共依赖下载，不称无安装/网络；不装Rust、系统包、模型。cache中每份.crate整字节SHA/checksum/size及实际数目保全；body压缩字节不是HTTP/TLS/index/checkout wire bytes，未观测流量为null。失败的可见完整cache也核身份；不编造未完成响应。

唯一编译：cargo test --locked --offline -p codex-hepta-types --no-default-features --test f32_vocab_boundary --no-run --jobs 1 --message-format=json-render-diagnostics。
一次Cargo会运行多个rustc/assembler/linker，不能写成只有1次rustc。全部JSON stdout保全；package/version必须属固定锁，必须见真实types/sha2-asm/pretty_assertions，出现native编译即拒绝。只执行唯一f32_vocab_boundary二进制一次：--test-threads=1 --nocapture。精确9个test名与9 passed/0 failed/ignored/measured/filtered均为门；不另开 --list 或资格进程。

## 运行时与权限

checkout=11d5960a326750d5838078e36cf38b85af677262；upload-artifact=ea165f8d65b6e75b540449e92b4886f43607fa02。官方refs/commit/action.yml已读取。contents:read，persist-credentials:false，无repo secret。官方动作自己的正常服务凭据不进入编译/测试环境。

runner ubuntu-24.04。官方 runner-images commit3d8475659fdb1dd8d916b36210cc758e3907ef73 的文档blobd8d8a04be2bed68f5856f7dcf4fe59bdb8a174bb列Rust/Cargo1.100.1（image20261129.29.1）；这是文档观察，不是未来job实测。入口核Linuxx86_64、Python>=3.11、pidfd/subreaper；只定位已安装stable并读取rustc/cargo -vV，要求rustc>=1.96及GNU x86_64，记录实际版本/两binary SHA。缺失即失败，不rustup install/update。

原仓声明1.96.0，本轮是预装stable兼容性编译，不称原1.96重现；两binary hash也不等于整个toolchain/动态库/linker闭包。原toolchain文件保全、不放临时根，直接调用已定位的实际编译器。子环境只保留PATH、原HOME/RUSTUP_HOME、语言/TMPDIR与明确Cargo/Rust字段；不传GITHUB/ACTIONS token或任意父环境。编译显式offline；测试固定源无网络/模型调用，但不冒称操作系统网络隔离sandbox。

## 资源与完整日志

|阶段|次数|wall|CPU soft/hard（每进程）|AS（每进程）|stdout+stderr cap|
|---|---:|---:|---:|---:|---:|
|定位及版本|4|各15s|5/10s|512MiB|各64KiB|
|固定依赖获取|1|60s|15/20s|512MiB|4MiB|
|编译|1|150s|120/125s|2GiB|8MiB|
|原9组测试|1|120s|90/95s|256MiB|8MiB|

每阶段唯一Popen、管道输出、最多5s cleanup；继承单CPU affinity。CPU/AS是逐进程限制，不谎称并发树总内存只有2GiB。完整CPU由wait4原观察另计；单核+wall约束整体计算时间。fetch单文件32MiB、compile256MiB，test FSIZE0（stdout仍为pipe）。work逻辑文件最多20,000项/1GiB，每秒观察；这有采样间隔，不冒充精确磁盘配额，也不涵盖checkout .git pack。

最多7阶段，raw log总cap20.25MiB；7个stage checkpoint+prepared+final各1MiB，锁/清单小原件约0.42MiB，结果artifact配置上界<32MiB。每个root路径<=512字符、工具路径<=4096、版本文本<=8192 ASCII、compiler-artifact条目<=64且每项<=2048B、全局逐child wait4条目<=256；超限失败，原Cargo/版本日志仍留完整可用原文，不由丢字段伪造成功。子代记录超限时累计reaped CPU仍继续记，明示逐child原记录不完整。

log EOF/exit0与原文件读回SHA均须满足。超log cap停止并保存已收到前缀、seen bytes及实际文件SHA，标截断，不称完整成功。job硬wall12min，checkout各2min、主步骤7min、upload2min。主阶段wall和390s；单个失败即停止，cleanup不触发后续阶段。阶段wall是拥有handle后的监控及晚终态拒绝门，不是任意阻塞Popen/内核I/O的硬中断；Actions步骤硬截止独立存在。外层硬截断或文件I/O阻塞仍可能导致缺最终receipt；原Actions日志与已写checkpoint保留，不能将缺终态变为通过。

## UNKNOWN、收尾和费用口径

attempted在Popen前登记；拿到handle才returned=1。启动抛错且无handle不能证明0执行，terminal_unknown=true、完整CPU/RSS=null；不新key重启。没有尝试则CPU0、RSSnull。普通非零退出也保留真实wait4、stdout/stderr。

subreaper仅对本Python自有子代；timeout在原root未reaped时kill原group，再用pidfd核PPid=本进程后发signal，5s收尾。每次wait4给exit/user/system/maxrss，ECHILD证明自有进程已清空。完整成本仅在root已reaped且没有剩余自有子进程时成立。CPU是各可见wait4树资源之和；RSS取其最大，不是并发RSS总和。未知成本null、已reaped部分单列。cleanup错误和日志失败独立保留，不能由cost字段替代原exit0/EOF。

finally核未动CI源、真实original源、编译器实际读取的staged源、四candidate与lock，并核依赖cache。ordinary异常、编译失败、测试失败、timeout、资源/日志超限均保留阶段原日志/checkpoint，不改source或重跑。摘要只存异常类型及固定错误码；原子进程完整可用日志单独留存。CI_RECEIPT文件写失败仍向stdout尝试输出完整有界JSON，返回非零。

外层CPU/wall/RSS截止最终JSON序列化前；I/O helper计数不包括pipe写入、子进程内部I/O和最终receipt。checkout、动作服务、wire bytes、upload的未观测成本null，不称全workflow费用；Actions原步骤日志为另一观察层。每个阶段原exit/limits/wall/CPU/RSS保持独立，不把源码审核费用混入测试。

## 通过范围与准入

唯一9组合成检查覆盖绝对三行安装、全50304字节透明传递、route0/1/非法查询、坏返回原件、generation/fence、once-only pending与finish UNKNOWN。测试owner/native hooks仍是mock，不据此称真实owner权限/CAS/HIA kernel/模型或科研质量已验证。原模型研究结果与Variable24 UNKNOWN不变。

当前公开main存在已queued正常Actions；针对actions/permissions的connector读取被URL allowlist拒绝，不能推断Actions关闭或此次准入已成立。新workflow尚未推送/运行。Root审完整源和依赖投影后才决定正常单次运行。全部结果，包括锁/工具链/构建失败，必须按原件报告；当前均为未执行准备。
