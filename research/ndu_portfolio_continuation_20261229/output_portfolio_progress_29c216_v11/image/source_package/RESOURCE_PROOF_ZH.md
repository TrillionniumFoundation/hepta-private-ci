# 有界资源与保全

这是静态预算，不是实际Torch可用或按时完成的证明。所有超帽均失败，保留已有原件。

五private输入。固定三件共4984518 B；source ZIP上限2MiB、ROOT_PLAN64KiB，总上界7147206 B<8MiB。每件≤4MiB。交付另外要求实际source ZIP≤512KiB，以保证安装stdin≤1MiB。4.94MiB私有整ZIP只在内存拼接。

producer逻辑raw≤16MiB/128唯一名/单logical8MiB；reader≤8MiB/64名/单logical2MiB。直接写分片ZIP，不另写raw文件。包括来源、数据、失败、PROCESS、FILE_INDEX。写前不可退款占位；没有close余量时只能是不完整失败前缀。

ASCII名≤160B，无extra/comment/ZIP64。seekable ZIP_STORED每成员开销30+名+46+名≤396B，尾22B。producer≤16777216+128×396+22=16827926<20MiB；reader≤8388608+64×396+22=8413974<12MiB。均<2GiB，因此无ZIP64。header重写≤190B/成员，独立requested-byte另预留1MiB；write calls≤8192。代码另强制20/12MiB高水位，不依赖压缩。

producer7片、reader4片，单片≤3MiB；producer末片≤2MiB，空尾实存。journals总≤1MiB；4全流总≤1MiB；2manifest≤0.5MiB；owner元数据总≤2MiB；两平台attestation≤0.125MiB。两份child lifecycle各≤256KiB另计0.5MiB（不占OwnerFiles计数）。合32+1+1+0.5+2+0.125+0.5=37.125MiB，低于40MiB总门及官方96MiB。27自有+2平台=29件<32。不存在第三份完整ZIP。

source展开≤2MiB/<64件。平台私有bundle/staging归官方原协议，不能冒充本子进程自行写入；不声称全机器disk quota或框架安装空间。

## 时钟和真实进程所有权

owner及source bootstrap共用首个monotonic时刻，500work/60close/560absolute。两个child依次运行，每个120/30/150、CPU90/120，parent外部180加5秒kill/drain。两次最多370秒，owner工作余130秒用于来源和归档；这是预算，不是I/O吞吐保证。官方600秒硬门及CPU550/560不动。

owner单CPU nice15、CPU90/120、ASsoft768MiB/hard16GiB；producerAS12GiB、reader768MiB，故合法降低继承hard限。FSIZE4MiB/NOFILE64/CORE0。Torch intra/inter1。未假称cgroup aggregate quota。

close屏蔽ALRM/XCPU/TERM/XFSZ，完整发布(closing,min(previous,absolute,now+close))，装hard handler并取fresh剩余量。重入不延长。parent只关闭已登记owned group；Popen登记在信号屏蔽段内，child在exec前恢复原mask。child有独立绝对timer。SIGKILL/不可中断内核不在完整失败归档保证内。

每logical put fsync片、完整body回读、journal追加fsync+目录fsync后登记record；不能提前声称中央目录完整。成功consumer核whole SHA、每成员CRC/EOF、journal原body、尾部/CD、所有片当前token。收集到另一目录时重新核全字，历史inode仅保存不冒认当前inode。

## 其他有限入口

installer60/15/75、CPU30/45、AS256MiB；stdin1MiB、sourceZIP512KiB、expanded2MiB、总写4MiB/<72名，仅AST。

PREPARE60/30/90、CPU30/45、AS256MiB；4上传+至多32空provider锁，总canonical写8MiB/<24名。只记录锁，未知额外文件拒绝。

READ_COLLECTED120/30/150、CPU90/120、AS768MiB；29artifact≤96MiB，另3原件各≤1MiB；新目录8固定输出≤5MiB，含失败。它不重算模型或数学reader。scheduler/H/owned release由root另核实际原文。


