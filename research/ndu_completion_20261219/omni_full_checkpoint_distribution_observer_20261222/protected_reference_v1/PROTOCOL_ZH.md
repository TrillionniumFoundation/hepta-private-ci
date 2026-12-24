# Protected reference：固定官方 wheel 字节的最小接线候选

## 本次结论与范围

三份候选源已经实际写入新 owned 目录并逐字完整读回；没有 import、AST、资格、H 进程、模型、Native、安装、provider 请求、Git 写入或权限修改。Root 是后续派发与发布者。此包没有宣称新目录、provider、GPU ABI 或模型已通过。

原 ba1f 失败和 5e92790d UNKNOWN 不变。保存拒绝为 official_reference_gate 中的 root_owned_nonwritable_directory；原 chain 最后是 /usr/local，下一目录为 /usr/local/lib。原记录没有保存失败 stat，所以不能补造它的 mode/uid，更不能据此 chmod。此前 6c0004cf 的 observed_directory 先记 stat 再执行原谓词，完整保留。

## 实现的唯一来源

OfficialWheels.record 仍按原 HTTPS/version/tags/唯一 wheel 选择、完整流 SHA、唯一 RECORD 和全局预算工作。仅精确 nvidia-cuda-runtime==13.0.96 进入新增分支。该 wheel 为 2,243,632 B，小于原 8 MiB tail；完整流 SHA 通过后直接消费这同一 tail，不新增 HTTP、安装、fallback 或源版本选择。

prepare_reference 再核完整 tail 的固定 SHA、原 receipt 和 99 项 RECORD。extract_fixed_member 检查固定经典 EOCD、99 个唯一 regular CD 项及对应 local header、无 descriptor/加密/ZIP64、名称与 RECORD 同集、所有 local spans 不重叠且完整连续到 CD。只解压唯一 libcudart.so.13，203,707 B 压缩体，最多返回 704,289 B；必须恰 704,288 B、完整结束、无余流、CRC 和固定 SHA 相同。整个其它成员不解压、不执行。

已经只读既存 whole-wheel 完整 SHA、尾部 16 KiB 和目标 local header 128 B。BYTE_SOURCE_OBSERVATION 记录这些真实读取与局部格式事实；未执行候选解压，不把全部 local header 检查预先记为实际通过。

## 路径和权限的责任

唯一新路径为现有 worker 的 args.output / official_wheels / nvidia-cuda-runtime.reference-v1 / libcudart.so.13。既有 args.output 仍由原 worker 创建和持有；没有第二 owner。

prepare_reference 在创建前，从 / 开始用原 O_DIRECTORY|O_NOFOLLOW 逐个打开既有 output 祖先，执行同一 root-owned、无 0022 的 directory 谓词。任一目录不合格立即失败；没有换路径、跳目录或 chmod。新子目录 mkdir(mode=0700) 且必须不存在；新文件 O_CREAT|O_EXCL|O_NOFOLLOW、mode=0444；它们是创建参数，不是覆盖已有对象的权限操作，实际 metadata 仍必须过原谓词。

写入按 64 KiB 块、最多 1,024 次，先登记请求，实际返回量先记再判断。fsync 文件、新目录和其既有 output 父目录；比较 fd/path 及全祖先身份；随后关闭所有创建 descriptor，再完整 read_fixed 读回。旧严格 reader 的 directory/file/EOF/SHA/recheck/close 谓词不变，只有显式允许这一个保护参考路径及更完整的实际 I/O 观察。

当前云 output 祖先的真实 metadata 未取得；新 admission 可能继续拒绝。这应被当作真实目录准入结果，不能绕过。provider 的既有固定路径、全祖先、文件 admission、字节相等、ELF、实际 maps dev/inode 门全部继续执行，未因新 reference 被放行。

## installed 与 protected 两个 inode

REFERENCE 常量和 LoadedClosure 的 self.known 旧键不变。_provider_cuda_copy 每次调用原 torch_overlay.identity 对原 installed 路径全读，随后 verify_copy 核 identity、旧 known stat 和同一路径当前 root/regular/single-link/no022 metadata。原 identity 的失败部分读取计数接口缺失被明确记为 null，不能记零、完整或成功。

新参考从已验证官方 tail 得到，不从 installed 文件复制。它绑定独立 create-only inode、父链、完整 SHA 和固定 member。verify_copy 重新 read_fixed 并要求结果等于创建证明，且与旧 installed inode 不同。两 inode 都保留；不得以新 inode 代填 known.stat，也不得删旧 known 项。

LoadedClosure.close 原 all-known 文件 full identity/stat 循环逐字不改；它仍复核 installed 文件。close 也照原流程重做 provider 观察。增加的计数留在 observation/journal，不混入 provider_cuda_copies 的不可变 row，避免第二次观察因计数增长而误拒。

## 原资源与新增工作

全局 retained 额度仍为 32 MiB。固定成员 704,288 B 在创建前占用一次 reservation；以后的普通 RECORD 和 jieba SOURCE_MEMBERS 都将这项 reservation 计入同一门。reservation 与实际 write_returned_bytes 分开。没有额外 receipt 文件；证明和账本通过既有 worker journal/closure 结果保留，仍受原 LOG_LIMIT 及失败锁存控制。

新增一次完整 tail hash、99 个 central/local 头检查、单成员 deflate/CRC/hash、创建/fsync/完整读回；每次 provider 观察新增一个保护参考文件读取。旧 installed 原 identity 读取与 provider 原严格读取均保留。成功时相对旧双文件比较增加 704,288 B/observation；失败时按实际观察报告，不能用成功常数补账。

RESOURCE_DELTA 给逐操作/返回上界。内容缓冲界不冒充 Python/zlib 总 RSS；原 outer RAM/CPU/time 合同、1200s official deadline 和 3470s closure deadline 不变。达到任何界限均失败，不延长任务。

## 最小复建和资格

source_v1 三个 patch 合计 442 行；分别严格应用到 SOURCE_MAP 的三份完整 base SHA。候选完整文件在同根 candidate_v1，可供全文审查；发布可只放 patch+map，避免重新发布 94,808 B 整文件副本。三份必须一起装配、绑定当前 SOURCE_FREEZE；不能仅换 verify_copy 却沿用旧六参调用者。

本次以纯文本逐 hunk 严格重建 6+6+2 个 hunk，三个输出均等于已完整读回的候选；没有 Python compile 或 AST。need/clock/node/directory/observed_directory/elf/mappings 函数体与已发表父源逐字相同。

ADMISSION_CASES 给 30 个具体边界说明，全部 actual=null。后续应复用原有限 fixture/进程入口，补足新的 7 参调用、same-wheel 提取、create-only/full-readback/双 inode/预算/主错加 close 错路径；旧 78 项结果不能冒称本候选的资格。深层 ZIP 格式变异若先被完整 SHA 拒绝，应如实只计该门；隔离 parser fixture 不得把生产 hash 门移除后宣称真实 source admission 已通过。

原 ba1f 请求不重放；UNKNOWN 不查询或采用。只有 Root 审阅、绑定这三源、完成必要新离线资格后，才可能提出一次新的正常 provider 工作，届时仍须真实观察全部目录与文件门。
