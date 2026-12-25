# Rust build-only v4 独立源码审阅

## 结论与范围

在本报告列明的完整源码及精确差分范围内，未发现新的确定执行阻断。v4 将“个人缓存必须保留物化时的旧 metadata”改为“原内容 pin 不变，本次完整首遍建立 metadata 基线，末遍与该基线相等”，并在比较前保留已返回观察。原失败不被改写，原 owned 两名硬链接及唯一 LICENSE 链接门保持。

这是一份源码静审，不是 v4 构建或测试通过证据。本轮未运行 H、Git、Cargo、候选 Python、import、AST、Rust 编译或任何测试；没有改作者源、旧输出、target、个人缓存或控制侧件。Root 仍须填真实 AUTH 并唯一派发；新成功只由实际终态、原件和全部收尾门决定。

审阅源根：/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v4/source_v1。
SOURCE_MANIFEST.json 为 2740 B / ec08b3bce5eab0101911077d9c9b81c40f2ea569f04c48482d12479e168f6fd0。
SOURCE_FREEZE.json 为 12896 B / ad65e5bec4ca5f378cb479ac701bf73530361898360118d0dec55f71fa6c020d。
REVISION_04.patch 为 13941 B / 3cdabc590112a7b3459b2ebfac71c82bfc723f9226a58497439b69bed48bfefb。

完整读取 v4 的 22 件、178030 B，另完整读取 v3 的 12 个父文件及 freeze/manifest 共 14 件、131781 B。合计 36 个不同文件、309811 B；首末两次全文、UTF-8 长度、SHA256、version、EOF 全相等。READ_IDENTITIES.json 逐件记录本审的实际读取；作者自己的 READ_IDENTITIES 只是被审材料，不代替这些独立读取。

## 精确修订和身份闭包

| 文件 | hunk | 增加 | 删除 | 独立核对 |
|---|---:|---:|---:|---|
| byte_inputs.py | 1 | 1 | 1 | 仅当前 SOURCE 根 |
| run_stage.py | 1 | 1 | 1 | 仅当前 SOURCE 根 |
| build.py | 3 | 3 | 3 | build 根、结果 schema、target_v4 |
| owned_cache.py | 4 | 32 | 4 | 两遍当前 metadata 基线及观察保存 |
| resume_admission.py | 6 | 53 | 15 | 实际 v3 H1/完整结果与旧谱系接合 |
| 合计 | 15 | 90 | 24 | 五父文件正反向逐字重构相等 |

7 件复用的是 4 个 Python（owned_command、cargo_disk、prepare_cache、build_profile）和 3 个 JSON 计划；均与实际读取的 v3 父件逐字相同，不能将其写成“7 个未改 Python”。v4 共 9 个 Python，freeze 中有 17 个平面文件，external_files 有 51 项。

外部表相对 v3 恰移除 v2/build_run_v1/RESULT.json、加入固定 v3/build_run_v1/RESULT.json；其余 50 项 pin 完全相等。本审核的是表和调用语义，未重新读取这些 50 项的全部真实内容、全部 10453 树或 1278 个缓存对象，不把来源表核对扩大为当前运行库/依赖已实际准入。

## 个人缓存当前 epoch 的完整性

首遍先登记 complete=false 的状态，再核原 CACHE_MANIFEST 的 copied_files 与 copied 名称集合恰为 1278。每项先核 owned 副本的原 pin，再记录 personal read_attempted。read_file 正常返回后，observed_pin、observed_metadata、旧 materialization_metadata、run_before_metadata、原字节比较和全部历史差异字段，在抛出业务比较错误之前已进入 CHECKS。

原个人内容仍逐项要求完整 bytes/SHA 与固定物化表相等。历史 stamp 的 dev/inode/mode/uid/gid/nlink/size/mtime_ns/ctime_ns 不被覆盖；允许的跨 run 漂移显式记在 historical_drift_fields 和 historical_drift_relatives。它不只豁免 allocator-api2，也不把其余漂移隐藏。canonical 路径、regular 文件、fd/path/stamp 稳定读、完整 EOF 和原 personal single=False 读规则保持。

只有 owned_pairs 全 10 项、copied_checked、personal_sources_checked、personal_reads 全部达到 1278，且完整循环正常结束，首遍才置 complete=true。build 在首遍返回之后才进入版本命令、编译和测试，因此部分首遍不能产生实际编译许可。

第二遍先要求 CHECKS[0].complete，并从同一首遍 observation 的 observed_metadata 建字典；名称集合须与原 copied 集合完全一致。各项仍核原 bytes/SHA，然后要求当前 metadata 与此基线相等。它没有使用第二遍值覆盖首遍、没有 fallback 到历史 stamp，也没有重建新基线的分支。第三次调用被 two_cache_identity_passes 拒绝。

若 read_file 本身失败，观察保留 read_returned=false 与 null pin/metadata，IO 按已发生工作保留；不能伪造未正常返回的完整摘要。若读取成功后 SHA 或 stamp 不同，实际返回值已记入观察。首遍中途失败时，最终检查会明确报 cache_first_pass_must_be_complete；build 保留先前 first_error，同时记录新的 final_error，不把不完整首遍补成成功。

两次快照不是排他锁，也不证明两观察之间没有所有外部修改。实际构建使用的仍是固定 owned 副本；本次准入只声称固定字节与本次前后 metadata 相同，协议对此范围写得准确。

## 两类 owned 链接与磁盘边界保持

pairs() 的语义正文未改：恰五个固定 Git commit 对应的 10 个 .pack/.idx 主名及其唯一 owned checkout 别名；完整相同 inode/stamp、nlink=2、uid/gid=1000、mode=0600、两名独立全文原 pin、末次稳定和前后 pair 记录相等。其它 owned 副本仍走 single=True。没有扩大为任意硬链接例外。

CargoDisk 未改，仍仅接受固定 nucleo matcher/LICENSE → ../LICENSE 的 10 B 原始链接文本、原探针 metadata、普通 owned 目标和固定两个 Git tree mode/blob 行。目录 fd 的 O_NOFOLLOW 规则和未知 symlink 拒绝保持；不跟随一般 Cargo 链接。目标全文 SHA/Git blob 与原 checkout/commit 绑定保持。

总量根仍为 v2/execution_assets_v1，因此旧 cache、失败 target、可能存在的 target_v3 和新 target_v4 都计入原 2 GiB 采样与最终严格扫描；没有删除或排除旧失败目录。按路径重复计算硬链接大小是保守计费。采样明确不是原子文件系统峰值保证。

## v3 实际失败与旧谱系

resume_admission 新增固定 v3 job 1a2ab0f545c-d253-22672、digest 0070ff3baf6191ce460d387125ca5300431cb1377675cf542eed0033673bfb8f 和完整原请求；必须整数 exit=1、三终态旗标与双 EOF。固定 v3 RESULT 为 3605923 B / 00ae9af415ccb92933146daf1bc685d42b38c240af884d72c27094c1533ebe0c。

源码要求该结果的 first_error/final_error 均为 original_cache_input_unchanged、五阶段全 not_run、两个缓存检查为 incomplete/21/20/10 且指向同一 allocator 路径、source/tree 首末相等及 10453 项。这里消费已有闭合失败，不根据事后 inode 观察倒填原 v3 未保存的失败时 metadata。

v2 失败结果的本轮读取槽被 v3 完整结果一换一替换。旧 v2 H1、原 RESULT pin、阶段、925 B compile receipt、原成功物化 H0/结果和探针 H0/完整 3376 B stdout，通过 v3 已保存 lineage 与本次 AUTH 严格接合；925 B receipt 仍从原路径完整读取，且须与嵌入内容相同。v2 RESULT 本轮不重新打开，这个范围在协议中明确。

cache_failure_work 单列保存 v3 的错误、阶段、部分缓存记录、IO、IO_before_result 与 wall。旧成本没有从本轮中扣除或归零。本审没有再次读取 3.6 MB 失败原件或查询 H；其历史实际事实来自 Root 已闭合材料，本审独立核的是固定 pin、字段谓词、整值相等链及来源表替换的实现。

## 资源、真实 crate 与失败收尾

原 work540s / final580s / H600s、4 GiB、CPU200 未提高。bootstrap 64 次/4 MiB，运行读 8 GiB/200000 calls、写 1 GiB、单 metadata 32 MiB，原源码树 128 MiB/12000 项均不变。三处旧结果替换分别增加 28406 B，总 85218 B；两种大小的 1 MiB 分块和 EOF 请求数相同。源码/文档自身的其它字节变化仍计入实际 IO，不能把 85218 B 当全部运行费用差。

新增观察最多两表各 1278 项，使用原 PRE_RESULT/RESULT 输出及大小门；无新独立 runner 或个人缓存复制。first_error、incomplete/not_run、close cleanup、FINALIZATION_FAILED 和 stdout flush 后的 final deadline 路径保持。CHECKS 在最终汇总中保存，所以正常 Python 异常不会仅因业务比较失败而丢弃已登记观察；外部强杀等仍不能由源码承诺完整结果。

实际 Rust 路径保持原 workspace、Cargo.lock/BUILD、codex-hepta-ndu/lib.rs、1.96.0 工具链、--locked --offline --no-run/ci-test/x86_64/-j2 以及原八测试过滤器和精确八名称/完整终态断言。离线 Cargo 配置没有改变；这里不将其夸大为整个 OS/任意 build script 的新沙箱证明。

v4 没有 materialize 路由；成功的 v2 树复用，唯一新 target 为 target_v4。未运行的八测试仍不得用旧 Python 40 项、纸面用例或本静审代替。缺依赖、超时、编译错误、测试失败、来源改变或最终门失败，均只能保留真实非零结果。

## 审阅结果

本次授权的最小缓存 epoch 修订、v3 失败绑定和旧链接/预算/八测试合同在源码层相接，未发现新的确定阻断。原 v2/v3 失败保持；新 v4 的实际编译与测试结果尚未知。没有新增测试执行、扩大读取个人目录或修改任何认证/权限。
