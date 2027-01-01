# Physical4 正常 Colab 最终入口 V1

PREPARED_NOT_EXECUTED。仅完成 Functions V8 的 UTF-8/CRC/SHA、ZIP_STORED、Base85 与模板替换；0 Python AST/compile/import、0科学/模型/solver/RNE/HTTP资产取得、0 H staging/plan/execute。root 全文审阅后独占唯一派发，旧 UNKNOWN 不变。

## 固定链和资源

physical4_public_entry.py 在同一 Python PID 中做下载、owning outer、归档；入口缺 -I -B 时 execv 替换自身，没有另起 wrapper。source ZIP 为 9 个绑定文件+BUNDLE_FREEZE，共10成员。原六源/raw freeze 115729cb8eafa818f5064ef42d0c8adb08a3d52635134ef23e7ee72d2071e151 与 cleanup 68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2 逐字不变。

四输入共2,880,097 B，只用 INPUT_BINDING 固定commit/URL，至多各一次 HTTPS GET。禁止redirect、自动retry、range、安装、凭据、checkpoint/NPZ。size+1/完整SHA/关闭fsync/读回SHA全部通过才启动唯一Popen。源和输出create-only。调用仍 prepare1、generate4、merge1；4/4完整共同context/parent/constraint/source gate沿原core，不重新求候选，不称真实WSP/多机/CAS或F32最优。

固定CPython3.13.18/Linux x86_64/小端/-I-B，单affinity、nice≥15。父CPU220/230s、AS512MiB、FSIZE32MiB、NOFILE128；child原CPU120/125s、AS256MiB、FSIZE8MiB、NOFILE64；CORE0。已有更低硬限不放宽；AS不等于RSS上限。父子分别限制CPU，同一affinity，不能把一个CPU限额当两者合计费用。

准备30s，socket≤min(10s,剩余时间)；child独立150s，outer阶段alarm175s；原cleanup≤5s/1000poll，随后drain≤2s，后读/证据≤20s，归档≤40s。profile600s，最终成功另须elapsed<595s。迟到terminal/EOF拒绝，不加时或换key。

## wait4、日志和UNKNOWN

stdout/stderr均PIPE，每份≤65536B；Popen后立即登记两handle，即便selector初始化失败仍清理/关闭。完整成功要求wait4自己的child终态、exit0及双EOF。正常轮询保留真实raw wait status；仅cleanup观察终态时原helper不提供raw status，该字段null，不伪造。冻结科学child没有后代，wait4计其完整Python进程CPU/RSS；child wall含finally清理。

Popen attempted但无handle或未确认terminal：UNKNOWN、完整CPU/RSS=null，已观察reaped数据另列，不重放。未attempt则CPU0/RSSnull。cleanup只作用本次owned process group。known failure亦可归档，不能由archive完成推导科学成功。

cleanup原件不改；输出错误投影保留全部≤1002事件的stage/type/原文本长度/SHA，另保留≤8条各≤128B精确样本，其余OS原错误文本明确省略。没有裁剪科学JSON或输入。其他ordinary错误只保留有限类型/code/errno/HTTP status。

## 留存、截止点与通过

原driver保留完整common/packet/reply/merged/TRACE/STATUS、输入副本及六源。固定3MiB界若违背但仍≤原8MiB，完整bound_failed原文保存并停止，原core通用门不改。新collector复用冻结raw_archive.FILE_CAPS，加入运输证据；没有调用旧pack_terminal，因为cleanup终态不提供该旧API所要求的raw status。新入口只在真实child_terminal_received后读科学文件，UNKNOWN活目录隔离。此处明确接续并取代旧准备稿§7尚缺outer的说明，原文件不覆写。

所有原JSON逐字存ZIP_STORED，逐成员SHA和整个ZIP SHA；已有正确science/INPUT副本不重复保存，前置失败保留assets中原件/partial。无删除。ZIP关闭后完整读回；不另声称ZIP fsync或云持久化，实际collect与版本绑定读取另验。OS写失败/fatal资源终止无法保证完整持久化，须报告实际partial，不可改称通过。

**TRACE io在自身store_raw之前序列化**，不含TRACE写/读回、STATUS及stdout后续动作；原driver保持原字节，outer与本说明明确截止点。完整child成本以wait4为准。下载、父self、archive计数另列；同PID各阶段重叠，不能相加。父self成本截止最终OP序列化/写/flush前，非父退出全成本。HTTP body不含TLS/DNS/headers；provider服务/货币成本未知仍null。

通过同时要求四资产/源前后身份、child exit0、双EOF、原1/4/1 attempted=returned=validated、4个reply+merge完整读回、同context、core complete、无错误/UNKNOWN、archive关闭/完整SHA。OP文件与stdout独立尝试：文件失败在完整对象加错误后重编码，仍尝试完整stdout，绝不改成仅hash摘要；stdout flush失败退出非零。最终receipt≤512KiB，inner≤384KiB；正常日志额度与实际日志EOF/SHA分开。

完整工件保留上界见OUTPUT_BOUNDS_V1.json：原29,635,169B预算加sourceZIP131072、准备65536、父INTENT16384、owning receipt393216、额外ZIP32768，共30,274,145B <30MiB。加最终OP≤524288B，共30,798,433B <32MiB。失败发生在source/input复制阶段时还未有wire，完整assets+partial副本增加至多2,880,097B而至少省去25,296,896B wire，因此也不扩大此界；科学阶段输入复制早已完整，不另存重复assets。所有实际尺寸先行准入，archive硬门30MiB，最终两个工件硬门合计30.5MiB。

不重写/重跑资格。真实CPU、HTTP、4/4结果、每个原JSON实际字节与云持久化仍未知。只将本包作为待审可派发入口，root使用NORMAL_PLAN_V1.json的固定request一次派发。
