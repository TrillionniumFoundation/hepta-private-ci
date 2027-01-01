# Physical4 会话本地 R1：固定原件的四物理块重放

状态：PREPARED_NOT_EXECUTED。本包是独立的本会话本地适配，未执行科学、Python AST/import、资格、模型、求解器或 RNE。原 Colab V1 和它的请求保持原件；本包不能记为 Colab 完成，也不改变任何旧 UNKNOWN。

## 1. 唯一改动范围

原最终入口树 e93896c691ef9a6853c47e760fe95cff96b34ab5 是本版父对象；原 raw-retention 树为 53596b5f98bb138067e634137cd9767fe8eb404c。LOCAL_R1_EXACT_DIFF.patch 保存完整差异。数学 physical_replay.py、affine_actual_spec.py、raw_archive.py、容量证明数据、原科学 freeze、INPUT_BINDING 和 cleanup 均逐字不变。

只把 raw driver 的一处版本门以及 owning outer 的两处版本门从 CPython 3.13.18 改为 3.12.16。原 raw driver 其余字节不变。运输层把四次固定 HTTPS 下载替换为四个原名本地文件的只读、完整身份核验、create-only 复制和读回。对应 task/request/schema、入口参数保留、实际运行时记录及两层 freeze 引用同步版本化。这些修改不改变算术、输入 SHA、1 prepare + 4 generate + 1 merge、完整 4/4 门或限额。

固定解释器为 /opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python；入口拒绝其他解析路径/版本，要求 Linux x86_64、小端、-I -B。不自动寻找替代环境，不安装依赖。root 曾观察该解释器可用，随后环境离线；这是历史环境证据，不能保证派发时可用。

## 2. 四原件和本地交接

调用使用 --inputs ABSOLUTE_DIRECTORY。目录必须绝对、已存在、解析后等于给定路径、非符号链接、可打印 ASCII、长度不超过 1536。只读取 INPUTS_LOCAL_V1R1.json 列出的四个原名，不探测其他位置，不扫描或推测 SUMMARY/OUTER 路径。四件合计 2,880,097 B。

每件以 O_RDONLY|O_NOFOLLOW 打开，核普通文件、固定字节上限、读前后 dev/inode/size/mtime/ctime 和实际长度，记录 read 返回字节后再检查身份。完整 SHA/长度必须等于原 INPUT_BINDING。目标用 xb 创建，记录 write 返回字节、flush/fsync/close，随后完整读回并核 SHA 与原字节相等。任何缺件、变化、超时或差异在科学子进程前拒绝；不重命名替代、不续传、不网络获取。源输入的原 URL 仅保留为来源元数据。

外层会把已核输入复制到自己的 assets，原 raw driver 再保存其固定 INPUT 原件。成功归档保留正确的 science/INPUT 一份；准备失败时保留当前 assets/partial，不把 partial 当已验证输入。原输入取得成本、复制/读回成本和科学解析成本分开，不把文件复制算成重新求候选。

root 已报告 INPUTS_LOCAL_V1R1.json 的四原名输入在固定目录 create-only 就位并全 SHA/完整读回一致。本准备 agent 未重复读取输入；REQUEST_LOCAL_V1R1.json 的 source/workdir 指向同一独立 R1 目录，入口源仍待 root 物化，实际请求尚未执行。

## 3. 一次子进程与预算

单一入口 PID 做本地准备、owning outer、归档。若直接调用缺 -I -B，则 execv 替换自身并保留 --inputs，不增添 wrapper 子进程。正式请求已经带 -I -B。科学仅一次 Popen，仍运行原 raw driver，数学核心不重新求解。

保持原预算：父 CPU 220/230 s、AS 512 MiB、FSIZE 32 MiB、NOFILE 128；科学 child CPU 120/125 s、AS 256 MiB、FSIZE 8 MiB、NOFILE 64；CORE 0、单 affinity、nice 至少 15。AS 不等同 RSS 限额。原正常 profile 名称仅作为资源数值来源，normal_profile_applied=false；本地没有申请、改变或绕过 provider profile。

准备独立 30 s，child 独立 150 s，owning 阶段 alarm 175 s。cleanup 至多 5 s/1000 poll，后续 drain 至多 2 s；源/输入/证据后读至多 20 s，归档至多 40 s；最终成功额外保留 elapsed<595 s 的历史总限。迟到终态拒绝，不扩时或自动再派发。

科学 stdout/stderr 均 PIPE，各 65,536 B，加一字节溢出证据；完整成功需要 exit0、真实 wait4 终态、双 EOF、原科学门全部通过。Popen 返回后立即登记 handles，清理 helper 原 68fb08 字节不变，只操作本次 owned process group。Popen attempted 但无 handle，或仍未确认终态，均 UNKNOWN；完整 CPU/RSS=null，已观察数据单列，不推断未启动且不得重放。未 attempted 则 CPU=0、RSS=null。

## 4. 完整留存和费用口径

固定有理 token 容量证明继续约束原 raw JSON：每个完整回复上界 2,503,109 B，driver 留存门 3 MiB，原 core 通用门 8 MiB 不改。若推导界失效但 core 已正常返回不超过原 8 MiB，保留完整 bound_failed 原文后停止，不裁剪成摘要。

完整归档保留 common、四 packet、四 reply、merged、TRACE、STATUS、四原输入及固定科学源，并保留 source ZIP、准备/父 INTENT、owning receipt、日志和实际身份。所有 JSON 原字节 ZIP_STORED；未知活目录隔离。source 解包 92,529 B/10 成员，ZIP 93,759 B。完整归档理论上界仍为 30,274,145 B，小于 30 MiB；加最终 OP 最多 524,288 B，合计 30,798,433 B，小于 32 MiB。R1 增加的 freeze/路径/运行时元数据均仍落在原预留 source 128 KiB、准备 64 KiB、父 INTENT 16 KiB 和最终非 owned 64 KiB 内。OUTPUT_BOUNDS_LOCAL_V1R1.json 给出原分项，不依赖压缩率。

TRACE 的 io 在其自身 store_raw 前序列化，不包含 TRACE 写/读回、STATUS、stdout 的全部后续动作。完整 child CPU/RSS 来自 wait4；父 self 截止最终 OP 序列化/写/flush前，同 PID 的准备/归档分阶段重叠，不能相加。本地原件/副本的 read 返回字节与身份重哈希计数保留；无 HTTP body/网络请求。外部 executor/service/观察费用未知仍 null，不伪称全系统成本。

最终 OP 文件和完整 stdout 独立尝试。文件写失败在对象加失败后重新编码，仍尝试完整 stdout；flush 失败 exit 非零。inner<=384 KiB，最终 OP<=512 KiB，无仅 hash fallback。原 OS 错误有限投影的范围不变：完整有限事件 stage/type/原文本长度与 SHA，加少量原文样本；不声称保存任意外部原错误全文。科学原 JSON 不截断。文件系统故障或 fatal kill 可导致 partial，按实际报告，不虚构持久化成功。

## 5. 通过门与结论边界

必须同时满足：四件原身份、source/input 前后身份、child exit0及双EOF、prepare1/generate4/merge1的 attempted=returned=validated、四完整 reply 与 merge、共同 parent/constraint/source/context、完整归档读回、无错误/UNKNOWN。只在 4/4 齐全时作原核心精确可行/最小范数声明，中途仅局部记录。

这是同一物理坐标分块、单进程科学 replay；不是四个独立主机、WSP 部署、跨运营商通信或实际 active 权重切换。不重算 Schur 候选、不重复 native88、不读取 checkpoint/NPZ、不改变已验证 F32 候选或64新输入。真实算术、耗时、回复尺寸及运行成功仍等待 root 的唯一实际执行。
