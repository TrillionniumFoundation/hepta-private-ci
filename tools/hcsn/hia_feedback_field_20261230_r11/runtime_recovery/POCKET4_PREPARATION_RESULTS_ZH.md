# Pocket4 输入与实际版本门已通过，资格尚未启动

唯一源码恢复 job 1a2cd553600-13a23-5475 正式 succeeded / exit 0。全部 922 文件、25,775,925 B、每个 SHA / Git blob / 执行位都与冻结来源相符；输入源和恢复器前后字节一致。主恢复耗时 1.1926190910162404 s，外入口 1.2013307359884493 s，包含原件和恢复后逐项复核。实际 cgroup memory.max=536870912、cpu.max=100000 100000、affinity=[1]，不是仅记请求参数。初始可用磁盘 851,453,739,008 B，保留原 6 GiB 门。原 RAW6 preparation 仍是 accepted=false，不把先前下载失败改写为成功。

唯一 nextest 版本 job 1a2cd55e715-13a23-5482 正式 succeeded / exit 0。实际 stdout 为 cargo-nextest 0.9.137 (75ddba7e9 2026-05-26)，完整 release / commit / host 信息随原 stdout 保存。归档解包一次，版本命令以 exec 替换同一受监督进程；无安装、编译或测试。原生二进制为 33,831,936 B，SHA 9c05bd3c7c5da1286b193873f12b37db386485fa483d8fa0554e68a53d9df550，执行后 file_info 独立读回相同。实际 512 MiB / 1 CPU / [1] 门通过；原归档仍为 SHA 38fd6275…、11,729,134 B。

搬运成本不记成科学计算：两个归档分别 16 和 6 次顺序分块写入、两次正常 commit；四份文本输入正常写入。恢复器的第一次写入遭网络路由/SSH拒绝，随后只读确认该精确路径不存在，再重用相同 create-only 请求正常完成。源码归档有两次只读分页失败，均在同一路径/版本恢复。完整传输壁时未单独计表；此处不声称其代价为零。所有失败和先前 ROG 准备历史保留。

下一步唯一资格的完整请求固定在 POCKET4_QUALIFICATION_READY.json：pocket4，taskset -c 1 /usr/bin/python3 -，stdin 为原 85e5b8e9… launcher，固定 key hcsn-observer-qualify-e2830d13-pocket4-20261231-v1。仍执行原 e2830d13… qualifier；初始 6 GiB、总 cgroup 4 GiB、单核 quota、1800 s 含归档及 1860 s 外限不变。CPU1绑定不宣称排他占用；两种feature的固定18×2函数、全target check/clippy与失败归档均不改。

当前 build/fixture/qualification/deploy/live JobRecord/HIA replay 均为 0。下一次正式资格须沿这一个新宿主身份；旧 UNKNOWN 请求彼此隔离，不由迁移或未来夹具结果推断其终态。
