# 75 段正常原件运输与 receive R1：独立源审

**结论：ADMIT_SOURCE_ONLY。** 本结论覆盖下面三个最终源码；0 builder/materializer/transport/H/HTTP/候选执行。原失败、原已执行 build 和未修源码保留，不把新修订回填为旧来源。

| 最终源码 | 字节 | SHA256 |
|---|---:|---|
| build_packet.py | 5169 | ff6ae1577dfff50e6cfe329eb1a2067bb7cc51f28ccd020065ca2a18abfa77cf |
| materialize.py | 6927 | 520c7fd03e3ce2f9b746915e6b4470b0fb85f753df08339880985f913c10968a |
| transport_receive_r1.py | 14895 | 829bf9e379d6fc77ad009fe2bca9c4bf00cf83f188ddfe326efef0b46e10eebb |

## 原件与路径

两个 normal 运输新源码全文已读，receive R1 是对前次全文审过 14782 B / 0cdc11f41fb162341acf4eeb79c5faba6acbeab3d64d57074ea6adabdbc67982 的完整差分审阅。四 Python 作 AST-only，无导入。

builder 固定 ALL75_NORMAL_REQUESTS.json：70558 B / 2d6cdd5cdacf541db0f5c028787fd358876f059dbeb35d9bce289f99e1231f60。0–8 来自 root_ai395_range_actual_v3 的四原件；9–74 来自 ndu_range_remaining_actual_v3。实际观察全300件在场，最大1774 B，总304391 B；前组MCP envelope、后组flat均有明确解析分支，输出保存原 bytes，不重新编码为替代原件。

源码核 canonical start.job.id、实际argv/cwd/executable/host/key、原request完整canonical、status/logs同job、75distinct jobs、exit0/complete/durable/publication、无retry/timeout/cancel，以及两流offset/EOF/hex/text/seen-stored/sync/truncation。stderr须空、worker stdout passed须真，不用摘要伪造normal。

## 接收与资源

固定 Desktop 根 /home/qian-qi/HeptaRuntimeTasks/ndu-exact-wheel-cache-29c21622-v3，目的 service_originals/segment_####/四件.original.json 与 assembler 消费一致。已读实际 claim_desktop.py，确实创建75个子目录；没有猜路径。

stdin packet<1MiB；ZIP whole pin、strict base64、301 unique固定成员、regular/非加密/单件≤64KiB、展开≤8MiB；manifest全SHA与固定请求集身份；逐member完整SHA/CRC/EOF。ROOT/DEST先核canonical/owned/无symlink并同步，OUT独占创建同步ROOT。文件O_EXCL/O_NOFOLLOW分块写、fsync、父目录fsync、完整回读并核regular/owner/nlink1及同inode/mtime/ctime。所有目录项的耐久链闭合。

单CPU，AS256MiB，CPU30/40，FSIZE16MiB，work90+close20/绝对110秒，normal120。work alarm先固定并武装同一closing deadline再抛异常，close不延长，hard handler直接_exit124。receipt/stdout也在同一期限内；硬退出只保证已经durable的前缀。

## 确定问题及最小修正

NORM-B01已修：原materialize 6780 B/ec219d78040d81126c3020118259559b08705f57b17e79a633d0b7ba02caf19e在try最后设passed=True，但except不复位，窄工作alarm窗口可留下error与真passed。最终except明确False，末尾合取error为空及300件written；无放宽数据/时间门。

NORM-B02已修：原builder5029 B/1ce0f371951c1bd3990d8c9076a90a386da70f285b6a495f084d037b39bda8e5只同步文件。最终补O_DIRECTORY/O_NOFOLLOW父目录fsync，其余原字。

原两源码已在本peer originals_pre_fix保全，等于根pre_review_originals。根另保留首次ENOSPC复制留下的零字节历史，本报告不把零字节当原源码恢复。

TAR receive R1同类修正已核：仅except复位False、终结要求error为空，原incoming TAR fsync、父目录同步、wholeSHA与fsynced token、375payload原字门均不变。原build源不改/不重跑；根报告其成功4.026秒，TAR227420160B/a0f2e6b9665d930da0d300ab8e7964b8e12849cc4fb888bf8982ebc5aefd6df2、375payload+manifest、body226687266B。本peer没有独立重读该大TAR，不能把未来receive源当实际build来源。此补充也明确收紧前次运输源码peer的成功门适用范围，旧报告保持原字。

## 准入边界

这是公共字节和normal原件运输，不是wheel装配/安装。根仍须取得本materializer完整实际normal，冻结assembler继续逐75normal、source/receipt/body、旧prefix与44wholeSHA准入；离线prepare另核完整assembly成功。运输不能把缺失normal或部分wheel变为通过。

元数据/AST/精确差分均为标准库检查，不是科学实验。未来builder/materializer/receive的实际结果本peer均为null。Git仅不可变文件保全，无ref/index变更。

