# 固定成功路径的源码计数

这些是本新协议的源码推导，尚不是本协议的实际调用账。独立代理 `/root/repo_audit` 已针对所列旧依赖完成限定静读，并给出相同分解；该限定检查不代替对新 outer 的完整独审。消息原文单独保留于 `provenance/COUNT_PEER_MESSAGE.original.txt`。

## 输入与恢复

每臂使用不同的新 Recorder：public/input、checkpoint、BEFORE 硬端点、AFTER 硬端点分别拥有自己的空账本。

输入计数为

\[
2(4\text{ public read}+1\text{ packet admit}+4\text{ decode}
 +4\text{ embedding read}+4\text{ F32 promote})
 +(1\text{ owner read}+1\text{ members}+23\text{ arrays}
 +1\text{ restore}+5\text{ kernel})=65.
\]

58 数组检查点为 `1 read + 1 members + 58 arrays + 1 restore = 61`。原 `saved_checkpoint.load` 要求 Recorder.rows 为空，不能与65次输入共用同一 Recorder。

## 硬输出端点

full 每行生成514次：root6、common8、critic/policy2、16 static×13、8 paid×23、8 paid emit×13、2 text checks。完整两行1028，再加 target1、48×9 hard score、2×6 row objective、aggregate18，共1491。Direct 每行222，两行444、target1、32×9 hard score、context16，共749。

Joint 两次1491、Direct两次749，加每臂65+61，共4732次原 Recorder.call。新 cache 导出I/O、lower内部调用、native协议、typed retention 和 readback 独立列账，不混入1491/749。

## native、lower 与媒体

Joint BEFORE/AFTER 两次硬端点各8 LINEARIZE，两次 lower forward各8 LINEARIZE，BEFORE一次反向8 VJP：合计32 LINEARIZE、8 VJP。HELLO/QUIT各1，所以42完整命令/42完整返回。正常 callback 分解为84 wire、64 scalar、16 reverse、2 worker_start、1 terminal，共167；实际 stderr 单列。Direct无 native。

Joint lower18×2=36 provider返回，Direct2×2=4；每provider固定text、numeric1/2/3、joint共5个数学调用，总200。provider完整返回由调用它的原 forward 保存一次，不另重复计成新数学调用。

硬 payload 为2×192+2×128=640，bundle160，serializer640。原硬生成和评分内部decode总1280；每臂public decode8，合计1296。旧target decode返回来自三个既存导出，不重新执行该codec。

成功门独立核这些值。若科学在门前失败，保存实际前缀，不用成功路径计数填补尚未发生的调用。
