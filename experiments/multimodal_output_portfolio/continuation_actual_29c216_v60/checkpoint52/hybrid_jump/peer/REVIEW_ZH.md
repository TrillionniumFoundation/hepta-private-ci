# Hybrid-jump v1r1：独立增量源码同行审阅

## 结论与精确对象

结论为 **ADMIT_CONDITIONAL_SOURCE_ONLY_HJ_B01_B02_REPAIR**。在本报告明确的源码范围内，原 HJ-B01 的关闭状态分开发布问题、HJ-B02 的 INPUT 快照及 PROCESS 来源漏链均已由 v1r1 关闭；未发现新增确定 must-fix。本结论不是安装、信号故障实验、producer、saved reader 或数学数值运行的 actual PASS。

唯一审阅源为 `ndu_theory/hybrid_jump_ndu_exact_v1r1`：

| 对象 | 完整字节数 | SHA-256 |
|---|---:|---|
| SOURCE_MANIFEST.json | 9,414 | c8ece65274a03cffb5fc595f6d530ebb3afc29edf4c7424cf512214898421640 |
| SOURCE_ORIGINALS.zip | 319,795 | 41a68cb329484fdd7d47a6971a9915aaac28cccb0e78e2396f3726a87ca0bab8 |
| 完整父差分 EFB491_TO_V1R1.patch | 20,055 | 6ab688cd9025cb70d39b7343de9ac120bdb8253f5c2a34f2ac5a3bc354d67de1 |
| 原完整 peer REVIEW_ZH.md | 20,608 | 98883589d3b93f8c328a7366ad2bbdc2aca51701fa1be60fb714eca6a491f43b |

旧 `efb491f2873abac6488a8fe964781f033bf7500ee545b7add302fcfbc5d9464a` 源与 HOLD 报告保持原字；本报告不回填其结论。新 actual 仍为 null，root 四项 review flags 仍为 false。

## 审阅覆盖与继承范围

先全文读了 runtime_hia 的原完整 peer，而后全文读本轮 `hj_runtime.py`、`hj_origin.py`、`hj_contract.py`、`INSTALL_SOURCE.py`，及未改的 `hj_io.py`、两个入口。上述七份活跃文件共 49,408 B。全文审阅新的 REVISION、资源说明、故障合同、执行合同、README、完整 20,055 B 差分，并核完整三份 normal、各输入及 root 模板。`READSET.json` 保存每项原路径、完整字节 pin、实际读取 token 和覆盖类别。

完整新源 49 payload 加 MF，共 50 ZIP 成员逐项 CRC、SHA、EOF、局部/中央目录及实际展开长度核对，且逐成员与当前冻结目录相等。20 个 Python 文件仅 AST 解析，没有 import 或调用。独立元数据脚本完成 1,695 条断言，其中包括 JSON 键唯一性、重复的逐成员关系等；这个数字不代表新增数学证明或科学案例。

完整差分独立从两份源 ZIP 重建，逐字等于交付 patch：旧 41 payload 中 31 件同字、10 件变化、0 删除，另有 8 件新增修订说明及原件。十个变化路径均在报告和元数据表列明；实质执行行为只落在 `hj_runtime.py` 和 `hj_origin.py`，`hj_contract.py` 与 installer 只有新任务身份。其他变化为模板路径、执行合同身份及文稿。

八份数学模块、固定 16 案例/16 负例输入、RESULT_CONTRACT 和 OUTPUT_INVENTORY 均逐字等于旧版。对这些未变数学，本报告继承原完整同行报告的适用范围，**没有把本次全字/AST比对写成再次独立逐式复核**。原 peer 已说明：合成的 16 个极限点、64 个有限步点及 16 个负例，不代表跳跃 BSDE/PDE 收敛、模型训练或真实输出质量。

## HJ-B01：完整 tuple 与重入关闭

原实现先令 `closing=True`，再赋 `close_end`；中间被 SIGALRM/SIGXCPU 重入时可能看到 `True/None`。本版初始化先令 `close_state=(False, absolute_end)`，然后才注册工作信号处理器。每次关闭统一发布：

`(True, min(previous_deadline, absolute_end, sampled_now + 60s))`。

因此任何可见状态都包含有效整数 deadline。`work()` 先拒绝已进入关闭状态的数学工作；`preserve()` 只读取一份完整 tuple，不再分别读 flag 与可空 deadline。所有普通异常的外层处理在 `str(exc)`、traceback 格式化与错误 I/O 之前调用 `begin_close()`；工作 alarm 自身也先调用它，再抛 TimeoutError。`finally` 只再次收紧关闭状态。

对同一 Python 主线程上的信号重入，设外层采样时刻为 t0，内层为 t1，t0≤t1。若外层在内层之前读取旧截止 D0、但在内层后才发布，则外层候选 `min(D0,E,t0+60)` 不大于内层候选 `min(D0,E,t1+60)`。若外层在内层之后读取截止，则显式 min 已包含内层截止。若信号抛异常而使外层不再继续，则也不存在晚发布延长。多层嵌套按同一关系归纳。这里 E 为入口起 180 秒；初始 D0=E。故逻辑 deadline 永不刷新延长，而且不存在原 `None` 窗口。

发布后将 SIGALRM、SIGXCPU 都设为 `os._exit(124)` 的 hard handler，按当前 tuple 截止重新计算剩余时间；非正则立即 hard exit。初始工作钟仍为入口起 120 秒，CPU soft/hard 90/120 秒。没有新线程或另一个可修改 close_state 的路径。

这是源码控制流及单线程信号模型的审阅。本轮没有实际投递信号或故障注入，也不把 Python/OS 调度延迟说成实时调度保证。内存不足、硬 CPU、平台强杀和已到 hard-close 仍可能只留下先前 fsync 的 prefix/H 日志，不能保证最终 archive/receipt 存在。新故障合同明确尚未运行，不应作为 actual 验收证据。

## HJ-B02：完整 INPUT/PROCESS 来源连接

新 `producer_input_snapshots()` 不再只比较两段 JSON 原字。它要求：

1. BEFORE/AFTER 全字相同，且 JSON 精确只有 `root_review`、`source_archive` 两个角色。
2. 每角色精确五键 `path/cap/pin/token/streaming_archive`；路径为本新任务固定路径，cap 严格 int 且分别为 65,536 和原 2 MiB，streaming_archive 必须是 False。
3. pin 严格解析，完整 bytes/SHA 与实际归档原文相等。REQUEST 对应 descriptor 全字段严格等于固定路径加该实际 pin。
4. token 为八个非负严格 int；检查正规文件、实际 euid、单链接与完整长度，再用递归精确类型的 `I.same` 将整条 record 与本次当前读取 record 全等。
5. 当前 producer root review 新增一次完整受界读取，必须逐字等于归档 ROOT_REVIEW；其原件进入当前 inputs，沿既有关闭路径再次完整读取并比较 token/SHA。当前 source ZIP 沿原当前 source_archive 输入读取，归档的完整 SOURCE_ORIGINALS.zip 字节必须与它全等。

`admit()` 已接收完整 source_zip_raw 与同一 inputs 对象，实际调用处参数顺序同步修复。新增 get_original 发生在当前 INPUT_SNAPSHOTS_BEFORE 落盘之前，所以新增角色也进入当前 before/after 的完整集合。并未通过构造无当前来源的摘要替代完整文件。

原 PROCESS 仍由 producer 在关闭阶段生成。本版显式要求 `process.source_manifest == 本轮 sha`，并保留原 CPU/AS 等资源、唯一 CPU affinity、nice、角色数学模块以及单次调用关系。producer SOURCE_BEFORE/AFTER/current 的全部源文件 pin 和 token 仍严格连接。改变 INPUT 中任一角色、路径、cap、pin、token、读法或 PROCESS MF，都不能仅凭 before=after 绕过这些门。

新增工作读取是 producer review ≤64 KiB，关闭时再读 ≤64 KiB；另完整读已入档 source ZIP ≤2 MiB。该 ZIP 的当前原字本来已读取；没有增加数学调用或新模型。它们计入原 120/60/180、AS 与完整原件帽，成功归档成员数维持 producer 45 / saved 34。

## 源容量、身份与正式 normal

本版展开 1,092,630 B **大于 1 MiB**；不能用“小于 1 MiB”概称整份展开源。实际原 installer 的每成员及展开总帽均是 2 MiB，运行时 `hj_io.SOURCE_CAP` 与 source snapshot/ZIP 展开门也为 2 MiB；本次完整字节数小于该既有门。未扩大合同。

| 项目 | 实际 | 对应原门 |
|---|---:|---:|
| 完整展开源（含 MF） | 1,092,630 B | 2,097,152 B |
| 源 ZIP | 319,795 B | 524,288 B |
| install stdin | 426,667 B | 1,048,576 B |
| 整份 install normal | 433,230 B | 本轮完整元数据核 <1 MiB |
| SOURCE payload / ZIP member | 49 / 50 | 至多 127 / 128 |

安装 normal 中完整 `args[-1]` 与 source/delivery installer 全字相等，`-I -S -B -u -c` 不变；stdin 与 INSTALL_INPUT 原字相同，严格 base64 解码后等于完整 source ZIP，MF/ZIP pins 一致。installer 对新目录 O_EXCL 写入、只做 CRC/SHA/AST、全字读回后只读，不导入项目。内层 30 秒 hard alarm、CPU15/20、AS256MiB、FSIZE2MiB；外层 H60秒/512MiB、单 CPU/nice15。不承诺安装一定在资源内成功；失败不得自动覆盖或换 key 重试。

producer/saved 两个 normal 的 host、解释器、完整 argv、cwd、stdin、MF、key、CPU、memory、nice、timeout 均独立重建后递归精确类型比较。唯一新任务为 `ndu-hybrid-jump-exact-29c21622-v1r1`，二角色 key 分别 `-producer-once-v1` 与 `-saved-once-v1`，独立输出 `producer_once_v1` 和 `saved_once_v1`。两角色内层 work120/close60/absolute180、CPU90/120、AS256MiB、FSIZE48MiB；外层 H210秒/512MiB，均未改。

数学 raw output 非退款总帽40MiB、一般单件1MiB、源ZIP2MiB、归档48MiB、成员128保持原字。source/input/current/whole archive 均在原截止内关闭检查。正式 source 模板的 MF/pins 为待填设计槽，delivery 已填精确冻结 MF/ZIP；实际 review、job、H 原件仍为空，不能直接把模板 dispatch 当已审实际。

## H 原文、完整保存与仍须满足的实际条件

原 H normal/start/status/logs 经完整原 text 解码，u64 保留 Python 整数，不经 JavaScript 数值重序列化。当前 `I.same` 递归检查精确类型，日志 offset/size/next_offset 明确 int，eof/output flags 明确 bool；完整 stdout 必须等于实际 receipt，stderr 必须为空。source/normal/receipt/report/member map/原 REQUEST/root collection 仍逐项连接，成功 H 的单一 job 必须完整、耐久、exit0，且无 timeout/cancel/automatic retry。

输入目录只按固定角色路径读取；source 目录才要求 exact inventory。没有为了兼容 provider 锁文件而放宽 source 或原件门。新 producer 的 root review 与源 ZIP 在 saved 时需要仍为同一完整原字与 token，不能事后覆盖或重新生成 review 后仍宣称 current identity 相同。

实际最小后续条件为：root 完整独审新源并填写四项真实 review；一次受界新安装的完整 source/receipt；一次 producer 实际成功、完整 H 原件和 whole45成员归档由 root 收回并签 collection；然后才有 saved 的真实输入与 review；最后一次独立 saved 实际完成及完整34成员归档/H回读。任一失败都保留原 key、原件和 prefix，不据本源码 peer 预填 PASS。是否另执行修订故障合同由 root 决定，本报告不补造其结果。

## 执行声明与交付

本轮只运行自有 `VERIFY_METADATA_ONLY.py` 及保存/打包脚本，使用标准库读字节、JSON、ZIP、AST。项目 imports=0，数学/producer/saved 函数调用=0，信号测试=0，H=0，Git=0。旧源、旧报告、新冻结源及其 flags 未修改。

新 peer 的完整原字读集、旧完整 peer ZIP、两源 ZIP、全差分、metadata 结果与本报告由 PEER_MANIFEST 和 COMPLETE_PEER.zip 封存。读集中的 token 是本轮实际读取时观察值，不冒称历史 inode。
