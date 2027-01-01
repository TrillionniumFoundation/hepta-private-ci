# 固定 27 项资源与原件上界

状态：SOURCE_ONLY，所有界为静态预算，尚无本菜单实际运行。三数学模块、gate149与真实 training_updates104 均不变。本资格只加载五个纯标准库模块；训练器不加载。

## 计算与内存边界

原 bounded Work 的单实例 8192 操作、接纳输入/结果 256bit、risk_interval 512bit root-integer 检查不变。完整观测 gate 的 837 次受检算术由 388+388+13+19+19+10 得到；本菜单 12 次成功 gate 加 3 次候选拒绝前旧 reducer，共 11208 次。这不统计独立参考 Fraction 操作、序列化、Python 执行或内存，也不把 256bit 称为所有临时分配硬界。

沿用 reviewed native owner CPU soft/hard 10/15 秒、AS 256MiB、NOFILE64、CORE0、单 affinity CPU、nice15、30秒 child alarm。launcher wall45秒，未终态则原 PGID KILL 后至多5秒 reap；H 外层70秒/CPU100%/MemoryMax512MiB。stage 为无 candidate import 的60秒外层、45秒alarm，资源与原 full133 stage 相同。这些是上限，未保证当前主机就绪或完成时间。

## 每文件与共同留存

原 reviewed RUN_ONCE.py 9148B/2ac12c51f5945517c0d90d2caee56679738daf588392df8e6362b22a4c123777 原字不变，stdout/stderr 分别受 child RLIMIT_FSIZE64MiB 与完整回读 cap64MiB。START/transport 各有原固定 cap；本 owner RESULT 从 full133 的8MiB收紧至原 gate 计划的4MiB。

原 50067B 的 success/active/error 同时过估 witness 模板仍提供单 journal 上界：每 Fraction 双十进制串各78位加符号、每输入 hex32ASCII、两个活跃异常各128字符类型及512个补充平面字符，全部可选字段同时保留。固定 qualifier 每行在该结构外加 GateResult 的10个 Fraction、最多12个参考 Fraction、原标签/预期错误/fixture记录等少于 8KiB，因此每行按64KiB计。27行每份 journal/returned 对象至多1769472B；双份3538944B，加256KiB owner/全局/错误元数据=3801088B，小于4MiB。原始 journal 的 Fraction 以 owner hex 双串保存，比该十进制双串过估更短；returned 保留原 decimal numerator/denominator 形式。

固定菜单未返回对象时只存已有 journal；返回后在所有 owner 后置断言前已保留 returned 变量，最终 RESULT 明确两字段。真实 I/O/最终 close/fsync/stdout 失败仍可留下未被外层接受的 passed 字段，不能以磁盘 RESULT 单独升级成功。RESULT 写失败会尝试发保留错误的终态摘要；不能保证故障磁盘总能保存完整原件。

stage 累计 read96MiB/write8MiB/tar4MiB；envelope1MiB、单源1MiB；只 create 新0700 root / 0600文件，父链 nofollow 与完整原字检查不变。正常前置空间256MiB，stage额外8MiB及留存4MiB是观察门而非预留。两流128MiB + RESULT4MiB +其余有限源/状态低于此空间门；并发他任务仍可耗尽，原拒绝不放宽。

## 与真实训练预算分开

本资格绝不消耗原训练32MiB PUBLIC_CAP。后续真实训练 Evidence.document 仍4MiB单件/32MiB共同账，private64MiB不变。完整四乘六 successor 最多144个原字 witness，按64KiB总9437184B；独立单 context 短程最多6个/393216B。旧证据加新 witness 触共同账时按原错误拒绝，不能声称剩余额度已预留。

原 Evidence.document 只 file fsync，未含父目录 barrier；CURRENT 的原 replace+父目录同步失败界保留。gate witness 不表示崩溃原子提交或生产激活，费用仍旁账。
