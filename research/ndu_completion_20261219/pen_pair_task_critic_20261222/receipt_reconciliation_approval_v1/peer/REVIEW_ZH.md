# PEN Meter snapshot / reconciliation 独立窄审

## 结论与范围

在本次完整读取、校验并静审的固定源码和保存回执范围内，未发现新的确定正常路径阻断；无需为本审修改冻结包。没有执行候选 Python、六个 case、reconcile、gzip/tar、模型、Owner 或任何 H；没有宿主读取、部署或 ref 写入。本结论不代替 Root 的唯一实际支持运行。

目标 DELIVERY_INDEX：97f3a0c0c4392e4e77df5436ebbf6cc7ac7d616a，14,346 B，SHA256 364cedcc9c0749fe7635a12b843191567a0863398f869d9b6f4bd54c0676cdbd。20 payload、MANIFEST、index 及十份父源/保存原件，共 32 对象、774,785 B，首末完整读取字节相同。精确 pins 在 READS.json。

## 1. 实质修复与六例

pen_checks.py:87–93 唯一变更是对 self.samples 做 json.dumps(...,allow_nan=False)/json.loads 值复制。父 e381ad5e9cbc7285b7966c44cd1691e1da14219c 到新 ef56a28f4b2a841f2f3c2f7ebf5684ea6c490987，1 hunk +3/−1 独立正反零模糊重构逐字相同；sample 与其余源码不改。该修复解除列表/嵌套字典别名，不宣称返回对象不可修改。原样本由 JSON 可表示的整数、布尔、字符串、None、字典/列表组成，非有限值会拒绝。

meter_snapshot_cases.py:27–119 调用实际新 Meter.report，不调用 sample。固定六个名字、正常 report 次数：

| case | 次数 | 覆盖 |
|---|---:|---|
| empty_snapshot_survives_later_append | 1 | 空快照后追加 |
| persisted_completed_sample_survives_final_append | 1 | 已保存样本后追加 |
| partial_sample_and_nested_error_are_detached | 1 | partial/nested 错误随后变化 |
| returned_snapshot_cannot_mutate_meter | 1 | 返回值反向修改隔离 |
| two_Owner_receipts_keep_their_original_prefix | 3 | 两个保存值与最终采样分离 |
| all_ninety_six_sample_records_are_detached | 1 | 原96样本上限及嵌套错误 |

合计六例、八次 report；第五例仅是 Owner receipt 形状的纯字典，不是新真实 Owner。attempted/report_started 在调用前登记，report_calls 在成功返回后增加；首异常保留 case 和已完成前缀。本审仅手核，不执行六例。

## 2. 保存回执的独立核对

完整读取原 RESULT 373,560 B、MF、两份原 teacher/test receipt、FIT、QUALITY、H_STATUS 和 published prefix。纯 JS 结构比较确认：两份盘上 receipt 对应 RESULT 内 receipt，唯一差异均为 disk_measurement.samples.length 从1到2。首项完全相同，新增项精确等于原 RESULT.disk 末项；仅在内存副本替换这个 samples 字段后，整份对象各自完全相等。没有改写旧字节。

新增保存采样为19,182,667 B、36 files、2 directories。原 run_pen_pair.py:166–171 在 science 返回后再次 sample/report，:200–203 再核盘上与内存 receipt 全等；父 report 直接共享 self.samples，与实际差异吻合。本审不据此推断未保存的宿主事件。

reconcile:63–120 强制原 H exit1/failed、完整持久终态及双EOF；原 QUALITY=false、RESULT.completed=false、known entry_cleanup=actual_Owner_receipt_full_join、原 MANIFEST.completed=false/command_files={} 必须保留。原八例、5888 sessions/35328 points/5888 paid heads/1 ridge/2 certified exp 只是读取历史字段，不是重放或新增资格。

两份原 Owner return0、passed/started/wait/ECHILD/group_absent、双EOF、first_error/cleanup_error=null 均已独立核对。原 QUALITY per-output support 的 −21845/65536 和 +40625/131072 原字保留；不会把第二输出不回归失败改成成功。新物流支持成功不能倒改科学 H1，也不认证独立泛化、模型或物理价格。

## 3. 38原件和 raw stdout

reconcile:36–58 固定30顶层science文件（含MF）和8 commands原件，共38 / 19,559,544 B。所有首次完整 bytes/SHA/metadata 读取先于新输出 mkdir。输入顶层严格31项、commands严格8项；各文件沿原 reader 的 canonical/regular/single-link/O_NOFOLLOW/descriptor与path首末身份门。

原MF29成员全部与固定 ORIGINAL_INPUTS pin 相同，原28 output attempts complete，FIT/QUALITY/critic pin 联接与保存 RESULT 相同。两 argv 的432 B预期值可按保存实际 argv/stdin pin 和原 write_json 的紧凑排序+LF格式重构，重构 SHA 与新表一致；这不代替新 H 对宿主原件读取。

reconcile:154–190 按原 producer 的16×80 teacher和8×128 test顺序核 schema/phase/index/arm。使用保存 footer_raw_hex 的原 bytes，既不重序列化也不省略 footer；shards+footer 的长度/SHA同时等于原 sink 和 Owner observed_stdout。原 pen_pair_transport 的行与footer合同吻合。

本审没有重新读取24个大 raw shard或宿主 stdin/argv/stderr。其完整 byte 验证属于拟运行支持入口；不可声称新archive已经生成或验收。

## 4. gzip 与失败收尾

pack_saved_pen.py:202–229 只将38原件加两份provenance（2,326 B），按名字排序成40-member USTAR，uid/gid/mtime=0、mode0600、空uname/gname，不向宿主解压。独立按每个512 B header、data向512对齐、1024 B尾和10240 B record重算，raw tar=19,599,360 B。

gzip.compress(level6,mtime0)一次、decompress一次；raw和compressed各受24 MiB门，整个decoded必须等于刚生成的raw tar，再逐成员核顺序、普通类型、metadata及原bytes。没有不受控外来压缩输入。跨zlib版本的gzip字节一致性未认证，完整stdlib动态库epoch也明确未声称；实际压缩pin待本次运行。

输出create-only，每次先记complete=false，原write/fsync后完整回读才true。主异常保留首错；finally按已读成功前缀重读source/original/runtime完整pin/metadata，再核原目录集合。读取不全不能通过。

late close 专门复核：byte_inputs.close_one 没有primary时抛close错误；有primary时加CLEANUP且不替换首错。入口在输出前和RESULT/MF完整收尾后均核CLEANUP，末端异常以late_error/原first_error/output_prefix报H1。因此未见本轮新增close-only漏报成功路径。

RESULT在自身写入前序列化，所以IO_before_result与output_work_before_result确为前态。即使已写RESULT/MF的passed=true，之后readback/fsync/stdout仍可能H1；CONSUMER_INTERFACE要求新H0完整终态/双EOF及完整三输出共同验收。部分目录不自动重放、不回滚。bootstrap失败可能只有顶层错误输出，也不能被当成功。

## 5. 预算独立重算

| 项目 | 复算值 |
|---|---:|
| 38原件两轮返回bytes | 39,119,088 |
| 每轮原件read（含两个空stderr的EOF） | 74 |
| 每轮source+freeze+AUTH | 26 reads / 13 opens |
| 两轮解释器 | 14,954,320 B /18 reads |
| 正常managed opens/加bootstrap |107/110|
| 按24 MiB archive上限的总read |250|
| archive≤19 MiB时总read |245|
| 保守总返回read bytes |82,204,736|
| 冻结read上限 |96 MiB /256 reads /128 opens|
| raw USTAR |19,599,360 B /40成员|
| 输出3文件最大payload |26,279,936 B|
| 冻结write上限 |32 MiB /4 calls（正常3）|
| directory enumeration |5次/正常90项|

read_block 先预约余量，EOF也计；正常regular BufferedReader的完整读取尚有6次read余量。异常/短读不获得无限重试额度，超帽真实失败。bootstrap计入组合bytes/reads/opens。256×1MiB=268,435,456 B是逻辑请求上界，区别于返回bytes帽和OS/import I/O。

120s外部/90s work/110s final、512 MiB、CPU100均为未运行提案。compress/decompress单次函数内部没有可中断checkpoint；前后和逐成员检查内部deadline，外H为硬时界。不能据静态算量保证每台机器上成功。

## 6. Freeze/AUTH/request

11 source payload=105,854 B；加freeze为12 native=107,574 B。map每项destination/blob/bytes/SHA与freeze相同。AUTH分开且approved=false/source_publication=null/approved_pin=null；request.dispatch_ready=false/actual=null。解释器原pin完整首末读取，argv为-I -S -B，所有current roots/caps一致。仅Root填approved/source publication/最终AUTH SHA后才有实际批准。

43项独立静态关联存STATIC.json，含父patch、真实旧回执差异、原MF/pin、read/USTAR预算及map/AUTH/argv/freeze。只做纯JS文本哈希、JSON保存字段比较、整数计数和精确patch复原，没有翻译或执行候选例/函数。

## 未关闭的实际边界

Root仍须对38原件当前完整集合及首末pin/metadata、40-member archive、实际compressed pin、运行时间/内存与最终H终态做真实验收。本审未认证全stdlib供应链或任意恶意并发写者隔离，未放宽原任何单链接/全hash/metadata门。原H1、QUALITY=false和禁止自动模型重放全部保留。
