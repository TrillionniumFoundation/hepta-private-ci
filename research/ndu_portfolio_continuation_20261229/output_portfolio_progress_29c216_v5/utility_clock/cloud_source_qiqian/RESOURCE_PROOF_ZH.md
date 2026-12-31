# 容量、时间与来源范围

## 输入与源

CARRIER_SOURCE.zip 强制≤512KiB，root plan≤64KiB，共≤576KiB，2件；低于正式16件/各4MiB/合8MiB。源包展开≤1MiB/64成员、单件≤256KiB，实际完整数由MF记录。utility原ZIP17件，展开121931 B。实际entry≤128KiB；源与输入raw类别上限1MiB包含完整carrierZIP、plan、实际entry、utility展开原件及两原平台观测，超帽拒绝。

## 原始输出共同上界

成功与失败使用同一raw_inventory：

| 类别 | 文件数上限 | 字节上限 |
|---|---:|---:|
| 原producer |16|8MiB|
| 原reader |16|8MiB|
| 四条完整stdout/stderr |4|8MiB|
| 全部新metadata/失败信息 |32|4MiB|
| 完整source/input原件 |28|1MiB|

合计≤96件、29MiB=30408704 B。原角色逐行/文件帽及累计帽原字执行；外层并不以“成功时实际很小”降低失败保全范围。每条stream最多2MiB；超帽即失败并标记不完整，绝不把前缀称为完整成功。metadata全部≤128KiB。名字按UTF-8≤512 B且深度≤8。

新ZIP使用ZIP_STORED、allowZip64=False、非seek单向流；条目长度≤2MiB，总长<2GiB，成员数≤96，无扩展字段/注释。按local30+central46+descriptor16+两个512字节名字，至多96×1116+22=107158 B格式开销。29MiB+107158 B严格小于36MiB。不能由此改变原角色数据帽，也不依赖压缩比。

分片12×3MiB=37748736 B，每片<4MiB。逻辑追加和原Writer同时在写前检查；失败的部分写入不退款，ZipFile异常close仍通过同sink/Writer。关闭超帽会失败而不裁剪原件。whole SHA按每次成功追加更新，最终顺序全读每片含空尾、内存拼接及逐成员CRC/SHA/EOF。此内存副本不是工作目录中的大文件。

artifact：12片+manifest/state各128KiB+平台两attestation各64KiB≤38141952 B<96MiB，16个名字<32。4MiB平台限制适用于所有新工作文件，源、单stream、每分片均不超过。整个源安装也不会写>4MiB文件。

parent Writer非退款52MiB覆盖归档36+日志8+metadata4+source1+两个终末记录0.25 MiB及余量；原两角色额外最多16MiB。此为逻辑写入上界，不声称有硬目录quota或跨进程cgroup保证。

## 时钟和CPU

官方CPU600：科学child CPU550/560、AS16GiB、FSIZE4MiB、NOFILE64、单CPU、nice15、wall600。新parent进一步降至CPU90/120、AS512MiB；唯一共同work90、close至多30、absolute120。每原角色独立CPU10/15、AS128MiB、work10/close5/absolute15不变。两角色顺序执行，仅一个活跃子进程；preexec不抬高父hard limit。原角色外层各20秒TERM+2秒KILL，涵盖标准库加载/argv时间；原内部clock起点仍按原代码。CPU按进程，不冒称OS聚合CPU/memory限额。

close期间屏蔽ALRM/XCPU/XFSZ，完整发布min(已有截止, started+absolute, now+close)，安装三硬handler后按fresh monotonic余量arm，再恢复signal mask。已经关闭时重复调用不延长deadline。硬退出先kill本轮owned进程组后os._exit(124)。无外部runtime清理权限。

源installer与prepare为60+30/90、CPU30/45、AS256MiB；只AST/metadata。回收器45+15/60、CPU30/45、AS256MiB；不执行原数学。外部H normals是控制调用限时，不等同云工作clock，也不保证网络服务在某秒返回。

## 实际与未知

作者仅写源码、读公开源码和元数据。没有import候选或调用数学。必要只读H取得公开协议/CLI，不创建job/runtime。旧UNKNOWN和不利结果不变。未来root必须保全plan/execute/inspect/collect原H封套及原content text，Python读取保留u64；本包不以JS重序列化H整数作为原件。UNKNOWN时只核原key的官方inspect，不新key绕过、不重放create，不改state/ledger/profile。

