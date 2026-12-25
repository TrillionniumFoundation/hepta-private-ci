# Rust 两阶段入口 revision 02：接收后的 filter 范围准入

## 状态与原件

本目录是独立 create-only v2。原 v1 的全部源、清单和 F1 独审保留。
本修订只创建文本并完整读回；没有运行候选 Python、AST、Git、Cargo、Rust、测试或 H。
F1 是静态发现的获取范围合同缺口，不把 v1 描述为已经执行失败的 fetch。
Root 独占实际源码发布与两阶段调度。build 模板必须等新的 materialization H0 和完整 RESULT 才能绑定。

原源目录：
/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v1/source_v1
原 SOURCE_MANIFEST：2519 B / 8823c27da86656456507dbef6e51801fe2330f69ad4fe8301363352327280a67。
原 SOURCE_FREEZE：5113 B / 1a400ca0d082ea0a3481e44be238661da46b36e68594675195a2917350c35bb5。
原 peer REVIEW：8524 B / 6855d90e0affc6b9fd019a99d1ff7d5ce88a2bca0848558afe63d57d9ada3527。

## 确切实现改动

materialize.py 只增加两个代码块，共52行：结果的部分状态，以及首次固定 fetch 后的准入。
先复读原 owner 已 fsync/关闭的 fixed_tree_fetch.stderr.bin，逐字比较长度和 SHA 与真实 receipt，
同时要求实际返回字节等于保留字节以及该流 EOF。原 owner 的 passed 还已要求双 EOF、
整数 exit0、wait/ECHILD、进程组消失、无首错或 cleanup 错。
只匹配 Git 公开源码中明确的“filtering not recognized by server, ignoring”警告；
匹配结果和 stderr pin 保存，正文不复制到公开摘要。

若没有该警告，增加一次同 owner 的本地完整对象枚举：
["cat-file","--batch-all-objects","--batch-check=%(objectname) %(objecttype) %(objectsize)"]。
实际 argv 没有 shell，也没有 --filter / --filters / --textconv / --unordered。
读取全部本地对象，包括不可达对象；每个对象只列一次，按完整 hash 顺序。
校验完整 inventory 与 owner 的 stdout 长度、SHA、保留长度及 EOF 一致，
末尾必须有 LF，行格式是40位小写 SHA1、四种真实类型之一、至多20位规范十进制尺寸。
随后要求对象 hash 严格升序、所有对象类型仅 commit/tree，并包含指定的 commit 类型对象。
任何 blob/tag、坏记录、重复/乱序、缺少固定 commit、不完整流或 deadline 失败均抛出原首错，
不进入 selected_blob_fetch。objects_checked/object_types 保存已检查的实际前缀，不冒充整表通过。
只有完成全部枚举、固定 commit 在内且末次 deadline 通过，filter_admission.passed 才为 true。
原 fixed_commit 原文 Git SHA1、完整 topology/尺寸库存和逐 blob 内容校验在其后照常执行。

byte_inputs.py 和 run_stage.py 仅变新 owned root；
build.py 仅将它精确核验的 materialization idempotency key 改为本次 v2 key。
三个未改 Python 是 blob_sink.py、prepare_cache.py、build_profile.py。
原 owned_command 外部7723 B / 205aab0a1bb7bc97a74d7fbe0b697b44dfa362ccdd93753c34758139ab609391 全字节不变。
SOURCE_SELECTION/CACHE_PLAN/TOOL_PLAN/REUSE_MAP/READ_IDENTITIES 均沿原字节；
最后一件仍是原已完成来源观察，不冒称本轮新增扫描。
完整 diff 为 REVISION_02.patch：4 Python 5 hunks +55/−3，加协议2 hunks +15/−2。
REQUESTS、AUTH、SOURCE_FREEZE 和本清单按实际新文件/root/key 重绑定。

## 保证范围与不保证的范围

这是 fetch 返回之后、选择 blob 请求之前的内容准入。
它证明该次已收到并由 cat-file 枚举的对象集合只有 commit/tree，不能证明服务端在发送前接受 filter。
服务端可以先发送未过滤数据；接收后拒绝不会撤回已发送字节。
未增加取消 filter 的备用请求、自动重试、另一账号、protocol trace 或个人 config/凭据读取。
原三个允许联网的 Git 调用保持为 ls-remote、固定 commit fetch、选中 blob fetch；
新增枚举是本地调用，GIT_NO_LAZY_FETCH=1 与新空对象库/空模板前提沿原入口。
明确忽略警告只是一条附加拒绝门；不依赖英语警告覆盖所有服务端实现，
真正的对象范围门不允许存在 blob/tag。
本版不把 Git 内部实际网络字节写成0，也不声称完整公网传输前界。

## 新增有限费用，原上限不变

- 两阶段仍各主体540秒、收尾580秒、外H600秒、CPU200%；物化2 GiB、构建4 GiB。
- 原 Git 对象库1 GiB每秒采样/最终门，cache+target2 GiB门均不变。
- 新枚举 stdout最多16 MiB、stderr最多8 MiB，完整 owner 日志与 receipt保留。
- 最短合法记录48 B；16 MiB最多349525条，逐条运行原绝对deadline检查，无跨执行累计余量。
- 新 fetch stderr 完整复读最多8 MiB、8个1 MiB block加1次 EOF探针，
  实际返回字节与9次以内读取计入原 Python 8 GiB/200000 calls，不提高帽。
- owner 内部 retained stdout 复读与 Git 内部 IO 仍按原合同单列，未冒充 Python IO字段。
- 新结果仅增加部分准入小对象；32 MiB单件元数据、自有1 GiB写界和既有收尾函数不变。
- 不新增依赖、源码文件选择、Cargo feature、测试、模型或科学预算。

## 可证伪分支（设计说明，未执行测试）

1. exit0且保留忽略警告：server_ignored_blob_filter；inventory未运行，selected fetch未运行。
2. 无警告但完整 inventory含 blob/tag：类型门拒绝；原对象与已读类型前缀保留。
3. 全部commit/tree但没有固定commit：received_fixed_commit_present拒绝。
4. 缺EOF/哈希错/缺LF/坏尺寸/重复或乱序OID：相应完整性门拒绝。
5. 只有commit/tree、固定commit存在且全部流/时间门相等：仅此物化子步骤通过；
   后续原源码/补丁/cache/工具链和实际H0仍全须通过。
6. 新命令失败、流超帽、读/close错或收尾失败：沿原owner/finish保首错与实际流，不继续阶段。

## 主来源说明

Git 官方手册 git-cat-file 的 --batch-all-objects 说明全对象枚举、默认 hash 顺序及不按 replace 替代：
https://git-scm.com/docs/git-cat-file
Git 固定公开 v2.43.0 fetch-pack.c 的 send_filter 在不支持时只发上述 warning：
https://raw.githubusercontent.com/git/git/v2.43.0/fetch-pack.c
这些用于核实命令语义，不替代本机固定 /usr/bin/git 的 SHA，也未据网页版本声称本机安装版本。
本地 executable 仍4551864 B / d568b97d259381d6dc350a67339e62f1043b8136a08783e1a956e0b80907aac7。

## 后续真实 gate

原 real codex-hepta-ndu crate、完整 workspace/Cargo.lock/BUILD、Rust1.96、离线缓存及八例合同不变。
原 Python40 和本文的六分支都不能替代真实 Rust 编译/八例结果。
未取得本次两个H0以前，实际编译/测试通过仍为未知；真实MAC、decoder及完整策略producer仍未闭合。
