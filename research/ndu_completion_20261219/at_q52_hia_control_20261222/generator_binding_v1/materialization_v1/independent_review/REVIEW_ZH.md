# HIA stdin 材料化器独立限定审阅

## 结论

对索引238058ef47dbbde3cf78fadd734ed0d5b63d65c0冻结的337行 materialize_at_hia.py，未见本次固定请求正常路径上的确定阻断，无需修改候选。核心、父脚本和支持合同完整阅读；45载荷、15输入引用、请求、预算及失败边界逐项核对。59个不同Git blob共2364489 B首末全文相同。没有执行、parse或import候选，没有H、宿主读写或ref修改。

科学44源只重新核原字节身份，本轮不重做模型/数值科学审计，也不把材料化器源码核验写成618 FFI、1107生成或新科学H通过。

## 固定身份与精确接合

主脚本3b7434d39f9beb0f0659ec1a8bbd1c7f3ca50ff8，26113 B / SHA256 77c03688f625a2bbaa4968ae1bf24abf7cfcd93e447a6651335ca2c0bb74e63d。本包MF deb578d580fc151cfa2e10e5e05358706920171e，3371 B / 921a42dae237f8abc476fe3ed3e49645887189d1903cee097f277f0313b740cb。

STDIN f49d785937dac121791ef4c328e8f8cd79f27871的773692 B全部解码、canonical重编码并逐项核SHA，再与原map 81366697fe037e9a93e2fabf7768d341bda79f88所指44源全文比较，全部相同。43份UTF-8及一份13720 B ELF分清；ELF仅核字节、未加载。44源559107 B加批准AUTH19408 B，恰45项578515 B；名字唯一、单组件、固定顺序和目标根全同。原freeze42payload/531078 B与原manifest逐项核同，加freeze6162 B和manifest21867 B后得到44源。

批准AUTH 044d9f0bc706671cf2cba94aa12a1cbaa32e41ad与模板全文比较，只有原3字段变化：两个review flag false→true，publication null→444c9cfed0c261c3a0f28e62a5388e2872bfa14d。没有扩展权限。15输入role/path/bytes/SHA和AUTH角色路径与原map完全一致；一遍14817999 B。此处读取的是Git来源引用，没有读取宿主科学文件。

H_REQUEST b0913637fcf8e93c6f7bacdec7759340e61d1475的args恰为-I/-S/-B/-c/完整原脚本，stdin逐字等于冻结STDIN；rog、/usr/bin/python3.14、固定cwd、key ndu-at-hia-binding-fixed-stdin-v1-282018167c22及120s/256MiB/CPU100均与PLAN相接。源码中的工作门100s。本审没有调用该请求。

## 写前、权限与收尾

第145–179行完整核stdin长度/SHA、唯一JSON key、45项固定schema/顺序、base64/每件pin/总量后，才允许进入文件系统操作。载荷本身不作科学解析。

第180–207行以逐组件O_DIRECTORY|O_NOFOLLOW取得held目录fd。source/AUTH/output先absence检查；15输入逐个完整pread、EOF、SHA及九字段fd/name/stamp稳定核验全部通过；再查三项absence，才mkdir。准确时序是首次15全读在mkdir前，末次15全读在写后，不把两轮都称为mkdir前。

source新建0700并核实际mode/uid/gid及name/fd身份。第208–236行只以固定名单O_RDWR|O_CREAT|O_EXCL|O_NOFOLLOW创建0600；有限写入、文件fsync、同一O_RDWR fd完整读回、父目录fsync。读回要求普通nlink1/current uid/gid、完整pin及stamp稳定。没有覆盖、删除、chmod/chown、rename或rollback。AUTH在base，44源在source；科学output前后absent，材料化器不创建它。

第239–307行在preflight成功后的可捕获安装失败也执行有界只读关闭：15输入同首次stamp末读、已verified新文件同readback stamp末读、output absence、held/reopened根dev/inode/mode/uid/gid、最多45目录项内恰44名库存。目录mtime/ctime/size不强求恒定，因为本操作会合法新增目录项；普通文件九字段完整比较，atime排除。不存在普通来源O_NOATIME权限假设。

first_error只写一次；后续读/close/预算错误追加。未verified文件不伪称末读成功，partial前缀和真实bytes_written/pending保留，不补写、不自动回滚。所有关闭观察继续用原剩余预算。成功要求45创建/持久化、15末输入、45末目标、总写578515 B及45/46 fsync全部闭合且无首错/cleanup_error。

第308–337行完整JSON若超128KiB即转失败紧凑前缀，成功不能压缩报告；stdout另有128KiB/32write门。kill、存储或stdout失败可能没有完整结果，必须由Root核原H，不能从源码预填终态。

## 独立预算与精确差分

正常非短读/完整write的复算与PLAN全同：

|量|复算|原帽|
|---|---:|---:|
|文件write|45 / 578515 B|45创建 / 请求1MiB|
|stdin|773692 B / 190读|1MiB / 512读|
|read调用（含EOF）|534|1024|
|显式读取请求|31571388 B|41943040 B|
|正常读取返回|31566720 B|由已预约请求界定|
|open / close|233 / 233|256 / 256|
|stat|561|1024|
|file / directory fsync|45 / 46|45 / 46|
|mkdir / scan / 正常目录项|1 / 1 / 44|1 / 1 / 45|

目录open首次53、新source1、末次59；文件open为15输入两轮30、45创建和45末读，合233。120次完整读各4stat，加45创建stamp、8目录stamp、base owner1、absence7、新目录2、末目录18，合561。科学每遍82读、新文件每遍90读，合190+164+180=534。读取请求为190×4096+2×14817999+30+2×578515+90；返回为773692+2×14817999+2×578515。

短读/短写按实际每次请求先预约，耗尽原帽即失败，不由上述正常算术增帽。计数覆盖显式os调用，不冒充解释器/stdlib启动和内核内部I/O的完整跟踪；stdout发送账也与发送前JSON快照分清。正常值不是未来耗时保证。

父e3217c9ec3aa8c8929d8dc9c1190787e233b287a，11109 B / aab08016de47fe9060ae4f0b8ad2506c888013abd5ba099b9921ce31d4c7b566。精确patch fd2d40909b4c1467746efe07ea4a48522541b23e的1hunk +288/−130，由独立纯文本程序正反逐行重构，两个方向全文相同；没有执行Python。

## 限定结论与实际门

held fd/O_EXCL/首末比对不等于未知writer全局互斥，也不是15文件跨对象原子快照。解释器只核路径、版本、flags，不把本支持H当新科学数值Epoch。原科学输入及数值准入仍由后续原runner负责。以上是已明示范围，不是新发现的正常路径阻断。

Root可按同一冻结请求继续唯一材料化H，并以原始终态、双EOF、完整结果和45目标pins决定实际接受。本报告不创建新请求、权限、预算或自动重试；当前材料化实际尚未由本审读取或执行。
