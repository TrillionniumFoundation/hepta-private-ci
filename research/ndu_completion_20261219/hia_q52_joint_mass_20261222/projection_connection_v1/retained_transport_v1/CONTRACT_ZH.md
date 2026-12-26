# Q52 bridge17 原件无损运输合同 v1

本包只提供待 Root 审阅、发布和一次执行的源。当前没有新 H、宿主调用、编译、Owner、adapter、FFI、投影或模型执行。原科学 H 与本运输 H 的接受条件分别保留。

## 1. 固定原件与来源

原科学 H 为 rog/1a2b45b6229-d253-34ec9，request digest 为 9876eb30723bd1940e72d43340ef72c32a57037fc66c39f7fc98de6e105318c2。Root 已普通发表完整终态与 MF，commit 44d0868670fc72e60115245077822a18f31d27ef；科学 source commit 为 f8cb944bfd7ab3d63b00652407281935a36c6422。

原件只来自：
/home/qian-qi/.cache/ndu-q52-projection-hia-282018167c22-v1/run_v1

原 MANIFEST.json 为 3,700 B / c47ada5d2eb977cf3aeda0e360e6a0a654c20a017e3812ab8ea40a834f493704。其16成员合计9,972,711 B，连原MF本身共17文件、9,976,411 B。程序硬编码16成员名、MF完整pin、精确计数和总额，并在完整读取且所有门通过前不创建输出。

compiled/q52_connection 与 execution_artifacts/q52_connection 各4,723,320 B，SHA相同但原路径、inode及权限不同。两者独立进入tar，不能去重替代。四个零字节stream也保留。commands/rustc_q52_connection.stderr.bin 的23,124 B warning完整保留。

本作者全文读取的是原MF、H_STATUS、H_READ、Root终态审阅及产生这些目录/清单的两源；没有把未取回的16成员称为本作者已逐件审读。所取H摘要记录24adapter/19FFI/5原预期拒绝/0投影重跑；运输程序不重新判定这些科学主张。

## 2. 精确路径与写域

固定 /、home、qian-qi、.cache、该root 每级通过dir_fd、O_DIRECTORY与O_NOFOLLOW打开并接合lstat/fstat。run_v1 与五个子目录 build_inputs、commands、compiled、execution_artifacts、tmp 同样逐组件打开。每个原件只以已固定basename相对于对应held目录fd读取，不把带斜线的manifest路径直接交os.open。

完整集合为run根9项、commands10项、build_inputs/compiled/execution_artifacts各1项、tmp0项。目录不符、symlink、非普通文件、nlink非1、完整pin或原MF九字段metadata不符均拒绝。源MF中的纳秒时间用Python整数原值解析，不经过浮点或JavaScript Number重序列化。MF本身的metadata由本次第一次完整读取绑定，其原始bytes/SHA已固定。

只创建新的：
/home/qian-qi/.cache/ndu-q52-projection-hia-282018167c22-v1/retained_transport_v1

目录0700，文件0600；目录存在即拒绝，文件使用O_CREAT|O_EXCL|O_NOFOLLOW。原root其余最多16个普通顶层条目只做首末metadata保存；本包不声称已对这些非运输原件进行全bytes审阅。run与五子目录全集合/metadata前后相等，17原件全读三遍。原MF另有最初准入全读。失败可能增加一次有界post-read，不构成科学重跑。

不创建任何其他源、执行目录或AUTH，不删除/重命名/覆盖任何原件。atime不在九字段stamp中；普通只读访问仍可能触发文件系统的atime行为。首末观察不等于全局互斥或对检查间并发改写的原子证明。

## 3. 单tar/gzip与读取映射

正常完成仅四新文件：
- ORIGINALS_0000.tar.gz
- MAPPING.json
- RESULT.json
- TRANSPORT_MANIFEST.json

按原相对名的ASCII排序给17个成员分配members/0000.bin…members/0016.bin。MAPPING保留原logical_name、原完整pin、MF metadata、三遍观察、tar偏移和逐件CRC32。tar用USTAR，uid/gid/mtime为0、mode0600；原真实权限与metadata在MAPPING，tar并非执行权限恢复包。

固定tar大小9,994,240 B：17个512B头及对齐数据9,988,608 B，再补两零块及10,240B记录对齐。gzip level6、mtime0、filename空，禁止多gzip member或尾随数据。压缩输出硬上界min(12MiB, tar+1MiB)=11,042,816 B；不依赖预期压缩率。原17字节按相同顺序还保存一个累计CRC32。

压缩同时进行第二遍原SHA/metadata核对。gzip写后fsync并全读回，流式解压验证CRC/ISIZE/EOF、完整未压缩tar长度与SHA。17原件第三遍全读核同后，写MAPPING/RESULT/运输MF；每个新文件都fsync、完整读回SHA。库内部header/deflate的CPU和分配另属运输，不能当原科学免费费用。

Root跨连接取回后须独立全gzip SHA、gzip CRC/EOF/ISIZE、tar完整SHA/长度、17个唯一tar名/偏移/长度、每成员原始SHA、原MF原字节及完整原metadata接合，并核累计CRC。每member及单tar均小于现纯V8 gunzip的64MiB输出硬帽。所有JSON纳秒字段的比较须使用保真整数解析或原始数字token，不能依赖普通JS Number。

## 4. 有限资源

H120秒，work100秒，final115秒，512MiB，CPU100%。stdin16KiB。原件每个≤8MiB，全部固定总额9,976,411 B。显式请求read≤128MiB/4096calls；新write≤16MiB/4096calls；open≤512、path stat≤1024、directory list≤64、同时owned fd≤16、fsync≤16。gunzip输出≤16MiB，单次≤64KiB；原件read块≤1MiB。

MAPPING/RESULT各≤256KiB，运输MF≤64KiB；全部新写严格≤11,632,640 B。创建前另要求可用空间≥28,409,856 B（上述完整新写上界+16MiB margin），只是观察与程序门，不是占用/保留空间。

正常full-progress读请求上界56,552,767 B、154 calls；若post-read失败再完整收尾一遍，上界66,529,208 B、192 calls。短读/短写仍真实计数，可触硬帽失败，不能从正常算式推断任意环境必然完成。fsync9次、同时held fd正常最多10、gzip feed52次为静态计数。os.stat计数不代表物理I/O，fstat/fstatvfs/stdlib导入及内部分配未另声称实际计量。执行器和库可能在阻塞系统调用中用尽外H限。

## 5. 失败与终态

所有首次异常、部分写、gzip close/fsync/fd close错误都保留；不删部分文件、不自动重试、不换key。若在输出目录创建前失败，仅H原stdout/stderr保存失败；若已创建输出目录，尽力保存有界MAPPING/RESULT/MF失败前缀。

RESULT和运输MF在最终所有close之前写入，故其passed=true本身不够。最终接受必须同时具有：本次唯一H exit0、complete/durable/terminal、无timeout/cancel、双EOF；最终summary passed=true/first_error=null/cleanup为空/所有owned fd关闭；四完整新输出的pin；Root独立解压并逐17原件全核。任何晚期错误会使进程非零，不能以早先文件中的passed覆盖。

原H0及其24/19事实仍由原证据承担；本包不改原科学判断，不提高为全域能力或性能收益。原结果保留直到Root独立完成全原件持久化；本程序从不清理。

## 6. 源与唯一请求

父是已审English384 transport d578995e8b5c092700ecb254d74968e5425dcb40。PARENT_DELTA.patch 为15hunks +178/−76，正反逐字相等；变更限固定路径/MF格式、原元数据接合、逐组件五子目录和缩小资源帽。

CONFIG.template.json只有approved及transport_source_publication待Root实际批准/发布填充；原科学H/MF/source/terminal ref和limits全部固定。模板approved=false不可直接dispatch。请求用 /usr/bin/python3.14 -I -S -B -X pycache_prefix=/dev/null -c 原脚本与CONFIG完整SHA；stdin为Root保存的原CONFIG字节，无shell。

唯一建议operation key：
ndu-q52-projection-hia-retained-transport-282018167c22-v1

本版actual config/request/H/output全为null，未开始运输。一次未知回执只保留该原身份及部分原件，由Root决定只读reconciliation；不自动另发启动。
