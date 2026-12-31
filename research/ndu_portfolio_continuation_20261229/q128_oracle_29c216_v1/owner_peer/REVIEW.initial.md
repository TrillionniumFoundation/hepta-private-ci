# Q128 local owner 独立源码小审

结论：HOLD_SOURCE_ONLY，QO-B01 必修。此处只审 root owner，三数学模块是本代理作者源，不把本小审称其第三方批准。没有运行候选、数学函数、H 或 Git。

## 原字

owner.py：15,943 B，SHA256 2c2d9df139b38a5f1f2af0180359839f56f10008f17bf8a2c5f9343e42be6f3e。完整初读原字另存 OWNER.2c2d.original.py。源码来源为 root 给定的本地文件，不通过新远端调用。

## QO-B01：工作钟晚起算

Clock.started 在 main 中创建 Clock 时记录。随后 owner_path.resolve 与完整 read(owner_path) 位于 try 和 clock.setup 之前；setup 又执行 setitimer(ITIMER_REAL, 120)，其工作期限从较晚的 setup 时刻开始。

因此该读取及调度间隔不包含在实际 SIGALRM 工作期限内。clock.work 在每次数学文件回调处会检查 started+120，但单次数学评估期间依赖 SIGALRM，不能靠回调检查消除这段延长。若前置延迟大于30秒，工作alarm甚至可能在 started+150之后才到达。外层 timeout180+5不等于本owner声明的150秒绝对门。

最小修复：将 owner路径解析/原件读取移入 setup之后的受保护try；setup按 started+120秒减去安装alarm前新取的 monotonic_ns 计算剩余量，非正则先进入close/拒绝新工作。不得从setup时刻重新给完整120秒。

## 其余全文结论

Clock.close 在每次调用均min已有deadline、原started+150及now+30，随后无条件安装三个hard handlers并重读当前时间计算剩余量。未见旧COS的先发布bool后跳过arm问题。这里的结论仍受QO-B01修复约束。

producer只导入source/q4_oracle，reader只导入saved/verify_oracle，设计为两个独立进程。reader先核root观察的实际exit0、receipt与manifest完整pin、完整stdout/stderr、全部producer原件，再逐数学文件核pin/token，末尾复核整个parent未变。它没有将日志称为独立模型运行或scheduler权威证明；完整tool原封套由root另保全。

Output在open前以tuple一次发布非退款字节/名字reservation；数学callback仍3MiB，owner单件8MiB、总160MiB、128文件。成功路径检查没有未报告partial reservation，并给完整OUTPUT_MANIFEST及RECEIPT。失败路径先close，再保全算术prefix、pending完整字节与失败记录；未承诺不可捕获OS终止后必有完整失败档。

SOURCE_MANIFEST及18源码逐件全字，原输入SHA、root review原字、owner自身SHA、前后source token/body均有门。producer和reader输出命名空间分离，旧producer不重算。最终数学报告不替代外层host/source实际准入。

## 耐久措辞限制

Output对文件fd执行fsync，却没有对新建目录或文件父目录fsync。因此现源码可称成功路径完整写入与读回，不能据此声称断电/系统崩溃后所有新目录项必已耐久。若root要保留durable namespace合同，应补创建目录及新文件父目录的fsync；否则明确收窄这一措辞。这个条件不冒作已经观察到的数据丢失。

## 状态

原owner未修改。QO-B01未闭合前不准入执行。未来修订须绑定新完整owner SHA；此小审不代填root review flags或actual。

