# Same12 record-flush-r1 独立增量源审

结论：源码及新元数据准备可准入；本审未授权或执行科学。绑定 source tree 5b971b63b1f610cfc0b59117f18ec9c8b75f267f、freeze aa96b7064f6808e13e02f5fb631bc3eeca8c0e382135ab495c30d48af6f60996。全部91原件/673713字节独立Git读回；90冻结绑定一致。运行源为27件原字、5件改动和1件新observer。

## 数值路径

在V8只做文本操作，删去明确的phase包装/import、metrics可选参数、evidence.metrics赋值和一个转发keyword，bp_phase与science分别逐字还原为旧r1。RESOURCE声明也逐字相同。没有执行Python AST或数学函数。作者另存的AST/compile回执只按历史证据读取。

原DIRECT、同379行、12维、原parent预算及current旧48字，BP128、每QP64轮、独立完整KKT、strict warm与Schur正定/方向残差检查、固定F32路径全由未改源或上述机械等价接线承担。本次不重复证明已审原数学模块，也不把旧60/128结果升级成新完整比较。精确梯度误差仍仅诊断；更新仍来自真实scalar binary64反向图。

## 单记录同步不变量

设L为完整已登记位置数，F为fsynced frontier。新位置只在完整write及尺寸检查后加入。dirty文件必须fsync，随后通过regular/single-link/size及有位置时dev/ino检查，才置F=L。每条canonical记录构造完token后、第一次restore前强制屏障；每个读取序号必须小于F。

rollover先刷并关旧文件，再开新文件。引用仍逐次pread完整record、核前后fstat/lstat、record SHA、独立decoder与token全字；restore还必须与原canonical字节完全相同。即使哈希索引碰撞，实际token比较仍拒绝不相同原字。没有引入只比摘要而免物理读回的路径。

成功前缀内每次dirty flush覆盖非空且不交的新完整对象组，故次数不超过完整新token数。失败部分写后的finally flush不满足这个成功组证明，必须单列。新观测本身增加同步，不能推断总fsync、CPU或墙时必降。

## 失败尾部与预算

named、journal、token均在本次open/write之前扣全部请求长度和新文件数；失败不退款。因此在原单worker、create-only、无外部修改条件下，所有物理部分尾部均被预扣上界覆盖。一个observer可能在底层write已发生后抛错，调用者尚未收到写入计数；此时完整预扣仍覆盖尾部，size/frontier检查可以拒绝，不能标成保存成功。

失败时bytes/files是保守尝试上界，不是最终物理库存。真正库存、完整前缀和外部终态必须保留。硬信号可能跳过finally；也不声称停电或敌对文件系统下的无条件持久性。

原20MiB/480 science、23MiB/512 run和32MiB artifacts不变。最多18份各64KiB performance science快照与一份64KiB control末快照都使用原预算。不得因观测或finally失败而豁免cap。新源码仍可能碰cap或截止而不完成128。

## 观察、控制与实际门

固定24 phase、16 IO桶；1296是完整固定计划的phase上界，硬门4096；IO硬门2^31、活动深度8、最近16段、累计完成统计小于2^63。区间含子调用，不能相加成端到端成本。block operation不是字节，context switch不是等待秒数。

checkpoint可能仍处于projection-save的active scope；末快照位于其自身写入及postcheck之前，明确是前缀。observer错误可以令运行失败；本审不保证原异常message在二次观察错误下不变。

原owner的单child、spawn信号登记、WNOWAIT→持有PGID清理→reap、live/post-reap日志核查、pack和最终库存门未改。新namespace必须新metadata、真实runtime/输入/timeout/Root许可与外部终态。静态PASS不是科学执行准入，不是运行成功、速度提升、全局BP最优、金融收益或生产采用证明。
